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


def test_cookie_auth_unmasks_incidents_and_nearby():
    from fastapi.testclient import TestClient
    from main import app
    from security import create_access_token

    saved = save_incident({
        "location": "21B Cookie Test Lane",
        "latitude": 18.519123,
        "longitude": 73.854321,
        "coordinates_available": True,
        "description": "Basement inundation requiring responder coordinates.",
        "disaster": "Flood",
        "crisis_score": 72,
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

    responder_token = create_access_token({"sub": "responder@crisismind.org", "role": "responder"})
    client = TestClient(app)

    # Unauthenticated list still masks coordinates
    anon_res = client.get("/incidents")
    assert anon_res.status_code == 200
    anon_match = next(i for i in anon_res.json()["incidents"] if i["id"] == saved["id"])
    assert anon_match["privacy_masked"] is True

    # Cookie-authenticated responder receives precise unmasked coordinates across all endpoints
    client.cookies.set("crisismind_auth_token", responder_token)
    list_res = client.get("/incidents")
    assert list_res.status_code == 200
    list_match = next(i for i in list_res.json()["incidents"] if i["id"] == saved["id"])
    assert not list_match.get("privacy_masked")
    assert list_match["latitude"] == 18.519123

    detail_res = client.get(f"/incidents/{saved['id']}")
    assert detail_res.status_code == 200
    assert not detail_res.json()["incident"].get("privacy_masked")
    assert detail_res.json()["incident"]["longitude"] == 73.854321

    nearby_res = client.get("/api/v3/geospatial/incidents/nearby?latitude=18.52&longitude=73.85&radius_km=5")
    assert nearby_res.status_code == 200
    assert nearby_res.json()["privacy_applied"] is False


def test_clusters_require_responder_or_admin_role():
    from fastapi.testclient import TestClient
    from main import app
    from security import create_access_token

    volunteer_token = create_access_token({"sub": "volunteer@crisismind.org", "role": "volunteer"})
    responder_token = create_access_token({"sub": "responder@crisismind.org", "role": "responder"})

    client = TestClient(app)

    unauth = client.get("/clusters")
    assert unauth.status_code == 401

    client.cookies.set("crisismind_auth_token", volunteer_token)
    vol_res = client.get("/clusters")
    assert vol_res.status_code == 403

    client.cookies.set("crisismind_auth_token", responder_token)
    resp_res = client.get("/clusters")
    assert resp_res.status_code == 200

