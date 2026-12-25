"""FastAPI router for CrisisMind 3.0 Human-Reviewed Emergency Coordination.

Provides endpoints for:
- Incident review triage and lifecycle state updates
- Human reviewer comments and deliberation logs
- Simulated resource and volunteer assignments (strictly simulated)
- Activity audit logging (immutable append-only)
- Coordination operational telemetry
"""

import logging
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field

from security import (
    check_rate_limit,
    coordination_rate_limiter,
    require_responder_or_admin,
)
from services import coordination_service

logger = logging.getLogger("crisismind.routers.coordination")

router = APIRouter(
    prefix="/api/v3/coordination",
    tags=["Emergency Coordination 3.0"],
)


# ------------------------------------------------------------------------------
# Request / Response Schemas
# ------------------------------------------------------------------------------

class ReviewStatusUpdateRequest(BaseModel):
    status: str = Field(..., description="Target review status: 'Under Review', 'Approved', 'Rejected', 'Needs More Information'")
    comments: str = Field(default="", max_length=2000, description="Reviewer justification or review notes")


class ReviewCommentCreateRequest(BaseModel):
    comment: str = Field(..., min_length=2, max_length=2000, description="Deliberation comment or operational note")


class SimulatedAssignmentCreateRequest(BaseModel):
    incident_id: int = Field(..., description="Target incident ID")
    review_id: int = Field(..., description="Linked approved review ID")
    resource_id: str | None = Field(default=None, description="Resource inventory ID, e.g. 'RES-001'")
    volunteer_id: int | None = Field(default=None, description="Vetted volunteer ID")
    category: str = Field(default="General Response", max_length=100, description="Assignment operational category")
    status: str = Field(default="Proposed", description="Initial status: 'Proposed' or 'Assigned'")
    notes: str = Field(default="", max_length=1000, description="Simulated dispatch instructions or notes")


class AssignmentStatusUpdateRequest(BaseModel):
    status: str = Field(..., description="Target assignment status: 'Proposed', 'Approved', 'Assigned', 'In Progress', 'Completed', 'Cancelled'")
    notes: str = Field(default="", max_length=1000, description="Status change justification or completion notes")


# ------------------------------------------------------------------------------
# Endpoints
# ------------------------------------------------------------------------------

@router.get("/reviews")
def get_reviews_endpoint(
    request: Request = None,
    status: str | None = Query(default=None, description="Filter by review status"),
    disaster: str | None = Query(default=None, description="Filter by disaster type"),
    severity: str | None = Query(default=None, description="Filter by severity"),
    page: int = Query(default=1, ge=1, description="Page number"),
    limit: int = Query(default=50, ge=1, le=100, description="Items per page"),
) -> dict[str, Any]:
    """Retrieve filtered, paginated list of emergency incident reviews."""
    if request:
        check_rate_limit(coordination_rate_limiter)(request)

    page_val = getattr(page, "default", page) if hasattr(page, "default") else page
    limit_val = getattr(limit, "default", limit) if hasattr(limit, "default") else limit
    status_val = getattr(status, "default", status) if hasattr(status, "default") else status
    disaster_val = getattr(disaster, "default", disaster) if hasattr(disaster, "default") else disaster
    severity_val = getattr(severity, "default", severity) if hasattr(severity, "default") else severity

    return coordination_service.list_reviews(
        status=status_val,
        disaster=disaster_val,
        severity=severity_val,
        page=int(page_val or 1),
        limit=int(limit_val or 50),
    )


@router.get("/reviews/{review_id}")
def get_review_detail_endpoint(
    review_id: int,
    request: Request = None,
) -> dict[str, Any]:
    """Retrieve detailed review dossier including incident details, comments, and simulated assignments."""
    if request:
        check_rate_limit(coordination_rate_limiter)(request)

    bundle = coordination_service.get_review_detail(review_id)
    if not bundle:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Incident review #{review_id} not found.",
        )
    return bundle


@router.post("/reviews/{review_id}/status")
def update_review_status_endpoint(
    review_id: int,
    payload: ReviewStatusUpdateRequest,
    current_user: dict[str, Any] = Depends(require_responder_or_admin),
) -> dict[str, Any]:
    """Update incident review status with state transition enforcement (Responders & Admins)."""
    username = current_user.get("username", "responder")
    role = current_user.get("role", "responder")

    try:
        updated = coordination_service.update_review_state(
            review_id=review_id,
            new_status=payload.status,
            reviewer_username=username,
            reviewer_role=role,
            comments=payload.comments,
        )
        return {
            "status": "success",
            "message": f"Incident review #{review_id} transitioned to '{payload.status}'.",
            "review": updated,
        }
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


@router.post("/reviews/{review_id}/comments")
def add_review_comment_endpoint(
    review_id: int,
    payload: ReviewCommentCreateRequest,
    current_user: dict[str, Any] = Depends(require_responder_or_admin),
) -> dict[str, Any]:
    """Append a human review comment to the coordination dossier (Responders & Admins)."""
    username = current_user.get("username", "responder")
    role = current_user.get("role", "responder")

    try:
        comment_record = coordination_service.add_comment_to_review(
            review_id=review_id,
            author=username,
            author_role=role,
            comment=payload.comment,
        )
        return {
            "status": "success",
            "message": "Comment recorded.",
            "comment": comment_record,
        }
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


@router.get("/assignments")
def get_assignments_endpoint(
    request: Request = None,
    incident_id: int | None = Query(default=None, description="Filter by incident ID"),
    status: str | None = Query(default=None, description="Filter by assignment status"),
) -> dict[str, Any]:
    """Retrieve simulated emergency resource and volunteer assignments."""
    if request:
        check_rate_limit(coordination_rate_limiter)(request)

    inc_id = getattr(incident_id, "default", incident_id) if hasattr(incident_id, "default") else incident_id
    st_val = getattr(status, "default", status) if hasattr(status, "default") else status

    assignments = coordination_service.list_assignments(
        incident_id=int(inc_id) if inc_id is not None else None,
        status=st_val,
    )
    return {
        "items": assignments,
        "total": len(assignments),
        "is_simulation": True,
        "disclaimer": "All assignments are simulated for emergency decision-support modeling only.",
    }


@router.post("/assignments")
def create_simulated_assignment_endpoint(
    payload: SimulatedAssignmentCreateRequest,
    current_user: dict[str, Any] = Depends(require_responder_or_admin),
) -> dict[str, Any]:
    """Create a simulated resource or volunteer assignment for an approved incident (Responders & Admins).

    Requires incident review to be 'Approved'. Rejects unapproved or conflicting assignments.
    """
    username = current_user.get("username", "responder")
    role = current_user.get("role", "responder")

    try:
        assignment = coordination_service.create_assignment(
            incident_id=payload.incident_id,
            review_id=payload.review_id,
            resource_id=payload.resource_id,
            volunteer_id=payload.volunteer_id,
            category=payload.category,
            assigned_by=username,
            assigned_by_role=role,
            status=payload.status,
            notes=payload.notes,
        )
        return {
            "status": "success",
            "message": "Simulated assignment registered successfully.",
            "assignment": assignment,
            "is_simulation": True,
        }
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


@router.patch("/assignments/{assignment_id}/status")
def update_assignment_status_endpoint(
    assignment_id: int,
    payload: AssignmentStatusUpdateRequest,
    current_user: dict[str, Any] = Depends(require_responder_or_admin),
) -> dict[str, Any]:
    """Update simulated assignment operational lifecycle state (Responders & Admins)."""
    username = current_user.get("username", "responder")
    role = current_user.get("role", "responder")

    try:
        updated = coordination_service.update_assignment_state(
            assignment_id=assignment_id,
            new_status=payload.status,
            actor_username=username,
            actor_role=role,
            notes=payload.notes,
        )
        return {
            "status": "success",
            "message": f"Assignment #{assignment_id} status updated to '{payload.status}'.",
            "assignment": updated,
            "is_simulation": True,
        }
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


@router.get("/activity")
def get_activity_endpoint(
    request: Request = None,
    incident_id: int | None = Query(default=None, description="Filter by incident ID"),
    page: int = Query(default=1, ge=1, description="Page number"),
    limit: int = Query(default=50, ge=1, le=100, description="Items per page"),
) -> dict[str, Any]:
    """Retrieve immutable chronological coordination activity logs."""
    if request:
        check_rate_limit(coordination_rate_limiter)(request)

    inc_id = getattr(incident_id, "default", incident_id) if hasattr(incident_id, "default") else incident_id
    page_val = getattr(page, "default", page) if hasattr(page, "default") else page
    limit_val = getattr(limit, "default", limit) if hasattr(limit, "default") else limit

    return coordination_service.get_activity_feed(
        incident_id=int(inc_id) if inc_id is not None else None,
        page=int(page_val or 1),
        limit=int(limit_val or 50),
    )


@router.get("/telemetry")
def get_telemetry_endpoint(request: Request = None) -> dict[str, Any]:
    """Retrieve operational telemetry and summary counts for the Coordination Center."""
    if request:
        check_rate_limit(coordination_rate_limiter)(request)

    return coordination_service.get_telemetry()
