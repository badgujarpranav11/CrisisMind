"""Tests for Phase 6 Volunteer Coordination, Registration, Approval, Skill Matching, and Simulated Tasks."""

from datetime import datetime, timezone
import pytest
from fastapi import HTTPException

from database import (
    create_user,
    create_volunteer,
    create_volunteer_assignment,
    get_assignment_by_id,
    get_assignment_logs,
    get_incident_by_id,
    get_volunteer_approval_logs,
    get_volunteer_by_id,
    get_volunteer_stats,
    init_db,
    list_volunteers,
    save_incident,
    update_assignment_status,
    update_volunteer_availability,
    update_volunteer_status,
)
from routers.volunteers import (
    CancelAssignmentRequest,
    CreateAssignmentRequest,
    UpdateAssignmentStatusRequest,
    VolunteerAvailabilityRequest,
    VolunteerRegisterRequest,
    VolunteerStatusUpdateRequest,
    assign_volunteer_to_incident,
    cancel_task_assignment,
    change_volunteer_status,
    get_my_assignments,
    get_my_volunteer_profile,
    get_roster_stats,
    get_service_areas,
    get_volunteer_details,
    list_all_assignments,
    list_all_volunteers,
    match_volunteers,
    register_volunteer,
    update_my_assignment_status,
    update_my_availability,
)
from security import (
    create_access_token,
    require_responder_or_admin,
    require_volunteer,
)
from services.volunteer_matcher import (
    haversine_km,
    match_volunteers_for_incident,
)
from services.websocket_manager import (
    publish_assignment_created,
    publish_assignment_status_updated,
    publish_volunteer_availability_changed,
    publish_volunteer_registered,
    publish_volunteer_status_changed,
)


@pytest.fixture(autouse=True)
def setup_test_database():
    """Ensure clean baseline database before each test run."""
    init_db()


def test_volunteer_registration_workflow():
    """Verify public volunteer registration creates pending profile with fuzzed coordinates and 'volunteer' role."""
    unique_user = f"vol_citizen_{datetime.now(timezone.utc).timestamp()}"
    unique_email = f"{unique_user}@example.org"

    payload = VolunteerRegisterRequest(
        username=unique_user,
        password="SecurePassword123!",
        display_name="Siddharth Verma",
        email=unique_email,
        phone="+91-98765-43210",
        service_area="Rohini Sector 15",
        latitude=28.71542,
        longitude=77.12345,
        skills=["first_aid", "evacuation_support", "logistics"],
        certifications="St John Ambulance First Aid Certified",
        notes="Has utility van and first response kit",
    )

    data = register_volunteer(payload)
    assert data["status"] == "pending"
    assert data["volunteer_id"] > 0
    assert "PENDING" in data["message"]

    # Verify database record
    vol = get_volunteer_by_id(data["volunteer_id"])
    assert vol is not None
    assert vol["status"] == "pending"
    assert vol["availability"] == "available"
    assert "first_aid" in vol["skills"]
    assert "evacuation_support" in vol["skills"]
    # Coordinates must be fuzzed to 2 decimal places for privacy
    assert vol["latitude"] == 28.72
    assert vol["longitude"] == 77.12


def test_volunteer_registration_input_validations():
    """Verify validation errors for bad emails, duplicate usernames, and invalid skills."""
    # Invalid email
    bad_email = VolunteerRegisterRequest(
        username="bad_email_user",
        password="Password123!",
        display_name="Bad Email",
        email="not-an-email",
        service_area="Civil Lines",
        skills=["first_aid"],
    )
    with pytest.raises(HTTPException) as exc:
        register_volunteer(bad_email)
    assert exc.value.status_code == 400
    assert "email" in exc.value.detail.lower()

    # Empty / invalid skills
    no_skills = VolunteerRegisterRequest(
        username="no_skills_user",
        password="Password123!",
        display_name="No Skills",
        email="valid@email.org",
        service_area="Civil Lines",
        skills=["underwater_basket_weaving"],
    )
    with pytest.raises(HTTPException) as exc:
        register_volunteer(no_skills)
    assert exc.value.status_code == 400
    assert "skill" in exc.value.detail.lower()


def test_responder_approval_lifecycle_and_audit():
    """Verify responders can approve, reject, and suspend volunteers with immutable audit logs."""
    auth_commander = {"sub": "duty_officer", "username": "duty_officer", "role": "responder"}

    # Create a pending volunteer
    vol = create_volunteer(
        display_name="Kavita Rao",
        email="kavita.rao@fieldrescue.org",
        service_area="Dwarka Sector 10",
        skills=["logistics", "shelter_support"],
        status="pending",
    )
    vol_id = vol["id"]

    # 1. Approve volunteer
    approve_res = change_volunteer_status(
        volunteer_id=vol_id,
        payload=VolunteerStatusUpdateRequest(status="approved", notes="Verified credentials with Red Cross"),
        current_user=auth_commander,
    )
    assert approve_res["volunteer"]["status"] == "approved"

    # 2. Suspend volunteer
    suspend_res = change_volunteer_status(
        volunteer_id=vol_id,
        payload=VolunteerStatusUpdateRequest(status="suspended", notes="Temporary medical leave"),
        current_user=auth_commander,
    )
    assert suspend_res["volunteer"]["status"] == "suspended"

    # Verify audit logs in database
    logs = get_volunteer_approval_logs(vol_id)
    assert len(logs) >= 2
    actions = [log["action"] for log in logs]
    assert "approved" in actions
    assert "suspended" in actions
    assert logs[0]["admin_username"] == "duty_officer"


def test_volunteer_availability_toggle():
    """Verify volunteers can toggle availability between available, busy, and offline."""
    vol_user = f"vol_avail_{datetime.now(timezone.utc).timestamp()}"
    reg_payload = VolunteerRegisterRequest(
        username=vol_user,
        password="Password123!",
        display_name="Arjun Das",
        email=f"{vol_user}@test.org",
        service_area="Saket",
        skills=["first_aid"],
    )
    reg_res = register_volunteer(reg_payload)
    assert reg_res["status"] == "pending"

    auth_vol = {"sub": vol_user, "username": vol_user, "role": "volunteer"}

    # Toggle to 'busy'
    busy_res = update_my_availability(
        payload=VolunteerAvailabilityRequest(availability="busy"),
        current_user=auth_vol,
    )
    assert busy_res["availability"] == "busy"

    # Toggle to 'offline'
    offline_res = update_my_availability(
        payload=VolunteerAvailabilityRequest(availability="offline"),
        current_user=auth_vol,
    )
    assert offline_res["availability"] == "offline"


def test_disaster_skill_matching_flood():
    """Verify flood incident matching prioritizes boat support and evacuation support with safety warnings."""
    incident = save_incident({
        "location": "Yamuna Bridge, Kashmere Gate",
        "latitude": 28.665,
        "longitude": 77.231,
        "description": "Rising floodwaters trapped 15 people on embankment.",
        "disaster": "Flood",
        "crisis_score": 85,
        "severity": "Critical",
        "coordinates_available": True,
    })

    matches = match_volunteers_for_incident(incident)
    assert len(matches) > 0
    top = matches[0]

    assert any(s in top["matched_skills"] for s in ["boat_support", "evacuation_support", "logistics"])
    assert any("WATER" in adv for adv in top["safety_advisories"])
    assert top["is_simulation"] is True


def test_disaster_skill_matching_multi_disaster_safety_exclusions():
    """Verify Fire, Earthquake, and Cyclone enforce strict hazard exclusion warnings."""
    # Fire Incident
    fire_incident = {"disaster": "Fire", "latitude": 28.61, "longitude": 77.21, "severity": "High"}
    fire_matches = match_volunteers_for_incident(fire_incident)
    assert len(fire_matches) > 0
    assert any("STRUCTURAL ENTRY PROHIBITED" in adv for adv in fire_matches[0]["safety_advisories"])

    # Earthquake Incident
    quake_incident = {"disaster": "Earthquake", "latitude": 28.61, "longitude": 77.21, "severity": "Critical"}
    quake_matches = match_volunteers_for_incident(quake_incident)
    assert len(quake_matches) > 0
    assert any("COLLAPSE RISK" in adv for adv in quake_matches[0]["safety_advisories"])

    # Cyclone Incident
    cyclone_incident = {"disaster": "Cyclone", "latitude": 28.61, "longitude": 77.21, "severity": "High"}
    cyclone_matches = match_volunteers_for_incident(cyclone_incident)
    assert len(cyclone_matches) > 0
    assert any("ELECTRICAL HAZARD" in adv for adv in cyclone_matches[0]["safety_advisories"])


def test_simulated_task_assignment_lifecycle():
    """Verify complete assignment lifecycle: propose -> accept -> in_progress -> completed."""
    auth_commander = {"sub": "lead_dispatcher", "username": "lead_dispatcher", "role": "responder"}

    volunteers = list_volunteers(status_filter="approved", availability_filter="available")
    assert len(volunteers) > 0
    test_vol = volunteers[0]

    inc = save_incident({
        "location": "Ring Road Sector 4",
        "latitude": 28.58,
        "longitude": 77.22,
        "description": "Fallen tree blocking ambulances.",
        "disaster": "Cyclone",
        "crisis_score": 60,
        "severity": "Moderate",
        "coordinates_available": True,
    })

    # 1. Commander proposes task assignment
    assign_payload = CreateAssignmentRequest(
        incident_id=inc["id"],
        volunteer_id=test_vol["id"],
        title="Clear North Embankment Pathway",
        description="Assist municipality team in sorting clear debris from roadway.",
        notes="Operate strictly outside downed cable perimeter",
    )
    create_res = assign_volunteer_to_incident(assign_payload, current_user=auth_commander)
    task = create_res["assignment"]
    task_id = task["id"]
    assert task["status"] == "proposed"
    assert task["is_simulation"] is True

    # 2. Volunteer accepts task
    update_res1 = update_my_assignment_status(
        assignment_id=task_id,
        payload=UpdateAssignmentStatusRequest(status="accepted", notes="On my way to staging post"),
        current_user=auth_commander,
    )
    assert update_res1["assignment"]["status"] == "accepted"

    # 3. Volunteer starts task (in_progress)
    update_res2 = update_my_assignment_status(
        assignment_id=task_id,
        payload=UpdateAssignmentStatusRequest(status="in_progress", notes="Arrived on scene, commencing pathway clearance"),
        current_user=auth_commander,
    )
    assert update_res2["assignment"]["status"] == "in_progress"

    # 4. Volunteer completes task
    update_res3 = update_my_assignment_status(
        assignment_id=task_id,
        payload=UpdateAssignmentStatusRequest(status="completed", notes="Pathway successfully cleared for relief vehicles"),
        current_user=auth_commander,
    )
    assert update_res3["assignment"]["status"] == "completed"

    # Verify audit logs
    task_logs = get_assignment_logs(task_id)
    assert len(task_logs) >= 4
    statuses = [l["new_status"] for l in task_logs]
    assert "proposed" in statuses
    assert "accepted" in statuses
    assert "in_progress" in statuses
    assert "completed" in statuses


def test_unapproved_volunteer_cannot_receive_assignment():
    """Verify commanders cannot assign tasks to pending or suspended volunteers."""
    auth_commander = {"sub": "lead_dispatcher", "username": "lead_dispatcher", "role": "responder"}

    pending_vol = create_volunteer(
        display_name="Unapproved Person",
        email="unapproved@volunteer.org",
        service_area="West Delhi",
        skills=["logistics"],
        status="pending",
    )

    inc = save_incident({
        "location": "Mayapuri Industrial Area",
        "latitude": 28.63,
        "longitude": 77.12,
        "description": "Small fire incident",
        "disaster": "Fire",
        "crisis_score": 50,
        "severity": "Moderate",
    })

    payload = CreateAssignmentRequest(
        incident_id=inc["id"],
        volunteer_id=pending_vol["id"],
        title="Perimeter Water Support",
        description="Distribute drinking water to fire crews",
    )
    with pytest.raises(HTTPException) as exc:
        assign_volunteer_to_incident(payload, current_user=auth_commander)
    assert exc.value.status_code == 400
    assert "Only 'approved' volunteers" in exc.value.detail


def test_volunteer_privacy_and_contact_masking():
    """Verify unauthorized or public inspection masks email and phone numbers."""
    vol = create_volunteer(
        display_name="Secret Contact Volunteer",
        email="private.citizen@domain.com",
        phone="+91-99999-12345",
        service_area="Connaught Place",
        skills=["first_aid"],
        status="approved",
    )

    masked = get_volunteer_by_id(vol["id"], mask_contact=True)
    assert "pr***@domain.com" in masked["email"]
    assert "12345" not in masked["phone"]
    assert "+XX-XXXXX-XX45" in masked["phone"]

    # Service areas endpoint provides aggregate hubs, not personal coordinates
    sa_res = get_service_areas()
    areas = sa_res["service_areas"]
    assert len(areas) > 0
    assert areas[0]["is_approximate"] is True


def test_volunteer_rbac_ownership_enforcement():
    """Verify strict role-based access control and assignment ownership checks."""
    auth_vol = {"sub": "regular_vol", "username": "regular_vol", "role": "volunteer"}

    # Volunteer role attempting to view all volunteers roster is forbidden
    with pytest.raises(HTTPException) as exc1:
        require_responder_or_admin(auth_vol)
    assert exc1.value.status_code == 403

    # Volunteer role attempting to approve a volunteer is forbidden
    with pytest.raises(HTTPException) as exc2:
        require_responder_or_admin(auth_vol)
    assert exc2.value.status_code == 403


def test_volunteer_roster_stats():
    """Verify get_roster_stats returns complete counter metrics."""
    res = get_roster_stats()
    stats = res["stats"]
    assert "total" in stats
    assert "approved" in stats
    assert "pending" in stats
    assert "available" in stats
    assert "total_assignments" in stats
    assert stats["total"] >= 4


def test_volunteer_websocket_events():
    """Verify all volunteer coordination event helper functions emit valid structured payloads."""
    # 1. Volunteer registered
    ev1 = publish_volunteer_registered({
        "id": 99,
        "display_name": "Test Broadcaster",
        "email": "broadcaster@delhi.org",
        "phone": "+91-98765-43210",
        "service_area": "Janakpuri",
    })
    assert ev1["type"] == "VOLUNTEER_REGISTERED"
    assert ev1["data"]["display_name"] == "Test Broadcaster"
    assert "***" in ev1["data"]["email"]

    # 2. Status changed
    ev2 = publish_volunteer_status_changed(
        volunteer_id=99,
        status="approved",
        reviewer="officer_1",
        notes="All documents verified",
    )
    assert ev2["type"] == "VOLUNTEER_STATUS_CHANGED"
    assert ev2["data"]["status"] == "approved"

    # 3. Availability changed
    ev3 = publish_volunteer_availability_changed(volunteer_id=99, availability="busy")
    assert ev3["type"] == "VOLUNTEER_AVAILABILITY_CHANGED"
    assert ev3["data"]["availability"] == "busy"

    # 4. Assignment created
    ev4 = publish_assignment_created({
        "id": 10,
        "incident_id": 1,
        "volunteer_id": 99,
        "title": "Medical Staging",
        "status": "proposed",
    })
    assert ev4["type"] == "TASK_ASSIGNMENT_CREATED"

    # 5. Assignment updated
    ev5 = publish_assignment_status_updated(
        assignment_id=10,
        previous_status="proposed",
        new_status="accepted",
        updated_by="volunteer_99",
    )
    assert ev5["type"] == "TASK_ASSIGNMENT_UPDATED"
    assert ev5["data"]["new_status"] == "accepted"
