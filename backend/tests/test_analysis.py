"""Integration tests for emergency report analysis and NLP extraction."""

import pytest
from pydantic import ValidationError

from routers.analysis import EmergencyReport, analyze_report
from services.emergency_analyzer import extract_emergency_information


def test_nlp_emergency_information_extraction():
    text = (
        "Flash flood in the neighborhood! Water level rising fast, around 15 people trapped on the first floor. "
        "Two elderly citizens need rescue, road blocked completely."
    )
    analysis = extract_emergency_information(text)

    assert analysis.disaster_type == "Flood"
    assert analysis.people_at_risk == 15
    assert "elderly" in analysis.vulnerable_people
    assert analysis.road_status == "Blocked"
    assert analysis.urgency in ("High", "Very High")


def test_analyze_report_handler_success():
    report = EmergencyReport(
        location="Connaught Place, New Delhi",
        description="Rising flood water trapping 8 people inside a basement shop. Urgent help required.",
    )
    data = analyze_report(report)

    assert data["success"] is True
    assert data["location"] == "Connaught Place, New Delhi"
    assert "crisis_score" in data
    assert "severity" in data
    assert "factors" in data
    assert "recommended_resources" in data
    assert len(data["recommended_resources"]) > 0
    assert "id" in data or "incident_id" in data


def test_analyze_report_validation_errors():
    # Location too short (< 2 chars)
    with pytest.raises(ValidationError):
        EmergencyReport(location="A", description="This is a valid long description.")

    # Description too short (< 10 chars)
    with pytest.raises(ValidationError):
        EmergencyReport(location="Valid Location", description="Too short")
