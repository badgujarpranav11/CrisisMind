"""FastAPI router for volunteer coordination, registration, approval, matching, and simulated dispatch.

Provides role-gated endpoints for:
1. Public volunteer registration (status initialized to 'pending').
2. Authenticated volunteer profile, availability toggling, and assignment progress tracking.
3. Responder/Commander volunteer review queue (approve, reject, suspend) with audit logging.
4. Disaster-specific explainable skill matching for emergency incidents.
5. Simulated task assignment dispatch and lifecycle management.
"""

from typing import Any
import re
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from database import (
    VALID_ASSIGNMENT_STATUSES,
    VALID_VOLUNTEER_AVAILABILITY,
    VALID_VOLUNTEER_STATUSES,
    create_user,
    create_volunteer,
    create_volunteer_assignment,
    get_assignment_by_id,
    get_assignment_logs,
    get_incident_by_id,
    get_user_by_username,
    get_volunteer_approval_logs,
    get_volunteer_assignments,
    get_volunteer_by_email,
    get_volunteer_by_id,
    get_volunteer_by_user_id,
    get_volunteer_service_areas,
    get_volunteer_stats,
    list_volunteers,
    update_assignment_status,
    update_volunteer_availability,
    update_volunteer_status,
)
from security import (
    check_rate_limit,
    get_current_user_from_header,
    require_responder_or_admin,
    require_volunteer_or_responder,
    sanitize_input_text,
    volunteer_reg_rate_limiter,
)
from services.volunteer_matcher import match_volunteers_for_incident
from services.websocket_manager import (
    publish_assignment_created,
    publish_assignment_status_updated,
    publish_volunteer_availability_changed,
    publish_volunteer_registered,
    publish_volunteer_status_changed,
)

router = APIRouter(prefix="/volunteers", tags=["Volunteer Coordination"])

EMAIL_REGEX = re.compile(r"^[\w\.-]+@[\w\.-]+\.\w+$")
ALLOWED_SKILLS = {
    "first_aid",
    "logistics",
    "communications",
    "evacuation_support",
    "technical_support",
    "shelter_support",
    "debris_clearance",
    "boat_support",
}


# ---------------------------------------------------------------------------
# Request and Response Models
# ---------------------------------------------------------------------------

class VolunteerRegisterRequest(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=6, max_length=128)
    display_name: str = Field(min_length=2, max_length=100)
    email: str = Field(min_length=5, max_length=100)
    phone: str | None = Field(default=None, max_length=25)
    service_area: str = Field(min_length=2, max_length=120)
    latitude: float | None = None
    longitude: float | None = None
    skills: list[str] = Field(min_length=1)
    certifications: str | None = Field(default="", max_length=250)
    notes: str | None = Field(default="", max_length=500)


class VolunteerAvailabilityRequest(BaseModel):
    availability: str = Field(pattern="^(available|busy|offline)$")


class VolunteerStatusUpdateRequest(BaseModel):
    status: str = Field(pattern="^(approved|rejected|suspended|pending)$")
    notes: str | None = Field(default="", max_length=500)


class CreateAssignmentRequest(BaseModel):
    incident_id: int
    volunteer_id: int
    title: str = Field(min_length=3, max_length=120)
    description: str = Field(min_length=5, max_length=1000)
    notes: str | None = Field(default="", max_length=500)


class UpdateAssignmentStatusRequest(BaseModel):
    status: str = Field(pattern="^(accepted|declined|in_progress|completed|cancelled)$")
    notes: str | None = Field(default="", max_length=500)


class CancelAssignmentRequest(BaseModel):
    notes: str | None = Field(default="", max_length=500)


# ---------------------------------------------------------------------------
# Public Registration Endpoint
# ---------------------------------------------------------------------------

@router.post("/register", status_code=status.HTTP_201_CREATED)
def register_volunteer(
    payload: VolunteerRegisterRequest,
    _rate_limit: None = Depends(check_rate_limit(volunteer_reg_rate_limiter)),
):
    """Register a new volunteer profile with initial 'pending' status awaiting responder review."""
    clean_username = sanitize_input_text(payload.username).lower()
    clean_email = payload.email.strip().lower()
    clean_name = sanitize_input_text(payload.display_name)
    clean_area = sanitize_input_text(payload.service_area)

    if not EMAIL_REGEX.match(clean_email):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid email format provided.",
        )

    # Validate skills against allowed dictionary
    normalized_skills = [
        s.strip().lower() for s in payload.skills if s.strip().lower() in ALLOWED_SKILLS
    ]
    if not normalized_skills:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"At least one valid emergency skill must be selected. Allowed: {', '.join(sorted(ALLOWED_SKILLS))}",
        )

    # Check username uniqueness
    if get_user_by_username(clean_username):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Username '{clean_username}' is already in use. Please select a different username.",
        )

    # Check email uniqueness
    if get_volunteer_by_email(clean_email):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"A volunteer profile with email '{clean_email}' already exists.",
        )

    # Provision user account with 'volunteer' role
    user_record = create_user(
        username=clean_username,
        password=payload.password,
        role="volunteer",
        full_name=clean_name,
    )

    # Create profile with status explicitly set to 'pending'
    volunteer_record = create_volunteer(
        display_name=clean_name,
        email=clean_email,
        phone=sanitize_input_text(payload.phone) if payload.phone else None,
        service_area=clean_area,
        latitude=payload.latitude,
        longitude=payload.longitude,
        skills=normalized_skills,
        certifications=sanitize_input_text(payload.certifications or ""),
        notes=sanitize_input_text(payload.notes or ""),
        user_id=user_record["id"],
        status="pending",
        availability="available",
    )

    # Publish real-time event for responder review queue
    publish_volunteer_registered(volunteer_record)

    return {
        "volunteer_id": volunteer_record["id"],
        "username": clean_username,
        "status": "pending",
        "message": (
            "Volunteer registration submitted successfully. Your profile is currently PENDING "
            "review by authorized emergency commanders before assignment eligibility."
        ),
        "is_simulation": True,
        "disclaimer": "DEMO / SIMULATION ONLY: Registered for simulated emergency exercise training.",
    }


# ---------------------------------------------------------------------------
# Authenticated Volunteer Portal Endpoints
# ---------------------------------------------------------------------------

@router.get("/me")
def get_my_volunteer_profile(current_user: dict[str, Any] = Depends(require_volunteer_or_responder)):
    """Return the profile, availability, and skills of the currently logged-in volunteer."""
    username = current_user.get("sub") or current_user.get("username")
    user_record = get_user_by_username(username)
    if not user_record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User account not found.")

    volunteer = get_volunteer_by_user_id(user_record["id"], mask_contact=False)
    if not volunteer:
        # Check if user is a responder looking for self-profile
        if current_user.get("role") in ("responder", "admin"):
            return {
                "message": "Authenticated as responder commander. No personal volunteer profile attached.",
                "user": current_user,
            }
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Volunteer profile not found for this account.",
        )

    return {"volunteer": volunteer}


@router.patch("/me/availability")
def update_my_availability(
    payload: VolunteerAvailabilityRequest,
    current_user: dict[str, Any] = Depends(require_volunteer_or_responder),
):
    """Allow an authenticated volunteer to toggle their current availability ('available', 'busy', 'offline')."""
    username = current_user.get("sub") or current_user.get("username")
    user_record = get_user_by_username(username)
    if not user_record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User account not found.")

    volunteer = get_volunteer_by_user_id(user_record["id"])
    if not volunteer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Volunteer profile not found.")

    updated = update_volunteer_availability(volunteer["id"], payload.availability)
    publish_volunteer_availability_changed(
        volunteer_id=volunteer["id"],
        availability=payload.availability,
        updated_at=updated["availability_updated_at"] if updated else None,
    )

    return {
        "volunteer_id": volunteer["id"],
        "availability": payload.availability,
        "updated_at": updated["availability_updated_at"] if updated else None,
        "message": f"Availability updated to '{payload.availability}'.",
    }


@router.get("/me/assignments")
def get_my_assignments(current_user: dict[str, Any] = Depends(require_volunteer_or_responder)):
    """List simulated task assignments dispatched to the authenticated volunteer."""
    username = current_user.get("sub") or current_user.get("username")
    user_record = get_user_by_username(username)
    if not user_record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User account not found.")

    volunteer = get_volunteer_by_user_id(user_record["id"])
    if not volunteer:
        return {"assignments": []}

    assignments = get_volunteer_assignments(volunteer_id=volunteer["id"])
    return {"assignments": assignments, "volunteer_id": volunteer["id"]}


@router.patch("/me/assignments/{assignment_id}/status")
def update_my_assignment_status(
    assignment_id: int,
    payload: UpdateAssignmentStatusRequest,
    current_user: dict[str, Any] = Depends(require_volunteer_or_responder),
):
    """Allow an authenticated volunteer to accept, decline, or update progress on their assigned task."""
    username = current_user.get("sub") or current_user.get("username")
    user_record = get_user_by_username(username)
    volunteer = get_volunteer_by_user_id(user_record["id"]) if user_record else None

    assignment = get_assignment_by_id(assignment_id)
    if not assignment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task assignment not found.")

    # Ownership check: volunteer can only modify assignments directed to them
    is_responder = current_user.get("role") in ("responder", "admin")
    if not is_responder and (not volunteer or assignment["volunteer_id"] != volunteer["id"]):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access forbidden: You cannot modify tasks assigned to another volunteer.",
        )

    current_status = assignment["status"]
    new_status = payload.status

    # Validate state transition rules
    valid_transitions = {
        "proposed": {"accepted", "declined", "cancelled"},
        "accepted": {"in_progress", "declined", "cancelled"},
        "in_progress": {"completed", "cancelled"},
        "declined": {"cancelled"},
        "completed": set(),
        "cancelled": set(),
    }

    if new_status not in valid_transitions.get(current_status, set()):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot transition task from '{current_status}' to '{new_status}'.",
        )

    updated = update_assignment_status(
        assignment_id=assignment_id,
        new_status=new_status,
        updated_by=username or "volunteer",
        notes=payload.notes or f"Status changed to {new_status} by volunteer",
    )

    publish_assignment_status_updated(
        assignment_id=assignment_id,
        previous_status=current_status,
        new_status=new_status,
        updated_by=username or "volunteer",
        notes=payload.notes or "",
        assignment=updated,
    )

    return {
        "assignment": updated,
        "message": f"Task status updated to '{new_status}'.",
    }


# ---------------------------------------------------------------------------
# Commander / Responder Management Endpoints
# ---------------------------------------------------------------------------

@router.get("")
def list_all_volunteers(
    status: str | None = Query(default=None, description="Filter by review status (pending, approved, rejected, suspended)"),
    availability: str | None = Query(default=None, description="Filter by availability (available, busy, offline)"),
    skill: str | None = Query(default=None, description="Filter by specific skill name"),
    service_area: str | None = Query(default=None, description="Filter by service area name"),
    current_user: dict[str, Any] = Depends(require_responder_or_admin),
):
    """List volunteer directory with filters for commanders (unmasked contact info)."""
    volunteers = list_volunteers(
        status_filter=status,
        availability_filter=availability,
        skill_filter=skill,
        service_area=service_area,
        mask_contact=False,
    )
    return {"volunteers": volunteers, "count": len(volunteers)}


@router.get("/stats")
def get_roster_stats():
    """Return summary statistics of volunteer roster and task counts."""
    stats = get_volunteer_stats()
    return {"stats": stats}


@router.get("/service-areas")
def get_service_areas():
    """Return approximate service area hubs with counts for public/dashboard map visualization."""
    areas = get_volunteer_service_areas()
    return {"service_areas": areas}


@router.get("/{volunteer_id}")
def get_volunteer_details(
    volunteer_id: int,
    current_user: dict[str, Any] = Depends(require_volunteer_or_responder),
):
    """Retrieve full volunteer details, approval history, and assignment records."""
    volunteer = get_volunteer_by_id(volunteer_id, mask_contact=False)
    if not volunteer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Volunteer not found.")

    # Restrict unmasked access to responders or own account
    is_responder = current_user.get("role") in ("responder", "admin")
    if not is_responder:
        username = current_user.get("sub") or current_user.get("username")
        user_record = get_user_by_username(username)
        if not user_record or volunteer.get("user_id") != user_record["id"]:
            volunteer = get_volunteer_by_id(volunteer_id, mask_contact=True)

    approval_logs = get_volunteer_approval_logs(volunteer_id)
    assignments = get_volunteer_assignments(volunteer_id=volunteer_id)

    return {
        "volunteer": volunteer,
        "approval_logs": approval_logs,
        "assignments": assignments,
    }


@router.patch("/{volunteer_id}/status")
def change_volunteer_status(
    volunteer_id: int,
    payload: VolunteerStatusUpdateRequest,
    current_user: dict[str, Any] = Depends(require_responder_or_admin),
):
    """Commander endpoint: approve, reject, or suspend a volunteer with audit logging."""
    volunteer = get_volunteer_by_id(volunteer_id)
    if not volunteer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Volunteer not found.")

    reviewer = current_user.get("sub") or current_user.get("username") or "commander"
    updated = update_volunteer_status(
        volunteer_id=volunteer_id,
        new_status=payload.status,
        admin_username=reviewer,
        notes=payload.notes or f"Status changed to {payload.status} by commander",
    )

    publish_volunteer_status_changed(
        volunteer_id=volunteer_id,
        status=payload.status,
        reviewer=reviewer,
        notes=payload.notes or "",
        volunteer=updated,
    )

    return {
        "volunteer": updated,
        "message": f"Volunteer status updated to '{payload.status}'.",
    }


# ---------------------------------------------------------------------------
# Task Assignment & Skill Matching Endpoints
# ---------------------------------------------------------------------------

@router.get("/match/{incident_id}")
def match_volunteers(
    incident_id: int,
    current_user: dict[str, Any] = Depends(require_responder_or_admin),
):
    """Calculate ranked volunteer candidates for an emergency incident with explainable skill matching."""
    incident = get_incident_by_id(incident_id)
    if not incident:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")

    recommendations = match_volunteers_for_incident(incident)

    return {
        "incident_id": incident["id"],
        "disaster": incident["disaster"],
        "location": incident["location"],
        "severity": incident["severity"],
        "recommendations": recommendations,
        "count": len(recommendations),
        "is_simulation": True,
        "disclaimer": "DEMO / SIMULATION ONLY: Decision-support suggestions. Human commander confirmation required.",
    }


@router.post("/assignments", status_code=status.HTTP_201_CREATED)
def assign_volunteer_to_incident(
    payload: CreateAssignmentRequest,
    current_user: dict[str, Any] = Depends(require_responder_or_admin),
):
    """Commander endpoint: create a simulated task assignment linking an approved volunteer to an incident."""
    incident = get_incident_by_id(payload.incident_id)
    if not incident:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")

    volunteer = get_volunteer_by_id(payload.volunteer_id)
    if not volunteer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Volunteer not found.")

    if volunteer["status"] != "approved":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot assign task: Volunteer status is '{volunteer['status']}'. Only 'approved' volunteers may receive assignments.",
        )

    commander = current_user.get("sub") or current_user.get("username") or "commander"

    try:
        assignment = create_volunteer_assignment(
            incident_id=payload.incident_id,
            volunteer_id=payload.volunteer_id,
            title=sanitize_input_text(payload.title),
            description=sanitize_input_text(payload.description),
            disaster_type=incident["disaster"],
            assigned_by=commander,
            notes=sanitize_input_text(payload.notes or ""),
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    publish_assignment_created(assignment)

    return {
        "assignment": assignment,
        "message": f"Simulated task assignment proposed to volunteer '{volunteer['display_name']}'.",
    }


@router.get("/assignments/all")
def list_all_assignments(
    incident_id: int | None = None,
    volunteer_id: int | None = None,
    status: str | None = None,
    current_user: dict[str, Any] = Depends(require_responder_or_admin),
):
    """Commander endpoint: inspect all active and past simulated assignments."""
    assignments = get_volunteer_assignments(
        volunteer_id=volunteer_id,
        incident_id=incident_id,
        status_filter=status,
    )
    return {"assignments": assignments, "count": len(assignments)}


@router.patch("/assignments/{assignment_id}/cancel")
def cancel_task_assignment(
    assignment_id: int,
    payload: CancelAssignmentRequest,
    current_user: dict[str, Any] = Depends(require_responder_or_admin),
):
    """Commander endpoint: cancel a simulated task assignment."""
    assignment = get_assignment_by_id(assignment_id)
    if not assignment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assignment not found.")

    commander = current_user.get("sub") or current_user.get("username") or "commander"
    updated = update_assignment_status(
        assignment_id=assignment_id,
        new_status="cancelled",
        updated_by=commander,
        notes=payload.notes or "Cancelled by commander",
    )

    publish_assignment_status_updated(
        assignment_id=assignment_id,
        previous_status=assignment["status"],
        new_status="cancelled",
        updated_by=commander,
        notes=payload.notes or "Assignment cancelled",
        assignment=updated,
    )

    return {
        "assignment": updated,
        "message": "Task assignment has been cancelled.",
    }
