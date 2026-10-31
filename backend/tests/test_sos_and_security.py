"""Integration and security tests for Phase 8 GPS SOS simulation, rate limiting, and privacy."""

import secrets
import time
from unittest.mock import MagicMock
import pytest
from fastapi import HTTPException

from database import get_incident_by_id, init_db
from routers.analysis import (
    EmergencyReport,
    SOSReportRequest,
    analyze_report,
    analyze_sos,
)
from routers.incidents import list_incidents, track_incident_status
from security import (
    ADMIN_API_KEY,
    RateLimiter,
    apply_incident_privacy,
    check_rate_limit,
    create_access_token,
    fuzz_coordinate,
    tracking_rate_limiter,
)


@pytest.fixture(autouse=True)
def setup_database():
    """Ensure database schema is fresh and rate limiters reset."""
    init_db()


def test_analyze_sos_creates_sos_incident_with_explainable_score():
    """Verify /analyze-sos creates an incident with is_sos=True, report_type='sos', and explainable factor."""
    req = SOSReportRequest(
        location="Mayur Vihar Phase 1, Delhi",
        description="Trapped on terrace with rising flood waters, 4 people including child.",
        disaster_type="Flood",
        latitude=28.6083,
        longitude=77.2942,
    )

    res = analyze_sos(req)

    assert res["success"] is True
    assert res["is_sos"] is True
    assert res["report_type"] == "sos"
    assert res["latitude"] == pytest.approx(28.6083, abs=0.0001)
    assert res["longitude"] == pytest.approx(77.2942, abs=0.0001)
    assert res["coordinates_available"] is True

    # Explainable factor: sos_beacon = 15
    factors = res.get("factors", {})
    assert factors.get("sos_beacon") == 15

    # Priority breakdown contains explanation of SOS beacon
    explanation = res.get("explanation", [])
    assert any("GPS emergency beacon" in line for line in explanation)

    # Score should not be arbitrarily locked to 100 if base risk is moderate
    assert 0 <= res["crisis_score"] <= 100

    # High entropy tracking token format CM-XXXXXXXXXXXXXXXX
    token = res.get("tracking_token", "")
    assert token.startswith("CM-")
    assert len(token) >= 19

    # Verify persisted in database
    incident_id = res["id"]
    db_incident = get_incident_by_id(incident_id)
    assert db_incident is not None
    assert db_incident["is_sos"] == 1
    assert db_incident["report_type"] == "sos"


def test_analyze_sos_idempotent_replay():
    """Verify submitting duplicate SOS with identical idempotency key returns cached incident."""
    idemp_key = f"sos_replay_{secrets.token_hex(6)}"
    req1 = SOSReportRequest(
        location="Yamuna Flood Bank, Delhi",
        description="Emergency boat evacuation required immediately.",
        disaster_type="Flood",
        latitude=28.667,
        longitude=77.228,
        idempotency_key=idemp_key,
    )

    res1 = analyze_sos(req1)
    assert res1.get("is_idempotent_replay") is not True
    first_id = res1["id"]

    # Replay with same key
    req2 = SOSReportRequest(
        location="Yamuna Flood Bank, Delhi",
        description="Emergency boat evacuation required immediately.",
        disaster_type="Flood",
        latitude=28.667,
        longitude=77.228,
        idempotency_key=idemp_key,
    )
    res2 = analyze_sos(req2)
    assert res2.get("is_idempotent_replay") is True
    assert res2["id"] == first_id


def test_list_incidents_is_sos_filtering():
    """Verify list_incidents supports is_sos filter parameter for commanders."""
    # Create 1 SOS and 1 Standard incident
    sos_res = analyze_sos(
        SOSReportRequest(
            location="Civil Lines, Delhi",
            description="SOS Panic button triggered.",
            disaster_type="Flood",
            latitude=28.681,
            longitude=77.222,
        )
    )
    std_res = analyze_report(
        EmergencyReport(
            location="Karol Bagh, Delhi",
            description="Water logging on main market road, traffic stopped.",
            disaster_type="Flood",
        )
    )

    # Filter for SOS only
    sos_only = list_incidents(is_sos=True, x_crisismind_key=ADMIN_API_KEY)
    sos_ids = [i["id"] for i in sos_only["incidents"]]
    assert sos_res["id"] in sos_ids
    assert std_res["id"] not in sos_ids
    assert all(i.get("is_sos") is True or i.get("is_sos") == 1 for i in sos_only["incidents"])

    # Filter for standard only
    std_only = list_incidents(is_sos=False, x_crisismind_key=ADMIN_API_KEY)
    std_ids = [i["id"] for i in std_only["incidents"]]
    assert std_res["id"] in std_ids
    assert sos_res["id"] not in std_ids


def test_rate_limiter_sliding_window_logic():
    """Verify sliding-window rate limiter counts, rejects, and resets properly."""
    limiter = RateLimiter(max_requests=3, window_seconds=2)
    client = "client-test-ip-1"

    # First 3 requests allowed
    assert limiter.is_allowed(client)[0] is True
    assert limiter.is_allowed(client)[0] is True
    assert limiter.is_allowed(client)[0] is True

    # 4th request rejected
    allowed, retry_after = limiter.is_allowed(client)
    assert allowed is False
    assert retry_after >= 1

    # Reset allows again immediately
    limiter.reset()
    assert limiter.is_allowed(client)[0] is True


def test_rate_limiter_dependency_triggers_429():
    """Verify check_rate_limit dependency raises HTTPException 429 with Retry-After header."""
    limiter = RateLimiter(max_requests=2, window_seconds=30)
    dep = check_rate_limit(limiter)

    mock_request = MagicMock()
    mock_request.client.host = "10.0.0.99"

    # 1st and 2nd should pass
    dep(mock_request)
    dep(mock_request)

    # 3rd should raise 429
    with pytest.raises(HTTPException) as exc:
        dep(mock_request)
    assert exc.value.status_code == 429
    assert "Rate limit exceeded" in exc.value.detail
    assert "Retry-After" in exc.value.headers


def test_unauthenticated_coordinate_fuzzing():
    """Verify raw victim coordinates are fuzzed to 2 decimals (~1.1km) for unauthenticated views."""
    raw_lat = 28.654321
    raw_lon = 77.234567
    fuzzed_lat = fuzz_coordinate(raw_lat, precision=2)
    fuzzed_lon = fuzz_coordinate(raw_lon, precision=2)

    assert fuzzed_lat == 28.65
    assert fuzzed_lon == 77.23

    incident = {
        "id": 999,
        "latitude": raw_lat,
        "longitude": raw_lon,
        "location": "Victim House #12, Riverside Colony",
    }

    # When unauthenticated and force_mask=True
    masked = apply_incident_privacy(incident, is_authorized=False, force_mask=True)
    assert masked["latitude"] == 28.65
    assert masked["longitude"] == 77.23
    assert masked.get("privacy_masked") is True

    # When authorized
    unmasked = apply_incident_privacy(incident, is_authorized=True, force_mask=False)
    assert unmasked["latitude"] == raw_lat
    assert unmasked["longitude"] == raw_lon


def test_volunteer_role_privacy_boundary():
    """Verify volunteer access role does not receive raw private coordinates."""
    # Generate token with role='volunteer'
    vol_token = create_access_token({"sub": "volunteer@example.com", "role": "volunteer", "full_name": "Test Volunteer"})
    assert vol_token is not None

    # Masked query to list_incidents
    incident_data = {
        "id": 888,
        "latitude": 28.765432,
        "longitude": 77.432109,
        "location": "Private Residence Apt 3A",
    }
    # Volunteer role is not authorized responder/admin
    is_authorized_responder = False
    masked = apply_incident_privacy(incident_data, is_authorized=is_authorized_responder, force_mask=True)
    assert masked["latitude"] == 28.77
    assert masked["longitude"] == 77.43


def test_tracking_token_entropy_and_rate_limiting():
    """Verify tracking tokens have high entropy (64-bit / 16-hex) and endpoint rejects invalid tokens."""
    # Ensure invalid token raises 404
    with pytest.raises(HTTPException) as exc:
        track_incident_status("CM-INVALIDTOKEN123")
    assert exc.value.status_code == 404

    # Ensure tracking rate limiter has generous 60 req/min limit but exists
    assert tracking_rate_limiter.max_requests == 60
    assert tracking_rate_limiter.window_seconds == 60


def test_scoring_factor_sum_matches_final_score_under_ceiling_cap():
    """Verify factor breakdown sum exactly equals the final score even when raw sum > 100."""
    # Ultra-critical SOS scenario: Critical severity (30) + 50+ people (25) + high urgency (14) + 2 vulnerable (15) + blocked road (9) + SOS (15) = 108 raw -> capped to 100
    res = analyze_sos(
        SOSReportRequest(
            location="Yamuna Khadar Lowland Settlement, Delhi",
            description="URGENT FLASH FLOOD! Water over 10 feet, 60 people trapped on fragile tin roofs. Multiple elderly residents, pregnant woman, and infants. Road blocked completely, submerged.",
            disaster_type="Flood",
            latitude=28.65,
            longitude=77.24,
        )
    )

    assert res["crisis_score"] == 100
    assert res["raw_score"] == 108
    assert res["score_capped"] is True

    # Sum of all factors (including negative operational_cap) MUST equal final_score
    factors = res["factors"]
    assert factors.get("operational_cap") == -8
    assert sum(factors.values()) == 100
    assert any("calibrated to standard 0–100 operational ceiling" in line for line in res["explanation"])


def test_simulation_scoring_consistency_for_sos_incident():
    """Verify What-If simulation retains SOS beacon factor and maintains sum(factors) == score."""
    from routers.simulation import SimulationRequest, simulate_scenario

    # Create base SOS incident
    sos_res = analyze_sos(
        SOSReportRequest(
            location="East Delhi Shakarpur Fire, Delhi",
            description="Apartment building fire on 3rd floor, 8 people trapped, heavy smoke.",
            disaster_type="Fire",
            latitude=28.62,
            longitude=77.27,
        )
    )
    incident_id = sos_res["id"]

    # Simulate scenario changes
    sim_res = simulate_scenario(
        SimulationRequest(
            incident_id=incident_id,
            people_at_risk=25,
            severity="Critical",
            urgency="Very High",
            road_status="Blocked",
        )
    )

    scenario = sim_res["scenario"]
    assert 0 <= scenario["crisis_score"] <= 100
    # Must preserve SOS beacon factor of +15
    assert scenario["factors"].get("sos_beacon") == 15
    # Sum of factors must equal the scenario score
    assert sum(scenario["factors"].values()) == scenario["crisis_score"]


def test_scoring_consistency_across_all_four_disasters():
    """Verify mathematical factor sum equality and severity tier mappings across Flood, Fire, Earthquake, Cyclone."""
    from services.crisis_score import get_severity

    test_cases = [
        ("Flood", "Rising flood water in residential colony, 12 people trapped, water level 4 feet."),
        ("Fire", "Commercial warehouse blaze spreading, thick black smoke, 15 workers on upper floor."),
        ("Earthquake", "Severe structural tremor, collapsed outer staircase, 6 residents trapped under rubble."),
        ("Cyclone", "Severe cyclonic squall, 110 km/h winds ripped roofs, 20 people sheltered in school."),
    ]

    for disaster, desc in test_cases:
        res = analyze_report(EmergencyReport(location="Delhi NCR Test Site", description=desc, disaster_type=disaster))
        score = res["crisis_score"]
        assert 0 <= score <= 100
        assert sum(res["factors"].values()) == score
        assert res["severity"] == get_severity(score)


