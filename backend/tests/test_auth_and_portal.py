"""Tests for responder authentication, session verification, status updates, and citizen tracking."""

import pytest
from fastapi import HTTPException

from database import get_incident_by_id, save_incident
from routers.auth import LoginRequest, get_current_profile, login
from routers.incidents import StatusUpdateRequest, change_incident_status, track_incident_status
from security import ADMIN_API_KEY, create_access_token, decode_access_token, hash_password, verify_password


def test_password_hashing_and_verification():
    pwd = "Emergency2026!"
    pwd_hash, salt = hash_password(pwd)

    assert verify_password(pwd, pwd_hash, salt) is True
    assert verify_password("WrongPassword123", pwd_hash, salt) is False


def test_access_token_creation_and_decoding():
    user_payload = {"sub": "commander@crisismind.org", "role": "admin", "full_name": "NDRF Commander"}
    token = create_access_token(user_payload, expires_delta=3600)

    decoded = decode_access_token(token)
    assert decoded is not None
    assert decoded["sub"] == "commander@crisismind.org"
    assert decoded["role"] == "admin"


def test_responder_login_success():
    req = LoginRequest(username="responder@crisismind.org", password="Emergency2026!")
    result = login(req)

    assert "access_token" in result
    assert result["token_type"] == "bearer"
    assert result["user"]["username"] == "responder@crisismind.org"
    assert result["user"]["role"] == "responder"


def test_responder_login_invalid_password():
    req = LoginRequest(username="responder@crisismind.org", password="WrongPassword999")
    with pytest.raises(HTTPException) as exc:
        login(req)
    assert exc.value.status_code == 401


def test_citizen_track_incident_status():
    # Seed an incident with tracking token
    incident = save_incident({
        "location": "Sarita Vihar, Delhi",
        "description": "Basement flooded, 4 people trapped.",
        "disaster": "Flood",
        "crisis_score": 65,
        "severity": "High",
        "factors": {},
        "explanation": [],
        "recommendation": "Dispatch rescue team immediately.",
        "analysis": {},
        "recommended_resources": [],
        "resource_summary": "",
        "image_analysis": {},
        "visual_adjustment": 0,
        "ai_analysis": {},
        "status": "responding",
        "tracking_token": "CM-TESTTRACK01",
    })

    # Track by tracking token
    res = track_incident_status("CM-TESTTRACK01")
    assert res["success"] is True
    assert res["incident"]["status"] == "responding"
    assert res["incident"]["location"] == "Sarita Vihar, Delhi"
    assert res["incident"]["crisis_score"] == 65

    # Non-existent tracking code raises 404
    with pytest.raises(HTTPException) as exc_404:
        track_incident_status("CM-NONEXISTENT")
    assert exc_404.value.status_code == 404


def test_responder_change_incident_status():
    incident = save_incident({
        "location": "Mayur Vihar Phase 1",
        "description": "Drainage overflow water rising.",
        "disaster": "Flood",
        "crisis_score": 40,
        "severity": "Moderate",
        "factors": {},
        "explanation": [],
        "recommendation": "Monitor local conditions",
        "analysis": {},
        "recommended_resources": [],
        "resource_summary": "",
        "image_analysis": {},
        "visual_adjustment": 0,
        "ai_analysis": {},
        "status": "reported",
        "tracking_token": "CM-STATUS02",
    })
    incident_id = incident["id"]

    # Valid responder session
    mock_responder_user = {"sub": "responder@crisismind.org", "role": "responder"}
    update_res = change_incident_status(
        incident_id=incident_id,
        body=StatusUpdateRequest(status="resolved"),
        current_user=mock_responder_user,
    )
    assert update_res["success"] is True
    assert update_res["incident"]["status"] == "resolved"

    # Verify persistent update in database
    db_record = get_incident_by_id(incident_id)
    assert db_record["status"] == "resolved"


def test_responder_invalid_status_rejected():
    mock_user = {"sub": "responder@crisismind.org", "role": "responder"}
    with pytest.raises(HTTPException) as exc:
        change_incident_status(
            incident_id=1,
            body=StatusUpdateRequest(status="unknown_status_flag"),
            current_user=mock_user,
        )
    assert exc.value.status_code == 400

