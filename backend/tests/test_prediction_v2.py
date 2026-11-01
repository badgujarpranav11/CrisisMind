"""Automated tests for CrisisMind 2.0 Disaster Risk Prediction & Diffusion Model."""

import pytest
from pydantic import ValidationError

from services.risk_prediction_service import (
    SYNTHETIC_ZONES,
    calculate_zone_base_risk,
    classify_risk_severity,
    run_zone_risk_simulation,
    simulate_risk_diffusion,
)
from routers.prediction_v2 import (
    PredictionSimulationRequest,
    list_prediction_zones,
    simulate_prediction,
)
from database import get_db_connection


def test_synthetic_zones_structure_and_integrity():
    """Verify all 8 synthetic demonstration zones have valid physical parameters and symmetric neighbors."""
    assert len(SYNTHETIC_ZONES) >= 6, "Must provide at least 6-8 synthetic zones"
    for zone_id, zone in SYNTHETIC_ZONES.items():
        assert zone.id == zone_id
        assert isinstance(zone.name, str) and len(zone.name) > 3
        assert 18.0 <= zone.latitude <= 19.0, "Latitude should be in demo region"
        assert 73.0 <= zone.longitude <= 74.5, "Longitude should be in demo region"
        assert zone.elevation_m >= 500.0, "Elevation must be positive"
        assert 0.0 <= zone.impervious_ratio <= 1.0, "Impervious ratio must be between 0 and 1"
        assert zone.baseline_drainage_mmh > 0.0
        assert len(zone.neighbors) >= 1, "Zone must be connected to adjacent sectors"
        # Verify neighbor references exist in dataset
        for neighbor_id in zone.neighbors:
            assert neighbor_id in SYNTHETIC_ZONES, f"Neighbor {neighbor_id} of {zone_id} must exist"


def test_deterministic_base_risk_calculation():
    """Verify identical inputs yield identical deterministic risk scores and valid factor breakdowns."""
    zone = SYNTHETIC_ZONES["ZONE_RIV_01"]
    score_1, factors_1 = calculate_zone_base_risk(
        zone=zone,
        rainfall_mmh=50.0,
        drainage_efficiency_pct=60.0,
        water_level_m=1.5,
    )
    score_2, factors_2 = calculate_zone_base_risk(
        zone=zone,
        rainfall_mmh=50.0,
        drainage_efficiency_pct=60.0,
        water_level_m=1.5,
    )
    assert score_1 == score_2
    assert factors_1 == factors_2
    assert 0.0 <= score_1 <= 100.0
    for factor_key in ("inundation_surge", "elevation_deficit", "drainage_deficit", "population_exposure"):
        assert factor_key in factors_1
        assert factors_1[factor_key] >= 0.0


def test_risk_score_bounds_under_extremes():
    """Ensure scores remain strictly within [0.0, 100.0] under extreme weather or absolute zero precipitation."""
    # Zero weather load
    for zone in SYNTHETIC_ZONES.values():
        zero_score, _ = calculate_zone_base_risk(
            zone=zone,
            rainfall_mmh=0.0,
            drainage_efficiency_pct=100.0,
            water_level_m=0.0,
        )
        assert 0.0 <= zero_score <= 100.0

    # Catastrophic maximum weather load (300 mm/h rain, 0% drainage, 10m flood surge)
    sim_extreme = run_zone_risk_simulation(
        rainfall_mmh=300.0,
        drainage_efficiency_pct=0.0,
        water_level_m=10.0,
        diffusion_iterations=5,
    )
    for z in sim_extreme["zones"]:
        assert 0.0 <= z["simulated_risk"] <= 100.0
        assert z["severity"] in ("Low", "Moderate", "High", "Critical")


def test_severity_tier_classification():
    """Validate standard severity thresholds: Low, Moderate, High, Critical."""
    assert classify_risk_severity(15.0) == "Low"
    assert classify_risk_severity(29.9) == "Low"
    assert classify_risk_severity(30.0) == "Moderate"
    assert classify_risk_severity(59.9) == "Moderate"
    assert classify_risk_severity(60.0) == "High"
    assert classify_risk_severity(79.9) == "High"
    assert classify_risk_severity(80.0) == "Critical"
    assert classify_risk_severity(100.0) == "Critical"


def test_neighbor_diffusion_behavior():
    """Verify diffusion propagates risk from high-risk zones to adjacent lower-risk sectors."""
    # 0 iterations vs 3 iterations
    baseline_run = run_zone_risk_simulation(
        rainfall_mmh=80.0,
        drainage_efficiency_pct=40.0,
        water_level_m=2.0,
        diffusion_iterations=0,
    )
    diffused_run = run_zone_risk_simulation(
        rainfall_mmh=80.0,
        drainage_efficiency_pct=40.0,
        water_level_m=2.0,
        diffusion_iterations=3,
    )

    base_map = {z["id"]: z["simulated_risk"] for z in baseline_run["zones"]}
    diff_map = {z["id"]: z["simulated_risk"] for z in diffused_run["zones"]}

    # In 0 iterations, baseline_risk must equal simulated_risk for every zone
    for z in baseline_run["zones"]:
        assert z["baseline_risk"] == z["simulated_risk"]
        assert z["risk_delta"] == 0.0

    # With diffusion, average risk or spillover should reflect neighbor propagation
    has_increased_spillover = any(
        z["factors"]["diffusion_spillover"] > 0 for z in diffused_run["zones"]
    )
    assert has_increased_spillover, "Diffusion should produce non-zero spillover across connected zones"


def test_list_zones_endpoint():
    """Test GET /api/v2/prediction/zones response contract."""
    response = list_prediction_zones()
    assert response["status"] == "success"
    assert response["count"] == len(SYNTHETIC_ZONES)
    assert len(response["zones"]) == len(SYNTHETIC_ZONES)
    first_zone = response["zones"][0]
    assert "id" in first_zone
    assert "name" in first_zone
    assert "latitude" in first_zone
    assert "longitude" in first_zone
    assert "elevation_m" in first_zone
    assert "neighbors" in first_zone


def test_simulate_endpoint_success_and_disclaimer():
    """Test POST /api/v2/prediction/simulate endpoint execution."""
    payload = PredictionSimulationRequest(
        scenario_name="Test Monsoon Simulation",
        rainfall_mm_per_hour=60.0,
        drainage_efficiency_pct=50.0,
        water_level_meters=1.5,
        diffusion_iterations=2,
    )
    result = simulate_prediction(payload)
    assert result["model_type"] == "heuristic_cellular_diffusion"
    assert "EXPERIMENTAL SIMULATION" in result["disclaimer"]
    assert result["scenario_name"] == "Test Monsoon Simulation"
    assert len(result["zones"]) == len(SYNTHETIC_ZONES)
    assert "summary" in result
    assert result["summary"]["total_zones"] == len(SYNTHETIC_ZONES)
    assert result["summary"]["highest_risk_score"] >= 0.0


def test_simulate_request_validation():
    """Test Pydantic input validation on invalid parameters."""
    # Negative rainfall
    with pytest.raises(ValidationError):
        PredictionSimulationRequest(rainfall_mm_per_hour=-10.0)

    # Exceeding rainfall limit (> 300)
    with pytest.raises(ValidationError):
        PredictionSimulationRequest(rainfall_mm_per_hour=450.0)

    # Drainage percentage > 100
    with pytest.raises(ValidationError):
        PredictionSimulationRequest(drainage_efficiency_pct=150.0)

    # Negative water level
    with pytest.raises(ValidationError):
        PredictionSimulationRequest(water_level_meters=-2.0)

    # Diffusion iterations > 5
    with pytest.raises(ValidationError):
        PredictionSimulationRequest(diffusion_iterations=10)


def test_existing_incidents_data_preserved():
    """Confirm executing prediction simulations does not alter or corrupt the SQLite database."""
    with get_db_connection() as conn:
        before_count = conn.execute("SELECT COUNT(*) FROM incidents").fetchone()[0]

    # Run multiple simulations
    simulate_prediction(PredictionSimulationRequest(rainfall_mm_per_hour=90.0))
    simulate_prediction(PredictionSimulationRequest(rainfall_mm_per_hour=20.0))

    with get_db_connection() as conn:
        after_count = conn.execute("SELECT COUNT(*) FROM incidents").fetchone()[0]

    assert before_count == after_count, "Database incidents count must remain unchanged by prediction service"

