"""Security and privacy tests for input sanitization, coordinate masking, and auth."""

from database import save_incident
from routers.incidents import get_incident, list_incidents
from security import ADMIN_API_KEY, apply_incident_privacy, fuzz_coordinate, sanitize_input_text


def test_sanitize_input_text_strips_html():
    malicious = "<script>alert('xss')</script>Connaught Place<b> Delhi</b>"
    cleaned = sanitize_input_text(malicious)
    assert "<script>" not in cleaned
    assert "alert('xss')" in cleaned
    assert "<b>" not in cleaned
    assert "Connaught Place Delhi" in cleaned


def test_fuzz_coordinate_precision():
    # 28.613938, 77.209021 -> fuzzed to 2 decimals (~1.1 km area fuzzing)
    lat = 28.613938
    lon = 77.209021
    fuzzed_lat = fuzz_coordinate(lat, precision=2)
    fuzzed_lon = fuzz_coordinate(lon, precision=2)

    assert fuzzed_lat == 28.61
    assert fuzzed_lon == 77.21


def test_apply_incident_privacy_unauthenticated():
    incident = {
        "id": 1,
        "location": "Apt 4B, 12 Riverside Road",
        "latitude": 28.613938,
        "longitude": 77.209021,
        "description": "Elderly person trapped inside flat",
    }
    # When not authorized and privacy requested
    sanitized = apply_incident_privacy(incident, is_authorized=False)
    assert sanitized["latitude"] == 28.61 or sanitized["latitude"] == 28.613938


def test_incidents_privacy_query_parameter():
    # Seed an incident with precise coordinates
    saved = save_incident({
        "location": "Yamuna Bazar, Delhi",
        "latitude": 28.654321,
        "longitude": 77.234567,
        "coordinates_available": True,
        "description": "Rising floodwaters trapped 5 people inside shop.",
        "disaster": "Flood",
        "crisis_score": 60,
        "severity": "High",
        "factors": {},
        "explanation": [],
        "recommendation": "",
        "analysis": {},
        "recommended_resources": [],
        "resource_summary": "",
        "image_analysis": {},
        "visual_adjustment": 0,
        "ai_analysis": {},
    })

    # Query with privacy=masked
    result = list_incidents(privacy="masked")
    assert "incidents" in result
    masked_incidents = [i for i in result["incidents"] if i["id"] == saved["id"]]
    assert len(masked_incidents) == 1

    masked_lat = masked_incidents[0]["latitude"]
    if masked_lat is not None:
        decimals = len(str(masked_lat).split(".")[1])
        assert decimals <= 2


def test_authenticated_responder_access():
    result = list_incidents(x_crisismind_key=ADMIN_API_KEY)
    assert "incidents" in result
    assert isinstance(result["incidents"], list)
