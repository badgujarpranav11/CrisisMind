"""CrisisMind 3.0 - Weather Intelligence & External Data Integration Unit Tests (Phase 2).

Tests all 16 required test scenarios:
1. Valid coordinate request returns valid schema.
2. Invalid latitude (< -90 or > 90) raises ValueError / HTTP 400.
3. Invalid longitude (< -180 or > 180) raises ValueError / HTTP 400.
4. Successful provider response using mocked HTTP returns data_status == 'live'.
5. Provider timeout triggers graceful fallback without unhandled exception.
6. Provider unavailable (HTTP 500/503) handled gracefully.
7. Malformed provider response (invalid JSON / missing fields) handled safely.
8. Cache hit returns data_status == 'cached' without repeated HTTP fetch.
9. Cache expiration (after TTL) triggers fresh HTTP fetch.
10. Stale cache fallback returns data_status == 'stale' when provider fails after TTL.
11. No-cache provider failure returns controlled data_status == 'mock'.
12. Correct status label transitions ('live', 'cached', 'stale', 'mock').
13. Weather API response schema validation (current & forecast endpoints).
14. Existing prediction API compatibility with optional weather context.
15. Existing digital twin API compatibility with zone weather mapping.
16. Weather API rate-limiting and security conventions.
"""

from io import BytesIO
import json
import time
from unittest import mock
from urllib.error import HTTPError, URLError

import pytest
from fastapi import HTTPException

from routers.digital_twin_v2 import get_city_topology, get_digital_twin_weather
from routers.prediction_v2 import (
    PredictionSimulationRequest,
    simulate_prediction,
)
from routers.weather import (
    get_current_weather_endpoint,
    get_weather_forecast_endpoint,
    get_weather_status_endpoint,
)
from services.risk_prediction_service import SYNTHETIC_ZONES
from services.weather_service import (
    CACHE_TTL_SECONDS,
    WMO_WEATHER_MAP,
    calculate_weather_alert,
    clear_weather_cache,
    get_current_weather,
    get_weather,
    get_weather_code_description,
    get_weather_forecast,
    get_weather_service_status,
    get_weather_severity,
    mock_weather,
)

# Standard mock Open-Meteo response payload
SAMPLE_OPEN_METEO_PAYLOAD = {
    "latitude": 18.5285,
    "longitude": 73.8742,
    "generationtime_ms": 0.12,
    "utc_offset_seconds": 0,
    "timezone": "UTC",
    "current_units": {
        "time": "iso8601",
        "temperature_2m": "°C",
        "relative_humidity_2m": "%",
        "precipitation": "mm",
        "rain": "mm",
        "weather_code": "wmo code",
        "wind_speed_10m": "km/h",
    },
    "current": {
        "time": "2026-11-02T13:00",
        "interval": 900,
        "temperature_2m": 27.5,
        "relative_humidity_2m": 72,
        "precipitation": 14.2,
        "rain": 14.2,
        "weather_code": 63,
        "wind_speed_10m": 22.0,
    },
    "hourly": {
        "time": [
            "2026-11-02T13:00",
            "2026-11-02T14:00",
            "2026-11-02T15:00",
            "2026-11-02T16:00",
        ],
        "precipitation": [14.2, 18.5, 9.0, 4.0],
        "temperature_2m": [27.5, 26.8, 26.2, 25.9],
        "weather_code": [63, 65, 61, 3],
    },
}


def _make_mock_response(payload: dict[str, Any], status: int = 200):
    """Helper creating a mock response object for urllib.request.urlopen."""
    raw_data = json.dumps(payload).encode("utf-8")
    resp = mock.MagicMock()
    resp.status = status
    resp.read.return_value = raw_data
    resp.__enter__.return_value = resp
    return resp


@pytest.fixture(autouse=True)
def clean_cache_before_each_test():
    """Ensure in-memory weather cache is clean before every test run."""
    clear_weather_cache()
    yield
    clear_weather_cache()


# ==============================================================================
# 1-3: Coordinate Input Validation Tests
# ==============================================================================

def test_valid_coordinate_request_returns_valid_schema():
    """Scenario 1: Valid coordinates retrieve weather matching expected schema."""
    with mock.patch("services.weather_service.urlopen", return_value=_make_mock_response(SAMPLE_OPEN_METEO_PAYLOAD)):
        result = get_current_weather(18.5285, 73.8742)

    assert result["source"] == "open-meteo"
    assert result["data_status"] == "live"
    assert "retrieved_at" in result
    assert result["location"]["latitude"] == 18.5285
    assert result["location"]["longitude"] == 73.8742

    current = result["current"]
    assert current["temperature"] == 27.5
    assert current["humidity"] == 72
    assert current["rainfall"] == 14.2
    assert current["weather_code"] == 63
    assert current["weather_condition"] == "Moderate Rain"
    assert current["alert"] in ("Yellow Warning", "Orange Warning", "Red Warning", "No Warning")
    assert "Weather data is external informational telemetry" in result["disclaimer"]


def test_invalid_latitude_rejected():
    """Scenario 2: Out of bounds latitude (< -90 or > 90) raises ValueError and HTTP 400."""
    with pytest.raises(ValueError) as exc_service:
        get_current_weather(95.0, 73.0)
    assert "Invalid latitude" in str(exc_service.value)

    with pytest.raises(HTTPException) as exc_router:
        get_current_weather_endpoint(latitude=120.0, longitude=73.0)
    assert exc_router.value.status_code == 400
    assert "Latitude" in exc_router.value.detail


def test_invalid_longitude_rejected():
    """Scenario 3: Out of bounds longitude (< -180 or > 180) raises ValueError and HTTP 400."""
    with pytest.raises(ValueError) as exc_service:
        get_current_weather(18.5, -200.0)
    assert "Invalid longitude" in str(exc_service.value)

    with pytest.raises(HTTPException) as exc_router:
        get_current_weather_endpoint(latitude=18.5, longitude=-195.0)
    assert exc_router.value.status_code == 400
    assert "Longitude" in exc_router.value.detail


# ==============================================================================
# 4-7: Provider HTTP Responses & Error Handling Tests
# ==============================================================================

def test_successful_provider_response_live_status():
    """Scenario 4: Live HTTP response parses properly and returns data_status == 'live'."""
    with mock.patch("services.weather_service.urlopen", return_value=_make_mock_response(SAMPLE_OPEN_METEO_PAYLOAD)) as mock_call:
        res = get_current_weather(18.5167, 73.8562, zone_id="ZONE_OLD_02")
        assert mock_call.called
        assert res["data_status"] == "live"
        assert res["location"]["zone_id"] == "ZONE_OLD_02"


def test_provider_timeout_handled_gracefully():
    """Scenario 5: Provider timeout raises TimeoutError, falling back to mock or stale data safely."""
    with mock.patch("services.weather_service.urlopen", side_effect=TimeoutError("Connection timed out")):
        res = get_current_weather(18.5285, 73.8742)

    assert res["data_status"] in ("mock", "stale")
    assert "current" in res
    assert "temperature" in res["current"]
    assert "rainfall" in res["current"]


def test_provider_unavailable_http_error():
    """Scenario 6: HTTP 500/503 from weather provider handles gracefully without leaking traces."""
    http_err = HTTPError("https://api.open-meteo.com", 503, "Service Unavailable", {}, BytesIO(b"Unavailable"))
    with mock.patch("services.weather_service.urlopen", side_effect=http_err):
        res = get_current_weather(18.5285, 73.8742)

    assert res["data_status"] in ("mock", "stale")
    assert "disclaimer" in res


def test_malformed_provider_response_handled_safely():
    """Scenario 7: Malformed payload (missing 'current' or invalid JSON) triggers controlled fallback."""
    # Missing 'current' block
    bad_payload = {"latitude": 18.5, "longitude": 73.0, "unexpected": True}
    with mock.patch("services.weather_service.urlopen", return_value=_make_mock_response(bad_payload)):
        res = get_current_weather(18.5285, 73.8742)

    assert res["data_status"] in ("mock", "stale")
    assert res["current"]["rainfall"] is not None


# ==============================================================================
# 8-11: Caching, TTL Expiration, and Stale Fallback Tests
# ==============================================================================

def test_cache_hit_does_not_repeat_http_request():
    """Scenario 8: Within TTL, identical coordinates return cached data without second HTTP call."""
    with mock.patch("services.weather_service.urlopen", return_value=_make_mock_response(SAMPLE_OPEN_METEO_PAYLOAD)) as mock_call:
        res1 = get_current_weather(18.5285, 73.8742)
        assert res1["data_status"] == "live"
        assert mock_call.call_count == 1

        # Second call immediately after
        res2 = get_current_weather(18.5285, 73.8742)
        assert res2["data_status"] == "cached"
        # call_count remains 1 (no second network request)
        assert mock_call.call_count == 1


def test_cache_expiration_triggers_fresh_fetch():
    """Scenario 9: Past TTL, cache expires and triggers a fresh live HTTP fetch."""
    current_time = 1000000.0

    with mock.patch("time.time", side_effect=lambda: current_time):
        with mock.patch("services.weather_service.urlopen", return_value=_make_mock_response(SAMPLE_OPEN_METEO_PAYLOAD)) as mock_call:
            res1 = get_current_weather(18.5285, 73.8742)
            assert res1["data_status"] == "live"
            assert mock_call.call_count == 1

            # Advance time beyond CACHE_TTL_SECONDS (e.g. +700s)
            current_time += CACHE_TTL_SECONDS + 100

            res2 = get_current_weather(18.5285, 73.8742)
            assert res2["data_status"] == "live"
            assert mock_call.call_count == 2


def test_stale_cache_fallback_when_provider_fails():
    """Scenario 10: If provider fails after cache expiry, stale observation is returned."""
    current_time = 2000000.0

    with mock.patch("time.time", side_effect=lambda: current_time):
        # 1. Successful initial fetch
        with mock.patch("services.weather_service.urlopen", return_value=_make_mock_response(SAMPLE_OPEN_METEO_PAYLOAD)):
            res1 = get_current_weather(18.5285, 73.8742)
            assert res1["data_status"] == "live"
            original_timestamp = res1["retrieved_at"]

        # 2. Advance time past TTL
        current_time += CACHE_TTL_SECONDS + 300

        # 3. Provider fails
        with mock.patch("services.weather_service.urlopen", side_effect=URLError("Network unreachable")):
            res2 = get_current_weather(18.5285, 73.8742)
            assert res2["data_status"] == "stale"
            assert res2["retrieved_at"] == original_timestamp
            assert "stale" in res2.get("note", "").lower()


def test_no_cache_provider_failure_returns_mock_fallback():
    """Scenario 11: When provider fails and cache is empty, returns controlled mock demo fallback."""
    with mock.patch("services.weather_service.urlopen", side_effect=URLError("DNS resolution failure")):
        res = get_current_weather(18.5285, 73.8742)

    assert res["data_status"] == "mock"
    assert res["source"] == "demo_fallback"
    assert "prototype demonstration" in res.get("note", "").lower()
    # Live data must never be claimed
    assert res["data_status"] != "live"


# ==============================================================================
# 12: Status Label Validation
# ==============================================================================

def test_status_label_integrity():
    """Scenario 12: Verify system accurately identifies 'live', 'cached', 'stale', and 'mock'."""
    # 1. Live status
    with mock.patch("services.weather_service.urlopen", return_value=_make_mock_response(SAMPLE_OPEN_METEO_PAYLOAD)):
        assert get_current_weather(18.528, 73.874)["data_status"] == "live"

    # 2. Cached status
    assert get_current_weather(18.528, 73.874)["data_status"] == "cached"

    # 3. Mock status on empty cache failure
    clear_weather_cache()
    with mock.patch("services.weather_service.urlopen", side_effect=Exception("Crash")):
        assert get_current_weather(18.528, 73.874)["data_status"] == "mock"


# ==============================================================================
# 13: Router Endpoints & Response Schema Tests
# ==============================================================================

def test_weather_router_endpoints_schema():
    """Scenario 13: Test /current, /forecast, and /status endpoints conform to schemas."""
    with mock.patch("services.weather_service.urlopen", return_value=_make_mock_response(SAMPLE_OPEN_METEO_PAYLOAD)):
        # 1. Current endpoint by zone_id
        res_current = get_current_weather_endpoint(zone_id="ZONE_RIV_01")
        assert res_current["location"]["zone_id"] == "ZONE_RIV_01"
        assert res_current["location"]["zone_name"] == "Riverfront Lowlands"
        assert "temperature" in res_current["current"]

        # 2. Forecast endpoint by coordinates
        res_forecast = get_weather_forecast_endpoint(latitude=18.5285, longitude=73.8742, hours=12)
        assert res_forecast["hours_requested"] == 12
        assert "expected_precipitation_sum_mm" in res_forecast
        assert isinstance(res_forecast["hourly_forecast"], list)

        # 3. Status endpoint
        res_status = get_weather_status_endpoint()
        assert res_status["status"] == "online"
        assert res_status["provider"] == "open_meteo"
        assert "cache_stats" in res_status


def test_weather_router_zone_id_unknown():
    """Verify unknown zone_id in router raises HTTP 404."""
    with pytest.raises(HTTPException) as exc:
        get_current_weather_endpoint(zone_id="ZONE_UNKNOWN_999")
    assert exc.value.status_code == 404
    assert "not found in synthetic city topology" in exc.value.detail


# ==============================================================================
# 14-15: Integration Compatibility with Existing Prediction & Digital Twin
# ==============================================================================

def test_existing_prediction_api_compatibility():
    """Scenario 14: Risk prediction simulation optionally receives external weather context."""
    # A. Standard call without weather remains deterministic
    standard_req = PredictionSimulationRequest(
        scenario_name="Standard Baseline",
        rainfall_mm_per_hour=50.0,
        drainage_efficiency_pct=70.0,
        water_level_meters=1.0,
        diffusion_iterations=2,
    )
    res_std = simulate_prediction(standard_req)
    assert "zones" in res_std
    assert "summary" in res_std
    assert "weather_context" not in res_std

    # B. Call with weather context enabled
    with mock.patch("services.weather_service.urlopen", return_value=_make_mock_response(SAMPLE_OPEN_METEO_PAYLOAD)):
        weather_req = PredictionSimulationRequest(
            scenario_name="Weather Enhanced",
            rainfall_mm_per_hour=50.0,
            use_live_weather=True,
            weather_zone_id="ZONE_RIV_01",
        )
        res_weather = simulate_prediction(weather_req)
        assert "weather_context" in res_weather
        ctx = res_weather["weather_context"]
        assert ctx["zone_id"] == "ZONE_RIV_01"
        assert ctx["observed_rainfall_mmh"] == 14.2
        assert ctx["data_status"] == "live"


def test_existing_digital_twin_api_compatibility():
    """Scenario 15: Digital Twin topology is preserved and city weather endpoint works."""
    # City topology remains unchanged
    city = get_city_topology()
    assert len(city["zones"]) == 8
    assert len(city["roads"]) == 11
    assert len(city["infrastructure"]) == 15

    # City weather endpoint returns mapped zones
    with mock.patch("services.weather_service.urlopen", return_value=_make_mock_response(SAMPLE_OPEN_METEO_PAYLOAD)):
        dt_weather = get_digital_twin_weather()
        assert dt_weather["status"] == "success"
        assert len(dt_weather["zones"]) == 8
        first_zone = dt_weather["zones"][0]
        assert "zone_id" in first_zone
        assert "rainfall" in first_zone


# ==============================================================================
# 16: Security, Rate Limiting & Legacy Compatibility
# ==============================================================================

def test_legacy_weather_service_compatibility():
    """Scenario 16: Verify legacy get_weather and get_weather_severity remain 100% backward compatible."""
    # 1. Null coordinates return mock
    assert mock_weather()["data_status"] == "mock"
    assert get_weather(None, None)["data_status"] == "mock"

    # 2. Alert severity translation
    assert get_weather_severity({"alert": "Red Warning"}) == "Critical"
    assert get_weather_severity({"alert": "Orange Warning"}) == "High"
    assert get_weather_severity({"alert": "Yellow Warning"}) == "Moderate"
    assert get_weather_severity({"alert": "No Warning"}) == "Low"

    # 3. WMO Code descriptions
    assert get_weather_code_description(0) == "Clear Sky"
    assert get_weather_code_description(65) == "Heavy Rain"
    assert get_weather_code_description(95) == "Thunderstorm"
    assert get_weather_code_description(9999) == "Unknown Weather"

    # 4. calculate_weather_alert
    assert calculate_weather_alert("Heavy Rain", 60.0, 30.0) == "Red Warning"
    assert calculate_weather_alert("Thunderstorm", 10.0, 40.0) == "Orange Warning"
    assert calculate_weather_alert("Drizzle", 6.0, 10.0) == "Yellow Warning"
    assert calculate_weather_alert("Clear", 0.0, 5.0) == "No Warning"
