"""Tests for resource recommendation, SQLite resources seeding, and What-If simulation."""

import pytest
from fastapi import HTTPException

from database import get_incident_by_id, save_incident
from routers.resources import list_resources
from routers.simulation import SimulationRequest, simulate_scenario
from services.emergency_analyzer import EmergencyAnalysis
from services.resource_recommender import recommend_resources


def test_list_resources_handler():
    data = list_resources()
    assert "resources" in data
    assert len(data["resources"]) >= 5

    resource_names = [r["name"] for r in data["resources"]]
    assert any("Rescue Boat" in name or "Ambulance" in name for name in resource_names)


def test_resource_recommendation_logic():
    analysis = EmergencyAnalysis(
        disaster_type="Flood",
        people_at_risk=25,
        vulnerable_people=["elderly"],
        road_status="Blocked",
    )
    resources, summary = recommend_resources(analysis, crisis_score=85)

    assert len(resources) > 0
    # For a high-score flood with blocked road, rescue teams or boats should be prioritized
    resource_types = [r["resource_type"] for r in resources]
    assert any(t in ("Rescue Team", "Rescue Boat", "Ambulance") for t in resource_types)
    assert len(summary) > 0


def test_what_if_simulation_handler():
    # First seed a baseline incident
    base_data = {
        "location": "Sector 18, Noida",
        "description": "Initial light water logging on road, traffic slow.",
        "disaster": "Flood",
        "crisis_score": 25,
        "severity": "Low",
        "factors": {"severity": 5, "people_at_risk": 0, "urgency": 0, "vulnerable_people": 0, "accessibility": 0},
        "explanation": ["Initial assessment"],
        "recommendation": "Monitor situation",
        "analysis": {"disaster_type": "Flood", "people_at_risk": 0, "urgency": "Low"},
        "recommended_resources": [],
        "resource_summary": "No dispatch needed",
        "image_analysis": {"image_analyzed": False},
        "visual_adjustment": 0,
        "ai_analysis": {},
        "coordinates_available": False,
    }
    saved = save_incident(base_data)
    incident_id = saved["id"]

    # Run What-If simulation: escalate to 30 people at risk, Critical severity, blocked road
    sim_request = SimulationRequest(
        incident_id=incident_id,
        people_at_risk=30,
        severity="Critical",
        urgency="Very High",
        road_status="Blocked",
        vulnerable_people=["elderly", "children"],
    )
    sim_data = simulate_scenario(sim_request)

    assert sim_data["success"] is True
    assert sim_data["is_simulation"] is True
    assert sim_data["incident_id"] == incident_id
    assert sim_data["scenario"]["crisis_score"] > sim_data["baseline"]["crisis_score"]
    assert sim_data["score_delta"] > 0

    # Verify that the underlying database record remained UNCHANGED (What-If does not mutate)
    db_incident = get_incident_by_id(incident_id)
    assert db_incident["crisis_score"] == 25
    assert db_incident["severity"] == "Low"


def test_simulate_nonexistent_incident_raises_404():
    with pytest.raises(HTTPException) as exc_info:
        simulate_scenario(SimulationRequest(incident_id=999999))
    assert exc_info.value.status_code == 404
