"""CrisisMind 3.0 - Geospatial Intelligence API Router (Phase 3).

Provides versioned endpoints under `/api/v3/geospatial` for:
1. Distance calculation between two GPS coordinate pairs.
2. Radius-based real-world incident proximity queries with privacy fuzzing.
3. Deterministic incident coordinate clustering.
4. OpenStreetMap infrastructure and road context queries with weather integration.
5. Service status, provider telemetry, cache statistics, and attribution.
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from pydantic import BaseModel, Field

from security import (
    check_rate_limit,
    decode_access_token,
    geospatial_rate_limiter,
    verify_admin_api_key,
)
from services.geospatial_service import (
    DEFAULT_CLUSTER_RADIUS_KM,
    DISCLAIMER_TEXT,
    MAX_SEARCH_RADIUS_KM,
    OSM_ATTRIBUTION,
    OSM_ATTRIBUTION_URL,
    cluster_geographic_points,
    fetch_osm_geographic_context,
    find_nearby_incidents,
    get_geospatial_status,
    haversine_distance,
    is_valid_coordinate,
    validate_coordinates,
)
from services.weather_service import get_current_weather

logger = logging.getLogger("crisismind.geospatial_router")

router = APIRouter(prefix="/api/v3/geospatial", tags=["Geospatial Intelligence 3.0"])


# ==============================================================================
# Pydantic Schemas
# ==============================================================================

class DistanceResponse(BaseModel):
    meters: float
    kilometers: float
    point1: dict[str, float]
    point2: dict[str, float]
    disclaimer: str = DISCLAIMER_TEXT


class NearbyIncidentsResponse(BaseModel):
    center: dict[str, float]
    radius_km: float
    incident_count: int
    privacy_applied: bool
    incidents: list[dict[str, Any]]
    disclaimer: str = DISCLAIMER_TEXT


class GeoPointInput(BaseModel):
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    id: Any | None = None
    location: str | None = None
    disaster: str | None = None
    severity: str | None = None
    crisis_score: float | int | None = None


class ClusterRequest(BaseModel):
    points: list[GeoPointInput]
    radius_km: float = Field(default=DEFAULT_CLUSTER_RADIUS_KM, gt=0.0, le=50.0)


class ClusterResponse(BaseModel):
    cluster_count: int
    total_points: int
    radius_km: float
    clusters: list[dict[str, Any]]
    disclaimer: str = DISCLAIMER_TEXT


class GeographicContextResponse(BaseModel):
    center: dict[str, float]
    radius_km: float
    facility_count: int
    road_count: int
    facilities: list[dict[str, Any]]
    roads: list[dict[str, Any]]
    weather: dict[str, Any] | None = None
    data_source: str
    attribution: str = OSM_ATTRIBUTION
    attribution_url: str = OSM_ATTRIBUTION_URL
    disclaimer: str = DISCLAIMER_TEXT


# ==============================================================================
# Helper for Optional Responder Authorization
# ==============================================================================

def _is_request_authorized(authorization: str | None, token: str | None) -> bool:
    """Check if the caller has valid responder or admin credentials."""
    token_str = ""
    if isinstance(authorization, str) and authorization.startswith("Bearer "):
        token_str = authorization.replace("Bearer ", "").strip()
    elif isinstance(token, str) and token.strip():
        token_str = token.strip()

    if not token_str:
        return False

    if verify_admin_api_key(token_str):
        return True

    payload = decode_access_token(token_str)
    if payload and payload.get("role") in ("responder", "admin"):
        return True

    return False


# ==============================================================================
# Endpoints
# ==============================================================================

@router.get(
    "/distance",
    response_model=DistanceResponse,
    dependencies=[Depends(check_rate_limit(geospatial_rate_limiter))],
)
def get_distance(
    lat1: float = Query(..., description="Latitude of point 1 [-90, 90]"),
    lon1: float = Query(..., description="Longitude of point 1 [-180, 180]"),
    lat2: float = Query(..., description="Latitude of point 2 [-90, 90]"),
    lon2: float = Query(..., description="Longitude of point 2 [-180, 180]"),
) -> dict[str, Any]:
    """Calculate the great-circle Haversine distance between two GPS coordinates."""
    if not is_valid_coordinate(lat1, lon1):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Point 1 coordinates invalid: latitude={lat1}, longitude={lon1}. Must be [-90, 90] and [-180, 180].",
        )
    if not is_valid_coordinate(lat2, lon2):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Point 2 coordinates invalid: latitude={lat2}, longitude={lon2}. Must be [-90, 90] and [-180, 180].",
        )

    dist = haversine_distance(lat1, lon1, lat2, lon2)
    return {
        "meters": dist["meters"],
        "kilometers": dist["kilometers"],
        "point1": {"latitude": lat1, "longitude": lon1},
        "point2": {"latitude": lat2, "longitude": lon2},
        "disclaimer": DISCLAIMER_TEXT,
    }


@router.get(
    "/incidents/nearby",
    response_model=NearbyIncidentsResponse,
    dependencies=[Depends(check_rate_limit(geospatial_rate_limiter))],
)
def get_nearby_incidents(
    latitude: float = Query(..., description="Center latitude [-90, 90]"),
    longitude: float = Query(..., description="Center longitude [-180, 180]"),
    radius_km: float = Query(default=10.0, description="Search radius in kilometers (max 100km)"),
    limit: int = Query(default=100, description="Maximum incidents to return"),
    authorization: str | None = Header(default=None),
    token: str | None = Query(default=None),
) -> dict[str, Any]:
    """Search for recorded real-world incidents within radius_km.
    
    If caller is unauthenticated, coordinates and sensitive details are fuzzed to protect citizen privacy.
    """
    try:
        r_km = float(radius_km.default if hasattr(radius_km, "default") else radius_km)
    except (TypeError, ValueError):
        r_km = 10.0

    try:
        safe_limit = int(limit.default if hasattr(limit, "default") else limit)
    except (TypeError, ValueError):
        safe_limit = 100

    if not is_valid_coordinate(latitude, longitude):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Center coordinates invalid: latitude={latitude}, longitude={longitude}.",
        )
    if r_km <= 0.0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"radius_km must be positive, got {r_km}.",
        )

    capped_radius = min(r_km, MAX_SEARCH_RADIUS_KM)
    is_authorized = _is_request_authorized(authorization, token)

    incidents = find_nearby_incidents(
        latitude=latitude,
        longitude=longitude,
        radius_km=capped_radius,
        is_authorized=is_authorized,
        limit=safe_limit,
    )

    return {
        "center": {"latitude": latitude, "longitude": longitude},
        "radius_km": capped_radius,
        "incident_count": len(incidents),
        "privacy_applied": not is_authorized,
        "incidents": incidents,
        "disclaimer": DISCLAIMER_TEXT,
    }


@router.post(
    "/clusters",
    response_model=ClusterResponse,
    dependencies=[Depends(check_rate_limit(geospatial_rate_limiter))],
)
def analyze_clusters(payload: ClusterRequest) -> dict[str, Any]:
    """Deterministically cluster a given list of geographic incident points within radius_km."""
    points_dict = [p.model_dump() for p in payload.points]
    clusters = cluster_geographic_points(points_dict, cluster_radius_km=payload.radius_km)

    return {
        "cluster_count": len(clusters),
        "total_points": len(payload.points),
        "radius_km": payload.radius_km,
        "clusters": clusters,
        "disclaimer": DISCLAIMER_TEXT,
    }


@router.get(
    "/context",
    response_model=GeographicContextResponse,
    dependencies=[Depends(check_rate_limit(geospatial_rate_limiter))],
)
def get_geographic_context(
    latitude: float = Query(..., description="Center latitude [-90, 90]"),
    longitude: float = Query(..., description="Center longitude [-180, 180]"),
    radius_km: float = Query(default=3.0, description="Context radius in km (max 5km)"),
    force_refresh: bool = Query(default=False, description="Bypass cache"),
    include_weather: bool = Query(default=True, description="Attach live weather observation"),
) -> dict[str, Any]:
    """Retrieve public infrastructure (hospitals, shelters, fire stations) and roads from OpenStreetMap.
    
    Optionally includes coordinate weather observation from Open-Meteo.
    """
    if not is_valid_coordinate(latitude, longitude):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Coordinates invalid: latitude={latitude}, longitude={longitude}.",
        )

    osm_context = fetch_osm_geographic_context(
        latitude=latitude,
        longitude=longitude,
        radius_km=radius_km,
        force_refresh=force_refresh,
    )

    weather_data: dict[str, Any] | None = None
    if include_weather:
        try:
            weather_data = get_current_weather(
                latitude=latitude,
                longitude=longitude,
                force_refresh=force_refresh,
            )
        except Exception as exc:
            logger.warning("Weather fetch inside geospatial context failed: %s", exc)
            weather_data = None

    return {
        "center": osm_context.get("center", {"latitude": latitude, "longitude": longitude}),
        "radius_km": osm_context.get("radius_km", radius_km),
        "facility_count": osm_context.get("facility_count", len(osm_context.get("facilities", []))),
        "road_count": osm_context.get("road_count", len(osm_context.get("roads", []))),
        "facilities": osm_context.get("facilities", []),
        "roads": osm_context.get("roads", []),
        "weather": weather_data,
        "data_source": osm_context.get("data_source", "unknown"),
        "attribution": osm_context.get("attribution", OSM_ATTRIBUTION),
        "attribution_url": osm_context.get("attribution_url", OSM_ATTRIBUTION_URL),
        "disclaimer": DISCLAIMER_TEXT,
    }


@router.get("/status")
def get_service_status() -> dict[str, Any]:
    """Retrieve status, telemetry, cache metrics, and provider information for the Geospatial Intelligence service."""
    return get_geospatial_status()
