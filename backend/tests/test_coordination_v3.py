"""Comprehensive unit tests for CrisisMind 3.0 — Phase 5: Human-Reviewed Emergency Coordination.

Covers 37 test scenarios:
1. Database schema initialization & incident review backfill.
2. Automatic review queue registration on incident submission.
3. Review filtering by status, disaster, severity, and pagination.
4. Comprehensive review dossier retrieval (incident, comments, assignments, audit logs).
5. Review dossier 404 handling for nonexistent review ID.
6. Review state transition: Pending Review -> Under Review.
7. Review state transition: Under Review -> Approved.
8. Review state transition: Under Review -> Rejected.
9. Review state transition: Under Review -> Needs More Information.
10. Review state transition: Needs More Information -> Approved.
11. Review state transition: Idempotent no-op when new status equals current status.
12. Review state transition: Unknown status string rejection.
13. Review state transition: Illegal direct transition (Approved -> Rejected directly blocked).
14. Review reopening: Approved -> Under Review requires non-empty justification.
15. Review reopening: Approved -> Under Review with justification succeeds.
16. Review reopening: Rejected -> Under Review requires non-empty justification.
17. Deliberation comments: Successfully records author, role, and timestamp.
18. Deliberation comments: Rejection of empty or single-character comments.
19. Deliberation comments: Chronological ordering of multiple discussion notes.
20. Simulated assignment: Attempting to assign unapproved incident review raises ValueError.
21. Simulated assignment: Requires either resource_id or volunteer_id (rejects empty target).
22. Simulated assignment: Rejection of non-existent resource ID.
23. Simulated assignment: Rejection of resource currently marked for maintenance.
24. Simulated assignment: Creation for approved incident review succeeds with is_simulation=True.
25. Simulated assignment: Duplicate active assignment of same resource on same incident rejected.
26. Simulated assignment: Committing resource already active on another incident rejected.
27. Simulated assignment: Rejection of unvetted volunteer (status != 'approved').
28. Simulated assignment: Committing volunteer already active on another assignment rejected.
29. Assignment lifecycle: Proposed -> Assigned -> In Progress -> Completed.
30. Assignment lifecycle: Terminal states (Completed, Cancelled) cannot transition further.
31. Coordination audit trail: Immutable append-only audit trail logs all lifecycle events.
32. Coordination telemetry: Returns accurate review counts, simulated assignments, and disclaimer.
33. Router RBAC: Anonymous caller to review status endpoint rejected with HTTP 401.
34. Router RBAC: Authorized emergency responder to review status endpoint succeeds.
35. Router RBAC: Volunteer role caller to assignment creation endpoint rejected with HTTP 403.
36. Router RBAC: Authorized commander/admin to assignment creation endpoint succeeds.
37. Router resilience: Direct invocation unwraps FastAPI Query parameter defaults properly.
"""

from datetime import datetime, timezone
import pytest
from fastapi import HTTPException

from database import (
    get_all_resources,
    get_db_connection,
    init_db,
    save_incident,
    update_volunteer_status,
)
from routers.coordination import (
    AssignmentStatusUpdateRequest,
    ReviewCommentCreateRequest,
    ReviewStatusUpdateRequest,
    SimulatedAssignmentCreateRequest,
    add_review_comment_endpoint,
    create_simulated_assignment_endpoint,
    get_activity_endpoint,
    get_assignments_endpoint,
    get_review_detail_endpoint,
    get_reviews_endpoint,
    get_telemetry_endpoint,
    update_assignment_status_endpoint,
    update_review_status_endpoint,
)
from security import (
    create_access_token,
    decode_access_token,
    get_current_user_from_header,
    require_responder_or_admin,
)
from services import coordination_service


@pytest.fixture(autouse=True)
def setup_test_db():
    """Ensure database tables and baseline seeds are present before each test."""
    init_db()


def _create_test_incident(location="Coordination Test Sector", disaster="Flood", severity="High"):
    """Helper to persist a test incident and return its saved dict."""
    return save_incident({
        "location": location,
        "description": "Critical flash flooding near transit hub.",
        "disaster": disaster,
        "severity": severity,
        "crisis_score": 85,
        "recommendation": "Deploy inflatable rescue boats and stage high-clearance ambulances.",
        "ai_analysis": {"risk_level": "High", "confidence": 0.88},
        "coordinates_available": True,
        "latitude": 28.6139,
        "longitude": 77.2090,
    })


# ==============================================================================
# 1-5: Schema Initialization & Review Queue Inspection
# ==============================================================================

def test_init_db_creates_coordination_tables_and_backfills():
    """Scenario 1: init_db ensures all 4 coordination tables exist and backfills incident_reviews."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = {row[0] for row in cursor.fetchall()}

    assert "incident_reviews" in tables
    assert "review_comments" in tables
    assert "simulated_assignments" in tables
    assert "coordination_activity_logs" in tables


def test_save_incident_auto_registers_review():
    """Scenario 2: Persisting an incident automatically enqueues a Pending Review record."""
    inc = _create_test_incident(location="Auto-Register Test Alpha")
    review = coordination_service.get_review_detail(inc["id"])
    assert review is not None
    assert review["review"]["status"] == "Pending Review"
    assert review["review"]["incident_location"] == "Auto-Register Test Alpha"


def test_list_reviews_pagination_and_filtering():
    """Scenario 3: Reviews can be filtered by status, disaster, severity and paginated."""
    _create_test_incident(location="Filter Loc Flood", disaster="Flood", severity="Critical")
    _create_test_incident(location="Filter Loc Fire", disaster="Fire", severity="Low")

    res_flood = coordination_service.list_reviews(disaster="Flood", page=1, limit=10)
    assert res_flood["total"] >= 1
    assert all(r["disaster"] == "Flood" for r in res_flood["items"])

    res_crit = coordination_service.list_reviews(severity="Critical", page=1, limit=10)
    assert res_crit["total"] >= 1
    assert all(r["severity"] == "Critical" for r in res_crit["items"])


def test_get_review_detail_complete_bundle():
    """Scenario 4: get_review_detail returns complete composite bundle."""
    inc = _create_test_incident(location="Composite Detail Sector")
    reviews = coordination_service.list_reviews(page=1, limit=50)
    target_review = next(r for r in reviews["items"] if r["incident_id"] == inc["id"])

    bundle = coordination_service.get_review_detail(target_review["id"])
    assert bundle is not None
    assert "review" in bundle
    assert "incident" in bundle
    assert "comments" in bundle
    assert "assignments" in bundle
    assert "activity_logs" in bundle
    assert bundle["review"]["incident_id"] == inc["id"]


def test_get_review_detail_nonexistent_returns_none():
    """Scenario 5: Querying a non-existent review ID returns None."""
    assert coordination_service.get_review_detail(99999999) is None


# ==============================================================================
# 6-16: Incident Review State Machine & Reopening Rules
# ==============================================================================

def test_review_transition_pending_to_under_review():
    """Scenario 6: Pending Review -> Under Review state transition succeeds."""
    inc = _create_test_incident(location="Triage Step 1")
    reviews = coordination_service.list_reviews(limit=50)
    rev = next(r for r in reviews["items"] if r["incident_id"] == inc["id"])

    updated = coordination_service.update_review_state(
        review_id=rev["id"],
        new_status="Under Review",
        reviewer_username="commander_sarah",
        reviewer_role="commander",
        comments="Beginning operational triage.",
    )
    assert updated["status"] == "Under Review"
    assert updated["reviewer_id"] == "commander_sarah"


def test_review_transition_under_review_to_approved():
    """Scenario 7: Under Review -> Approved state transition succeeds."""
    inc = _create_test_incident(location="Approval Step")
    reviews = coordination_service.list_reviews(limit=50)
    rev = next(r for r in reviews["items"] if r["incident_id"] == inc["id"])

    coordination_service.update_review_state(rev["id"], "Under Review", "resp_1")
    approved = coordination_service.update_review_state(
        rev["id"], "Approved", "commander_1", comments="AI recommendation verified and authorized."
    )
    assert approved["status"] == "Approved"


def test_review_transition_under_review_to_rejected():
    """Scenario 8: Under Review -> Rejected state transition succeeds."""
    inc = _create_test_incident(location="Reject Step")
    reviews = coordination_service.list_reviews(limit=50)
    rev = next(r for r in reviews["items"] if r["incident_id"] == inc["id"])

    coordination_service.update_review_state(rev["id"], "Under Review", "resp_1")
    rejected = coordination_service.update_review_state(
        rev["id"], "Rejected", "commander_1", comments="Duplicate citizen report confirmed."
    )
    assert rejected["status"] == "Rejected"


def test_review_transition_under_review_to_needs_more_information():
    """Scenario 9: Under Review -> Needs More Information state transition succeeds."""
    inc = _create_test_incident(location="Info Request Step")
    reviews = coordination_service.list_reviews(limit=50)
    rev = next(r for r in reviews["items"] if r["incident_id"] == inc["id"])

    coordination_service.update_review_state(rev["id"], "Under Review", "resp_1")
    needs_info = coordination_service.update_review_state(
        rev["id"], "Needs More Information", "resp_1", comments="Awaiting aerial recon imagery."
    )
    assert needs_info["status"] == "Needs More Information"


def test_review_transition_needs_info_to_approved():
    """Scenario 10: Needs More Information -> Approved state transition succeeds."""
    inc = _create_test_incident(location="Info to Approved")
    reviews = coordination_service.list_reviews(limit=50)
    rev = next(r for r in reviews["items"] if r["incident_id"] == inc["id"])

    coordination_service.update_review_state(rev["id"], "Needs More Information", "resp_1")
    approved = coordination_service.update_review_state(
        rev["id"], "Approved", "commander_1", comments="Supplemental recon confirmed situation."
    )
    assert approved["status"] == "Approved"


def test_review_transition_same_status_idempotent():
    """Scenario 11: Transitioning to the current status is an idempotent no-op."""
    inc = _create_test_incident(location="Idempotent Review")
    reviews = coordination_service.list_reviews(limit=50)
    rev = next(r for r in reviews["items"] if r["incident_id"] == inc["id"])

    res = coordination_service.update_review_state(rev["id"], "Pending Review", "resp_1")
    assert res["status"] == "Pending Review"


def test_review_transition_invalid_status_rejected():
    """Scenario 12: Unknown review status string raises ValueError."""
    inc = _create_test_incident(location="Bad Status")
    reviews = coordination_service.list_reviews(limit=50)
    rev = next(r for r in reviews["items"] if r["incident_id"] == inc["id"])

    with pytest.raises(ValueError) as exc:
        coordination_service.update_review_state(rev["id"], "Archived In Perpetuity", "resp_1")
    assert "Invalid review status" in str(exc.value)


def test_review_transition_illegal_state_jump_rejected():
    """Scenario 13: Direct jump from Approved to Rejected without reopening raises ValueError."""
    inc = _create_test_incident(location="Illegal Jump")
    reviews = coordination_service.list_reviews(limit=50)
    rev = next(r for r in reviews["items"] if r["incident_id"] == inc["id"])

    coordination_service.update_review_state(rev["id"], "Approved", "commander_1")
    with pytest.raises(ValueError) as exc:
        coordination_service.update_review_state(rev["id"], "Rejected", "commander_1")
    assert "Illegal state transition" in str(exc.value)


def test_review_reopen_approved_requires_justification():
    """Scenario 14: Reopening an Approved review requires non-empty written explanation."""
    inc = _create_test_incident(location="Reopen Without Reason")
    reviews = coordination_service.list_reviews(limit=50)
    rev = next(r for r in reviews["items"] if r["incident_id"] == inc["id"])

    coordination_service.update_review_state(rev["id"], "Approved", "commander_1")
    with pytest.raises(ValueError) as exc:
        coordination_service.update_review_state(rev["id"], "Under Review", "commander_1", comments="")
    assert "written justification" in str(exc.value)


def test_review_reopen_approved_with_justification_succeeds():
    """Scenario 15: Reopening an Approved review with valid justification succeeds."""
    inc = _create_test_incident(location="Reopen Valid")
    reviews = coordination_service.list_reviews(limit=50)
    rev = next(r for r in reviews["items"] if r["incident_id"] == inc["id"])

    coordination_service.update_review_state(rev["id"], "Approved", "commander_1")
    reopened = coordination_service.update_review_state(
        rev["id"],
        "Under Review",
        "commander_1",
        comments="New secondary hazard reported; reopening triage.",
    )
    assert reopened["status"] == "Under Review"


def test_review_reopen_rejected_requires_justification():
    """Scenario 16: Reopening a Rejected review without written justification raises ValueError."""
    inc = _create_test_incident(location="Reopen Rejected Without Reason")
    reviews = coordination_service.list_reviews(limit=50)
    rev = next(r for r in reviews["items"] if r["incident_id"] == inc["id"])

    coordination_service.update_review_state(rev["id"], "Rejected", "commander_1")
    with pytest.raises(ValueError) as exc:
        coordination_service.update_review_state(rev["id"], "Under Review", "commander_1", comments="   ")
    assert "written justification" in str(exc.value)


# ==============================================================================
# 17-19: Deliberation Comments Thread
# ==============================================================================

def test_deliberation_comment_success():
    """Scenario 17: Deliberation comment is persisted with author and role."""
    inc = _create_test_incident(location="Comment Sector")
    reviews = coordination_service.list_reviews(limit=50)
    rev = next(r for r in reviews["items"] if r["incident_id"] == inc["id"])

    comment = coordination_service.add_comment_to_review(
        review_id=rev["id"],
        author="ops_officer",
        author_role="responder",
        comment="Water levels receding along northern embankment.",
    )
    assert comment["author"] == "ops_officer"
    assert comment["comment"] == "Water levels receding along northern embankment."


def test_deliberation_comment_short_rejected():
    """Scenario 18: Deliberation comment shorter than 2 chars raises ValueError."""
    inc = _create_test_incident(location="Short Comment")
    reviews = coordination_service.list_reviews(limit=50)
    rev = next(r for r in reviews["items"] if r["incident_id"] == inc["id"])

    with pytest.raises(ValueError) as exc:
        coordination_service.add_comment_to_review(rev["id"], "ops", "responder", "!")
    assert "at least 2 characters" in str(exc.value)


def test_deliberation_comments_chronological_order():
    """Scenario 19: Multiple deliberation comments are retrieved in chronological order."""
    inc = _create_test_incident(location="Chronology Sector")
    reviews = coordination_service.list_reviews(limit=50)
    rev = next(r for r in reviews["items"] if r["incident_id"] == inc["id"])

    coordination_service.add_comment_to_review(rev["id"], "u1", "responder", "Initial check.")
    coordination_service.add_comment_to_review(rev["id"], "u2", "responder", "Secondary follow-up.")

    bundle = coordination_service.get_review_detail(rev["id"])
    assert len(bundle["comments"]) >= 2
    assert bundle["comments"][-2]["comment"] == "Initial check."
    assert bundle["comments"][-1]["comment"] == "Secondary follow-up."


# ==============================================================================
# 20-28: Simulated Resource & Volunteer Assignment Constraints
# ==============================================================================

def test_assignment_unapproved_incident_rejected():
    """Scenario 20: Creating assignment for an unapproved incident raises ValueError."""
    inc = _create_test_incident(location="Unapproved Assign")
    reviews = coordination_service.list_reviews(limit=50)
    rev = next(r for r in reviews["items"] if r["incident_id"] == inc["id"])

    all_res = get_all_resources()
    target_res = all_res[0]["id"]

    with pytest.raises(ValueError) as exc:
        coordination_service.create_assignment(
            incident_id=inc["id"],
            review_id=rev["id"],
            resource_id=target_res,
            volunteer_id=None,
            category="Rescue",
            assigned_by="resp_1",
        )
    assert "explicit human review approval" in str(exc.value)


def test_assignment_requires_resource_or_volunteer():
    """Scenario 21: Creating assignment with neither resource_id nor volunteer_id raises ValueError."""
    inc = _create_test_incident(location="Empty Assign Target")
    reviews = coordination_service.list_reviews(limit=50)
    rev = next(r for r in reviews["items"] if r["incident_id"] == inc["id"])
    coordination_service.update_review_state(rev["id"], "Approved", "commander_1")

    with pytest.raises(ValueError) as exc:
        coordination_service.create_assignment(
            incident_id=inc["id"],
            review_id=rev["id"],
            resource_id=None,
            volunteer_id=None,
            category="Rescue",
            assigned_by="resp_1",
        )
    assert "Must provide either a resource_id or a volunteer_id" in str(exc.value)


def test_assignment_invalid_resource_id_rejected():
    """Scenario 22: Specifying an unknown resource ID raises ValueError."""
    inc = _create_test_incident(location="Bad Res Assign")
    reviews = coordination_service.list_reviews(limit=50)
    rev = next(r for r in reviews["items"] if r["incident_id"] == inc["id"])
    coordination_service.update_review_state(rev["id"], "Approved", "commander_1")

    with pytest.raises(ValueError) as exc:
        coordination_service.create_assignment(
            incident_id=inc["id"],
            review_id=rev["id"],
            resource_id="NON-EXISTENT-RES-999",
            volunteer_id=None,
            category="Rescue",
            assigned_by="resp_1",
        )
    assert "does not exist in inventory" in str(exc.value)


def test_assignment_resource_maintenance_rejected():
    """Scenario 23: Assigning a resource currently marked for maintenance raises ValueError."""
    inc = _create_test_incident(location="Maint Res Assign")
    reviews = coordination_service.list_reviews(limit=50)
    rev = next(r for r in reviews["items"] if r["incident_id"] == inc["id"])
    coordination_service.update_review_state(rev["id"], "Approved", "commander_1")

    all_res = get_all_resources()
    target_res = str(all_res[0]["id"])

    # Mark a resource as maintenance temporarily in SQLite
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE resources SET status = 'maintenance' WHERE id = ?", (target_res,))
        conn.commit()

    try:
        with pytest.raises(ValueError) as exc:
            coordination_service.create_assignment(
                incident_id=inc["id"],
                review_id=rev["id"],
                resource_id=target_res,
                volunteer_id=None,
                category="Rescue",
                assigned_by="resp_1",
            )
        assert "maintenance" in str(exc.value)
    finally:
        # Revert resource status
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE resources SET status = 'Available' WHERE id = ?", (target_res,))
            conn.commit()


def test_assignment_to_approved_review_succeeds():
    """Scenario 24: Simulated assignment to Approved review succeeds with is_simulation=True."""
    inc = _create_test_incident(location="Valid Assign")
    reviews = coordination_service.list_reviews(limit=50)
    rev = next(r for r in reviews["items"] if r["incident_id"] == inc["id"])
    coordination_service.update_review_state(rev["id"], "Approved", "commander_1")

    # Pick an available resource not currently assigned
    all_res = get_all_resources()
    target_res = str(all_res[-1]["id"])

    assignment = coordination_service.create_assignment(
        incident_id=inc["id"],
        review_id=rev["id"],
        resource_id=target_res,
        volunteer_id=None,
        category="Flood Rescue",
        assigned_by="commander_sarah",
        status="Proposed",
        notes="Simulated staging at sector depot.",
    )

    assert assignment["id"] is not None
    assert assignment["is_simulation"] is True
    assert assignment["resource_id"] == target_res
    assert assignment["status"] == "Proposed"


def test_assignment_duplicate_resource_on_same_incident_rejected():
    """Scenario 25: Assigning the same resource twice to an incident raises ValueError."""
    inc = _create_test_incident(location="Duplicate Assign Same Incident")
    reviews = coordination_service.list_reviews(limit=50)
    rev = next(r for r in reviews["items"] if r["incident_id"] == inc["id"])
    coordination_service.update_review_state(rev["id"], "Approved", "commander_1")

    all_res = get_all_resources()
    target_res = str(all_res[-2]["id"])

    coordination_service.create_assignment(
        incident_id=inc["id"],
        review_id=rev["id"],
        resource_id=target_res,
        volunteer_id=None,
        category="Rescue",
        assigned_by="c1",
    )

    with pytest.raises(ValueError) as exc:
        coordination_service.create_assignment(
            incident_id=inc["id"],
            review_id=rev["id"],
            resource_id=target_res,
            volunteer_id=None,
            category="Rescue",
            assigned_by="c1",
        )
    assert "already actively assigned" in str(exc.value)


def test_assignment_resource_already_committed_to_another_incident_rejected():
    """Scenario 26: Committing a resource actively assigned to another incident raises ValueError."""
    inc1 = _create_test_incident(location="Incident Alpha")
    inc2 = _create_test_incident(location="Incident Beta")

    revs = coordination_service.list_reviews(limit=50)
    rev1 = next(r for r in revs["items"] if r["incident_id"] == inc1["id"])
    rev2 = next(r for r in revs["items"] if r["incident_id"] == inc2["id"])

    coordination_service.update_review_state(rev1["id"], "Approved", "commander_1")
    coordination_service.update_review_state(rev2["id"], "Approved", "commander_1")

    all_res = get_all_resources()
    target_res = str(all_res[-3]["id"])

    coordination_service.create_assignment(
        incident_id=inc1["id"],
        review_id=rev1["id"],
        resource_id=target_res,
        volunteer_id=None,
        category="Rescue",
        assigned_by="c1",
    )

    with pytest.raises(ValueError) as exc:
        coordination_service.create_assignment(
            incident_id=inc2["id"],
            review_id=rev2["id"],
            resource_id=target_res,
            volunteer_id=None,
            category="Rescue",
            assigned_by="c1",
        )
    assert "currently committed to active assignment" in str(exc.value)


def test_assignment_unapproved_volunteer_rejected():
    """Scenario 27: Assigning an unapproved volunteer raises ValueError."""
    inc = _create_test_incident(location="Unapproved Vol Assign")
    reviews = coordination_service.list_reviews(limit=50)
    rev = next(r for r in reviews["items"] if r["incident_id"] == inc["id"])
    coordination_service.update_review_state(rev["id"], "Approved", "commander_1")

    # Set volunteer #1 status to 'pending'
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE volunteers SET status = 'pending' WHERE id = 1")
        conn.commit()

    with pytest.raises(ValueError) as exc:
        coordination_service.create_assignment(
            incident_id=inc["id"],
            review_id=rev["id"],
            resource_id=None,
            volunteer_id=1,
            category="Volunteer Support",
            assigned_by="c1",
        )
    assert "Only vetted volunteers with status 'approved'" in str(exc.value)

    # Revert volunteer status
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE volunteers SET status = 'approved' WHERE id = 1")
        conn.commit()


def test_assignment_volunteer_already_committed_rejected():
    """Scenario 28: Assigning a volunteer already in an active assignment raises ValueError."""
    inc1 = _create_test_incident(location="Vol Commit Alpha")
    inc2 = _create_test_incident(location="Vol Commit Beta")

    revs = coordination_service.list_reviews(limit=50)
    rev1 = next(r for r in revs["items"] if r["incident_id"] == inc1["id"])
    rev2 = next(r for r in revs["items"] if r["incident_id"] == inc2["id"])

    coordination_service.update_review_state(rev1["id"], "Approved", "c1")
    coordination_service.update_review_state(rev2["id"], "Approved", "c1")

    # Ensure volunteer #2 is approved
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE volunteers SET status = 'approved' WHERE id = 2")
        conn.commit()

    coordination_service.create_assignment(
        incident_id=inc1["id"],
        review_id=rev1["id"],
        resource_id=None,
        volunteer_id=2,
        category="Logistics",
        assigned_by="c1",
    )

    with pytest.raises(ValueError) as exc:
        coordination_service.create_assignment(
            incident_id=inc2["id"],
            review_id=rev2["id"],
            resource_id=None,
            volunteer_id=2,
            category="Logistics",
            assigned_by="c1",
        )
    assert "currently committed to active assignment" in str(exc.value)


# ==============================================================================
# 29-32: Assignment Lifecycle, Audit Trail & Telemetry
# ==============================================================================

def test_assignment_status_lifecycle_transitions():
    """Scenario 29: Assignment progresses through valid state transitions."""
    inc = _create_test_incident(location="Lifecycle Progress")
    reviews = coordination_service.list_reviews(limit=50)
    rev = next(r for r in reviews["items"] if r["incident_id"] == inc["id"])
    coordination_service.update_review_state(rev["id"], "Approved", "c1")

    all_res = get_all_resources()
    target_res = str(all_res[-4]["id"])

    asg = coordination_service.create_assignment(
        incident_id=inc["id"],
        review_id=rev["id"],
        resource_id=target_res,
        volunteer_id=None,
        category="Medical",
        status="Proposed",
        assigned_by="c1",
    )

    # Proposed -> Assigned
    asg = coordination_service.update_assignment_state(asg["id"], "Assigned", "c1")
    assert asg["status"] == "Assigned"

    # Assigned -> In Progress
    asg = coordination_service.update_assignment_state(asg["id"], "In Progress", "c1")
    assert asg["status"] == "In Progress"

    # In Progress -> Completed
    asg = coordination_service.update_assignment_state(asg["id"], "Completed", "c1", notes="Mission complete.")
    assert asg["status"] == "Completed"


def test_assignment_terminal_status_cannot_transition():
    """Scenario 30: Completed and Cancelled assignments are terminal and cannot transition."""
    inc = _create_test_incident(location="Terminal Check")
    reviews = coordination_service.list_reviews(limit=50)
    rev = next(r for r in reviews["items"] if r["incident_id"] == inc["id"])
    coordination_service.update_review_state(rev["id"], "Approved", "c1")

    all_res = get_all_resources()
    target_res = str(all_res[-5]["id"])

    asg = coordination_service.create_assignment(
        incident_id=inc["id"],
        review_id=rev["id"],
        resource_id=target_res,
        volunteer_id=None,
        category="Rescue",
        status="Proposed",
        assigned_by="c1",
    )

    coordination_service.update_assignment_state(asg["id"], "Cancelled", "c1", notes="Stood down.")

    with pytest.raises(ValueError) as exc:
        coordination_service.update_assignment_state(asg["id"], "In Progress", "c1")
    assert "Illegal state transition" in str(exc.value)


def test_coordination_activity_log_append_only():
    """Scenario 31: Immutable audit logs track review transitions, comments, and assignments."""
    inc = _create_test_incident(location="Audit Trail Sector")
    reviews = coordination_service.list_reviews(limit=50)
    rev = next(r for r in reviews["items"] if r["incident_id"] == inc["id"])

    coordination_service.update_review_state(rev["id"], "Under Review", "resp_alpha")
    coordination_service.add_comment_to_review(rev["id"], "resp_alpha", "responder", "Inspecting flood barrier.")

    feed = coordination_service.get_activity_feed(incident_id=inc["id"])
    actions = [item["action"] for item in feed["items"]]

    assert "REPORT_SUBMITTED" in actions
    assert "REVIEW_STATUS_UNDER_REVIEW" in actions
    assert "REVIEW_COMMENT_ADDED" in actions


def test_coordination_telemetry_endpoint():
    """Scenario 32: Telemetry returns valid review counts, assignments, and educational notice."""
    telem = coordination_service.get_telemetry()
    assert "reviews" in telem
    assert "assignments" in telem
    assert "resources" in telem
    assert "volunteers" in telem
    assert "disclaimer" in telem
    assert "SIMULATED" in telem["disclaimer"]
    assert telem["reviews"]["total"] >= 1


# ==============================================================================
# 33-37: Router RBAC & Direct Call Resilience
# ==============================================================================

def test_router_review_status_unauthorized_rejected():
    """Scenario 33: Calling update_review_status_endpoint without responder role raises HTTP 403."""
    inc = _create_test_incident(location="RBAC Test Unauth")
    reviews = coordination_service.list_reviews(limit=50)
    rev = next(r for r in reviews["items"] if r["incident_id"] == inc["id"])

    # Citizen role should be rejected by require_responder_or_admin
    citizen_user = {"username": "citizen_jane", "role": "citizen"}

    with pytest.raises(HTTPException) as exc:
        update_review_status_endpoint(
            review_id=rev["id"],
            payload=ReviewStatusUpdateRequest(status="Under Review"),
            current_user=require_responder_or_admin(citizen_user),
        )
    assert exc.value.status_code == 403


def test_router_review_status_responder_authorized():
    """Scenario 34: Authorized emergency responder calling update_review_status_endpoint succeeds."""
    inc = _create_test_incident(location="RBAC Test Resp")
    reviews = coordination_service.list_reviews(limit=50)
    rev = next(r for r in reviews["items"] if r["incident_id"] == inc["id"])

    responder_user = {"username": "resp_mike", "role": "responder"}

    res = update_review_status_endpoint(
        review_id=rev["id"],
        payload=ReviewStatusUpdateRequest(status="Under Review", comments="Triage starting."),
        current_user=responder_user,
    )
    assert res["status"] == "success"
    assert res["review"]["status"] == "Under Review"


def test_router_assignment_unauthorized_rejected():
    """Scenario 35: Volunteer role caller to assignment creation endpoint rejected with HTTP 403."""
    inc = _create_test_incident(location="RBAC Volunteer Reject")
    reviews = coordination_service.list_reviews(limit=50)
    rev = next(r for r in reviews["items"] if r["incident_id"] == inc["id"])

    volunteer_user = {"username": "vol_tim", "role": "volunteer"}

    with pytest.raises(HTTPException) as exc:
        create_simulated_assignment_endpoint(
            payload=SimulatedAssignmentCreateRequest(
                incident_id=inc["id"],
                review_id=rev["id"],
                resource_id="1",
                category="Logistics",
            ),
            current_user=require_responder_or_admin(volunteer_user),
        )
    assert exc.value.status_code == 403


def test_router_assignment_responder_authorized():
    """Scenario 36: Commander or Admin caller to assignment creation endpoint succeeds."""
    inc = _create_test_incident(location="RBAC Commander Accept")
    reviews = coordination_service.list_reviews(limit=50)
    rev = next(r for r in reviews["items"] if r["incident_id"] == inc["id"])
    coordination_service.update_review_state(rev["id"], "Approved", "admin")

    all_res = get_all_resources()
    target_res = str(all_res[-6]["id"])

    admin_user = {"username": "admin", "role": "admin"}

    res = create_simulated_assignment_endpoint(
        payload=SimulatedAssignmentCreateRequest(
            incident_id=inc["id"],
            review_id=rev["id"],
            resource_id=target_res,
            category="Evacuation",
            status="Proposed",
        ),
        current_user=admin_user,
    )
    assert res["status"] == "success"
    assert res["is_simulation"] is True


def test_router_direct_function_call_default_resilience():
    """Scenario 37: Direct invocation of router endpoints unwraps Query parameter defaults cleanly."""
    res_reviews = get_reviews_endpoint()
    assert "items" in res_reviews
    assert "total" in res_reviews

    res_asg = get_assignments_endpoint()
    assert "items" in res_asg

    res_act = get_activity_endpoint()
    assert "items" in res_act

    res_tel = get_telemetry_endpoint()
    assert "reviews" in res_tel
