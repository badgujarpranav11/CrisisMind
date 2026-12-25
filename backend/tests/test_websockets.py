"""Tests for authenticated WebSocket incident streaming, event delivery, and rejection."""

from routers.websockets import authenticate_websocket_token, get_websocket_service_status
from security import create_access_token
from services.websocket_manager import (
    ConnectionManager,
    publish_incident_created,
    publish_incident_status_updated,
    publish_simulation_executed,
    websocket_manager,
)


def test_authenticate_websocket_token_valid():
    """Verify valid responder session token is authenticated successfully."""
    token = create_access_token({"sub": "1", "username": "responder@crisismind.org", "role": "responder"})
    payload = authenticate_websocket_token(token)
    assert payload is not None
    assert payload["username"] == "responder@crisismind.org"
    assert payload["role"] == "responder"


def test_authenticate_websocket_token_unauthorized_role():
    """Verify citizen tokens cannot subscribe to the responder incident stream."""
    citizen_token = create_access_token({"sub": "2", "username": "citizen@example.com", "role": "citizen"})
    payload = authenticate_websocket_token(citizen_token)
    assert payload is None


def test_authenticate_websocket_token_invalid_or_missing():
    """Verify missing, empty, or forged tokens are rejected."""
    assert authenticate_websocket_token(None) is None
    assert authenticate_websocket_token("") is None
    assert authenticate_websocket_token("not-a-token") is None
    assert authenticate_websocket_token("invalid.signature.here") is None


def test_connection_manager_registration_and_disconnect():
    """Verify connection manager registers active clients and cleans up on disconnect."""
    manager = ConnectionManager()
    dummy_ws_1 = object()
    dummy_ws_2 = object()

    manager.register_connection(dummy_ws_1, {"username": "officer_1", "role": "responder"})
    manager.register_connection(dummy_ws_2, {"username": "officer_2", "role": "responder"})
    assert manager.active_count == 2
    assert manager.get_connected_responders() == [
        {"username": "officer_1", "role": "responder"},
        {"username": "officer_2", "role": "responder"},
    ]

    manager.disconnect(dummy_ws_1)
    assert manager.active_count == 1
    assert manager.get_connected_responders() == [
        {"username": "officer_2", "role": "responder"},
    ]


def test_publish_incident_created_event_structure():
    """Verify publish_incident_created formats valid structured payload with unique event_id."""
    sample_incident = {
        "id": 888,
        "location": "Indiranagar 100ft Road",
        "latitude": 12.9716,
        "longitude": 77.5946,
        "severity": "Critical",
        "crisis_score": 85,
        "status": "reported",
        "created_at": "2026-10-31T01:00:00Z",
        "recommended_resources": [{"resource_id": "RES-01", "name": "Boat Team 1"}],
    }

    event = publish_incident_created(sample_incident)
    assert event["type"] == "INCIDENT_CREATED"
    assert event["data"]["incident_id"] == 888
    assert event["data"]["location"] == "Indiranagar 100ft Road"
    assert event["data"]["crisis_score"] == 85
    assert event["data"]["severity"] == "Critical"
    assert event["event_id"].startswith("evt_")
    assert "timestamp" in event


def test_publish_incident_status_updated_event_structure():
    """Verify publish_incident_status_updated formats valid structured payload."""
    event = publish_incident_status_updated(
        incident_id=101,
        status="responding",
        updated_by="responder@crisismind.org",
    )
    assert event["type"] == "INCIDENT_STATUS_UPDATED"
    assert event["data"]["incident_id"] == 101
    assert event["data"]["status"] == "responding"
    assert event["data"]["updated_by"] == "responder@crisismind.org"
    assert "updated_at" in event["data"]
    assert event["event_id"].startswith("evt_")


def test_publish_simulation_executed_event_structure():
    """Verify publish_simulation_executed formats valid simulation payload."""
    sim_data = {
        "incident_id": 101,
        "baseline_score": 50,
        "simulated_score": 80,
        "score_delta": 30,
        "simulated_severity": "Critical",
    }
    event = publish_simulation_executed(sim_data)
    assert event["type"] == "SIMULATION_EXECUTED"
    assert event["data"]["incident_id"] == 101
    assert event["data"]["score_delta"] == 30
    assert event["event_id"].startswith("evt_")


def test_event_deduplication_and_uniqueness():
    """Verify multiple generated events have unique event IDs to prevent duplicate processing."""
    manager = ConnectionManager()
    events = [manager.create_event("TEST", {"i": i}) for i in range(50)]
    ids = [e["event_id"] for e in events]
    assert len(ids) == len(set(ids)), "Event IDs must be strictly unique"


def test_websocket_status_endpoint_metrics():
    """Verify get_websocket_service_status returns active count and responder list."""
    dummy_ws = object()
    websocket_manager.register_connection(dummy_ws, {"username": "radar_operator", "role": "responder"})
    try:
        user = {"username": "admin", "role": "admin"}
        status_data = get_websocket_service_status(current_user=user)
        assert status_data["active_connections"] >= 1
        assert any(r["username"] == "radar_operator" for r in status_data["connected_responders"])
        assert "server_time" in status_data
    finally:
        websocket_manager.disconnect(dummy_ws)
