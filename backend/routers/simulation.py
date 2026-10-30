"""Scenario simulation endpoints for What-If emergency response planning."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from database import get_incident_by_id
from services.crisis_score import calculate_crisis_priority, get_recommendation, get_severity
from services.emergency_analyzer import EmergencyAnalysis
from services.resource_recommender import recommend_resources

router = APIRouter(tags=["Simulation"])


class SimulationRequest(BaseModel):
    incident_id: int
    people_at_risk: int | None = None
    urgency: str | None = None
    severity: str | None = None
    road_status: str | None = None
    water_condition: str | None = None
    vulnerable_people: list[str] | None = None


@router.post("/simulate")
def simulate_scenario(scenario: SimulationRequest):
    """Simulate temporary crisis scenario changes without modifying SQLite data."""
    incident = get_incident_by_id(scenario.incident_id)
    if incident is None:
        raise HTTPException(status_code=404, detail=f"Incident #{scenario.incident_id} not found.")

    baseline_analysis = incident.get("analysis", {})

    simulated_analysis = EmergencyAnalysis(
        disaster_type=incident.get("disaster", "Flood"),
        people_at_risk=scenario.people_at_risk if scenario.people_at_risk is not None else baseline_analysis.get("people_at_risk"),
        people_at_risk_estimated=baseline_analysis.get("people_at_risk_estimated", False),
        people_at_risk_unit=baseline_analysis.get("people_at_risk_unit", "people"),
        vulnerable_people=scenario.vulnerable_people if scenario.vulnerable_people is not None else baseline_analysis.get("vulnerable_people", []),
        urgency=scenario.urgency if scenario.urgency is not None else baseline_analysis.get("urgency", "Moderate"),
        severity=scenario.severity if scenario.severity is not None else baseline_analysis.get("severity", "Moderate"),
        road_status=scenario.road_status if scenario.road_status is not None else baseline_analysis.get("road_status", "Not reported"),
        water_condition=scenario.water_condition if scenario.water_condition is not None else baseline_analysis.get("water_condition", "Not reported"),
        key_risk_indicators=baseline_analysis.get("key_risk_indicators", []),
    )

    base_sim_score, sim_factors, sim_explanation = calculate_crisis_priority(simulated_analysis)
    visual_adjustment = incident.get("visual_adjustment", 0)
    sim_score = min(base_sim_score + visual_adjustment, 100)

    if visual_adjustment > 0 and "Prototype visual signal added +5 to the final priority score." not in sim_explanation:
        sim_explanation.append("Prototype visual signal added +5 to the final priority score.")

    sim_severity = get_severity(sim_score)
    sim_recommendation = get_recommendation(sim_score)
    sim_resources, sim_resource_summary = recommend_resources(simulated_analysis, sim_score)

    baseline_score = incident["crisis_score"]
    score_delta = sim_score - baseline_score

    return {
        "success": True,
        "is_simulation": True,
        "incident_id": incident["id"],
        "location": incident["location"],
        "baseline": {
            "crisis_score": baseline_score,
            "severity": incident["severity"],
            "factors": incident["factors"],
            "explanation": incident["explanation"],
            "recommendation": incident["recommendation"],
            "analysis": baseline_analysis,
            "recommended_resources": incident["recommended_resources"],
            "resource_summary": incident["resource_summary"],
        },
        "scenario": {
            "crisis_score": sim_score,
            "severity": sim_severity,
            "factors": sim_factors,
            "explanation": sim_explanation,
            "recommendation": sim_recommendation,
            "analysis": simulated_analysis.to_dict(),
            "recommended_resources": sim_resources,
            "resource_summary": sim_resource_summary,
        },
        "score_delta": score_delta,
        "severity_transition": f"{incident['severity']} → {sim_severity}",
    }

