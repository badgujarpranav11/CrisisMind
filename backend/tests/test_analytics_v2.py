"""Unit and integration tests for CrisisMind 2.0 Smart Analytics Service & Router."""

import csv
import io
import pytest
from fastapi import HTTPException

from database import (
    get_db_connection,
    list_digital_twin_scenarios,
    save_digital_twin_scenario,
)
from routers.analytics_v2 import (
    analytics_summary,
    compare_scenarios,
    export_analytics,
    list_scenarios,
    resource_analytics,
    zone_analytics,
)
from services.analytics_service import (
    compare_saved_scenarios,
    export_analytics_csv,
    get_analytics_summary,
    get_real_incidents_summary,
    get_resource_analytics,
    get_saved_scenarios_analytics,
    get_stored_database_counts,
    get_zone_risk_analytics,
)


def test_get_stored_database_counts():
    """Verify that database table counts are accurately retrieved."""
    counts = get_stored_database_counts()
    assert isinstance(counts, dict)
    assert "incidents" in counts
    assert "resources" in counts
    assert "digital_twin_scenarios" in counts
    assert "volunteers" in counts
    assert counts["incidents"] >= 0
    assert counts["resources"] >= 0


def test_get_real_incidents_summary():
    """Verify stored incident statistics computation."""
    summary = get_real_incidents_summary()
    assert isinstance(summary, dict)
    assert "has_records" in summary
    if summary["has_records"]:
        assert summary["total_incidents"] > 0
        assert summary["average_crisis_score"] is not None
        assert isinstance(summary["severity_distribution"], dict)
        assert isinstance(summary["disaster_distribution"], dict)


def test_api_analytics_summary_empty_or_existing():
    """Test analytics_summary endpoint returns valid structure."""
    data = analytics_summary(scenario_id=None)
    assert "status" in data
    assert data["status"] in ("ready", "no_scenarios_saved")
    assert "database_counts" in data
    assert "real_incidents" in data
    assert "simulated_metrics" in data


def test_api_analytics_scenarios_list():
    """Test list_scenarios returns a valid scenarios list."""
    data = list_scenarios(limit=10)
    assert "has_data" in data
    assert "total_saved" in data
    assert "scenarios" in data
    assert isinstance(data["scenarios"], list)


def test_analytics_with_saved_scenario_lifecycle():
    """Test analytics calculations with an explicitly saved Digital Twin scenario."""
    counts_before = get_stored_database_counts()

    # Save a test scenario
    test_scenario = save_digital_twin_scenario(
        name="Test Analytical Typhoon Scenario",
        description="Integration test scenario for Analytics Module",
        rainfall_mm_per_hour=75.0,
        water_level_meters=2.2,
        drainage_efficiency_pct=50.0,
        diffusion_iterations=2,
        results_summary={"affected_zones_count": 3, "disrupted_roads_count": 2},
    )
    scen_id = test_scenario["id"]
    assert scen_id is not None

    try:
        # 1. Test Summary for this specific scenario
        sum_data = analytics_summary(scenario_id=scen_id)
        assert sum_data["status"] == "ready"
        metrics = sum_data["simulated_metrics"]
        assert metrics["active_scenario_id"] == scen_id
        assert metrics["average_simulated_risk"] > 0
        assert metrics["maximum_simulated_risk"] >= metrics["average_simulated_risk"]
        assert metrics["highest_risk_zone"]["id"].startswith("ZONE_")
        assert metrics["optimized_coverage_pct"] > 0
        assert metrics["unmet_simulated_demand_count"] >= 0

        # 2. Test Zone Risk Analytics
        z_data = zone_analytics(scenario_id=scen_id)
        assert z_data["status"] == "ready"
        assert z_data["total_zones_analyzed"] == 8
        assert "severity_distribution" in z_data
        assert z_data["risk_metrics"]["maximum_risk"] <= 100.0
        assert z_data["risk_metrics"]["minimum_risk"] >= 0.0

        # Test Zone Filter
        zf_data = zone_analytics(scenario_id=scen_id, zone_id="ZONE_RIV_01")
        assert zf_data["total_zones_analyzed"] == 1
        assert zf_data["zones"][0]["id"] == "ZONE_RIV_01"

        # 3. Test Resource Analytics
        r_data = resource_analytics(scenario_id=scen_id)
        assert r_data["status"] == "ready"
        assert "categories" in r_data
        assert len(r_data["categories"]) == 5  # rescue_teams, ambulances, boats, supplies, shelter
        for cat in r_data["categories"]:
            assert cat["stockpile_capacity"] >= 0
            assert cat["total_demanded"] >= 0
            assert cat["allocated_optimized"] >= 0
            assert cat["unmet_demand"] >= 0
            assert 0.0 <= cat["utilization_pct"] <= 100.0

        # 4. Test CSV Export with Scenario
        res_csv = export_analytics(scenario_id=scen_id)
        assert res_csv.media_type.startswith("text/csv")
        csv_text = res_csv.body.decode("utf-8")
        reader = csv.reader(io.StringIO(csv_text))
        rows = list(reader)
        assert len(rows) == 9  # 1 header + 8 zones
        assert rows[0][0] == "Scenario_ID"
        assert rows[1][0] == str(scen_id)

    finally:
        # Clean up test scenario to preserve existing database state
        with get_db_connection() as conn:
            conn.execute("DELETE FROM digital_twin_scenarios WHERE id = ?", (scen_id,))
            conn.commit()

    # Verify counts restored
    counts_after = get_stored_database_counts()
    assert counts_after["digital_twin_scenarios"] == counts_before["digital_twin_scenarios"]
    assert counts_after["incidents"] == counts_before["incidents"]


def test_scenario_comparison_endpoint():
    """Test comparing two saved scenarios side-by-side."""
    s1 = save_digital_twin_scenario(
        name="Mild Weather Baseline",
        description="Scenario 1 for comparison",
        rainfall_mm_per_hour=30.0,
        water_level_meters=0.8,
        drainage_efficiency_pct=80.0,
        diffusion_iterations=1,
        results_summary={},
    )
    s2 = save_digital_twin_scenario(
        name="Severe Monsoonal Surge",
        description="Scenario 2 for comparison",
        rainfall_mm_per_hour=110.0,
        water_level_meters=3.1,
        drainage_efficiency_pct=35.0,
        diffusion_iterations=3,
        results_summary={},
    )

    try:
        data = compare_scenarios(scenario_id_1=s1["id"], scenario_id_2=s2["id"])
        assert data["status"] == "ready"
        assert data["scenario_1"]["id"] == s1["id"]
        assert data["scenario_2"]["id"] == s2["id"]
        assert data["deltas"]["rainfall_delta_mmh"] == 80.0
        assert len(data["zone_comparisons"]) == 8
        avg_delta = sum(z["delta_risk"] for z in data["zone_comparisons"]) / 8.0
        assert avg_delta > 0.0

    finally:
        with get_db_connection() as conn:
            conn.execute("DELETE FROM digital_twin_scenarios WHERE id IN (?, ?)", (s1["id"], s2["id"]))
            conn.commit()


def test_invalid_filters_and_missing_scenario():
    """Verify HTTPException 404 for invalid scenario IDs or zone names."""
    with pytest.raises(HTTPException) as exc_info:
        analytics_summary(scenario_id=999999)
    assert exc_info.value.status_code == 404

    s = save_digital_twin_scenario(
        name="Zone Filter Test",
        rainfall_mm_per_hour=40.0,
        water_level_meters=1.0,
        drainage_efficiency_pct=70.0,
        diffusion_iterations=1,
        results_summary={},
    )
    try:
        with pytest.raises(HTTPException) as exc_zone:
            zone_analytics(scenario_id=s["id"], zone_id="NON_EXISTENT_ZONE")
        assert exc_zone.value.status_code == 404
    finally:
        with get_db_connection() as conn:
            conn.execute("DELETE FROM digital_twin_scenarios WHERE id = ?", (s["id"],))
            conn.commit()


def test_csv_export_fallback_incidents():
    """Verify that when no scenario_id is passed and 0 scenarios exist, CSV exports real incidents."""
    csv_content = export_analytics_csv(scenario_id=None)
    assert isinstance(csv_content, str)
    assert len(csv_content) > 0
    first_line = csv_content.splitlines()[0]
    assert ("Scenario_ID" in first_line) or ("Incident_ID" in first_line)


def test_database_immutability():
    """Verify all analytics operations are read-only and preserve database records."""
    counts_start = get_stored_database_counts()

    _ = analytics_summary(scenario_id=None)
    _ = list_scenarios(limit=10)
    _ = zone_analytics(scenario_id=None)
    _ = resource_analytics(scenario_id=None)
    _ = export_analytics(scenario_id=None)

    counts_end = get_stored_database_counts()
    assert counts_start == counts_end
