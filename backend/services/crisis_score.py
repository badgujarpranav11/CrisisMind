"""Explainable multi-disaster Crisis Priority Score engine.

Produces a calibrated 0–100 score, explainable factor breakdown,
and disaster-tailored operational response recommendations.
"""

from typing import Any

from services.disaster_engine import get_disaster_strategy
from services.emergency_analyzer import EmergencyAnalysis


def score_severity(analysis: EmergencyAnalysis) -> tuple[int, list[str]]:
    scores = {"Low": 5, "Moderate": 15, "High": 23, "Critical": 30}
    score = scores.get(analysis.severity, 5)
    if score:
        return score, [f"Incident severity classified as {analysis.severity.lower()}"]
    return 0, []


def score_people_at_risk(analysis: EmergencyAnalysis) -> tuple[int, list[str]]:
    count = analysis.people_at_risk
    if count is None:
        return 0, []
    if count >= 50:
        score = 25
    elif count >= 20:
        score = 22
    elif count >= 10:
        score = 18
    elif count >= 5:
        score = 14
    else:
        score = 9

    qualifier = "estimated " if analysis.people_at_risk_estimated else ""
    unit = analysis.people_at_risk_unit or "people"
    return score, [f"{qualifier.capitalize()}{count} {unit} at risk"]


def score_urgency(analysis: EmergencyAnalysis) -> tuple[int, list[str]]:
    scores = {"Low": 0, "Moderate": 8, "High": 14, "Very High": 20}
    score = scores.get(analysis.urgency, 0)
    if score:
        return score, [f"Urgency classified as {analysis.urgency.lower()}"]
    return 0, []


def score_vulnerable_people(analysis: EmergencyAnalysis) -> tuple[int, list[str]]:
    group_count = len(analysis.vulnerable_people)
    if group_count >= 2:
        return 15, [f"Vulnerable groups reported: {', '.join(analysis.vulnerable_people)}"]
    if group_count == 1:
        return 12, [f"Vulnerable group reported: {analysis.vulnerable_people[0]}"]
    return 0, []


def score_accessibility(analysis: EmergencyAnalysis) -> tuple[int, list[str]]:
    """Score access and hazard impediments using the disaster-specific strategy."""
    strategy = get_disaster_strategy(analysis.disaster_type)
    return strategy.score_hazard_impact(analysis.road_status, analysis.hazard_condition)


def calculate_crisis_priority(analysis: EmergencyAnalysis) -> tuple[int, dict[str, int], list[str]]:
    """Return the clamped 0–100 score and its five explainable factors."""
    factor_results = {
        "severity": score_severity(analysis),
        "people_at_risk": score_people_at_risk(analysis),
        "urgency": score_urgency(analysis),
        "vulnerable_people": score_vulnerable_people(analysis),
        "accessibility": score_accessibility(analysis),
    }
    factors = {name: result[0] for name, result in factor_results.items()}
    explanation = [reason for _, reasons in factor_results.values() for reason in reasons]
    score = max(0, min(sum(factors.values()), 100))

    if not explanation:
        explanation.append(f"No high-priority {analysis.disaster_type.lower()} indicators were detected in this report")
    return score, factors, explanation


def get_severity(score: int) -> str:
    if score <= 25:
        return "Low"
    if score <= 50:
        return "Moderate"
    if score <= 75:
        return "High"
    return "Critical"


def get_recommendation(score: int, disaster_type: str = "Flood") -> str:
    disaster = disaster_type.title()
    if disaster == "Fire":
        if score <= 25:
            return "Monitor smoldering perimeter and maintain watchful eye on embers."
        if score <= 50:
            return "Alert local fire station; verify hydrant pressure and access corridors."
        if score <= 75:
            return "Dispatch Fire Brigade and establish containment lines; evacuate immediate structure."
        return "Urgent: Full structural fire suppression and immediate search & rescue for trapped occupants."
    
    if disaster == "Earthquake":
        if score <= 25:
            return "Inspect for minor structural cracks and issue aftershock safety precautions."
        if score <= 50:
            return "Deploy structural engineers to assess building integrity and shut off gas utilities."
        if score <= 75:
            return "Dispatch USAR team to assess compromised structures; establish exclusion perimeter."
        return "Critical: Deploy USAR and K-9 search teams for collapsed building victim extrication."

    if disaster == "Cyclone":
        if score <= 25:
            return "Monitor gale advisories and advise residents to secure loose outdoor property."
        if score <= 50:
            return "Deploy tree clearance crews along primary emergency routes; check power line integrity."
        if score <= 75:
            return "Dispatch heavy clearance teams and stage evacuation transports in safe muster points."
        return "Critical: Activate maximum cyclone response, clear fallen power lines, and execute mass evacuation."

    # Default / Flood recommendations
    if score <= 25:
        return "Monitor the area and share flood-safety guidance with residents."
    if score <= 50:
        return "Alert local response teams and assess drainage and access routes."
    if score <= 75:
        return "Dispatch an assessment and rescue team; secure alternate access routes."
    return "Prioritize rescue and deploy the nearest available response team."
