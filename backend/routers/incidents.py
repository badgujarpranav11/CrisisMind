"""Incidents retrieval endpoints with privacy protection."""

from fastapi import APIRouter, Header, HTTPException, Query
from database import get_all_incidents, get_incident_by_id
from security import apply_incident_privacy, is_authenticated_responder

router = APIRouter(tags=["Incidents"])


@router.get("/incidents")
def list_incidents(
    authorization: str | None = Header(default=None),
    x_crisismind_key: str | None = Header(default=None),
    privacy: str | None = Query(default=None),
):
    """Return all stored emergency incidents from SQLite with privacy protections."""
    is_authorized = is_authenticated_responder(authorization, x_crisismind_key)
    raw_incidents = get_all_incidents()
    force_mask = (privacy == "masked")

    return {"incidents": [apply_incident_privacy(inc, is_authorized, force_mask=force_mask) for inc in raw_incidents]}


@router.get("/incidents/{incident_id}")
def get_incident(
    incident_id: int,
    authorization: str | None = Header(default=None),
    x_crisismind_key: str | None = Header(default=None),
):
    """Retrieve a single stored incident by ID with privacy safeguards."""
    incident = get_incident_by_id(incident_id)
    if incident is None:
        raise HTTPException(status_code=404, detail=f"Incident #{incident_id} not found.")

    is_authorized = is_authenticated_responder(authorization, x_crisismind_key)
    return {"incident": apply_incident_privacy(incident, is_authorized)}
