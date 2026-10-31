"""WebSocket router for live, authenticated CrisisMind incident streams."""

from datetime import datetime, timezone
import logging
import secrets
from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect, status

from security import ADMIN_API_KEY, decode_access_token, get_current_user_from_header
from services.websocket_manager import websocket_manager

logger = logging.getLogger("crisismind.websockets")

router = APIRouter(tags=["websockets"])


def authenticate_websocket_token(token: str | None) -> dict | None:
    """Validate query-param session token for WebSocket connections."""
    if not token or not isinstance(token, str):
        return None

    # Support legacy admin key if configured
    if token == ADMIN_API_KEY:
        return {"username": "admin", "role": "admin", "full_name": "CrisisMind System Admin"}

    payload = decode_access_token(token)
    if payload and payload.get("role") in ("responder", "admin"):
        return payload

    return None


@router.websocket("/ws/incidents")
async def incident_stream_endpoint(
    websocket: WebSocket,
    token: str | None = Query(default=None),
):
    """Authenticated real-time incident event stream for emergency responders.

    Rejects unauthenticated or unauthorized connections with WS 1008 Policy Violation.
    Delivers structured events for new reports, triage score revisions, and status changes.
    """
    user = authenticate_websocket_token(token)

    if not user:
        logger.warning("Rejected unauthenticated WebSocket subscription attempt.")
        # Reject without accepting
        await websocket.close(
            code=status.WS_1008_POLICY_VIOLATION,
            reason="Unauthorized: Valid responder session required.",
        )
        return

    # Accept authorized connection
    await websocket_manager.connect(websocket, user)

    # Send handshake confirmation
    handshake = {
        "event_id": f"evt_{secrets.token_hex(6)}",
        "type": "CONNECTION_ESTABLISHED",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "data": {
            "authenticated": True,
            "username": user.get("username") or user.get("sub", "responder"),
            "role": user.get("role", "responder"),
            "connected_at": datetime.now(timezone.utc).isoformat(),
            "message": "Connected to CrisisMind Real-Time Operations Stream",
        },
    }
    await websocket.send_json(handshake)

    try:
        while True:
            # Listen for client heartbeat/ping messages
            message = await websocket.receive_text()
            if message == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        websocket_manager.disconnect(websocket)
    except Exception as exc:
        logger.debug("WebSocket terminated with exception: %s", exc)
        websocket_manager.disconnect(websocket)


@router.get("/ws/status")
def get_websocket_service_status(
    current_user: dict = Depends(get_current_user_from_header),
):
    """Retrieve active connection metrics and status for system monitoring."""
    return {
        "active_connections": websocket_manager.active_count,
        "connected_responders": [
            {"username": u.get("username") or u.get("sub", "responder"), "role": u.get("role")}
            for u in websocket_manager.get_connected_responders()
        ],
        "server_time": datetime.now(timezone.utc).isoformat(),
    }

