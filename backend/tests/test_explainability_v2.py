"""Automated test suite for CrisisMind 2.0 Explainable AI (XAI) Engine (Phase 6)."""

import pytest
from pydantic import ValidationError

from database import get_db_connection
from routers.explainability_v2 import (
    IncidentExplainRequest,
    ResourceExplainRequest,
    UnifiedExplainRequest,
    WhatIfExplainRequest,
    ZonePredictionExplainRequest,
    analyze_explainability,
    get_explainability_summary,
)
from services.explainability_service import (
    explain_incident_priority,
    explain_resource_allocation,
    explain_what_if_comparison,
    explain_zone_prediction,
)


def test_explainability_summary_metadata():
    """Verify GET /api/v2/explainability/summary returns model formulas and weights."""
    summary = get_explainability_summary()
    assert summary["status"] == "online"
    assert "disclaimer" in summary
    assert "scoring_models" in summary
    assert "incident_triage" in summary["scoring_models"]
    assert "risk_prediction" in summary["scoring_models"]
    assert "resource_optimization" in summary["scoring_models"]


def test_incident_score_factor_reconciliation():
    """Verify factor point contributions mathematically reconcile with the final total priority score."""
    desc = (
        "Flash flood water rising in basement. 15 people trapped including 2 elderly persons. "
        "Road completely submerged and impassable."
    )
    result = explain_incident_priority(description=desc, location="Central Market")
    assert result["status"] == "success"
    assert "disclaimer" in result

    factors = result["factors_breakdown"]
    assert len(factors) == 5

    # Sum of factors should equal calibrated total (unless hitting ceiling 100)
    sum_pts = sum(f["points_awarded"] for f in factors)
    calibrated_total = result["incident_summary"]["total_score"]
    assert sum_pts == result["score_reconciliation"]["sum_of_factors"]
    assert calibrated_total == min(100, sum_pts)

    # Utilization bounds
    for f in factors:
        assert 0 <= f["points_awarded"] <= f["max_possible_points"]
        assert 0.0 <= f["utilization_pct"] <= 100.0


def test_incident_zero_and_maximum_factor_bounds():
    """Verify minimum and maximum edge case incident score explanations."""
    # Zero/minimal incident
    min_res = explain_incident_priority(description="A minor issue reported.")
    assert min_res["incident_summary"]["total_score"] <= 20
    assert min_res["incident_summary"]["severity_level"] in ("Low", "Moderate")

    # Extreme catastrophe
    max_desc = (
        "Catastrophic chemical fire and explosion with building collapse! Over 100 people trapped alive, "
        "multiple burn victims, children and elderly injured. Immediate rescue needed, gas leak hazard, "
        "all exit staircases blocked completely."
    )
    max_res = explain_incident_priority(description=max_desc)
    assert max_res["incident_summary"]["total_score"] >= 80
    assert max_res["top_driver"] is not None
    assert max_res["top_driver"]["points_awarded"] > 0


def test_zone_prediction_explanation_deterministic():
    """Verify zone risk explanation correctly decomposes into runoff deficit, elevation, and diffusion."""
    res = explain_zone_prediction(
        zone_id="ZONE_RIV_01",
        rainfall_mmh=85.0,
        drainage_efficiency_pct=40.0,
        water_level_m=2.5,
        diffusion_iterations=2,
    )
    assert res["status"] == "success"
    assert res["zone_id"] == "ZONE_RIV_01"
    assert res["final_risk_score"] >= 60.0
    assert len(res["components_breakdown"]) >= 4

    comp_names = [c["component"] for c in res["components_breakdown"]]
    assert "Precipitation Inundation" in comp_names
    assert "Elevation Topography Deficit" in comp_names
    assert "Drainage Culvert Bottleneck" in comp_names


def test_resource_allocation_constraints_explanation():
    """Verify resource allocation explanation justifies boat restriction, detours, and dry shelters."""
    # Lowland zone should justify boats
    lowland_res = explain_resource_allocation(zone_id="ZONE_RIV_01")
    assert lowland_res["status"] == "success"
    assert lowland_res["zone_id"] == "ZONE_RIV_01"
    
    boat_exp = next(r for r in lowland_res["resource_explanations"] if r["resource"] == "Rescue Boats")
    assert "low elevation" in boat_exp["explanation"].lower()

    # Highland zone should explain why boats are zero (dry hill constraint)
    highland_res = explain_resource_allocation(zone_id="ZONE_HILL_08")
    highland_boat_exp = next(r for r in highland_res["resource_explanations"] if r["resource"] == "Rescue Boats")
    assert highland_boat_exp["allocated_optimized"] == 0
    assert "waste" in highland_boat_exp["explanation"].lower() or "prevents" in highland_boat_exp["explanation"].lower()


def test_what_if_comparative_explanation():
    """Verify What-If sensitivity comparison demonstrates delta impacts of changing weather inputs."""
    res = explain_what_if_comparison(
        baseline_rainfall=30.0,
        modified_rainfall=100.0,
        baseline_drainage=80.0,
        modified_drainage=30.0,
    )
    assert res["status"] == "success"
    assert res["input_deltas"]["rainfall_delta_mmh"] == 70.0
    assert res["input_deltas"]["drainage_delta_pct"] == -50.0
    assert res["aggregate_impact"]["delta_avg_risk"] > 0
    assert res["most_impacted_zone"] is not None
    assert len(res["zone_comparisons"]) == 8


def test_unified_api_router_requests():
    """Verify POST /api/v2/explainability/analyze handles all polymorphic targets."""
    # Target: incident
    req_inc = UnifiedExplainRequest(
        target="incident",
        incident=IncidentExplainRequest(description="Fire broke out in warehouse with 5 workers trapped inside."),
    )
    res_inc = analyze_explainability(req_inc)
    assert res_inc["status"] == "success"
    assert res_inc["incident_summary"]["disaster_type"] == "Fire"

    # Target: prediction
    req_pred = UnifiedExplainRequest(
        target="prediction",
        prediction=ZonePredictionExplainRequest(zone_id="ZONE_OLD_02", rainfall_mmh=60.0),
    )
    res_pred = analyze_explainability(req_pred)
    assert res_pred["status"] == "success"
    assert res_pred["zone_id"] == "ZONE_OLD_02"

    # Target: resources
    req_res = UnifiedExplainRequest(
        target="resources",
        resources=ResourceExplainRequest(zone_id="ZONE_BRG_03"),
    )
    res_res = analyze_explainability(req_res)
    assert res_res["status"] == "success"

    # Target: what_if
    req_wi = UnifiedExplainRequest(
        target="what_if",
        what_if=WhatIfExplainRequest(baseline_rainfall=40.0, modified_rainfall=80.0),
    )
    res_wi = analyze_explainability(req_wi)
    assert res_wi["status"] == "success"
    assert res_wi["input_deltas"]["rainfall_delta_mmh"] == 40.0


def test_invalid_input_validation():
    """Verify Pydantic validation rejects out-of-bounds or malformed requests."""
    with pytest.raises(ValidationError):
        ZonePredictionExplainRequest(rainfall_mmh=-50.0)  # ge=0.0 violated

    with pytest.raises(ValidationError):
        IncidentExplainRequest(description="tiny")  # min_length=5 violated


def test_database_incidents_preserved_during_explainability_calls():
    """Verify running explainability queries performs zero mutation on SQLite database records."""
    with get_db_connection() as conn:
        before_incidents = conn.execute("SELECT COUNT(*) FROM incidents").fetchone()[0]
        before_volunteers = conn.execute("SELECT COUNT(*) FROM volunteers").fetchone()[0]

    # Perform multiple explainability calls
    explain_incident_priority("Simulated test description for database immutability verification.")
    explain_zone_prediction("ZONE_RIV_01")
    explain_resource_allocation("ZONE_RIV_01")
    explain_what_if_comparison()

    with get_db_connection() as conn:
        after_incidents = conn.execute("SELECT COUNT(*) FROM incidents").fetchone()[0]
        after_volunteers = conn.execute("SELECT COUNT(*) FROM volunteers").fetchone()[0]

    assert before_incidents == after_incidents, "Incident count must not change"
    assert before_volunteers == after_volunteers, "Volunteer count must not change"
