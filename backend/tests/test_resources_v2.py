"""Automated tests for CrisisMind 2.0 AI Resource Optimization and Multi-Objective Dispatch."""

import pytest
from pydantic import ValidationError

from services.risk_prediction_service import SYNTHETIC_ZONES
from services.resource_optimizer_v2 import (
    DISPATCH_HUBS,
    ResourcePool,
    calculate_zone_demand,
    optimize_emergency_resources,
)
from routers.resources_v2 import (
    ResourceOptimizationRequest,
    get_optimization_summary,
    run_optimization,
)
from database import get_db_connection


def test_resource_demand_calculation_and_prioritization():
    """Verify zone demand scales with simulated risk, population exposure, and elevation."""
    lowland_zone = SYNTHETIC_ZONES["ZONE_RIV_01"]  # Elev 510m, riverfront
    highland_zone = SYNTHETIC_ZONES["ZONE_HILL_08"]  # Elev 620m, upland ridge

    demand_lowland = calculate_zone_demand(
        zone_id="ZONE_RIV_01",
        zone=lowland_zone,
        simulated_risk=80.0,
        exposed_population=22400,
    )
    demand_highland = calculate_zone_demand(
        zone_id="ZONE_HILL_08",
        zone=highland_zone,
        simulated_risk=20.0,
        exposed_population=2400,
    )

    # Lowland flooded zone must have higher priority and demand boats
    assert demand_lowland["priority_score"] > demand_highland["priority_score"]
    assert demand_lowland["demand"]["rescue_boats"] > 0
    # Highland zone must require 0 rescue boats
    assert demand_highland["demand"]["rescue_boats"] == 0
    assert demand_lowland["demand"]["ambulances"] >= demand_highland["demand"]["ambulances"]


def test_deterministic_resource_optimization_results():
    """Verify identical environmental and pool parameters produce identical deterministic allocations."""
    run_1 = optimize_emergency_resources(
        rainfall_mmh=70.0,
        water_level_m=2.0,
        drainage_efficiency_pct=50.0,
        diffusion_iterations=2,
    )
    run_2 = optimize_emergency_resources(
        rainfall_mmh=70.0,
        water_level_m=2.0,
        drainage_efficiency_pct=50.0,
        diffusion_iterations=2,
    )

    assert run_1["comparison"] == run_2["comparison"]
    assert run_1["baseline_strategy"]["total_allocated"] == run_2["baseline_strategy"]["total_allocated"]
    assert run_1["optimized_strategy"]["total_allocated"] == run_2["optimized_strategy"]["total_allocated"]
    assert run_1["optimized_strategy"]["demand_coverage_pct"] == run_2["optimized_strategy"]["demand_coverage_pct"]


def test_resource_stockpile_capacity_constraints():
    """Verify allocations strictly respect stockpile resource limits under extreme demand."""
    pool_limits = {
        "rescue_teams": 15,
        "ambulances": 20,
        "rescue_boats": 10,
        "supply_units": 25,
        "shelter_capacity": 3000,
    }

    result = optimize_emergency_resources(
        rainfall_mmh=180.0,  # Catastrophic demand load
        water_level_m=4.5,
        drainage_efficiency_pct=20.0,
        diffusion_iterations=4,
        custom_pool=pool_limits,
    )

    for strat_key in ("baseline_strategy", "optimized_strategy"):
        allocated = result[strat_key]["total_allocated"]
        assert allocated["rescue_teams"] <= pool_limits["rescue_teams"]
        assert allocated["ambulances"] <= pool_limits["ambulances"]
        assert allocated["rescue_boats"] <= pool_limits["rescue_boats"]
        assert allocated["supply_units"] <= pool_limits["supply_units"]
        assert allocated["shelter_capacity"] <= pool_limits["shelter_capacity"]


def test_shelter_capacity_respects_flood_inundation():
    """Verify shelter allocation does not exceed verified dry shelter capacity from Digital Twin."""
    result = optimize_emergency_resources(
        rainfall_mmh=120.0,
        water_level_m=3.5,
        drainage_efficiency_pct=30.0,
        diffusion_iterations=3,
    )

    usable_shelters = result["resource_pool"]["usable_shelter_capacity"]
    opt_shelter_alloc = result["optimized_strategy"]["total_allocated"]["shelter_capacity"]

    assert opt_shelter_alloc <= usable_shelters, "Optimized allocation cannot exceed usable dry shelters"


def test_baseline_versus_optimized_comparison():
    """Verify optimized strategy achieves higher priority-weighted coverage and lower transit delay."""
    result = optimize_emergency_resources(
        rainfall_mmh=65.0,
        water_level_m=1.9,
        drainage_efficiency_pct=55.0,
        diffusion_iterations=2,
    )

    baseline = result["baseline_strategy"]
    optimized = result["optimized_strategy"]

    # Coverage improvement
    assert optimized["demand_coverage_pct"] >= baseline["demand_coverage_pct"]
    assert result["comparison"]["coverage_improvement_pct"] >= 0.0

    # Simulated travel detour cost savings
    assert optimized["total_simulated_travel_km"] <= baseline["total_simulated_travel_km"]
    assert result["comparison"]["travel_km_saved"] >= 0.0


def test_unmet_demand_calculation():
    """Verify unmet demand is correctly computed when requests exceed available assets."""
    scarce_pool = {
        "rescue_teams": 4,
        "ambulances": 4,
        "rescue_boats": 2,
        "supply_units": 5,
        "shelter_capacity": 500,
    }

    result = optimize_emergency_resources(
        rainfall_mmh=90.0,
        water_level_m=2.5,
        drainage_efficiency_pct=40.0,
        diffusion_iterations=3,
        custom_pool=scarce_pool,
    )

    unmet = result["optimized_strategy"]["unmet_demand"]
    assert unmet["rescue_teams"] > 0
    assert unmet["ambulances"] > 0
    assert unmet["supply_units"] > 0
    assert unmet["shelter_capacity"] > 0


def test_road_disruption_impacts_simulated_travel_cost():
    """Verify severe road disruption causes baseline travel cost to spike due to unrouted delays."""
    # Mild rain (all roads open)
    mild = optimize_emergency_resources(rainfall_mmh=15.0, water_level_m=0.3, drainage_efficiency_pct=90.0, diffusion_iterations=0)
    # Severe flood (multiple bridges & causeways overtopped)
    flooded = optimize_emergency_resources(rainfall_mmh=140.0, water_level_m=3.8, drainage_efficiency_pct=25.0, diffusion_iterations=3)

    assert flooded["baseline_strategy"]["total_simulated_travel_km"] > mild["baseline_strategy"]["total_simulated_travel_km"]


def test_resource_optimization_api_endpoints():
    """Verify POST /api/v2/resources/optimize and GET /api/v2/resources/optimization-summary."""
    # Summary endpoint
    summary = get_optimization_summary()
    assert summary["status"] == "success"
    assert "summary" in summary
    assert summary["baseline_coverage_pct"] > 0.0
    assert summary["optimized_coverage_pct"] > 0.0
    assert len(summary["dispatch_hubs"]) == len(DISPATCH_HUBS)
    assert "SIMULATED RESOURCE ALLOCATION" in summary["disclaimer"]

    # POST optimization endpoint
    req = ResourceOptimizationRequest(
        rainfall_mm_per_hour=55.0,
        water_level_meters=1.6,
        drainage_efficiency_pct=65.0,
        diffusion_iterations=2,
    )
    response = run_optimization(req)
    assert response["model_type"] == "multi_objective_resource_optimization"
    assert "baseline_strategy" in response
    assert "optimized_strategy" in response
    assert len(response["zones_demand"]) == 8


def test_resource_optimization_input_validation():
    """Verify input validation on negative or out-of-range parameters."""
    with pytest.raises(ValidationError):
        ResourceOptimizationRequest(rainfall_mm_per_hour=-10.0)

    with pytest.raises(ValidationError):
        ResourceOptimizationRequest(rainfall_mm_per_hour=350.0)

    with pytest.raises(ValidationError):
        ResourceOptimizationRequest(water_level_meters=-1.0)

    with pytest.raises(ValidationError):
        ResourceOptimizationRequest(drainage_efficiency_pct=150.0)

    with pytest.raises(ValidationError):
        ResourceOptimizationRequest(diffusion_iterations=10)


def test_incidents_data_unaffected_by_resource_optimization():
    """Confirm executing resource optimizations never alters or corrupts database incidents."""
    with get_db_connection() as conn:
        before_count = conn.execute("SELECT COUNT(*) FROM incidents").fetchone()[0]

    run_optimization(ResourceOptimizationRequest(rainfall_mm_per_hour=85.0))
    get_optimization_summary()

    with get_db_connection() as conn:
        after_count = conn.execute("SELECT COUNT(*) FROM incidents").fetchone()[0]

    assert before_count == after_count, "Database incidents count must remain unaltered"
