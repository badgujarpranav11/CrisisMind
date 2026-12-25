"""CrisisMind 3.0 - Geospatial Intelligence & Real-World Mapping Service.

Provides:
- Coordinate validation and boundary verification
- Accurate Haversine distance calculations (meters and km)
- Bounding-box computation for geographic search windows
- Radius search for real-world incidents with privacy-fuzzing compliance
- Deterministic spatial clustering of incident coordinates
- Bounded OpenStreetMap / Overpass API context retrieval with caching & timeouts
- Separation between real-world geographic coordinates and synthetic simulation grids
- OpenStreetMap attribution and educational decision-support disclaimers
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import logging
import math
import os
import sqlite3
import threading
import time
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from database import DB_FILE_PATH, get_db_connection
from security import apply_incident_privacy, fuzz_coordinate

logger = logging.getLogger("crisismind.geospatial")

# Constants
EARTH_RADIUS_KM = 6371.0
EARTH_RADIUS_METERS = 6371000.0

MAX_SEARCH_RADIUS_KM = 100.0
DEFAULT_CLUSTER_RADIUS_KM = 2.0
MAX_OVERPASS_RADIUS_KM = 5.0

OVERPASS_TIMEOUT_SECONDS = int(os.getenv("CRISIS_OVERPASS_TIMEOUT", "10"))
OVERPASS_CACHE_TTL_SECONDS = int(os.getenv("CRISIS_OVERPASS_CACHE_TTL", "900"))  # 15 minutes
OVERPASS_ENDPOINT = os.getenv("CRISIS_OVERPASS_ENDPOINT", "https://overpass-api.de/api/interpreter")

DISCLAIMER_TEXT = (
    "Geospatial data, facility markers, and proximity calculations are provided for "
    "educational and decision-support simulation purposes only. Routes and facility points "
    "do NOT constitute certified evacuation corridors or verified real-time rescue directions."
)

OSM_ATTRIBUTION = "© OpenStreetMap contributors"
OSM_ATTRIBUTION_URL = "https://www.openstreetmap.org/copyright"

# In-memory thread-safe cache for external geographic queries
_OVERPASS_CACHE: dict[str, dict[str, Any]] = {}
_OVERPASS_CACHE_LOCK = threading.Lock()
_CACHE_HITS = 0
_CACHE_MISSES = 0


# ============================================================================
# Coordinate Validation & Geometry Helpers
# ============================================================================

def is_valid_coordinate(latitude: Any, longitude: Any) -> bool:
    """Validate that latitude and longitude are valid numeric coordinates within physical bounds.
    
    Latitude must be between -90.0 and +90.0 degrees.
    Longitude must be between -180.0 and +180.0 degrees.
    Missing, NaN, or non-numeric values return False.
    """
    if latitude is None or longitude is None:
        return False
    try:
        lat = float(latitude)
        lon = float(longitude)
    except (ValueError, TypeError):
        return False

    if math.isnan(lat) or math.isinf(lat) or math.isnan(lon) or math.isinf(lon):
        return False

    return -90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0


def validate_coordinates(latitude: Any, longitude: Any) -> tuple[float, float]:
    """Validate and return float coordinates, or raise ValueError if invalid."""
    if not is_valid_coordinate(latitude, longitude):
        raise ValueError(
            f"Invalid coordinates: latitude={latitude}, longitude={longitude}. "
            "Latitude must be [-90, 90] and longitude [-180, 180]."
        )
    return float(latitude), float(longitude)


def haversine_distance(
    lat1: float, lon1: float, lat2: float, lon2: float
) -> dict[str, float]:
    """Calculate great-circle distance between two GPS coordinates using the Haversine formula.
    
    Returns a dictionary with distance in meters and kilometers.
    """
    v_lat1, v_lon1 = validate_coordinates(lat1, lon1)
    v_lat2, v_lon2 = validate_coordinates(lat2, lon2)

    phi1 = math.radians(v_lat1)
    phi2 = math.radians(v_lat2)
    delta_phi = math.radians(v_lat2 - v_lat1)
    delta_lambda = math.radians(v_lon2 - v_lon1)

    a = (
        math.sin(delta_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
    )
    # Clamp 'a' to [0.0, 1.0] to prevent math domain error due to floating point inaccuracies
    a = min(1.0, max(0.0, a))
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))

    meters = EARTH_RADIUS_METERS * c
    kilometers = EARTH_RADIUS_KM * c

    return {
        "meters": round(meters, 2),
        "kilometers": round(kilometers, 4),
    }


def calculate_bounding_box(
    latitude: float, longitude: float, radius_km: float
) -> dict[str, float]:
    """Calculate approximate bounding box coordinates for a circle of radius_km around (lat, lon)."""
    v_lat, v_lon = validate_coordinates(latitude, longitude)
    r_km = max(0.01, min(float(radius_km), MAX_SEARCH_RADIUS_KM))

    # 1 degree latitude ~= 111.32 km
    delta_lat = (r_km / EARTH_RADIUS_KM) * (180.0 / math.pi)

    # 1 degree longitude depends on latitude
    lat_rad = math.radians(v_lat)
    cos_lat = math.cos(lat_rad)
    if abs(cos_lat) < 1e-6:
        delta_lon = 180.0  # Near the poles
    else:
        delta_lon = (r_km / (EARTH_RADIUS_KM * cos_lat)) * (180.0 / math.pi)

    min_lat = max(-90.0, v_lat - delta_lat)
    max_lat = min(90.0, v_lat + delta_lat)
    min_lon = max(-180.0, v_lon - delta_lon)
    max_lon = min(180.0, v_lon + delta_lon)

    return {
        "min_latitude": round(min_lat, 6),
        "min_longitude": round(min_lon, 6),
        "max_latitude": round(max_lat, 6),
        "max_longitude": round(max_lon, 6),
        "radius_km": round(r_km, 2),
    }


# ============================================================================
# Real-World Incident Spatial Radius Search & Queries
# ============================================================================

def find_nearby_incidents(
    latitude: float,
    longitude: float,
    radius_km: float,
    is_authorized: bool = False,
    limit: int = 100,
    db_path: str | None = None,
) -> list[dict[str, Any]]:
    """Retrieve incidents located within radius_km from (latitude, longitude).
    
    - Validates coordinates and caps radius at 100 km.
    - Filters by bounding box first, then applies exact Haversine distance.
    - Never treats missing/zero coordinates as valid real-world points unless verified.
    - If caller is not authorized, coordinates and sensitive details are fuzzed.
    - Results are sorted deterministically by distance ascending.
    """
    target_db = db_path if db_path is not None else DB_FILE_PATH
    v_lat, v_lon = validate_coordinates(latitude, longitude)
    capped_radius = max(0.05, min(float(radius_km), MAX_SEARCH_RADIUS_KM))
    try:
        raw_limit = int(limit)
    except (TypeError, ValueError):
        raw_limit = 100
    safe_limit = max(1, min(raw_limit, 500))

    bbox = calculate_bounding_box(v_lat, v_lon, capped_radius)

    incidents: list[dict[str, Any]] = []

    try:
        with sqlite3.connect(target_db) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            # Query incidents within the coarse bounding box where coordinates are recorded
            cursor.execute(
                """
                SELECT id, location, latitude, longitude, description, disaster,
                       crisis_score, severity, status, tracking_token, coordinates_available,
                       cluster_id, created_at
                FROM incidents
                WHERE coordinates_available = 1
                  AND latitude >= ? AND latitude <= ?
                  AND longitude >= ? AND longitude <= ?
                ORDER BY id DESC
                """,
                (
                    bbox["min_latitude"],
                    bbox["max_latitude"],
                    bbox["min_longitude"],
                    bbox["max_longitude"],
                ),
            )
            rows = cursor.fetchall()
    except Exception as exc:
        logger.error("Failed to query nearby incidents from database: %s", exc)
        return []

    for row in rows:
        row_dict = dict(row)
        lat = row_dict.get("latitude")
        lon = row_dict.get("longitude")

        if not is_valid_coordinate(lat, lon):
            continue

        dist_info = haversine_distance(v_lat, v_lon, float(lat), float(lon))
        dist_km = dist_info["kilometers"]

        if dist_km <= capped_radius:
            row_dict["distance_km"] = dist_km
            row_dict["distance_meters"] = dist_info["meters"]

            # Apply incident privacy protection for non-responders
            processed = apply_incident_privacy(row_dict, is_authorized=is_authorized)
            incidents.append(processed)

    # Sort deterministically by distance ascending, then id
    incidents.sort(key=lambda item: (item.get("distance_km", 0.0), item.get("id", 0)))
    return incidents[:safe_limit]


# ============================================================================
# Deterministic Spatial Clustering
# ============================================================================

def cluster_geographic_points(
    points: list[dict[str, Any]],
    cluster_radius_km: float = DEFAULT_CLUSTER_RADIUS_KM,
) -> list[dict[str, Any]]:
    """Deterministically group geographic points into spatial clusters within cluster_radius_km.
    
    Each point must have 'latitude' and 'longitude'. Optional fields like 'id', 'disaster',
    'severity', 'crisis_score' are aggregated into cluster telemetry.
    
    Clustering is deterministic: points are sorted by ID or coordinates prior to grouping.
    Centroids are computed as arithmetic mean coordinates, and spread is maximum distance
    from the centroid in kilometers.
    """
    valid_points: list[dict[str, Any]] = []
    for pt in points:
        lat = pt.get("latitude")
        lon = pt.get("longitude")
        if is_valid_coordinate(lat, lon):
            valid_points.append(dict(pt))

    if not valid_points:
        return []

    # Sort points deterministically: by ID if present, otherwise by (lat, lon)
    def point_sort_key(p: dict[str, Any]) -> tuple:
        pid = p.get("id")
        if pid is not None:
            try:
                return (0, int(pid))
            except (ValueError, TypeError):
                return (0, str(pid))
        return (1, float(p["latitude"]), float(p["longitude"]))

    valid_points.sort(key=point_sort_key)

    radius_km = max(0.1, min(float(cluster_radius_km), 25.0))
    clusters: list[dict[str, Any]] = []
    visited: set[int] = set()

    for i, seed in enumerate(valid_points):
        if i in visited:
            continue

        cluster_members = [seed]
        visited.add(i)

        for j in range(i + 1, len(valid_points)):
            if j in visited:
                continue
            candidate = valid_points[j]
            dist = haversine_distance(
                float(seed["latitude"]),
                float(seed["longitude"]),
                float(candidate["latitude"]),
                float(candidate["longitude"]),
            )["kilometers"]

            if dist <= radius_km:
                cluster_members.append(candidate)
                visited.add(j)

        # Compute centroid
        mean_lat = sum(float(m["latitude"]) for m in cluster_members) / len(cluster_members)
        mean_lon = sum(float(m["longitude"]) for m in cluster_members) / len(cluster_members)

        # Compute maximum spread from centroid
        spread_km = 0.0
        for m in cluster_members:
            d = haversine_distance(mean_lat, mean_lon, float(m["latitude"]), float(m["longitude"]))["kilometers"]
            if d > spread_km:
                spread_km = d

        # Aggregate incident telemetry
        incident_ids = [m.get("id") for m in cluster_members if m.get("id") is not None]
        disasters: dict[str, int] = {}
        severities: dict[str, int] = {}
        scores: list[float] = []

        for m in cluster_members:
            dis = m.get("disaster", "unknown")
            disasters[dis] = disasters.get(dis, 0) + 1
            sev = m.get("severity", "unknown")
            severities[sev] = severities.get(sev, 0) + 1
            if m.get("crisis_score") is not None:
                try:
                    scores.append(float(m["crisis_score"]))
                except (ValueError, TypeError):
                    pass

        avg_score = round(sum(scores) / len(scores), 1) if scores else 0.0
        max_score = max(scores) if scores else 0.0

        cluster_id = f"geo-cluster-{len(clusters) + 1}"
        clusters.append({
            "cluster_id": cluster_id,
            "center": {
                "latitude": round(mean_lat, 6),
                "longitude": round(mean_lon, 6),
            },
            "incident_count": len(cluster_members),
            "spread_km": round(spread_km, 3),
            "radius_threshold_km": radius_km,
            "incident_ids": incident_ids,
            "top_disaster": max(disasters, key=disasters.get) if disasters else "unknown",
            "disaster_breakdown": disasters,
            "severity_breakdown": severities,
            "avg_crisis_score": avg_score,
            "max_crisis_score": max_score,
            "members": [
                {
                    "id": m.get("id"),
                    "latitude": round(float(m["latitude"]), 6),
                    "longitude": round(float(m["longitude"]), 6),
                    "location": m.get("location", ""),
                    "disaster": m.get("disaster", "unknown"),
                    "severity": m.get("severity", "unknown"),
                    "crisis_score": m.get("crisis_score", 0),
                }
                for m in cluster_members
            ],
        })

    # Sort clusters descending by incident count then max_crisis_score
    clusters.sort(key=lambda c: (c["incident_count"], c["max_crisis_score"]), reverse=True)
    return clusters


# ============================================================================
# Bounded OpenStreetMap / Overpass Context Provider
# ============================================================================

def _build_overpass_cache_key(lat: float, lon: float, radius_km: float) -> str:
    """Generate cache key normalized to ~2 decimal places (~1.1km grid)."""
    return f"osm_{round(lat, 2)}_{round(lon, 2)}_{round(radius_km, 1)}"


def fetch_osm_geographic_context(
    latitude: float,
    longitude: float,
    radius_km: float = 3.0,
    force_refresh: bool = False,
) -> dict[str, Any]:
    """Retrieve public infrastructure and road context from OpenStreetMap via Overpass API.
    
    - Bounded bounding box calculation (radius capped at 5 km).
    - In-memory TTL caching with hit/miss telemetry.
    - 10-second timeout.
    - Graceful fallback with source attribution and error state on failure.
    """
    global _CACHE_HITS, _CACHE_MISSES

    v_lat, v_lon = validate_coordinates(latitude, longitude)
    capped_radius = max(0.5, min(float(radius_km), MAX_OVERPASS_RADIUS_KM))
    cache_key = _build_overpass_cache_key(v_lat, v_lon, capped_radius)

    now = time.time()

    # Check cache unless force_refresh
    if not force_refresh:
        with _OVERPASS_CACHE_LOCK:
            cached = _OVERPASS_CACHE.get(cache_key)
            if cached and (now - cached["cached_at"]) < OVERPASS_CACHE_TTL_SECONDS:
                _CACHE_HITS += 1
                return {
                    **cached["data"],
                    "data_source": "cached",
                    "cache_age_seconds": round(now - cached["cached_at"], 1),
                }

    _CACHE_MISSES += 1
    bbox = calculate_bounding_box(v_lat, v_lon, capped_radius)
    # Overpass bbox format: (south, west, north, east) -> (min_lat, min_lon, max_lat, max_lon)
    bbox_str = f"{bbox['min_latitude']},{bbox['min_longitude']},{bbox['max_latitude']},{bbox['max_longitude']}"

    overpass_query = f"""[out:json][timeout:{OVERPASS_TIMEOUT_SECONDS}];
(
  node["amenity"~"hospital|clinic|shelter|fire_station|police"]({bbox_str});
  way["highway"~"primary|secondary|trunk|motorway"]({bbox_str});
);
out center 40;"""

    req_data = urlencode({"data": overpass_query}).encode("utf-8")
    req = Request(
        OVERPASS_ENDPOINT,
        data=req_data,
        headers={
            "User-Agent": "CrisisMind-Emergency-DSS/3.0 (https://crisismind.org; educational research)",
            "Accept": "application/json",
        },
    )

    try:
        with urlopen(req, timeout=OVERPASS_TIMEOUT_SECONDS) as response:
            raw_body = response.read().decode("utf-8")
            payload = json.loads(raw_body)
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        logger.warning("Overpass API request failed (%s): %s", type(exc).__name__, exc)
        # Check if we have stale cached data to return gracefully
        with _OVERPASS_CACHE_LOCK:
            cached = _OVERPASS_CACHE.get(cache_key)
            if cached:
                return {
                    **cached["data"],
                    "data_source": "stale_fallback",
                    "status_note": f"Live query failed ({type(exc).__name__}); serving stale cached data.",
                    "attribution": OSM_ATTRIBUTION,
                    "attribution_url": OSM_ATTRIBUTION_URL,
                    "disclaimer": DISCLAIMER_TEXT,
                }

        # Return clean empty context with explicit fallback status
        return {
            "center": {"latitude": v_lat, "longitude": v_lon},
            "radius_km": capped_radius,
            "facilities": [],
            "roads": [],
            "data_source": "fallback_unavailable",
            "status_note": f"External OpenStreetMap service unavailable ({type(exc).__name__}). Using fallback mode.",
            "attribution": OSM_ATTRIBUTION,
            "attribution_url": OSM_ATTRIBUTION_URL,
            "disclaimer": DISCLAIMER_TEXT,
        }

    # Parse Overpass elements
    elements = payload.get("elements", [])
    facilities: list[dict[str, Any]] = []
    roads: list[dict[str, Any]] = []

    for el in elements:
        tags = el.get("tags", {})
        amenity = tags.get("amenity")
        highway = tags.get("highway")
        name = tags.get("name") or tags.get("name:en") or "Unnamed"

        # Coordinates may be in 'lat'/'lon' or 'center' for ways
        lat = el.get("lat") or (el.get("center", {}).get("lat") if "center" in el else None)
        lon = el.get("lon") or (el.get("center", {}).get("lon") if "center" in el else None)

        if not is_valid_coordinate(lat, lon):
            continue

        dist_km = haversine_distance(v_lat, v_lon, float(lat), float(lon))["kilometers"]

        if amenity in ("hospital", "clinic", "shelter", "fire_station", "police"):
            facilities.append({
                "osm_id": el.get("id"),
                "name": name,
                "type": amenity,
                "latitude": round(float(lat), 6),
                "longitude": round(float(lon), 6),
                "distance_km": dist_km,
                "emergency_capable": tags.get("emergency") == "yes" or amenity in ("hospital", "fire_station"),
            })
        elif highway:
            roads.append({
                "osm_id": el.get("id"),
                "name": name,
                "highway_type": highway,
                "latitude": round(float(lat), 6),
                "longitude": round(float(lon), 6),
                "distance_km": dist_km,
            })

    facilities.sort(key=lambda f: f["distance_km"])
    roads.sort(key=lambda r: r["distance_km"])

    result_data = {
        "center": {"latitude": v_lat, "longitude": v_lon},
        "radius_km": capped_radius,
        "facilities": facilities[:25],
        "roads": roads[:25],
        "facility_count": len(facilities),
        "road_count": len(roads),
        "data_source": "live",
        "attribution": OSM_ATTRIBUTION,
        "attribution_url": OSM_ATTRIBUTION_URL,
        "disclaimer": DISCLAIMER_TEXT,
    }

    # Store in cache
    with _OVERPASS_CACHE_LOCK:
        _OVERPASS_CACHE[cache_key] = {
            "data": result_data,
            "cached_at": now,
        }
        # Evict old entries if cache grows past 200
        if len(_OVERPASS_CACHE) > 200:
            oldest_key = min(_OVERPASS_CACHE.keys(), key=lambda k: _OVERPASS_CACHE[k]["cached_at"])
            _OVERPASS_CACHE.pop(oldest_key, None)

    return result_data


def get_geospatial_status() -> dict[str, Any]:
    """Return status, telemetry, provider information, and health for the geospatial service."""
    now = time.time()
    with _OVERPASS_CACHE_LOCK:
        active_cache_entries = sum(
            1 for c in _OVERPASS_CACHE.values() if (now - c["cached_at"]) < OVERPASS_CACHE_TTL_SECONDS
        )
        total_cache_entries = len(_OVERPASS_CACHE)

    return {
        "service": "CrisisMind Geospatial Intelligence Layer",
        "version": "3.0",
        "status": "operational",
        "providers": {
            "geocoding": "Nominatim / OpenStreetMap (geopy)",
            "context": "Overpass API (OpenStreetMap)",
            "weather": "Open-Meteo Integration",
        },
        "attribution": {
            "openstreetmap": OSM_ATTRIBUTION,
            "url": OSM_ATTRIBUTION_URL,
        },
        "cache_telemetry": {
            "active_entries": active_cache_entries,
            "total_cached_keys": total_cache_entries,
            "cache_ttl_seconds": OVERPASS_CACHE_TTL_SECONDS,
            "cache_hits": _CACHE_HITS,
            "cache_misses": _CACHE_MISSES,
        },
        "disclaimer": DISCLAIMER_TEXT,
    }


def clear_geospatial_cache() -> None:
    """Clear in-memory Overpass cache (useful for testing)."""
    global _CACHE_HITS, _CACHE_MISSES
    with _OVERPASS_CACHE_LOCK:
        _OVERPASS_CACHE.clear()
        _CACHE_HITS = 0
        _CACHE_MISSES = 0
