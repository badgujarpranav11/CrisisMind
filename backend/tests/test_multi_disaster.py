"""Automated unit and integration test suite for Multi-Disaster Engine (Phase 5).

Verifies canonical disaster classification, explainable scoring consistency,
multi-disaster vision fallbacks, resource recommendations, What-If simulation,
and spatiotemporal duplicate separation across Flood, Fire, Earthquake, and Cyclone.
"""

from io import BytesIO
import pytest
from PIL import Image

from routers.analysis import EmergencyReport, analyze_report
from routers.simulation import SimulationRequest, simulate_scenario
from services.clustering_service import evaluate_duplicate_candidate
from services.crisis_score import calculate_crisis_priority, get_recommendation, get_severity
from services.disaster_engine import (
    CANONICAL_DISASTERS,
    detect_disaster_from_text,
    get_disaster_strategy,
    normalize_disaster_type,
)
from services.emergency_analyzer import EmergencyAnalysis, extract_emergency_information
from services.image_analyzer import analyze_image, get_visual_risk_adjustment, no_image_analysis
from services.resource_recommender import recommend_resources


def test_canonical_disaster_normalization_and_detection():
    # Canonical names
    for disaster in CANONICAL_DISASTERS:
        assert normalize_disaster_type(disaster) == disaster
        assert normalize_disaster_type(disaster.lower()) == disaster
        assert normalize_disaster_type(disaster.upper()) == disaster

    # Aliases
    assert normalize_disaster_type("flash flood") == "Flood"
    assert normalize_disaster_type("wildfire blaze") == "Fire"
    assert normalize_disaster_type("seismic tremor") == "Earthquake"
    assert normalize_disaster_type("tropical hurricane") == "Cyclone"
    assert normalize_disaster_type("unknown hazard") == "Flood"

    # Text keyword detection
    assert detect_disaster_from_text("Dense smoke and raging flames engulfing a 3-story warehouse.") == "Fire"
    assert detect_disaster_from_text("Building collapsed after massive tremor, victims trapped under rubble.") == "Earthquake"
    assert detect_disaster_from_text("Severe gale winds, uprooted trees, and coastal storm surge.") == "Cyclone"
    assert detect_disaster_from_text("Rising water levels flooding houses near the riverbank.") == "Flood"


def test_flood_analysis_regression():
    report_text = (
        "Rising floodwater has entered ground-floor homes. 12 residents trapped on roofs, "
        "two elderly citizens present. Road completely submerged."
    )
    analysis = extract_emergency_information(report_text, disaster_hint="Flood")

    assert analysis.disaster_type == "Flood"
    assert analysis.people_at_risk == 12
    assert "elderly" in analysis.vulnerable_people
    assert analysis.road_status == "Blocked"
    assert analysis.hazard_condition in ("Flooded homes", "Rising water", "Flooded")
    assert analysis.water_condition == analysis.hazard_condition

    score, factors, explanation = calculate_crisis_priority(analysis)
    assert 0 <= score <= 100
    assert score == sum(factors.values())
    assert any("flood" in reason.lower() for reason in explanation)

    resources, summary = recommend_resources(analysis, score)
    assert any(r["resource_type"] == "Rescue Boat" for r in resources)
    assert "flood" in summary.lower()


def test_fire_disaster_extraction_and_scoring():
    report_text = (
        "Active blaze spreading fast in commercial complex! Heavy smoke billowing, 25 occupants trapped on 3rd floor. "
        "Two burn injury victims and infants present. Exit stairs cut off by flames."
    )
    analysis = extract_emergency_information(report_text, disaster_hint="Fire")

    assert analysis.disaster_type == "Fire"
    assert analysis.people_at_risk == 25
    assert "injured" in analysis.vulnerable_people or "infants" in analysis.vulnerable_people
    assert analysis.road_status == "Blocked"
    assert analysis.hazard_condition == "Active blaze"
    assert analysis.severity == "Critical"

    score, factors, explanation = calculate_crisis_priority(analysis)
    assert score >= 70
    assert score == sum(factors.values())
    assert any("fire" in reason.lower() or "smoke" in reason.lower() for reason in explanation)

    recommendation = get_recommendation(score, "Fire")
    assert "fire" in recommendation.lower() or "suppression" in recommendation.lower()

    resources, summary = recommend_resources(analysis, score)
    assert any(r["resource_type"] == "Fire Brigade" for r in resources)
    assert "fire" in summary.lower()


def test_earthquake_disaster_extraction_and_scoring():
    report_text = (
        "Severe earthquake tremor! Residential apartment building collapsed into rubble. "
        "Approximately 30 people trapped under concrete slabs, four injured citizens screaming for help. "
        "Road blocked by debris and fissures."
    )
    analysis = extract_emergency_information(report_text, disaster_hint="Earthquake")

    assert analysis.disaster_type == "Earthquake"
    assert analysis.people_at_risk == 30
    assert "injured" in analysis.vulnerable_people
    assert analysis.road_status == "Blocked"
    assert analysis.hazard_condition == "Building collapse"
    assert analysis.structural_damage in ("Collapsed", "Severe")
    assert analysis.severity == "Critical"

    score, factors, explanation = calculate_crisis_priority(analysis)
    assert score >= 75
    assert score == sum(factors.values())
    assert any("rubble" in reason.lower() or "structural" in reason.lower() or "earthquake" in reason.lower() for reason in explanation)

    recommendation = get_recommendation(score, "Earthquake")
    assert "usar" in recommendation.lower() or "search" in recommendation.lower()

    resources, summary = recommend_resources(analysis, score)
    assert any(r["resource_type"] in ("USAR Team", "Canine Unit") for r in resources)
    assert "earthquake" in summary.lower()


def test_cyclone_disaster_extraction_and_scoring():
    report_text = (
        "Destructive cyclone landfall! Extreme gale winds tore roofs off 15 houses. "
        "Uprooted banyan trees and downed high-tension power lines blocking main road. "
        "Storm surge flooding coastal huts with 40 people needing evacuation."
    )
    analysis = extract_emergency_information(report_text, disaster_hint="Cyclone")

    assert analysis.disaster_type == "Cyclone"
    assert analysis.people_at_risk == 40
    assert analysis.road_status == "Blocked"
    assert analysis.hazard_condition in ("Storm surge", "Extreme gale winds")
    assert analysis.severity in ("High", "Critical")

    score, factors, explanation = calculate_crisis_priority(analysis)
    assert score >= 60
    assert score == sum(factors.values())
    assert any("cyclone" in reason.lower() or "trees" in reason.lower() or "power" in reason.lower() for reason in explanation)

    recommendation = get_recommendation(score, "Cyclone")
    assert "cyclone" in recommendation.lower() or "clearance" in recommendation.lower()

    resources, summary = recommend_resources(analysis, score)
    assert any(r["resource_type"] in ("Tree Clearance Crew", "Emergency Power Unit", "Evacuation Transport") for r in resources)
    assert "cyclone" in summary.lower()


def test_multi_disaster_vision_analysis_fallbacks():
    # 1. No image fallback
    no_img = no_image_analysis()
    assert no_img["image_analyzed"] is False
    assert no_img["confidence"] == 0.0

    # 2. Fire-toned synthetic image (predominantly red/orange)
    fire_img = Image.new("RGB", (64, 64), color=(220, 60, 20))
    buffer = BytesIO()
    fire_img.save(buffer, format="JPEG")
    fire_bytes = buffer.getvalue()

    fire_result = analyze_image(fire_bytes, disaster_hint="Fire")
    assert fire_result["image_analyzed"] is True
    assert fire_result["fire_detected"] == "Elevated"
    assert fire_result["visual_risk"] == "Elevated visual signal"

    adj, note = get_visual_risk_adjustment(fire_result)
    assert adj == 5
    assert "visual signal" in note.lower()

    # 3. Water-toned synthetic image (predominantly blue)
    water_img = Image.new("RGB", (64, 64), color=(30, 80, 210))
    buf_water = BytesIO()
    water_img.save(buf_water, format="PNG")
    water_result = analyze_image(buf_water.getvalue(), disaster_hint="Flood")
    assert water_result["flood_detected"] == "Elevated"
    assert water_result["visual_risk"] == "Elevated visual signal"


def test_cross_disaster_clustering_prevention():
    # Incident A: Flood in Connaught Place
    report_a = {
        "id": 101,
        "location": "Connaught Place, New Delhi",
        "latitude": 28.6289,
        "longitude": 77.2065,
        "disaster": "Flood",
        "severity": "High",
        "crisis_score": 70,
        "description": "Rising flood waters submerged the metro station entrance.",
        "coordinates_available": 1,
        "created_at": "2026-10-31T05:00:00Z",
    }

    # Incident B: Fire in Connaught Place at IDENTICAL coordinates and IDENTICAL time
    report_b = {
        "id": 102,
        "location": "Connaught Place, New Delhi",
        "latitude": 28.6289,
        "longitude": 77.2065,
        "disaster": "Fire",
        "severity": "Critical",
        "crisis_score": 85,
        "description": "Electrical transformer explosion caused intense blaze.",
        "coordinates_available": 1,
        "created_at": "2026-10-31T05:01:00Z",
    }

    evaluation = evaluate_duplicate_candidate(report_b, report_a)
    assert evaluation["is_duplicate_candidate"] is False
    assert evaluation["match_tier"] == "UNRELATED"
    assert any("Different disaster categories" in r for r in evaluation["reasons"])


def test_multi_disaster_analysis_and_simulation_contract():
    # Create Fire incident via analyze_report
    fire_report = EmergencyReport(
        location="Okhla Industrial Area, New Delhi",
        description="Warehouse fire with 15 workers trapped inside. Thick black smoke, chemical drums nearby.",
        disaster_type="Fire",
    )
    incident = analyze_report(fire_report)

    assert incident["disaster"] == "Fire"
    assert incident["crisis_score"] >= 60
    assert "Fire Brigade" in [r["resource_type"] for r in incident["recommended_resources"]]

    # Run What-If Simulation on the Fire incident
    sim_request = SimulationRequest(
        incident_id=incident["id"],
        disaster_type="Fire",
        people_at_risk=50,
        severity="Critical",
        urgency="Very High",
        hazard_condition="Active blaze",
        road_status="Blocked",
    )
    sim_result = simulate_scenario(sim_request)

    assert sim_result["success"] is True
    assert sim_result["disaster"] == "Fire"
    assert sim_result["scenario"]["crisis_score"] >= sim_result["baseline"]["crisis_score"]
    assert sim_result["scenario"]["factors"]["severity"] == 30
    assert sim_result["scenario"]["factors"]["people_at_risk"] == 25
    assert sim_result["scenario"]["factors"]["urgency"] == 20
    assert sim_result["scenario"]["factors"]["accessibility"] == 10
    # Total sum of factors is 30 + 25 + 20 + 0 (vulnerable) + 10 (access) = 85
    assert sim_result["scenario"]["crisis_score"] == sum(sim_result["scenario"]["factors"].values())
