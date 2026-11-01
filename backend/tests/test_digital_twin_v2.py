"""Automated tests for CrisisMind 2.0 Digital Twin City Infrastructure Sandbox."""

import pytest
from pydantic import ValidationError

from services.risk_prediction_service import SYNTHETIC_ZONES
from services.digital_twin_service import (
    SYNTHETIC_INFRASTRUCTURE,
    SYNTHETIC_ROADS,
    evaluate_digital_twin_simulation,
    get_city_infrastructure_model,
)
from routers.digital_twin_v2 import (
    DigitalTwinSimulateRequest,
    SaveScenarioRequest,
    create_scenario,
    get_city_topology,
    get_scenario,
    get_scenarios,
    simulate_digital_twin,
)
from database import get_db_connection


def test_digital_twin_city_zones_consistency_with_phase_1():
    """Verify Digital Twin reuses the exact same 8 zones from Phase 1 risk prediction."""
    city_model = get_city_topology()
    assert city_model["status"] == "success"
    assert city_model["zones_count"] == 8
    zone_ids = [z["id"] for z in city_model["zones"]]
    assert set(zone_ids) == set(SYNTHETIC_ZONES.keys()), "Must match Phase 1 zone IDs"

    for z in city_model["zones"]:
        orig = SYNTHETIC_ZONES[z["id"]]
        assert z["latitude"] == orig.latitude
        assert z["longitude"] == orig.longitude
        assert z["elevation_m"] == orig.elevation_m
        assert z["population"] == orig.population_density


def test_infrastructure_and_road_geometry_validity():
    """Verify all infrastructure assets and roads reference existing city zones and valid coordinates."""
    city_model = get_city_topology()
    assert len(SYNTHETIC_INFRASTRUCTURE) >= 12
    assert len(SYNTHETIC_ROADS) >= 10

    valid_zone_ids = set(SYNTHETIC_ZONES.keys())

    # Infrastructure checks
    for asset in SYNTHETIC_INFRASTRUCTURE.values():
        assert asset.zone_id in valid_zone_ids, f"Asset {asset.id} references invalid zone {asset.zone_id}"
        assert 18.0 <= asset.latitude <= 19.0
        assert 73.0 <= asset.longitude <= 74.5
        assert asset.capacity > 0
        assert asset.category in ("hospital", "shelter", "bridge", "fire_station", "rescue_center")

    # Road checks
    for road in SYNTHETIC_ROADS:
        assert road.source_zone_id in valid_zone_ids
        assert road.target_zone_id in valid_zone_ids
        assert road.source_zone_id != road.target_zone_id
        assert road.distance_km > 0.0
        assert road.flood_water_threshold_m > 0.0


def test_deterministic_digital_twin_simulation():
    """Ensure identical environmental parameters yield identical deterministic infrastructure evaluations."""
    run_1 = evaluate_digital_twin_simulation(
        rainfall_mmh=60.0,
        water_level_m=1.8,
        drainage_efficiency_pct=50.0,
        diffusion_iterations=2,
    )
    run_2 = evaluate_digital_twin_simulation(
        rainfall_mmh=60.0,
        water_level_m=1.8,
        drainage_efficiency_pct=50.0,
        diffusion_iterations=2,
    )

    assert run_1["summary"] == run_2["summary"]
    assert run_1["comparison"] == run_2["comparison"]
    assert len(run_1["roads"]) == len(run_2["roads"])
    for r1, r2 in zip(run_1["roads"], run_2["roads"]):
        assert r1["id"] == r2["id"]
        assert r1["status"] == r2["status"]
        assert r1["passability_pct"] == r2["passability_pct"]


def test_population_exposure_boundaries():
    """Verify simulated exposed population is bounded within [0, total_population]."""
    total_pop = sum(z.population_density for z in SYNTHETIC_ZONES.values())
    assert total_pop == 206000

    # Low flood load
    mild = evaluate_digital_twin_simulation(
        rainfall_mmh=5.0,
        water_level_m=0.1,
        drainage_efficiency_pct=100.0,
        diffusion_iterations=0,
    )
    assert 0 <= mild["summary"]["simulated_exposed_population"] <= total_pop

    # Severe flood load
    severe = evaluate_digital_twin_simulation(
        rainfall_mmh=180.0,
        water_level_m=4.5,
        drainage_efficiency_pct=20.0,
        diffusion_iterations=4,
    )
    assert 0 <= severe["summary"]["simulated_exposed_population"] <= total_pop
    assert severe["summary"]["simulated_exposed_population"] > mild["summary"]["simulated_exposed_population"]


def test_road_and_bridge_disruption_rules():
    """Verify low-lying bridges and roads are disrupted when water surge exceeds threshold."""
    # Low water level (0.5m) -> Bund Garden Bridge and causeway remain open
    safe_run = evaluate_digital_twin_simulation(
        rainfall_mmh=20.0,
        water_level_m=0.5,
        drainage_efficiency_pct=90.0,
        diffusion_iterations=1,
    )
    road_01_safe = next(r for r in safe_run["roads"] if r["id"] == "ROAD_01")
    assert road_01_safe["status"] in ("open", "caution")

    # High water level (3.0m) -> Exceeds 1.5m threshold of ROAD_01 (Riverfront causeway)
    flooded_run = evaluate_digital_twin_simulation(
        rainfall_mmh=100.0,
        water_level_m=3.0,
        drainage_efficiency_pct=30.0,
        diffusion_iterations=3,
    )
    road_01_flooded = next(r for r in flooded_run["roads"] if r["id"] == "ROAD_01")
    assert road_01_flooded["status"] == "disrupted"
    assert road_01_flooded["passability_pct"] == 0

    # Bridge check: Bund Garden Bridge (threshold 2.0m) should be closed_submerged at 3.0m
    bridge_01 = next(a for a in flooded_run["infrastructure"] if a["id"] == "BRIDGE_01")
    assert bridge_01["status"] == "closed_submerged"


def test_scenario_save_and_retrieve_sqlite_lifecycle():
    """Verify POST and GET /api/v2/digital-twin/scenarios saves and loads from SQLite."""
    scenario_payload = SaveScenarioRequest(
        name="Automated Test Monsoon Scenario",
        description="Testing SQLite persistence for Digital Twin runs",
        rainfall_mm_per_hour=75.0,
        water_level_meters=2.0,
        drainage_efficiency_pct=60.0,
        diffusion_iterations=2,
        results_summary={
            "affected_zones_count": 4,
            "disrupted_roads_count": 3,
            "simulated_exposed_population": 94000,
        },
    )

    save_response = create_scenario(scenario_payload)
    assert save_response["status"] == "success"
    scenario_id = save_response["scenario"]["id"]
    assert scenario_id > 0

    # Fetch list
    list_response = get_scenarios(limit=10)
    assert list_response["status"] == "success"
    assert any(s["id"] == scenario_id for s in list_response["scenarios"])

    # Fetch single
    single_response = get_scenario(scenario_id)
    assert single_response["status"] == "success"
    fetched = single_response["scenario"]
    assert fetched["name"] == "Automated Test Monsoon Scenario"
    assert fetched["rainfall_mm_per_hour"] == 75.0
    assert fetched["results_summary"]["disrupted_roads_count"] == 3


def test_digital_twin_input_validation():
    """Verify boundary checks on rainfall, water level, drainage, and diffusion."""
    with pytest.raises(ValidationError):
        DigitalTwinSimulateRequest(rainfall_mm_per_hour=-5.0)

    with pytest.raises(ValidationError):
        DigitalTwinSimulateRequest(rainfall_mm_per_hour=400.0)

    with pytest.raises(ValidationError):
        DigitalTwinSimulateRequest(water_level_meters=-1.0)

    with pytest.raises(ValidationError):
        DigitalTwinSimulateRequest(drainage_efficiency_pct=120.0)

    with pytest.raises(ValidationError):
        DigitalTwinSimulateRequest(diffusion_iterations=8)


def test_database_incidents_preserved_during_digital_twin_operations():
    """Ensure Digital Twin simulation and scenario storage never touch or delete incident records."""
    with get_db_connection() as conn:
        before_count = conn.execute("SELECT COUNT(*) FROM incidents").fetchone()[0]

    # Execute simulation
    simulate_digital_twin(DigitalTwinSimulateRequest(rainfall_mm_per_hour=80.0))

    # Save a scenario
    create_scenario(SaveScenarioRequest(
        name="Data Safety Check Scenario",
        rainfall_mm_per_hour=50.0,
        water_level_meters=1.0,
        drainage_efficiency_pct=70.0,
        diffusion_iterations=1,
    ))

    with get_db_connection() as conn:
        after_count = conn.execute("SELECT COUNT(*) FROM incidents").fetchone()[0]

    assert before_count == after_count, "Database incidents count must remain completely unaltered"
