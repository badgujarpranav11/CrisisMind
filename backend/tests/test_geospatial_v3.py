"""CrisisMind 3.0 - Geospatial Intelligence & Real-World Mapping Unit Tests (Phase 3).

Covers 20 comprehensive test scenarios:
1. Coordinate validation: valid coordinates within boundaries.
2. Coordinate validation: invalid latitude (< -90 or > 90) rejected.
3. Coordinate validation: invalid longitude (< -180 or > 180) rejected.
4. Coordinate validation: NaN, Inf, None, and non-numeric inputs rejected.
5. Coordinate validation: missing coordinates never treated as (0, 0).
6. Haversine distance: calculation matches known distance between Pune and Mumbai.
7. Haversine distance: zero distance for identical coordinates.
8. Haversine distance: symmetric distance d(A, B) == d(B, A).
9. Bounding box calculation: accurately computes min/max bounds for given radius.
10. Bounding box polar clamping: prevents latitude from exceeding [-90, 90].
11. Radius search: correctly filters incidents within radius from database.
12. Radius search: excludes incidents located beyond the specified radius.
13. Radius search: caps maximum search radius at 100 km.
14. Incident privacy masking: fuzzes coordinates for unauthorized callers.
15. Incident privacy masking: preserves exact coordinates for authorized responders.
16. Deterministic clustering: groups proximate incidents and isolates distant ones.
17. Deterministic clustering: computes accurate centroid and spread radius.
18. Deterministic clustering: aggregates disaster, severity, and crisis score metrics.
19. OpenStreetMap Overpass: parses mocked responses, caches hits, and falls back gracefully on timeout.
20. API Router endpoints: distance, nearby incidents, clusters, context, and status endpoints.
"""

from io import BytesIO
import json
import sqlite3
import time
from unittest import mock
from urllib.error import HTTPError, URLError

import pytest
from fastapi import HTTPException

from routers.geospatial import (
    ClusterRequest,
    GeoPointInput,
    analyze_clusters,
    get_distance,
    get_geographic_context,
    get_nearby_incidents,
    get_service_status,
)
from security import create_access_token, get_admin_api_key
from services.geospatial_service import (
    DEFAULT_CLUSTER_RADIUS_KM,
    DISCLAIMER_TEXT,
    MAX_SEARCH_RADIUS_KM,
    OSM_ATTRIBUTION,
    calculate_bounding_box,
    clear_geospatial_cache,
    cluster_geographic_points,
    fetch_osm_geographic_context,
    find_nearby_incidents,
    get_geospatial_status,
    haversine_distance,
    is_valid_coordinate,
    validate_coordinates,
)


@pytest.fixture(autouse=True)
def reset_cache_state():
    """Ensure in-memory geospatial cache is cleared before and after each test."""
    clear_geospatial_cache()
    yield
    clear_geospatial_cache()


# ==============================================================================
# 1-5: Coordinate Validation Tests
# ==============================================================================

def test_coordinate_validation_valid_bounds():
    """Test valid latitudes and longitudes pass validation."""
    assert is_valid_coordinate(18.5204, 73.8567) is True
    assert is_valid_coordinate(0.0, 0.0) is True
    assert is_valid_coordinate(-90.0, -180.0) is True
    assert is_valid_coordinate(90.0, 180.0) is True

    lat, lon = validate_coordinates("18.5204", "73.8567")
    assert lat == 18.5204
    assert lon == 73.8567


def test_coordinate_validation_invalid_latitude():
    """Test latitude outside [-90, 90] is rejected."""
    assert is_valid_coordinate(90.001, 73.85) is False
    assert is_valid_coordinate(-90.1, 73.85) is False
    assert is_valid_coordinate(180.0, 73.85) is False

    with pytest.raises(ValueError, match="Invalid coordinates"):
        validate_coordinates(95.0, 73.85)


def test_coordinate_validation_invalid_longitude():
    """Test longitude outside [-180, 180] is rejected."""
    assert is_valid_coordinate(18.52, 180.001) is False
    assert is_valid_coordinate(18.52, -180.1) is False

    with pytest.raises(ValueError, match="Invalid coordinates"):
        validate_coordinates(18.52, -195.0)


def test_coordinate_validation_nan_inf_none():
    """Test NaN, Inf, None, and non-numeric inputs are rejected safely."""
    assert is_valid_coordinate(float("nan"), 73.85) is False
    assert is_valid_coordinate(18.52, float("inf")) is False
    assert is_valid_coordinate(None, 73.85) is False
    assert is_valid_coordinate(18.52, None) is False
    assert is_valid_coordinate("not-a-number", 73.85) is False


def test_never_treat_missing_as_zero_zero():
    """Test that missing or invalid coordinates are never treated as (0, 0)."""
    assert is_valid_coordinate(None, None) is False
    assert is_valid_coordinate("", "") is False
    # Only legitimate (0, 0) numeric coordinates are valid, not None or blanks
    assert is_valid_coordinate(0.0, 0.0) is True


# ==============================================================================
# 6-8: Haversine Distance Tests
# ==============================================================================

def test_haversine_distance_known_landmarks():
    """Test distance between Pune (18.5204, 73.8567) and Mumbai (19.0760, 72.8777).
    Known great-circle distance is ~120 km.
    """
    res = haversine_distance(18.5204, 73.8567, 19.0760, 72.8777)
    km = res["kilometers"]
    meters = res["meters"]

    assert 115.0 <= km <= 125.0
    assert abs(meters - (km * 1000.0)) < 1.0


def test_haversine_distance_identical_points():
    """Test distance from a coordinate to itself is 0."""
    res = haversine_distance(18.5204, 73.8567, 18.5204, 73.8567)
    assert res["kilometers"] == 0.0
    assert res["meters"] == 0.0


def test_haversine_distance_symmetric():
    """Test that d(A, B) == d(B, A)."""
    d1 = haversine_distance(28.6139, 77.2090, 12.9716, 77.5946)
    d2 = haversine_distance(12.9716, 77.5946, 28.6139, 77.2090)
    assert abs(d1["kilometers"] - d2["kilometers"]) < 0.0001


# ==============================================================================
# 9-10: Bounding Box Calculation Tests
# ==============================================================================

def test_bounding_box_calculation():
    """Test bounding box calculation properly covers the requested radius."""
    bbox = calculate_bounding_box(18.5204, 73.8567, radius_km=10.0)
    assert bbox["min_latitude"] < 18.5204 < bbox["max_latitude"]
    assert bbox["min_longitude"] < 73.8567 < bbox["max_longitude"]
    assert bbox["radius_km"] == 10.0


def test_bounding_box_polar_clamping():
    """Test that bounding box clamps latitude to [-90, 90] near poles."""
    bbox = calculate_bounding_box(89.5, 0.0, radius_km=100.0)
    assert bbox["max_latitude"] <= 90.0
    assert bbox["min_latitude"] >= -90.0


# ==============================================================================
# 11-15: Incident Radius Search & Privacy Tests
# ==============================================================================

@pytest.fixture
def mock_incidents_db(tmp_path):
    """Create a temporary SQLite database seeded with controlled incidents."""
    db_file = tmp_path / "test_geo_incidents.db"
    with sqlite3.connect(db_file) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            CREATE TABLE incidents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                location TEXT,
                latitude REAL,
                longitude REAL,
                description TEXT,
                disaster TEXT,
                crisis_score INTEGER,
                severity TEXT,
                status TEXT,
                tracking_token TEXT,
                coordinates_available INTEGER DEFAULT 1,
                cluster_id INTEGER,
                created_at TEXT
            )
            """
        )
        # Incident 1: Pune City Center (0 km from Pune)
        cursor.execute(
            """
            INSERT INTO incidents (location, latitude, longitude, description, disaster, crisis_score, severity, status, coordinates_available, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            ("Shivajinagar, Pune", 18.5314, 73.8446, "Waterlogging on main road", "Flood", 65, "medium", "active", 1, "2026-11-01T10:00:00Z"),
        )
        # Incident 2: Kothrud, Pune (~4 km from Pune center)
        cursor.execute(
            """
            INSERT INTO incidents (location, latitude, longitude, description, disaster, crisis_score, severity, status, coordinates_available, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            ("Kothrud, Pune", 18.5074, 73.8077, "Tree fallen on electric wire", "Cyclone", 45, "low", "active", 1, "2026-11-01T10:05:00Z"),
        )
        # Incident 3: Mumbai (~120 km from Pune center - outside 20km radius)
        cursor.execute(
            """
            INSERT INTO incidents (location, latitude, longitude, description, disaster, crisis_score, severity, status, coordinates_available, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            ("Dadar, Mumbai", 19.0178, 72.8478, "High tide inundation", "Flood", 85, "critical", "active", 1, "2026-11-01T10:10:00Z"),
        )
        # Incident 4: No coordinates available
        cursor.execute(
            """
            INSERT INTO incidents (location, latitude, longitude, description, disaster, crisis_score, severity, status, coordinates_available, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            ("Unknown Street", 0.0, 0.0, "Missing GPS coordinates", "Fire", 30, "low", "active", 0, "2026-11-01T10:15:00Z"),
        )
        conn.commit()
    return str(db_file)


def test_find_nearby_incidents_filtering(mock_incidents_db):
    """Test that find_nearby_incidents returns incidents within radius and excludes distant ones."""
    # Search within 10 km from Pune Center (18.5204, 73.8567)
    results = find_nearby_incidents(
        latitude=18.5204,
        longitude=73.8567,
        radius_km=10.0,
        is_authorized=True,
        db_path=mock_incidents_db,
    )

    # Incidents 1 and 2 are within 10km; Incident 3 (Mumbai) and 4 (no coords) excluded
    assert len(results) == 2
    locations = [r["location"] for r in results]
    assert "Shivajinagar, Pune" in locations
    assert "Kothrud, Pune" in locations
    assert "Dadar, Mumbai" not in locations

    # Ensure results have distance attached and are sorted ascending
    assert results[0]["distance_km"] <= results[1]["distance_km"]


def test_find_nearby_incidents_excludes_beyond_radius(mock_incidents_db):
    """Test that a tiny radius (e.g. 0.5 km) excludes farther incidents."""
    results = find_nearby_incidents(
        latitude=18.5204,
        longitude=73.8567,
        radius_km=0.5,
        is_authorized=True,
        db_path=mock_incidents_db,
    )
    # Neither incident is within 500m of (18.5204, 73.8567)
    assert len(results) == 0


def test_find_nearby_incidents_caps_max_radius(mock_incidents_db):
    """Test that search radius is capped at 100 km."""
    # When requesting 500 km, radius should be capped at 100 km, so Mumbai (~120 km) is not returned
    results = find_nearby_incidents(
        latitude=18.5204,
        longitude=73.8567,
        radius_km=500.0,
        is_authorized=True,
        db_path=mock_incidents_db,
    )
    locations = [r["location"] for r in results]
    assert "Dadar, Mumbai" not in locations


def test_incident_privacy_masking_for_unauthorized(mock_incidents_db):
    """Test that unauthorized callers receive fuzzed coordinates (~1.1km grid)."""
    results = find_nearby_incidents(
        latitude=18.5204,
        longitude=73.8567,
        radius_km=15.0,
        is_authorized=False,
        db_path=mock_incidents_db,
    )
    assert len(results) >= 1
    for inc in results:
        assert inc.get("privacy_masked") is True
        # Fuzzed coordinate has at most 2 decimal places
        lat_str = str(inc["latitude"]).split(".")[-1]
        lon_str = str(inc["longitude"]).split(".")[-1]
        assert len(lat_str) <= 2
        assert len(lon_str) <= 2


def test_incident_privacy_exact_for_authorized_responder(mock_incidents_db):
    """Test that authorized responders receive unmasked high-precision coordinates."""
    results = find_nearby_incidents(
        latitude=18.5204,
        longitude=73.8567,
        radius_km=15.0,
        is_authorized=True,
        db_path=mock_incidents_db,
    )
    assert len(results) >= 1
    # Check that exact float 18.5314 is preserved
    pune_inc = next(r for r in results if r["location"] == "Shivajinagar, Pune")
    assert pune_inc.get("privacy_masked") is not True
    assert pune_inc["latitude"] == 18.5314
    assert pune_inc["longitude"] == 73.8446


# ==============================================================================
# 16-18: Deterministic Spatial Clustering Tests
# ==============================================================================

def test_deterministic_clustering_grouping():
    """Test clustering groups proximate points and isolates distant points."""
    points = [
        {"id": 1, "latitude": 18.5204, "longitude": 73.8567, "disaster": "Flood", "severity": "high", "crisis_score": 75},
        {"id": 2, "latitude": 18.5220, "longitude": 73.8580, "disaster": "Flood", "severity": "medium", "crisis_score": 60},
        {"id": 3, "latitude": 18.5210, "longitude": 73.8570, "disaster": "Flood", "severity": "high", "crisis_score": 80},
        # Distant point (Mumbai ~120 km away)
        {"id": 4, "latitude": 19.0760, "longitude": 72.8777, "disaster": "Fire", "severity": "critical", "crisis_score": 90},
    ]

    clusters = cluster_geographic_points(points, cluster_radius_km=2.0)
    assert len(clusters) == 2

    # Cluster 1 should contain 3 Pune points
    cluster_pune = next(c for c in clusters if c["incident_count"] == 3)
    assert set(cluster_pune["incident_ids"]) == {1, 2, 3}

    # Cluster 2 should contain 1 Mumbai point
    cluster_mumbai = next(c for c in clusters if c["incident_count"] == 1)
    assert cluster_mumbai["incident_ids"] == [4]


def test_deterministic_clustering_centroid_and_spread():
    """Test cluster centroid is computed as mean coordinates and spread is calculated."""
    points = [
        {"id": 10, "latitude": 18.0, "longitude": 73.0, "disaster": "Flood"},
        {"id": 11, "latitude": 18.01, "longitude": 73.01, "disaster": "Flood"},
    ]
    clusters = cluster_geographic_points(points, cluster_radius_km=5.0)
    assert len(clusters) == 1
    c = clusters[0]
    # Mean of (18.0, 18.01) is 18.005
    assert abs(c["center"]["latitude"] - 18.005) < 0.0001
    assert abs(c["center"]["longitude"] - 73.005) < 0.0001
    assert c["spread_km"] > 0.0


def test_deterministic_clustering_aggregations():
    """Test aggregation of disasters, severities, and crisis scores."""
    points = [
        {"id": 1, "latitude": 18.520, "longitude": 73.850, "disaster": "Flood", "severity": "critical", "crisis_score": 80},
        {"id": 2, "latitude": 18.521, "longitude": 73.851, "disaster": "Flood", "severity": "high", "crisis_score": 60},
        {"id": 3, "latitude": 18.522, "longitude": 73.852, "disaster": "Cyclone", "severity": "medium", "crisis_score": 70},
    ]
    clusters = cluster_geographic_points(points, cluster_radius_km=2.0)
    assert len(clusters) == 1
    c = clusters[0]
    assert c["top_disaster"] == "Flood"
    assert c["disaster_breakdown"] == {"Flood": 2, "Cyclone": 1}
    assert c["severity_breakdown"] == {"critical": 1, "high": 1, "medium": 1}
    assert c["avg_crisis_score"] == 70.0
    assert c["max_crisis_score"] == 80.0


# ==============================================================================
# 19: OpenStreetMap Overpass & Caching Tests
# ==============================================================================

def test_fetch_osm_context_mocked_success_and_caching():
    """Test OpenStreetMap Overpass query parsing, caching, and graceful timeout handling."""
    mock_overpass_payload = {
        "elements": [
            {
                "type": "node",
                "id": 101,
                "lat": 18.5205,
                "lon": 73.8568,
                "tags": {"amenity": "hospital", "name": "City General Hospital", "emergency": "yes"},
            },
            {
                "type": "node",
                "id": 102,
                "lat": 18.5250,
                "lon": 73.8600,
                "tags": {"amenity": "fire_station", "name": "Central Fire Brigade"},
            },
            {
                "type": "way",
                "id": 201,
                "center": {"lat": 18.5220, "lon": 73.8580},
                "tags": {"highway": "primary", "name": "JM Road"},
            },
        ]
    }

    mock_resp = mock.MagicMock()
    mock_resp.read.return_value = json.dumps(mock_overpass_payload).encode("utf-8")
    mock_resp.__enter__.return_value = mock_resp

    with mock.patch("services.geospatial_service.urlopen", return_value=mock_resp) as mock_url:
        # First call: hits provider and caches
        res1 = fetch_osm_geographic_context(18.5204, 73.8567, radius_km=2.0)
        assert res1["data_source"] == "live"
        assert res1["facility_count"] == 2
        assert res1["road_count"] == 1
        assert res1["attribution"] == OSM_ATTRIBUTION
        assert mock_url.call_count == 1

        # Second call: served from in-memory cache
        res2 = fetch_osm_geographic_context(18.5204, 73.8567, radius_km=2.0)
        assert res2["data_source"] == "cached"
        assert res2["facility_count"] == 2
        assert mock_url.call_count == 1  # No additional network call


def test_fetch_osm_context_timeout_graceful_fallback():
    """Test that Overpass timeout triggers clean fallback with disclaimer without crashing."""
    with mock.patch("services.geospatial_service.urlopen", side_effect=TimeoutError("Overpass gateway timeout")):
        res = fetch_osm_geographic_context(18.5204, 73.8567, radius_km=3.0)
        assert res["data_source"] == "fallback_unavailable"
        assert res["facilities"] == []
        assert res["roads"] == []
        assert "unavailable" in res["status_note"].lower()
        assert res["attribution"] == OSM_ATTRIBUTION


# ==============================================================================
# 20: Geospatial API Router Tests
# ==============================================================================

def test_router_endpoints_comprehensive(mock_incidents_db):
    """Test all /api/v3/geospatial endpoints end-to-end."""
    # 1. /distance endpoint
    dist_res = get_distance(lat1=18.5204, lon1=73.8567, lat2=19.0760, lon2=72.8777)
    assert 115.0 <= dist_res["kilometers"] <= 125.0
    assert dist_res["disclaimer"] == DISCLAIMER_TEXT

    # 1b. /distance 422 validation on bad coordinates
    with pytest.raises(HTTPException) as exc1:
        get_distance(lat1=95.0, lon1=73.8567, lat2=19.0760, lon2=72.8777)
    assert exc1.value.status_code == 422

    # 2. /incidents/nearby endpoint
    with mock.patch("services.geospatial_service.DB_FILE_PATH", mock_incidents_db):
        nearby_res = get_nearby_incidents(
            latitude=18.5204,
            longitude=73.8567,
            radius_km=15.0,
            authorization=None,
            token=None,
        )
        assert nearby_res["incident_count"] >= 1
        assert nearby_res["privacy_applied"] is True

    # 3. /clusters endpoint
    req = ClusterRequest(
        points=[
            GeoPointInput(latitude=18.520, longitude=73.850, id=1, disaster="Flood", severity="high", crisis_score=80),
            GeoPointInput(latitude=18.521, longitude=73.851, id=2, disaster="Flood", severity="medium", crisis_score=60),
        ],
        radius_km=2.0,
    )
    cluster_res = analyze_clusters(req)
    assert cluster_res["cluster_count"] == 1
    assert cluster_res["total_points"] == 2

    # 4. /status endpoint
    status_res = get_service_status()
    assert status_res["status"] == "operational"
    assert "cache_telemetry" in status_res
    assert status_res["disclaimer"] == DISCLAIMER_TEXT

    # 5. /context endpoint with mocked Overpass and Weather
    with mock.patch("routers.geospatial.fetch_osm_geographic_context") as mock_osm, \
         mock.patch("routers.geospatial.get_current_weather") as mock_w:
        mock_osm.return_value = {
            "center": {"latitude": 18.52, "longitude": 73.85},
            "radius_km": 3.0,
            "facilities": [{"name": "Test Clinic", "type": "clinic", "distance_km": 0.5}],
            "roads": [],
            "data_source": "live",
            "attribution": OSM_ATTRIBUTION,
            "disclaimer": DISCLAIMER_TEXT,
        }
        mock_w.return_value = {
            "current": {"temperature": 27.5, "weather_condition": "Partly Cloudy"},
            "data_status": "live",
        }

        ctx_res = get_geographic_context(
            latitude=18.52,
            longitude=73.85,
            radius_km=3.0,
            force_refresh=False,
            include_weather=True,
        )
        assert ctx_res["facility_count"] == 1
        assert ctx_res["weather"]["current"]["temperature"] == 27.5
        assert ctx_res["attribution"] == OSM_ATTRIBUTION
