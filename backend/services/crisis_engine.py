"""Explainable, failure-safe weighted crisis-priority decision engine.

Calibrates composite scores across text AI, computer vision, road accessibility,
emergency density, and severe weather signals for all canonical disaster types.
"""

import re
from typing import Any, Mapping


WEIGHTS = {
    "severity": 30,
    "people_at_risk": 25,
    "visual_damage": 20,
    "road_accessibility": 10,
    "ai_confidence": 10,
    "weather": 5,
}


def _text(value: Any) -> str:
    return value.strip().lower() if isinstance(value, str) else ""


def _number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _clamp(value: float, maximum: int) -> float:
    return max(0, min(value, maximum))


def _severity_score(severity: Any, urgency: Any) -> int:
    severity_scores = {"low": 8, "moderate": 16, "medium": 16, "high": 24, "critical": 30}
    urgency_scores = {"low": 0, "moderate": 16, "medium": 16, "high": 24, "very high": 30, "immediate": 30, "critical": 30}
    return max(severity_scores.get(_text(severity), 0), urgency_scores.get(_text(urgency), 0))


def _people_score(value: Any, emergency_density: Any, people_visible: Any) -> int:
    text = _text(value)
    count_match = re.search(r"\d+", text)
    count = int(count_match.group()) if count_match else None
    if count is None:
        qualitative_counts = {"very high": 50, "high": 25, "moderate": 10, "medium": 10, "low": 3}
        count = next((estimate for label, estimate in qualitative_counts.items() if label in text), 0)

    visible_count = _number(people_visible)
    if visible_count is not None:
        count = max(count, int(max(0, visible_count)))

    density_scores = {"low": 5, "moderate": 12, "medium": 12, "high": 20, "critical": 25, "very high": 25}
    count_scores = ((50, 25), (20, 22), (10, 18), (5, 14), (1, 9))
    score = next((points for threshold, points in count_scores if count >= threshold), 0)
    return max(score, density_scores.get(_text(emergency_density), 0))


def _visual_score(vision: Mapping[str, Any]) -> int:
    damage_scores = {"low": 5, "moderate": 12, "high": 17, "critical": 20}
    damage = damage_scores.get(_text(vision.get("damage_level")), 0)
    
    # Check flood probability, fire probability, or general visual damage confidence
    prob = _number(vision.get("flood_probability")) or _number(vision.get("damage_probability")) or _number(vision.get("hazard_probability"))
    probability_score = 0 if prob is None else _clamp(prob, 100) * WEIGHTS["visual_damage"] / 100
    return round(max(damage, probability_score))


def _road_score(vision: Mapping[str, Any], road_accessibility: Any) -> int:
    if vision.get("road_blocked") is True:
        return WEIGHTS["road_accessibility"]
    accessibility_scores = {"blocked": 10, "restricted": 7, "limited": 7, "poor": 7, "moderate": 4, "open": 0, "clear": 0}
    return accessibility_scores.get(_text(road_accessibility), 0)


def _confidence_score(text_ai: Mapping[str, Any], vision: Mapping[str, Any]) -> int:
    confidences = []
    for source in (text_ai, vision):
        confidence = _number(source.get("confidence"))
        if confidence is not None:
            confidences.append(_clamp(confidence, 100))
    if not confidences:
        return 0
    return round(sum(confidences) / len(confidences) * WEIGHTS["ai_confidence"] / 100)


def _weather_score(weather_severity: Any) -> int:
    numeric = _number(weather_severity)
    if numeric is not None:
        return round(_clamp(numeric, 100) * WEIGHTS["weather"] / 100)
    return {"low": 1, "moderate": 3, "medium": 3, "high": 4, "critical": 5, "severe": 5}.get(_text(weather_severity), 0)


def _risk_level(score: int) -> str:
    if score <= 25:
        return "LOW"
    if score <= 50:
        return "MODERATE"
    if score <= 75:
        return "HIGH"
    return "CRITICAL"


def get_priority_rank(score: int) -> int:
    """Return a response-tier rank where 1 is the highest operational priority."""
    if score >= 76:
        return 1
    if score >= 51:
        return 2
    if score >= 26:
        return 3
    return 4


def _has_vulnerable_people(text_ai: Mapping[str, Any]) -> bool:
    source_text = " ".join(
        [str(text_ai.get("people_at_risk", ""))]
        + [str(reason) for reason in text_ai.get("reasoning", []) if isinstance(reason, str)]
    ).lower()
    return any(term in source_text for term in ("child", "elder", "infant", "disabled", "pregnant", "burn", "trapped"))


def _explanation(
    text_ai: Mapping[str, Any],
    vision: Mapping[str, Any],
    scores: Mapping[str, int],
) -> list[str]:
    explanation = []
    disaster = _text(text_ai.get("disaster_type")) or "emergency"
    severity = _text(text_ai.get("severity"))
    if severity == "critical":
        explanation.append(f"Critical {disaster} detected")
    elif scores["severity"] >= 24:
        explanation.append("High urgency or severity detected")

    if scores["people_at_risk"] >= 18:
        explanation.append("High number of people reported at risk")
    if _has_vulnerable_people(text_ai):
        explanation.append("Children, elderly, or other vulnerable people mentioned")
    if vision.get("road_blocked") is True or scores["road_accessibility"] >= 7:
        explanation.append("Road access is blocked or restricted")
    if scores["visual_damage"] >= 15:
        explanation.append(f"High visual damage or {disaster} impact detected")
    if scores["ai_confidence"] >= 8:
        explanation.append("High AI confidence supports this assessment")
    if scores["weather"] >= 4:
        explanation.append("Severe weather conditions reported")
    return explanation or ["Priority calculated from the available incident data"]


def calculate_crisis_priority(
    text_analysis: Mapping[str, Any] | None = None,
    vision_analysis: Mapping[str, Any] | None = None,
    *,
    weather_severity: Any = None,
    road_accessibility: Any = None,
    emergency_density: Any = None,
) -> dict[str, Any]:
    """Calculate a 0–100 score using all available inputs without requiring any source."""
    try:
        text_ai = text_analysis if isinstance(text_analysis, Mapping) else {}
        vision = vision_analysis if isinstance(vision_analysis, Mapping) else {}

        scores = {
            "severity": _severity_score(text_ai.get("severity"), text_ai.get("urgency")),
            "people_at_risk": _people_score(text_ai.get("people_at_risk"), emergency_density, vision.get("people_visible")),
            "visual_damage": _visual_score(vision),
            "road_accessibility": _road_score(vision, road_accessibility),
            "ai_confidence": _confidence_score(text_ai, vision),
            "weather": _weather_score(weather_severity),
        }
        score = int(_clamp(sum(scores.values()), 100))
        return {
            "crisis_score": score,
            "risk_level": _risk_level(score),
            "priority_rank": get_priority_rank(score),
            "factors": scores,
            "explanation": _explanation(text_ai, vision, scores),
        }
    except Exception:
        # An incomplete or unexpected AI response must never stop report handling.
        return {
            "crisis_score": 0,
            "risk_level": "LOW",
            "priority_rank": 4,
            "factors": {},
            "explanation": ["Priority could only be calculated from the available incident data"],
        }
