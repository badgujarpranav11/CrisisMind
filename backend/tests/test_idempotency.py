"""Tests for Phase 7 Offline Resilience, Idempotent Incident Replay, and Health Probe."""

import os
import tempfile
import uuid
import pytest

# Ensure isolated temporary test database is used so production DB is never modified
temp_idemp_fd, temp_idemp_path = tempfile.mkstemp(suffix="_test_idemp_isolated.db")
os.close(temp_idemp_fd)
os.environ["CRISIS_DB_PATH"] = temp_idemp_path
os.environ["CRISIS_ENV"] = "test"

from database import (
    get_all_incidents,
    get_incident_by_idempotency_key,
    init_db,
    save_incident,
)
from main import health_check
from routers.analysis import EmergencyReport, analyze_report


@pytest.fixture(autouse=True)
def setup_database():
    """Ensure database schema is initialized before each test."""
    init_db()


def teardown_module():
    if os.path.exists(temp_idemp_path):
        try:
            os.remove(temp_idemp_path)
        except Exception:
            pass


def test_health_check_endpoint():
    """Verify health probe returns status ok, service name, and timestamp for offline/online probes."""
    res = health_check()
    assert res["status"] == "ok"
    assert res["service"] == "CrisisMind API"
    assert res["version"] == "1.0.0"
    assert "timestamp" in res
    assert isinstance(res["timestamp"], int)


def test_database_idempotency_key_lookup():
    """Verify get_incident_by_idempotency_key returns correct incident or None."""
    assert get_incident_by_idempotency_key(None) is None
    assert get_incident_by_idempotency_key("") is None
    assert get_incident_by_idempotency_key("   ") is None
    assert get_incident_by_idempotency_key("non_existent_key_12345") is None

    test_key = f"idemp_{uuid.uuid4().hex[:12]}"
    incident_data = {
        "location": "Yamuna Bazar, Delhi",
        "description": "Flood water rising near residential shelters, need evacuation boat.",
        "disaster": "Flood",
        "crisis_score": 75,
        "severity": "High",
        "factors": {"water_depth": 2.5},
        "explanation": ["Water depth high"],
        "recommendation": "Dispatch rescue team",
        "analysis": {},
        "recommended_resources": [],
        "resource_summary": "1 Rescue Boat",
        "image_analysis": {},
        "visual_adjustment": 0,
        "ai_analysis": {},
        "coordinates_available": True,
        "latitude": 28.66,
        "longitude": 77.23,
        "idempotency_key": test_key,
    }
    saved = save_incident(incident_data)
    assert saved["idempotency_key"] == test_key

    retrieved = get_incident_by_idempotency_key(test_key)
    assert retrieved is not None
    assert retrieved["id"] == saved["id"]
    assert retrieved["idempotency_key"] == test_key
    assert retrieved["location"] == "Yamuna Bazar, Delhi"
    assert retrieved["tracking_token"] == saved["tracking_token"]


def test_analyze_report_idempotent_replay():
    """Submitting with identical idempotency key returns existing incident with is_idempotent_replay: True."""
    test_key = f"idemp_{uuid.uuid4().hex[:12]}"
    report = EmergencyReport(
        location="Connaught Place, New Delhi",
        description="Electrical fire breakout in commercial basement, smoke spreading rapidly.",
        disaster_type="Fire",
        idempotency_key=test_key,
    )

    initial_incidents = get_all_incidents()
    initial_count = len(initial_incidents)

    # First submission
    resp1 = analyze_report(report)
    assert resp1["idempotency_key"] == test_key
    assert "tracking_token" in resp1
    assert resp1["tracking_token"].startswith("CM-")
    assert resp1.get("is_idempotent_replay") is not True

    incident_id_1 = resp1["id"]
    tracking_token_1 = resp1["tracking_token"]

    count_after_first = len(get_all_incidents())
    assert count_after_first == initial_count + 1

    # Second submission with EXACT same idempotency key (simulating network retry/offline sync)
    resp2 = analyze_report(report)
    assert resp2["is_idempotent_replay"] is True
    assert resp2["id"] == incident_id_1
    assert resp2["tracking_token"] == tracking_token_1
    assert resp2["idempotency_key"] == test_key

    # Verify no second record was created in the database
    count_after_replay = len(get_all_incidents())
    assert count_after_replay == count_after_first


def test_analyze_report_without_idempotency_key_backward_compatibility():
    """Reports without idempotency key create distinct incidents normally."""
    report1 = EmergencyReport(
        location="Karol Bagh, Delhi",
        description="Minor waterlogging after torrential rain, drain blocked.",
        disaster_type="Flood",
    )
    report2 = EmergencyReport(
        location="Karol Bagh, Delhi",
        description="Minor waterlogging after torrential rain, drain blocked.",
        disaster_type="Flood",
    )

    initial_count = len(get_all_incidents())

    resp1 = analyze_report(report1)
    resp2 = analyze_report(report2)

    assert resp1["id"] != resp2["id"]
    assert resp1["tracking_token"] != resp2["tracking_token"]
    assert len(get_all_incidents()) == initial_count + 2
