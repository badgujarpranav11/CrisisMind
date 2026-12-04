"""Targeted verification test suite for Phase 6C Batch 1:
SEC-03: Idempotency payload conflict detection (HTTP 409)
SEC-04: Protect the simulation endpoint with authorization (HTTP 401/403)
"""

import os
import tempfile
import pytest
from fastapi.testclient import TestClient

# Use an isolated temporary database for all test fixtures
temp_db_fd, temp_db_path = tempfile.mkstemp(suffix="_test_phase6c_batch1.db")
os.close(temp_db_fd)
os.environ["CRISIS_DB_PATH"] = temp_db_path
os.environ["CRISIS_ENV"] = "test"

from database import init_db, get_incident_by_idempotency_key
from main import app
from security import create_access_token

client = TestClient(app)


@pytest.fixture(scope="module", autouse=True)
def setup_isolated_test_db():
    init_db()
    yield
    if os.path.exists(temp_db_path):
        try:
            os.remove(temp_db_path)
        except Exception:
            pass


def test_sec03_new_key_and_valid_payload():
    """Verify new unique key processes and saves successfully."""
    payload = {
        "location": "Swargate, Pune",
        "description": "High water levels near bus terminus, 10 people waiting for rescue.",
        "disaster_type": "Flood",
        "idempotency_key": "IDEMP-TEST-KEY-001",
    }
    resp = client.post("/analyze-report", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["idempotency_key"] == "IDEMP-TEST-KEY-001"
    assert data.get("is_idempotent_replay") is not True


def test_sec03_same_key_identical_payload_returns_replay():
    """Verify identical payload with same key returns original incident (200 OK, is_idempotent_replay=True)."""
    payload = {
        "location": "Swargate, Pune",
        "description": "High water levels near bus terminus, 10 people waiting for rescue.",
        "disaster_type": "Flood",
        "idempotency_key": "IDEMP-TEST-KEY-001",
    }
    resp = client.post("/analyze-report", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["idempotency_key"] == "IDEMP-TEST-KEY-001"
    assert data["is_idempotent_replay"] is True


def test_sec03_same_key_changed_location_returns_409_conflict():
    """Verify reusing same key with changed location triggers HTTP 409 Conflict with IDEMPOTENCY_KEY_PAYLOAD_MISMATCH."""
    conflicting_payload = {
        "location": "Kothrud, Pune",  # CHANGED LOCATION
        "description": "High water levels near bus terminus, 10 people waiting for rescue.",
        "disaster_type": "Flood",
        "idempotency_key": "IDEMP-TEST-KEY-001",
    }
    resp = client.post("/analyze-report", json=conflicting_payload)
    assert resp.status_code == 409
    err = resp.json()
    assert err["detail"]["error_code"] == "IDEMPOTENCY_KEY_PAYLOAD_MISMATCH"


def test_sec03_same_key_changed_description_returns_409_conflict():
    """Verify reusing same key with changed description triggers HTTP 409 Conflict."""
    conflicting_payload = {
        "location": "Swargate, Pune",
        "description": "Completely different situation: electrical fire in substation nearby.",  # CHANGED DESC
        "disaster_type": "Flood",
        "idempotency_key": "IDEMP-TEST-KEY-001",
    }
    resp = client.post("/analyze-report", json=conflicting_payload)
    assert resp.status_code == 409
    err = resp.json()
    assert err["detail"]["error_code"] == "IDEMPOTENCY_KEY_PAYLOAD_MISMATCH"


def test_sec03_same_key_changed_disaster_type_returns_409_conflict():
    """Verify reusing same key with changed disaster type triggers HTTP 409 Conflict."""
    conflicting_payload = {
        "location": "Swargate, Pune",
        "description": "High water levels near bus terminus, 10 people waiting for rescue.",
        "disaster_type": "Fire",  # CHANGED DISASTER
        "idempotency_key": "IDEMP-TEST-KEY-001",
    }
    resp = client.post("/analyze-report", json=conflicting_payload)
    assert resp.status_code == 409
    err = resp.json()
    assert err["detail"]["error_code"] == "IDEMPOTENCY_KEY_PAYLOAD_MISMATCH"


def test_sec04_simulate_unauthenticated_returns_401():
    """Verify unauthenticated call to /simulate receives HTTP 401 Unauthorized."""
    payload = {
        "incident_id": 1,
        "disaster_type": "Flood",
        "people_at_risk": 20,
    }
    resp = client.post("/simulate", json=payload)
    assert resp.status_code == 401
    assert "detail" in resp.json()


def test_sec04_simulate_insufficient_role_returns_403():
    """Verify authenticated user with role 'volunteer' receives HTTP 403 Forbidden."""
    volunteer_token = create_access_token({"sub": "vol_alice", "role": "volunteer", "full_name": "Alice Volunteer"})
    headers = {"Authorization": f"Bearer {volunteer_token}"}
    payload = {
        "incident_id": 1,
        "disaster_type": "Flood",
        "people_at_risk": 20,
    }
    resp = client.post("/simulate", json=payload, headers=headers)
    assert resp.status_code == 403
    assert "Access restricted" in resp.json()["detail"]


def test_sec04_simulate_responder_returns_200():
    """Verify authenticated responder receives HTTP 200 OK with simulated scenario results."""
    responder_token = create_access_token({"sub": "resp_bob", "role": "responder", "full_name": "Bob Commander"})
    headers = {"Authorization": f"Bearer {responder_token}"}
    payload = {
        "incident_id": 1,
        "disaster_type": "Flood",
        "people_at_risk": 50,
        "urgency": "Very High",
    }
    resp = client.post("/simulate", json=payload, headers=headers)
    assert resp.status_code == 200
    res = resp.json()
    assert res["success"] is True
    assert res["is_simulation"] is True
    assert res["scenario"]["crisis_score"] > 0


def test_sec04_simulate_admin_returns_200():
    """Verify authenticated administrator receives HTTP 200 OK."""
    admin_token = create_access_token({"sub": "admin_carol", "role": "admin", "full_name": "Carol Admin"})
    headers = {"Authorization": f"Bearer {admin_token}"}
    payload = {
        "incident_id": 1,
        "disaster_type": "Flood",
        "people_at_risk": 30,
    }
    resp = client.post("/simulate", json=payload, headers=headers)
    assert resp.status_code == 200
    assert resp.json()["success"] is True
