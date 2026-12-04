"""Scenario simulation endpoints for What-If emergency response planning.

Enables responders to model dynamic scenario shifts across Flood, Fire,
Earthquake, and Cyclone incidents without modifying persistent records.
"""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from database import get_incident_by_id
from security import require_responder_or_admin
from services.crisis_score import calculate_crisis_priority, get_recommendation, get_severity
from services.disaster_engine import normalize_disaster_type
from services.emergency_analyzer import EmergencyAnalysis
from services.resource_recommender import recommend_resources

router = APIRouter(tags=["Simulation"])


class SimulationRequest(BaseModel):
    incident_id: int
    disaster_type: str | None = None
    people_at_risk: int | None = None
    urgency: str | None = None
    severity: str | None = None
    road_status: str | None = None
    water_condition: str | None = None
    hazard_condition: str | None = None
    vulnerable_people: list[str] | None = None


@router.post("/simulate")
def simulate_scenario(
    scenario: SimulationRequest,
    current_user: dict = Depends(require_responder_or_admin),
):
    """Simulate temporary crisis scenario changes without modifying SQLite data."""
    incident = get_incident_by_id(scenario.incident_id)
    if incident is None:
        raise HTTPException(status_code=404, detail=f"Incident #{scenario.incident_id} not found.")

    baseline_analysis = incident.get("analysis", {})

    target_disaster = normalize_disaster_type(
        scenario.disaster_type or incident.get("disaster") or baseline_analysis.get("disaster_type", "Flood")
    )

    hazard_cond = (
        scenario.hazard_condition
        or scenario.water_condition
        or baseline_analysis.get("hazard_condition")
        or baseline_analysis.get("water_condition", "Not reported")
    )

    simulated_analysis = EmergencyAnalysis(
        disaster_type=target_disaster,
        people_at_risk=scenario.people_at_risk if scenario.people_at_risk is not None else baseline_analysis.get("people_at_risk"),
        people_at_risk_estimated=baseline_analysis.get("people_at_risk_estimated", False),
        people_at_risk_unit=baseline_analysis.get("people_at_risk_unit", "people"),
        vulnerable_people=scenario.vulnerable_people if scenario.vulnerable_people is not None else baseline_analysis.get("vulnerable_people", []),
        urgency=scenario.urgency if scenario.urgency is not None else baseline_analysis.get("urgency", "Moderate"),
        severity=scenario.severity if scenario.severity is not None else baseline_analysis.get("severity", "Moderate"),
        road_status=scenario.road_status if scenario.road_status is not None else baseline_analysis.get("road_status", "Not reported"),
        hazard_condition=hazard_cond,
        water_condition=hazard_cond if target_disaster == "Flood" else "Not reported",
        structural_damage=baseline_analysis.get("structural_damage", "Not reported"),
        key_risk_indicators=baseline_analysis.get("key_risk_indicators", []),
    )

    base_sim_score, sim_factors, sim_explanation = calculate_crisis_priority(simulated_analysis)
    visual_adjustment = incident.get("visual_adjustment", 0)

    is_sos = bool(incident.get("is_sos"))
    sos_adjustment = 15 if is_sos else 0
    if is_sos:
        sim_factors["sos_beacon"] = sos_adjustment
        sim_explanation.append("Simulated citizen GPS emergency beacon active in scenario")

    if visual_adjustment > 0:
        sim_factors["visual_adjustment"] = visual_adjustment
        signal_note = "Prototype visual signal added +5 to the final priority score."
        if signal_note not in sim_explanation:
            sim_explanation.append(signal_note)

    raw_sim_score = sum(sim_factors.values())
    sim_score = max(0, min(raw_sim_score, 100))
    if raw_sim_score > 100:
        sim_factors["operational_cap"] = 100 - raw_sim_score
        sim_explanation.append(f"Cumulative raw risk factors ({raw_sim_score} pts) calibrated to standard 0–100 operational ceiling.")

    sim_severity = get_severity(sim_score)
    sim_recommendation = get_recommendation(sim_score, target_disaster)
    sim_resources, sim_resource_summary = recommend_resources(simulated_analysis, sim_score)

    baseline_score = incident["crisis_score"]
    score_delta = sim_score - baseline_score

    return {
        "success": True,
        "is_simulation": True,
        "incident_id": incident["id"],
        "location": incident["location"],
        "disaster": target_disaster,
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
