"""CrisisMind 3.0 — Emergency Coordination & Incident Management Service.

Implements human-reviewed emergency workflows:
Incident Report -> AI Analysis -> Recommendation -> Human Review -> Approval/Rejection -> Simulated Assignment -> Audit History.

Enforces zero-autonomous-dispatch safety rules:
- AI recommendations NEVER auto-dispatch.
- All assignments are strictly marked IS_SIMULATION=True.
- Only approved incident reviews can receive simulated assignments.
- Strict state-machine transitions and immutable audit logs.
"""

from datetime import datetime, timezone
import logging
from typing import Any

from database import (
    VALID_REVIEW_STATUSES,
    VALID_SIMULATED_ASSIGNMENT_STATUSES as VALID_ASSIGNMENT_STATUSES,
    get_incident_reviews,
    get_incident_review_by_id,
    get_incident_review_by_incident_id,
    update_incident_review_status,
    add_review_comment as db_add_review_comment,
    get_review_comments,
    create_simulated_assignment as db_create_simulated_assignment,
    get_simulated_assignment_by_id,
    get_simulated_assignments,
    update_simulated_assignment_status,
    log_coordination_activity,
    get_coordination_activity_logs,
    get_coordination_summary_telemetry,
    get_incident_by_id,
    get_all_resources,
    get_db_connection,
)
from services.websocket_manager import publish_coordination_event

logger = logging.getLogger("crisismind.coordination")

# Valid state machine transitions for incident reviews
ALLOWED_REVIEW_TRANSITIONS: dict[str, set[str]] = {
    "Pending Review": {"Under Review", "Approved", "Rejected", "Needs More Information"},
    "Under Review": {"Approved", "Rejected", "Needs More Information", "Pending Review"},
    "Needs More Information": {"Under Review", "Approved", "Rejected", "Pending Review"},
    "Approved": {"Under Review"},  # Allowed only with explicit reopening rationale
    "Rejected": {"Under Review"},  # Allowed only with explicit reopening rationale
}

# Valid state machine transitions for simulated assignments
ALLOWED_ASSIGNMENT_TRANSITIONS: dict[str, set[str]] = {
    "Proposed": {"Approved", "Assigned", "Cancelled"},
    "Approved": {"Assigned", "Cancelled"},
    "Assigned": {"In Progress", "Cancelled"},
    "In Progress": {"Completed", "Cancelled"},
    "Completed": set(),  # Terminal state
    "Cancelled": set(),  # Terminal state
}

ACTIVE_ASSIGNMENT_STATUSES = {"Proposed", "Approved", "Assigned", "In Progress"}


def list_reviews(
    status: str | None = None,
    disaster: str | None = None,
    severity: str | None = None,
    page: int = 1,
    limit: int = 50,
) -> dict[str, Any]:
    """Retrieve filtered, paginated list of emergency incident reviews."""
    return get_incident_reviews(
        status=status,
        disaster=disaster,
        severity=severity,
        page=page,
        limit=limit,
    )


def get_review_detail(review_id: int) -> dict[str, Any] | None:
    """Retrieve complete review bundle: incident data, comments, assignments, and audit history."""
    review = get_incident_review_by_id(review_id)
    if not review:
        return None

    incident_id = review["incident_id"]
    incident = get_incident_by_id(incident_id) or {}
    comments = get_review_comments(review_id)
    assignments = get_simulated_assignments(incident_id=incident_id)
    activity_logs = get_coordination_activity_logs(incident_id=incident_id, limit=50, page=1)

    return {
        "review": review,
        "incident": incident,
        "comments": comments,
        "assignments": assignments,
        "activity_logs": activity_logs.get("items", []),
    }


def update_review_state(
    review_id: int,
    new_status: str,
    reviewer_username: str,
    reviewer_role: str = "responder",
    comments: str = "",
) -> dict[str, Any]:
    """Execute human review state transition with validation and audit logging.

    Raises ValueError if transition is invalid or lacks required rationale.
    """
    review = get_incident_review_by_id(review_id)
    if not review:
        raise ValueError(f"Incident review #{review_id} not found.")

    current_status = review["status"]
    target_status = new_status.strip()

    if target_status not in VALID_REVIEW_STATUSES:
        raise ValueError(
            f"Invalid review status '{target_status}'. Allowed values: {', '.join(sorted(VALID_REVIEW_STATUSES))}"
        )

    if current_status == target_status:
        return review

    # State machine transition check
    allowed_targets = ALLOWED_REVIEW_TRANSITIONS.get(current_status, set())
    if target_status not in allowed_targets:
        raise ValueError(
            f"Illegal state transition from '{current_status}' to '{target_status}'. "
            f"Allowed transitions from '{current_status}': {', '.join(sorted(allowed_targets)) or 'None (Terminal state)'}"
        )

    # Reopening an approved or rejected review requires mandatory explanation
    if current_status in ("Approved", "Rejected") and target_status == "Under Review":
        if not comments or len(comments.strip()) < 5:
            raise ValueError(
                f"Reopening a previously {current_status} incident review requires a written justification of at least 5 characters."
            )

    updated_review = update_incident_review_status(
        review_id=review_id,
        new_status=target_status,
        reviewer_id=reviewer_username,
        reviewer_role=reviewer_role,
        comments=comments.strip(),
    )

    action_label = f"REVIEW_STATUS_{target_status.upper().replace(' ', '_')}"
    log_coordination_activity(
        incident_id=review["incident_id"],
        review_id=review_id,
        assignment_id=None,
        actor=reviewer_username,
        actor_role=reviewer_role,
        action=action_label,
        previous_status=current_status,
        new_status=target_status,
        comment=comments.strip(),
    )

    publish_coordination_event(
        action=action_label,
        incident_id=review["incident_id"],
        review_id=review_id,
        payload={
            "previous_status": current_status,
            "new_status": target_status,
            "reviewer": reviewer_username,
            "role": reviewer_role,
            "comment": comments.strip(),
        },
    )

    return updated_review or review


def add_comment_to_review(
    review_id: int,
    author: str,
    author_role: str,
    comment: str,
) -> dict[str, Any]:
    """Append a human review comment and log activity."""
    clean_comment = comment.strip()
    if not clean_comment or len(clean_comment) < 2:
        raise ValueError("Comment must be at least 2 characters in length.")

    review = get_incident_review_by_id(review_id)
    if not review:
        raise ValueError(f"Incident review #{review_id} not found.")

    comment_record = db_add_review_comment(
        review_id=review_id,
        incident_id=review["incident_id"],
        author=author,
        author_role=author_role,
        comment=clean_comment,
    )

    log_coordination_activity(
        incident_id=review["incident_id"],
        review_id=review_id,
        assignment_id=None,
        actor=author,
        actor_role=author_role,
        action="REVIEW_COMMENT_ADDED",
        previous_status=review["status"],
        new_status=review["status"],
        comment=clean_comment,
    )

    publish_coordination_event(
        action="REVIEW_COMMENT_ADDED",
        incident_id=review["incident_id"],
        review_id=review_id,
        payload={
            "author": author,
            "role": author_role,
            "comment": clean_comment,
        },
    )

    return comment_record


def create_assignment(
    incident_id: int,
    review_id: int,
    resource_id: str | None,
    volunteer_id: int | None,
    category: str,
    assigned_by: str,
    assigned_by_role: str = "responder",
    status: str = "Proposed",
    notes: str = "",
) -> dict[str, Any]:
    """Create a simulated resource or volunteer assignment for an approved incident.

    Strict Safety Rules:
    1. Incident review must be Approved.
    2. At least one of resource_id or volunteer_id must be provided.
    3. Resource must be available and not committed to another active assignment.
    4. Volunteer must be approved and not committed to another active assignment.
    5. No duplicate active assignment of the same resource to this incident.
    """
    review = get_incident_review_by_id(review_id)
    if not review:
        raise ValueError(f"Incident review #{review_id} does not exist.")

    if review["incident_id"] != incident_id:
        raise ValueError(f"Review #{review_id} belongs to incident #{review['incident_id']}, not #{incident_id}.")

    # STRICT RULE 1: Only Approved incident reviews can receive simulated assignments
    if review["status"] != "Approved":
        raise ValueError(
            f"Cannot create assignment: Incident review #{review_id} has status '{review['status']}'. "
            "Simulated assignments require explicit human review approval (status 'Approved')."
        )

    # STRICT RULE 2: Resource or Volunteer must be specified
    clean_resource_id = str(resource_id).strip() if resource_id else None
    if clean_resource_id == "":
        clean_resource_id = None

    if clean_resource_id is None and volunteer_id is None:
        raise ValueError("Must provide either a resource_id or a volunteer_id for assignment.")

    # Validate target status
    target_status = status.strip() if status else "Proposed"
    if target_status not in VALID_ASSIGNMENT_STATUSES:
        raise ValueError(
            f"Invalid assignment status '{target_status}'. Allowed: {', '.join(sorted(VALID_ASSIGNMENT_STATUSES))}"
        )

    # STRICT RULE 3: Resource availability check
    if clean_resource_id is not None:
        all_resources = get_all_resources()
        matching_resource = next((r for r in all_resources if str(r["id"]) == clean_resource_id), None)
        if not matching_resource:
            raise ValueError(f"Resource '{clean_resource_id}' does not exist in inventory.")

        if matching_resource.get("status", "").lower() == "maintenance":
            raise ValueError(f"Resource '{clean_resource_id}' is currently marked for maintenance and unavailable.")

        # Check existing active assignments for this resource across all incidents
        existing_assignments = get_simulated_assignments()
        for assign in existing_assignments:
            if assign.get("resource_id") == clean_resource_id and assign.get("status") in ACTIVE_ASSIGNMENT_STATUSES:
                if assign.get("incident_id") == incident_id:
                    raise ValueError(
                        f"Resource '{clean_resource_id}' is already actively assigned ({assign['status']}) to incident #{incident_id}."
                    )
                raise ValueError(
                    f"Resource '{clean_resource_id}' is currently committed to active assignment #{assign['id']} on incident #{assign['incident_id']}."
                )

    # STRICT RULE 4: Volunteer availability check
    if volunteer_id is not None:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id, display_name, status FROM volunteers WHERE id = ?", (volunteer_id,))
            vol_row = cursor.fetchone()

        if not vol_row:
            raise ValueError(f"Volunteer #{volunteer_id} does not exist in registry.")

        if vol_row["status"].lower() != "approved":
            raise ValueError(
                f"Volunteer #{volunteer_id} ({vol_row['display_name']}) has status '{vol_row['status']}'. "
                "Only vetted volunteers with status 'approved' can receive simulated task assignments."
            )

        # Check existing active assignments for this volunteer
        existing_assignments = get_simulated_assignments()
        for assign in existing_assignments:
            if assign.get("volunteer_id") == volunteer_id and assign.get("status") in ACTIVE_ASSIGNMENT_STATUSES:
                if assign.get("incident_id") == incident_id:
                    raise ValueError(
                        f"Volunteer #{volunteer_id} ({vol_row['display_name']}) is already actively assigned to incident #{incident_id}."
                    )
                raise ValueError(
                    f"Volunteer #{volunteer_id} is currently committed to active assignment #{assign['id']} on incident #{assign['incident_id']}."
                )

    assignment = db_create_simulated_assignment(
        incident_id=incident_id,
        review_id=review_id,
        resource_id=clean_resource_id,
        volunteer_id=volunteer_id,
        category=category.strip() or "General Response",
        status=target_status,
        assigned_by=assigned_by,
        assigned_by_role=assigned_by_role,
        notes=notes.strip(),
    )

    log_coordination_activity(
        incident_id=incident_id,
        review_id=review_id,
        assignment_id=assignment["id"],
        actor=assigned_by,
        actor_role=assigned_by_role,
        action="ASSIGNMENT_CREATED",
        previous_status=None,
        new_status=target_status,
        comment=f"Assigned {clean_resource_id or f'Volunteer #{volunteer_id}'} ({category}). Note: {notes.strip()}",
    )

    publish_coordination_event(
        action="ASSIGNMENT_CREATED",
        incident_id=incident_id,
        review_id=review_id,
        assignment_id=assignment["id"],
        payload=assignment,
    )

    return assignment


def update_assignment_state(
    assignment_id: int,
    new_status: str,
    actor_username: str,
    actor_role: str = "responder",
    notes: str = "",
) -> dict[str, Any]:
    """Transition assignment status with state machine enforcement."""
    assignment = get_simulated_assignment_by_id(assignment_id)
    if not assignment:
        raise ValueError(f"Simulated assignment #{assignment_id} not found.")

    current_status = assignment["status"]
    target_status = new_status.strip()

    if target_status not in VALID_ASSIGNMENT_STATUSES:
        raise ValueError(
            f"Invalid assignment status '{target_status}'. Allowed: {', '.join(sorted(VALID_ASSIGNMENT_STATUSES))}"
        )

    if current_status == target_status:
        return assignment

    allowed_targets = ALLOWED_ASSIGNMENT_TRANSITIONS.get(current_status, set())
    if target_status not in allowed_targets:
        raise ValueError(
            f"Illegal state transition from '{current_status}' to '{target_status}'. "
            f"Allowed transitions: {', '.join(sorted(allowed_targets)) or 'None (Terminal state)'}"
        )

    updated = update_simulated_assignment_status(
        assignment_id=assignment_id,
        new_status=target_status,
        notes=notes.strip() if notes else assignment["notes"],
    )

    log_coordination_activity(
        incident_id=assignment["incident_id"],
        review_id=assignment["review_id"],
        assignment_id=assignment_id,
        actor=actor_username,
        actor_role=actor_role,
        action=f"ASSIGNMENT_STATUS_{target_status.upper().replace(' ', '_')}",
        previous_status=current_status,
        new_status=target_status,
        comment=notes.strip(),
    )

    publish_coordination_event(
        action="ASSIGNMENT_STATUS_CHANGED",
        incident_id=assignment["incident_id"],
        review_id=assignment["review_id"],
        assignment_id=assignment_id,
        payload={
            "previous_status": current_status,
            "new_status": target_status,
            "notes": notes.strip(),
            "actor": actor_username,
        },
    )

    return updated or assignment


def list_assignments(
    incident_id: int | None = None,
    status: str | None = None,
) -> list[dict[str, Any]]:
    """Retrieve simulated assignments list."""
    return get_simulated_assignments(incident_id=incident_id, status=status)


def get_activity_feed(
    incident_id: int | None = None,
    limit: int = 50,
    page: int = 1,
) -> dict[str, Any]:
    """Retrieve coordination activity audit feed."""
    return get_coordination_activity_logs(incident_id=incident_id, limit=limit, page=page)


def get_telemetry() -> dict[str, Any]:
    """Retrieve coordination summary telemetry."""
    return get_coordination_summary_telemetry()
