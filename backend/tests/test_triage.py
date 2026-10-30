"""Unit tests for CrisisMind crisis triage and priority scoring engines."""

from services.crisis_score import (
    calculate_crisis_priority,
    get_recommendation,
    get_severity,
    score_accessibility,
    score_people_at_risk,
    score_severity,
    score_urgency,
    score_vulnerable_people,
)
from services.crisis_engine import (
    calculate_crisis_priority as calculate_weighted_priority,
    get_priority_rank,
)
from services.emergency_analyzer import EmergencyAnalysis


def test_score_severity():
    analysis = EmergencyAnalysis(disaster_type="Flood", severity="Critical")
    score, reasons = score_severity(analysis)
    assert score == 30
    assert "critical" in reasons[0]

    analysis_low = EmergencyAnalysis(disaster_type="Flood", severity="Low")
    score_low, _ = score_severity(analysis_low)
    assert score_low == 5


def test_score_people_at_risk():
    # Large scale: >= 50 people
    analysis_large = EmergencyAnalysis(disaster_type="Flood", people_at_risk=60)
    score, reasons = score_people_at_risk(analysis_large)
    assert score == 25
    assert "60 people at risk" in reasons[0]

    # Moderate scale: 12 people
    analysis_mod = EmergencyAnalysis(disaster_type="Flood", people_at_risk=12)
    score_mod, _ = score_people_at_risk(analysis_mod)
    assert score_mod == 18

    # Unreported
    analysis_none = EmergencyAnalysis(disaster_type="Flood", people_at_risk=None)
    score_none, reasons_none = score_people_at_risk(analysis_none)
    assert score_none == 0
    assert len(reasons_none) == 0


def test_score_vulnerable_people():
    analysis_multi = EmergencyAnalysis(
        disaster_type="Flood", vulnerable_people=["elderly", "infants"]
    )
    score, reasons = score_vulnerable_people(analysis_multi)
    assert score == 15
    assert "elderly" in reasons[0]

    analysis_single = EmergencyAnalysis(
        disaster_type="Flood", vulnerable_people=["children"]
    )
    score_single, _ = score_vulnerable_people(analysis_single)
    assert score_single == 12


def test_score_accessibility():
    blocked = EmergencyAnalysis(disaster_type="Flood", road_status="Blocked")
    score, reasons = score_accessibility(blocked)
    assert score == 9
    assert "blocked" in reasons[0]

    clear = EmergencyAnalysis(disaster_type="Flood", road_status="Open")
    score_clear, _ = score_accessibility(clear)
    assert score_clear == 0


def test_composite_crisis_priority_clamping():
    # Max possible inputs
    critical_analysis = EmergencyAnalysis(
        disaster_type="Flood",
        severity="Critical",
        people_at_risk=100,
        urgency="Very High",
        vulnerable_people=["elderly", "children", "disabled"],
        road_status="Blocked",
    )
    score, factors, explanation = calculate_crisis_priority(critical_analysis)
    assert score <= 100
    assert score >= 75
    assert get_severity(score) == "Critical"
    assert len(explanation) >= 4


def test_crisis_engine_weighted_scoring():
    text_ai = {
        "disaster_type": "Flood",
        "severity": "Critical",
        "urgency": "Immediate",
        "people_at_risk": "40",
        "reasoning": ["Water rising above ground level", "Elderly residents trapped"],
        "confidence": 92,
    }
    vision = {
        "damage_level": "Critical",
        "flood_probability": 95,
        "road_blocked": True,
        "people_visible": 4,
        "confidence": 88,
    }
    result = calculate_weighted_priority(text_ai, vision, weather_severity="High")

    assert result["crisis_score"] >= 80
    assert result["risk_level"] == "CRITICAL"
    assert result["priority_rank"] == 1
    assert any("Critical" in r for r in result["explanation"])
    assert any("Road access" in r for r in result["explanation"])


def test_priority_ranks():
    assert get_priority_rank(90) == 1
    assert get_priority_rank(65) == 2
    assert get_priority_rank(40) == 3
    assert get_priority_rank(15) == 4

