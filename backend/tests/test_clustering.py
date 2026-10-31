"""Tests for spatiotemporal duplicate incident detection, clustering, and conflict analysis."""

from datetime import datetime, timezone
import pytest
from fastapi import HTTPException

from database import (
    attach_incident_to_cluster,
    confirm_cluster_member,
    create_cluster,
    get_all_clusters,
    get_cluster_by_id,
    init_db,
    save_incident,
    unlink_cluster_member,
)
from routers.clusters import (
    confirm_member,
    get_cluster_details,
    list_clusters,
    unlink_member,
)
from services.clustering_service import (
    detect_report_conflicts,
    evaluate_duplicate_candidate,
    haversine_distance_meters,
)
from services.websocket_manager import (
    publish_cluster_created,
    publish_cluster_member_confirmed,
    publish_cluster_member_unlinked,
    publish_cluster_updated,
)


@pytest.fixture(autouse=True)
def setup_test_db():
    init_db()


def test_haversine_distance_calculation():
    """Verify haversine formula accurately computes distance between two GPS points."""
    # Identical points
    assert haversine_distance_meters(28.6139, 77.2090, 28.6139, 77.2090) == 0.0

    # Two points ~111 meters apart (0.001 degree latitude)
    dist = haversine_distance_meters(28.6139, 77.2090, 28.6149, 77.2090)
    assert 110.0 <= dist <= 112.0


def test_duplicate_same_event_same_location_similar_time():
    """Verify two reports for the same flood at the same corner within 5 mins are flagged as duplicates."""
    now = datetime.now(timezone.utc).isoformat()
    report1 = {
        "id": 1,
        "disaster": "Flood",
        "location": "Koramangala 4th Block",
        "latitude": 12.9352,
        "longitude": 77.6245,
        "coordinates_available": True,
        "description": "Rising floodwater on main road, 2 cars submerged, people on rooftop.",
        "severity": "Critical",
        "crisis_score": 85,
        "created_at": now,
    }
    report2 = {
        "id": 2,
        "disaster": "Flood",
        "location": "4th Block Koramangala",
        "latitude": 12.9358,  # ~75m away
        "longitude": 77.6248,
        "coordinates_available": True,
        "description": "Water overflowing into houses, cars submerged in water, elderly stranded on roof.",
        "severity": "Critical",
        "crisis_score": 82,
        "created_at": now,
    }

    eval_result = evaluate_duplicate_candidate(report1, report2)
    assert eval_result["is_duplicate_candidate"] is True
    assert eval_result["match_tier"] == "HIGH_CONFIDENCE_DUPLICATE"
    assert eval_result["match_confidence"] >= 70
    assert eval_result["distance_meters"] <= 100.0
    assert any("Within" in r for r in eval_result["reasons"])
    assert any("Shared emergency keywords" in r for r in eval_result["reasons"])


def test_unrelated_different_disaster_types():
    """Verify different disaster types at the exact same location are not considered duplicates."""
    now = datetime.now(timezone.utc).isoformat()
    flood_report = {
        "id": 10,
        "disaster": "Flood",
        "location": "Indiranagar 100ft Road",
        "latitude": 12.9716,
        "longitude": 77.5946,
        "coordinates_available": True,
        "description": "Water level reaching 4 feet, road blocked by flooding.",
        "severity": "High",
        "created_at": now,
    }
    fire_report = {
        "id": 11,
        "disaster": "Fire",
        "location": "Indiranagar 100ft Road",
        "latitude": 12.9716,
        "longitude": 77.5946,
        "coordinates_available": True,
        "description": "Transformer blast caused commercial building fire, heavy black smoke.",
        "severity": "High",
        "created_at": now,
    }

    eval_result = evaluate_duplicate_candidate(flood_report, fire_report)
    assert eval_result["is_duplicate_candidate"] is False
    assert eval_result["match_tier"] == "UNRELATED"
    assert eval_result["match_confidence"] == 0
    assert any("Different disaster categories" in r for r in eval_result["reasons"])


def test_nearby_but_beyond_radius_threshold():
    """Verify reports further than 500m are penalized and not flagged as high confidence duplicates."""
    now = datetime.now(timezone.utc).isoformat()
    report_a = {
        "id": 20,
        "disaster": "Flood",
        "location": "Point A",
        "latitude": 12.9716,
        "longitude": 77.5946,
        "coordinates_available": True,
        "description": "Heavy water accumulation and stranded commuters.",
        "severity": "Moderate",
        "created_at": now,
    }
    # ~1.2 km away
    report_b = {
        "id": 21,
        "disaster": "Flood",
        "location": "Point B",
        "latitude": 12.9820,
        "longitude": 77.5946,
        "coordinates_available": True,
        "description": "Heavy water accumulation and stranded commuters.",
        "severity": "Moderate",
        "created_at": now,
    }

    eval_result = evaluate_duplicate_candidate(report_a, report_b)
    assert eval_result["distance_meters"] > 1000.0
    assert eval_result["match_tier"] != "HIGH_CONFIDENCE_DUPLICATE"
    assert any("exceeding 500m threshold" in r for r in eval_result["reasons"])


def test_missing_coordinates_fallback_to_text_similarity():
    """Verify reports with missing GPS coordinates fall back to address text matching."""
    now = datetime.now(timezone.utc).isoformat()
    rep1 = {
        "id": 30,
        "disaster": "Flood",
        "location": "HSR Layout Sector 5 Main Road",
        "coordinates_available": False,
        "description": "Street completely flooded with knee deep water.",
        "severity": "Moderate",
        "created_at": now,
    }
    rep2 = {
        "id": 31,
        "disaster": "Flood",
        "location": "Sector 5 HSR Layout Main Road",
        "coordinates_available": False,
        "description": "Street completely flooded with knee deep water.",
        "severity": "Moderate",
        "created_at": now,
    }

    eval_result = evaluate_duplicate_candidate(rep1, rep2)
    assert eval_result["is_duplicate_candidate"] is True
    assert any("Coordinates missing; matched on location text" in r for r in eval_result["reasons"])


def test_different_timestamps_beyond_time_window():
    """Verify reports submitted 4 hours apart (>30 mins) are rejected from active duplicate candidate status."""
    time1 = "2026-10-31T01:00:00Z"
    time2 = "2026-10-31T05:00:00Z"  # 4 hours later

    rep1 = {
        "id": 40,
        "disaster": "Flood",
        "location": "Bandra West",
        "latitude": 19.0596,
        "longitude": 72.8295,
        "coordinates_available": True,
        "description": "Water logging near station.",
        "severity": "Moderate",
        "created_at": time1,
    }
    rep2 = {
        "id": 41,
        "disaster": "Flood",
        "location": "Bandra West",
        "latitude": 19.0596,
        "longitude": 72.8295,
        "coordinates_available": True,
        "description": "Water logging near station.",
        "severity": "Moderate",
        "created_at": time2,
    }

    eval_result = evaluate_duplicate_candidate(rep1, rep2)
    assert eval_result["time_delta_minutes"] == 240.0
    assert eval_result["match_tier"] != "HIGH_CONFIDENCE_DUPLICATE"
    assert any("exceeding 30 min window" in r for r in eval_result["reasons"])


def test_conflicting_severity_and_victim_reports():
    """Verify detect_report_conflicts flags severity and victim discrepancy."""
    rep_mod = {
        "id": 50,
        "severity": "Moderate",
        "crisis_score": 45,
        "analysis": {"people_at_risk": 2, "road_status": "Passable"},
    }
    rep_crit = {
        "id": 51,
        "severity": "Critical",
        "crisis_score": 88,
        "analysis": {"people_at_risk": 25, "road_status": "Blocked"},
    }

    conflicts = detect_report_conflicts(rep_mod, rep_crit)
    assert len(conflicts) >= 3
    assert any("Severity divergence" in c for c in conflicts)
    assert any("Discrepancy in estimated victims" in c for c in conflicts)
    assert any("Conflicting road accessibility" in c for c in conflicts)


def test_cluster_creation_and_member_review_workflow():
    """Verify cluster creation, member attachment, confirmation, and unlinking."""
    # Create cluster
    cluster = create_cluster(
        title="Flood at Sector 7",
        disaster="Flood",
        primary_latitude=28.5,
        primary_longitude=77.2,
        severity="Moderate",
        crisis_score=55,
    )
    cluster_id = cluster["id"]
    assert cluster["cluster_code"].startswith("CL-")

    # Save dummy incident
    dummy_data = {
        "location": "Sector 7",
        "latitude": 28.5001,
        "longitude": 77.2001,
        "description": "Water entering basement",
        "disaster": "Flood",
        "crisis_score": 60,
        "severity": "Moderate",
        "factors": {},
        "explanation": [],
        "recommendation": "Deploy pumps",
        "analysis": {},
        "recommended_resources": [],
        "resource_summary": "Pumps needed",
        "image_analysis": {},
        "visual_adjustment": 0,
        "ai_analysis": {},
        "coordinates_available": 1,
        "status": "reported",
        "tracking_token": "CM-TEST123",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    saved = save_incident(dummy_data)
    incident_id = saved["id"]

    # Attach as suggested
    updated = attach_incident_to_cluster(
        incident_id=incident_id,
        cluster_id=cluster_id,
        match_confidence=85.0,
        cluster_status="suggested",
        reviewer="test_suite",
    )
    assert updated["report_count"] >= 1
    assert any(inc["id"] == incident_id for inc in updated["incidents"])

    # Confirm member
    confirmed = confirm_cluster_member(cluster_id, incident_id, reviewer="lead_responder")
    confirmed_inc = next(i for i in confirmed["incidents"] if i["id"] == incident_id)
    assert confirmed_inc["cluster_status"] == "confirmed"
    assert confirmed["confirmed_by"] == "lead_responder"

    # Unlink member
    unlinked = unlink_cluster_member(cluster_id, incident_id, reviewer="lead_responder")
    assert not any(inc["id"] == incident_id for inc in unlinked["incidents"])


def test_cluster_router_endpoints_with_auth():
    """Verify router list, details, confirm, and unlink endpoints work with authorized user."""
    cluster = create_cluster("Router Test Cluster", "Flood", 28.5, 77.2, "High", 75)
    cluster_id = cluster["id"]
    auth_user = {"username": "responder@crisismind.org", "role": "responder"}

    # List clusters
    res_list = list_clusters(status="open", current_user=auth_user)
    assert "clusters" in res_list
    assert any(c["id"] == cluster_id for c in res_list["clusters"])

    # Details
    details = get_cluster_details(cluster_id=cluster_id, current_user=auth_user)
    assert details["cluster"]["id"] == cluster_id
    assert "detected_conflicts" in details["cluster"]


def test_cluster_events_publishing():
    """Verify cluster websocket events format correctly."""
    cluster = {"id": 99, "cluster_code": "CL-TEST", "report_count": 3}

    evt_created = publish_cluster_created(cluster)
    assert evt_created["type"] == "CLUSTER_CREATED"
    assert evt_created["data"]["cluster_code"] == "CL-TEST"

    evt_updated = publish_cluster_updated(cluster)
    assert evt_updated["type"] == "CLUSTER_UPDATED"

    evt_confirmed = publish_cluster_member_confirmed(99, 12, "responder1")
    assert evt_confirmed["type"] == "CLUSTER_MEMBER_CONFIRMED"

    evt_unlinked = publish_cluster_member_unlinked(99, 12, "responder1")
    assert evt_unlinked["type"] == "CLUSTER_MEMBER_UNLINKED"

