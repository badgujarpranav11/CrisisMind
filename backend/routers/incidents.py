"""Incidents retrieval, tracking, and operational status management."""

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from pydantic import BaseModel, Field

from database import (
    get_all_incidents,
    get_incident_by_id,
    get_incident_by_tracking_token,
    update_incident_status,
)
from security import (
    apply_incident_privacy,
    check_rate_limit,
    get_current_user_from_header,
    is_authenticated_responder,
    tracking_rate_limiter,
)

router = APIRouter(tags=["Incidents"])


class StatusUpdateRequest(BaseModel):
    status: str = Field(description="Operational status: reported, responding, resolved, verified, false_alarm")


@router.get("/incidents")
def list_incidents(
    request: Request = None,
    authorization: str | None = Header(default=None),
    x_crisismind_key: str | None = Header(default=None),
    privacy: str | None = Query(default=None),
    severity: str | None = Query(default=None),
    status: str | None = Query(default=None),
    is_sos: bool | None = Query(default=None),
):
    """Return stored emergency incidents with optional priority/status/SOS filters and privacy safeguards."""
    is_authorized = is_authenticated_responder(authorization, x_crisismind_key, request=request)

    clean_severity = severity if isinstance(severity, str) else None
    clean_status = status if isinstance(status, str) else None
    clean_privacy = privacy if isinstance(privacy, str) else None
    clean_is_sos = is_sos if isinstance(is_sos, bool) else None

    raw_incidents = get_all_incidents(
        severity_filter=clean_severity,
        status_filter=clean_status,
        is_sos_filter=clean_is_sos,
    )
    force_mask = (clean_privacy == "masked")

    return {
        "incidents": [
            apply_incident_privacy(inc, is_authorized, force_mask=force_mask)
            for inc in raw_incidents
        ]
    }


@router.get("/incidents/{incident_id}")
def get_incident(
    incident_id: int,
    request: Request = None,
    authorization: str | None = Header(default=None),
    x_crisismind_key: str | None = Header(default=None),
):
    """Retrieve a single stored incident by ID with privacy safeguards."""
    incident = get_incident_by_id(incident_id)
    if incident is None:
        raise HTTPException(status_code=404, detail=f"Incident #{incident_id} not found.")

    is_authorized = is_authenticated_responder(authorization, x_crisismind_key, request=request)
    return {"incident": apply_incident_privacy(incident, is_authorized)}


@router.patch("/incidents/{incident_id}/status")
def change_incident_status(
    incident_id: int,
    body: StatusUpdateRequest,
    current_user: dict = Depends(get_current_user_from_header),
):
    """Update incident operational status. Requires authorized responder session."""
    try:
        updated = update_incident_status(incident_id, body.status)
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err)) from err

    if updated is None:
        raise HTTPException(status_code=404, detail=f"Incident #{incident_id} not found.")

    # Broadcast real-time status update to authorized command center responders
    try:
        from services.websocket_manager import publish_incident_status_updated
        publish_incident_status_updated(
            incident_id=incident_id,
            status=body.status,
            updated_by=current_user.get("username", "responder"),
            full_incident=updated,
        )
    except Exception as exc:
        logger.warning("Failed to broadcast INCIDENT_STATUS_UPDATED event: %s", exc)

    return {
        "success": True,
        "incident": updated,
        "updated_by": current_user.get("username", "responder"),
    }


@router.get("/citizen/track/{tracking_token}")
def track_incident_status(
    tracking_token: str,
    _rate_limit: None = Depends(check_rate_limit(tracking_rate_limiter)),
):
    """Allow a citizen to privately track their own report status by tracking code."""
    incident = get_incident_by_tracking_token(tracking_token)
    if incident is None:
        raise HTTPException(
            status_code=404,
            detail="Emergency report not found. Please verify your tracking ID.",
        )
    return {"success": True, "incident": incident}
