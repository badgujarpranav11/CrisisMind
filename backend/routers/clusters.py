"""API Router for spatiotemporal incident clustering, duplicate review, and conflict detection."""

import logging
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from database import (
    attach_incident_to_cluster,
    confirm_cluster_member,
    get_all_clusters,
    get_cluster_by_id,
    get_incident_by_id,
    unlink_cluster_member,
)
from security import get_current_user_from_header
from services.clustering_service import (
    detect_report_conflicts,
    evaluate_duplicate_candidate,
)
from services.websocket_manager import (
    publish_cluster_member_confirmed,
    publish_cluster_member_unlinked,
    publish_cluster_updated,
)

logger = logging.getLogger("crisismind.clusters")

router = APIRouter(prefix="/clusters", tags=["Clustering & Duplicate Detection"])


class ReviewActionRequest(BaseModel):
    notes: str | None = None


class ManualLinkRequest(BaseModel):
    cluster_id: int
    incident_ids: list[int]
    notes: str | None = None


@router.get("")
def list_clusters(
    status: str | None = Query(default=None),
    current_user: dict = Depends(get_current_user_from_header),
):
    """List all spatiotemporal incident clusters with member counts and highest priority."""
    clusters = get_all_clusters(status_filter=status)
    return {"clusters": clusters, "count": len(clusters)}


@router.get("/{cluster_id}")
def get_cluster_details(
    cluster_id: int,
    current_user: dict = Depends(get_current_user_from_header),
):
    """Retrieve full cluster details, member incidents, review audit log, and detected conflicts."""
    cluster = get_cluster_by_id(cluster_id)
    if not cluster:
        raise HTTPException(status_code=404, detail=f"Cluster #{cluster_id} not found.")

    # Detect conflicts across member incidents
    members = cluster.get("incidents", [])
    conflicts: list[str] = []
    for i in range(len(members)):
        for j in range(i + 1, len(members)):
            c = detect_report_conflicts(members[i], members[j])
            conflicts.extend(c)

    cluster["detected_conflicts"] = list(dict.fromkeys(conflicts))
    return {"cluster": cluster}


@router.get("/candidates/{incident_id}")
def get_duplicate_candidates(
    incident_id: int,
    radius_meters: float = Query(default=500.0, ge=50.0, le=5000.0),
    time_window_mins: float = Query(default=30.0, ge=5.0, le=720.0),
    current_user: dict = Depends(get_current_user_from_header),
):
    """Find potential duplicate reports for an incident with explainable matching reasons."""
    target_incident = get_incident_by_id(incident_id)
    if not target_incident:
        raise HTTPException(status_code=404, detail=f"Incident #{incident_id} not found.")

    from database import get_all_incidents

    all_incidents = get_all_incidents()
    candidates: list[dict[str, Any]] = []

    for other in all_incidents:
        if other["id"] == incident_id:
            continue
        evaluation = evaluate_duplicate_candidate(
            target_incident,
            other,
            max_radius_meters=radius_meters,
            max_time_window_sec=time_window_mins * 60.0,
        )
        if evaluation["is_duplicate_candidate"]:
            candidates.append({
                "incident": other,
                "evaluation": evaluation,
            })

    # Sort descending by match confidence
    candidates.sort(key=lambda x: x["evaluation"]["match_confidence"], reverse=True)
    return {
        "target_incident_id": incident_id,
        "candidates": candidates,
        "count": len(candidates),
    }


@router.post("/{cluster_id}/confirm/{incident_id}")
def confirm_member(
    cluster_id: int,
    incident_id: int,
    body: ReviewActionRequest | None = None,
    current_user: dict = Depends(get_current_user_from_header),
):
    """Authorized human review: Confirm that an emergency report belongs to this cluster."""
    reviewer_name = current_user.get("username", "responder")
    notes = body.notes if body else None

    updated = confirm_cluster_member(
        cluster_id=cluster_id,
        incident_id=incident_id,
        reviewer=reviewer_name,
        notes=notes,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Cluster or member incident not found.")

    # Broadcast cluster update over WebSocket
    try:
        publish_cluster_member_confirmed(cluster_id, incident_id, reviewer_name)
        publish_cluster_updated(updated)
    except Exception as exc:
        logger.warning("Failed to broadcast cluster confirmation: %s", exc)

    return {"success": True, "cluster": updated}


@router.post("/{cluster_id}/unlink/{incident_id}")
def unlink_member(
    cluster_id: int,
    incident_id: int,
    body: ReviewActionRequest | None = None,
    current_user: dict = Depends(get_current_user_from_header),
):
    """Authorized human review: Reject false match and unlink report into standalone queue."""
    reviewer_name = current_user.get("username", "responder")
    notes = body.notes if body else None

    updated = unlink_cluster_member(
        cluster_id=cluster_id,
        incident_id=incident_id,
        reviewer=reviewer_name,
        notes=notes,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Cluster or member incident not found.")

    try:
        publish_cluster_member_unlinked(cluster_id, incident_id, reviewer_name)
        publish_cluster_updated(updated)
    except Exception as exc:
        logger.warning("Failed to broadcast cluster unlink: %s", exc)

    return {"success": True, "cluster": updated}


@router.post("/link")
def link_incidents_to_cluster(
    body: ManualLinkRequest,
    current_user: dict = Depends(get_current_user_from_header),
):
    """Manually link one or more emergency reports into an existing cluster."""
    reviewer_name = current_user.get("username", "responder")
    cluster = get_cluster_by_id(body.cluster_id)
    if not cluster:
        raise HTTPException(status_code=404, detail=f"Cluster #{body.cluster_id} not found.")

    for inc_id in body.incident_ids:
        attach_incident_to_cluster(
            incident_id=inc_id,
            cluster_id=body.cluster_id,
            match_confidence=100.0,
            cluster_status="confirmed",
            reviewer=reviewer_name,
            notes=body.notes or "Manually linked by responder",
        )

    updated_cluster = get_cluster_by_id(body.cluster_id)
    if updated_cluster:
        try:
            publish_cluster_updated(updated_cluster)
        except Exception as exc:
            logger.warning("Failed to broadcast manual cluster link: %s", exc)

    return {"success": True, "cluster": updated_cluster}

