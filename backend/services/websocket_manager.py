"""Real-time WebSocket connection manager and event publishing service for CrisisMind.

Manages authenticated responder WebSocket sessions and broadcasts structured emergency
events (incident creation, status changes, and simulation updates).
"""

import asyncio
from datetime import datetime, timezone
import logging
import secrets
from typing import Any
from fastapi import WebSocket

logger = logging.getLogger("crisismind.websockets")


class ConnectionManager:
    """Manages active WebSocket connections for authorized responders."""

    def __init__(self) -> None:
        self.active_connections: list[WebSocket] = []
        self.connection_users: dict[WebSocket, dict[str, Any]] = {}
        self._main_loop: asyncio.AbstractEventLoop | None = None

    def set_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        """Register the primary asyncio event loop for thread-safe cross-worker publishing."""
        self._main_loop = loop

    def register_connection(self, websocket: Any, user: dict[str, Any]) -> None:
        """Register a connection and its authenticated user metadata."""
        if websocket not in self.active_connections:
            self.active_connections.append(websocket)
        self.connection_users[websocket] = user

    async def connect(self, websocket: WebSocket, user: dict[str, Any]) -> None:
        """Accept and register an authenticated responder WebSocket connection."""
        await websocket.accept()
        self.register_connection(websocket, user)
        logger.info(
            "WebSocket connected for responder '%s' (active: %d)",
            user.get("username", "unknown"),
            len(self.active_connections),
        )

    def create_event(self, event_type: str, data: dict[str, Any]) -> dict[str, Any]:
        """Format a structured event payload with a unique ID and UTC timestamp."""
        return {
            "event_id": f"evt_{secrets.token_hex(8)}",
            "type": event_type,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "data": data,
        }

    def disconnect(self, websocket: WebSocket) -> None:
        """Remove a disconnected WebSocket."""
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
        user = self.connection_users.pop(websocket, None)
        logger.info(
            "WebSocket disconnected for responder '%s' (remaining: %d)",
            user.get("username", "unknown") if user else "unknown",
            len(self.active_connections),
        )

    async def _send_payload_to_all(self, payload: dict[str, Any]) -> None:
        """Deliver payload to all connected clients, removing any dead connections."""
        stale_connections = []
        for connection in list(self.active_connections):
            try:
                await connection.send_json(payload)
            except Exception as exc:
                logger.warning("Error transmitting event to client: %s", exc)
                stale_connections.append(connection)

        for stale in stale_connections:
            self.disconnect(stale)

    async def broadcast(self, event_type: str, data: dict[str, Any]) -> dict[str, Any]:
        """Broadcast a structured event payload to all authenticated clients."""
        payload = self.create_event(event_type, data)
        await self._send_payload_to_all(payload)
        return payload

    def broadcast_sync(self, event_type: str, data: dict[str, Any]) -> dict[str, Any]:
        """Thread-safe synchronous broadcast callable from standard sync route handlers."""
        payload = self.create_event(event_type, data)

        # Check if an asyncio loop is active in the current thread
        try:
            loop = asyncio.get_running_loop()
            if loop.is_running():
                loop.create_task(self._send_payload_to_all(payload))
                return payload
        except RuntimeError:
            pass

        # If invoked from a threadpool worker thread, dispatch to registered main loop
        if self._main_loop and self._main_loop.is_running():
            asyncio.run_coroutine_threadsafe(self._send_payload_to_all(payload), self._main_loop)
        else:
            logger.debug("No active loop available for broadcast_sync. Event logged: %s", event_type)

        return payload

    @property
    def active_count(self) -> int:
        return len(self.active_connections)

    def get_connected_responders(self) -> list[dict[str, Any]]:
        return list(self.connection_users.values())


# Global singleton manager instance
websocket_manager = ConnectionManager()


def publish_incident_created(incident: dict[str, Any]) -> dict[str, Any]:
    """Publish an INCIDENT_CREATED event to all connected command center dispatchers."""
    # Ensure raw coordinates and complete metadata are broadcast to authorized responders
    event_data = {
        "incident_id": incident.get("id") or incident.get("incident_id"),
        "location": incident.get("location"),
        "latitude": incident.get("latitude"),
        "longitude": incident.get("longitude"),
        "coordinates_available": incident.get("coordinates_available", False),
        "disaster": incident.get("disaster"),
        "crisis_score": incident.get("crisis_score"),
        "severity": incident.get("severity"),
        "status": incident.get("status", "reported"),
        "description": incident.get("description"),
        "analysis": incident.get("analysis", {}),
        "factors": incident.get("factors", {}),
        "explanation": incident.get("explanation", []),
        "recommendation": incident.get("recommendation"),
        "recommended_resources": incident.get("recommended_resources", []),
        "resource_recommendation": incident.get("resource_recommendation"),
        "resource_summary": incident.get("resource_summary"),
        "weather": incident.get("weather"),
        "ai_analysis": incident.get("ai_analysis"),
        "image_analysis": incident.get("image_analysis"),
        "visual_adjustment": incident.get("visual_adjustment", 0),
        "is_sos": bool(incident.get("is_sos")),
        "report_type": str(incident.get("report_type") or "standard"),
        "created_at": incident.get("created_at"),
    }
    return websocket_manager.broadcast_sync("INCIDENT_CREATED", event_data)


def publish_incident_status_updated(
    incident_id: int,
    status: str,
    updated_by: str = "responder",
    full_incident: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Publish an INCIDENT_STATUS_UPDATED event to all connected command center dispatchers."""
    event_data = {
        "incident_id": incident_id,
        "status": status,
        "updated_by": updated_by,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    if full_incident:
        event_data["incident"] = full_incident
    return websocket_manager.broadcast_sync("INCIDENT_STATUS_UPDATED", event_data)


def publish_simulation_executed(simulation_data: dict[str, Any]) -> dict[str, Any]:
    """Publish a SIMULATION_EXECUTED event when a scenario is projected."""
    return websocket_manager.broadcast_sync("SIMULATION_EXECUTED", simulation_data)


def publish_cluster_created(cluster: dict[str, Any]) -> dict[str, Any]:
    """Publish a CLUSTER_CREATED event when an incident cluster is formed."""
    return websocket_manager.broadcast_sync("CLUSTER_CREATED", cluster)


def publish_cluster_updated(cluster: dict[str, Any]) -> dict[str, Any]:
    """Publish a CLUSTER_UPDATED event when cluster reports or metrics change."""
    return websocket_manager.broadcast_sync("CLUSTER_UPDATED", cluster)


def publish_cluster_member_confirmed(cluster_id: int, incident_id: int, reviewer: str) -> dict[str, Any]:
    """Publish event when a suspected duplicate is confirmed by a responder."""
    return websocket_manager.broadcast_sync(
        "CLUSTER_MEMBER_CONFIRMED",
        {"cluster_id": cluster_id, "incident_id": incident_id, "reviewer": reviewer},
    )


def publish_cluster_member_unlinked(cluster_id: int, incident_id: int, reviewer: str) -> dict[str, Any]:
    """Publish event when an incorrect match is unlinked back to an individual incident."""
    return websocket_manager.broadcast_sync(
        "CLUSTER_MEMBER_UNLINKED",
        {"cluster_id": cluster_id, "incident_id": incident_id, "reviewer": reviewer},
    )


def publish_volunteer_registered(volunteer: dict[str, Any]) -> dict[str, Any]:
    """Publish event when a new citizen volunteer registers for coordination."""
    sanitized = dict(volunteer)
    # Mask contact info in broadcast payload for general transmission safety
    if sanitized.get("email") and "@" in sanitized["email"]:
        parts = sanitized["email"].split("@", 1)
        sanitized["email"] = f"{parts[0][:2]}***@{parts[1]}"
    if sanitized.get("phone"):
        sanitized["phone"] = "+XX-XXXXX-XX" + str(sanitized["phone"])[-2:]
    return websocket_manager.broadcast_sync("VOLUNTEER_REGISTERED", sanitized)


def publish_volunteer_status_changed(
    volunteer_id: int,
    status: str,
    reviewer: str,
    notes: str = "",
    volunteer: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Publish event when an emergency commander updates a volunteer review status."""
    payload = {
        "volunteer_id": volunteer_id,
        "status": status,
        "reviewer": reviewer,
        "notes": notes,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    if volunteer:
        payload["volunteer"] = volunteer
    return websocket_manager.broadcast_sync("VOLUNTEER_STATUS_CHANGED", payload)


def publish_volunteer_availability_changed(
    volunteer_id: int,
    availability: str,
    updated_at: str | None = None,
) -> dict[str, Any]:
    """Publish event when a volunteer toggles their on-duty availability state."""
    payload = {
        "volunteer_id": volunteer_id,
        "availability": availability,
        "updated_at": updated_at or datetime.now(timezone.utc).isoformat(),
    }
    return websocket_manager.broadcast_sync("VOLUNTEER_AVAILABILITY_CHANGED", payload)


def publish_assignment_created(assignment: dict[str, Any]) -> dict[str, Any]:
    """Publish event when a simulated emergency task assignment is created."""
    return websocket_manager.broadcast_sync("TASK_ASSIGNMENT_CREATED", assignment)


def publish_assignment_status_updated(
    assignment_id: int,
    previous_status: str,
    new_status: str,
    updated_by: str,
    notes: str = "",
    assignment: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Publish event when a task assignment lifecycle status updates."""
    payload = {
        "assignment_id": assignment_id,
        "previous_status": previous_status,
        "new_status": new_status,
        "updated_by": updated_by,
        "notes": notes,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    if assignment:
        payload["assignment"] = assignment
    return websocket_manager.broadcast_sync("TASK_ASSIGNMENT_UPDATED", payload)


def publish_coordination_event(
    action: str,
    incident_id: int,
    review_id: int | None = None,
    assignment_id: int | None = None,
    payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Publish a COORDINATION_UPDATE event across WebSocket subscribers."""
    event_payload = {
        "action": action,
        "incident_id": incident_id,
        "review_id": review_id,
        "assignment_id": assignment_id,
        "details": payload or {},
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    return websocket_manager.broadcast_sync("COORDINATION_UPDATE", event_payload)


