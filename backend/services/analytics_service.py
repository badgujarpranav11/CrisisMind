"""CrisisMind 2.0 - Smart Analytics Service.

Aggregates, computes, and formats read-only analytics from stored database records
and simulated Digital Twin scenarios.

DISCLAIMER:
ANALYTICS ENGINE FOR DECISION SUPPORT & SIMULATION AUDITABILITY.
Metrics reflect stored database records and deterministic simulation models.
No fabricated historical records or unverified field measurements.
"""

from datetime import datetime, timezone
import io
import csv
from typing import Any

from database import (
    get_all_resources,
    get_db_connection,
    get_digital_twin_scenario_by_id,
    list_digital_twin_scenarios,
)
from services.digital_twin_service import (
    SYNTHETIC_INFRASTRUCTURE,
    SYNTHETIC_ROADS,
    evaluate_digital_twin_simulation,
)
from services.resource_optimizer_v2 import optimize_emergency_resources
from services.risk_prediction_service import SYNTHETIC_ZONES


def get_stored_database_counts() -> dict[str, int]:
    """Retrieve raw row counts from SQLite tables for auditability."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        incident_count = cursor.execute("SELECT COUNT(*) FROM incidents").fetchone()[0]
        resource_count = cursor.execute("SELECT COUNT(*) FROM resources").fetchone()[0]
        scenario_count = cursor.execute("SELECT COUNT(*) FROM digital_twin_scenarios").fetchone()[0]
        volunteer_count = cursor.execute("SELECT COUNT(*) FROM volunteers").fetchone()[0]
        cluster_count = cursor.execute("SELECT COUNT(*) FROM clusters").fetchone()[0]

    return {
        "incidents": incident_count,
        "resources": resource_count,
        "digital_twin_scenarios": scenario_count,
        "volunteers": volunteer_count,
        "clusters": cluster_count,
    }


def get_real_incidents_summary() -> dict[str, Any]:
    """Calculate summary statistics over genuine stored incidents in SQLite."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT disaster, severity, crisis_score, status, created_at
            FROM incidents
            ORDER BY id DESC
        """)
        rows = cursor.fetchall()

    if not rows:
        return {
            "has_records": False,
            "total_incidents": 0,
            "average_crisis_score": None,
            "severity_distribution": {},
            "disaster_distribution": {},
        }

    scores = [r["crisis_score"] for r in rows if r["crisis_score"] is not None]
    avg_score = round(sum(scores) / max(1, len(scores)), 1) if scores else 0.0

    sev_dist: dict[str, int] = {}
    dis_dist: dict[str, int] = {}

    for r in rows:
        sev = r["severity"] or "Unknown"
        dis = r["disaster"] or "General"
        sev_dist[sev] = sev_dist.get(sev, 0) + 1
        dis_dist[dis] = dis_dist.get(dis, 0) + 1

    return {
        "has_records": True,
        "total_incidents": len(rows),
        "average_crisis_score": avg_score,
        "severity_distribution": sev_dist,
        "disaster_distribution": dis_dist,
    }


def get_saved_scenarios_analytics(limit: int = 50) -> dict[str, Any]:
    """Retrieve saved Digital Twin scenarios and aggregate scenario-level telemetry."""
    scenarios = list_digital_twin_scenarios(limit=limit)

    if not scenarios:
        return {
            "has_data": False,
            "total_saved": 0,
            "scenarios": [],
            "message": "No Digital Twin scenarios currently saved in SQLite. Run and save a simulation in Digital Twin Lab to view scenario analytics.",
        }

    rainfalls = [s["rainfall_mm_per_hour"] for s in scenarios]
    waters = [s["water_level_meters"] for s in scenarios]
    drainages = [s["drainage_efficiency_pct"] for s in scenarios]

    avg_rainfall = round(sum(rainfalls) / len(rainfalls), 1)
    avg_water = round(sum(waters) / len(waters), 2)
    avg_drainage = round(sum(drainages) / len(drainages), 1)

    return {
        "has_data": True,
        "total_saved": len(scenarios),
        "summary": {
            "average_rainfall_mmh": avg_rainfall,
            "average_water_level_m": avg_water,
            "average_drainage_pct": avg_drainage,
            "newest_scenario_date": scenarios[0]["created_at"],
            "oldest_scenario_date": scenarios[-1]["created_at"],
        },
        "scenarios": scenarios,
    }


def resolve_active_scenario(scenario_id: int | None = None) -> tuple[dict[str, Any] | None, str | None]:
    """Helper to resolve a scenario by ID or pick the latest saved scenario.
    
    Returns (scenario_dict, error_message).
    """
    if scenario_id is not None and isinstance(scenario_id, int):
        scenario = get_digital_twin_scenario_by_id(scenario_id)
        if not scenario:
            return None, f"Scenario with ID {scenario_id} was not found in database."
        return scenario, None

    # Try to load the most recent saved scenario
    scenarios = list_digital_twin_scenarios(limit=1)
    if scenarios:
        return scenarios[0], None

    return None, None


def get_analytics_summary(scenario_id: int | None = None) -> dict[str, Any]:
    """Build high-level KPI cards and overview metrics for the Smart Analytics Dashboard."""
    db_counts = get_stored_database_counts()
    incidents_meta = get_real_incidents_summary()
    scenario, err = resolve_active_scenario(scenario_id)

    if err:
        return {
            "status": "error",
            "message": err,
            "database_counts": db_counts,
            "real_incidents": incidents_meta,
            "simulated_metrics": None,
        }

    if not scenario:
        return {
            "status": "no_scenarios_saved",
            "message": "Zero saved scenarios available. Showing stored incident telemetry. Save a scenario in Digital Twin Lab to unlock simulated analytics.",
            "database_counts": db_counts,
            "real_incidents": incidents_meta,
            "simulated_metrics": {
                "active_scenario_id": None,
                "active_scenario_name": None,
                "total_saved_scenarios": 0,
                "average_simulated_risk": None,
                "maximum_simulated_risk": None,
                "highest_risk_zone": None,
                "demand_coverage_pct": None,
                "unmet_simulated_demand_count": None,
                "affected_zones_count": None,
                "disrupted_roads_count": None,
                "compromised_hospitals_count": None,
            },
        }

    # Evaluate digital twin simulation using scenario's exact stored parameters
    dt_res = evaluate_digital_twin_simulation(
        rainfall_mmh=scenario["rainfall_mm_per_hour"],
        water_level_m=scenario["water_level_meters"],
        drainage_efficiency_pct=scenario["drainage_efficiency_pct"],
        diffusion_iterations=scenario["diffusion_iterations"],
    )

    opt_res = optimize_emergency_resources(
        rainfall_mmh=scenario["rainfall_mm_per_hour"],
        water_level_m=scenario["water_level_meters"],
        drainage_efficiency_pct=scenario["drainage_efficiency_pct"],
        diffusion_iterations=scenario["diffusion_iterations"],
    )

    zones = dt_res["zones"]
    risks = [z["simulated_risk"] for z in zones]
    avg_risk = round(sum(risks) / len(risks), 1) if risks else 0.0
    max_risk = max(risks) if risks else 0.0

    highest_zone = max(zones, key=lambda z: z["simulated_risk"]) if zones else None

    # Unmet demand total across mobile units
    opt_strategy = opt_res["optimized_strategy"]
    unmet_counts = opt_strategy["unmet_demand"]
    total_unmet = sum(unmet_counts.values())

    return {
        "status": "ready",
        "database_counts": db_counts,
        "real_incidents": incidents_meta,
        "simulated_metrics": {
            "active_scenario_id": scenario["id"],
            "active_scenario_name": scenario["name"],
            "active_scenario_created_at": scenario["created_at"],
            "parameters": {
                "rainfall_mm_per_hour": scenario["rainfall_mm_per_hour"],
                "water_level_meters": scenario["water_level_meters"],
                "drainage_efficiency_pct": scenario["drainage_efficiency_pct"],
                "diffusion_iterations": scenario["diffusion_iterations"],
            },
            "total_saved_scenarios": db_counts["digital_twin_scenarios"],
            "average_simulated_risk": avg_risk,
            "maximum_simulated_risk": max_risk,
            "highest_risk_zone": {
                "id": highest_zone["id"],
                "name": highest_zone["name"],
                "simulated_risk": highest_zone["simulated_risk"],
                "severity": highest_zone["severity"],
            } if highest_zone else None,
            "baseline_coverage_pct": opt_res["baseline_strategy"]["demand_coverage_pct"],
            "optimized_coverage_pct": opt_strategy["demand_coverage_pct"],
            "coverage_improvement_pct": opt_res["comparison"]["coverage_improvement_pct"],
            "unmet_simulated_demand_count": total_unmet,
            "affected_zones_count": dt_res["summary"]["affected_zones_count"],
            "disrupted_roads_count": dt_res["summary"]["disrupted_roads_count"],
            "compromised_hospitals_count": dt_res["summary"]["compromised_hospitals_count"],
            "available_shelters_count": dt_res["summary"]["available_shelters_count"],
            "available_shelter_capacity": dt_res["summary"]["available_shelter_capacity"],
        },
    }


def get_zone_risk_analytics(
    scenario_id: int | None = None,
    zone_id: str | None = None,
) -> dict[str, Any]:
    """Compute zone-level disaster risk distribution and topographic metrics."""
    scenario, err = resolve_active_scenario(scenario_id)

    if err:
        return {"status": "error", "message": err, "has_data": False}

    if not scenario:
        return {
            "status": "no_scenarios_saved",
            "message": "Zero saved scenarios available in database.",
            "has_data": False,
            "total_saved_scenarios": 0,
            "zones": [],
            "severity_distribution": {"Low": 0, "Moderate": 0, "High": 0, "Critical": 0},
            "risk_metrics": None,
        }

    dt_res = evaluate_digital_twin_simulation(
        rainfall_mmh=scenario["rainfall_mm_per_hour"],
        water_level_m=scenario["water_level_meters"],
        drainage_efficiency_pct=scenario["drainage_efficiency_pct"],
        diffusion_iterations=scenario["diffusion_iterations"],
    )

    all_zones = dt_res["zones"]

    # Filter by zone_id if specified
    if zone_id and isinstance(zone_id, str):
        target_id = zone_id.strip().upper()
        filtered_zones = [z for z in all_zones if z["id"].upper() == target_id]
        if not filtered_zones:
            return {
                "status": "error",
                "message": f"Zone '{zone_id}' not found among the 8 synthetic city zones.",
                "has_data": False,
            }
        zones_to_analyze = filtered_zones
    else:
        zones_to_analyze = all_zones

    # Distribution counts
    sev_counts = {"Low": 0, "Moderate": 0, "High": 0, "Critical": 0}
    for z in all_zones:
        sev = z["severity"]
        if sev in sev_counts:
            sev_counts[sev] += 1

    all_risks = [z["simulated_risk"] for z in zones_to_analyze]
    avg_risk = round(sum(all_risks) / len(all_risks), 1) if all_risks else 0.0
    max_risk = max(all_risks) if all_risks else 0.0
    min_risk = min(all_risks) if all_risks else 0.0

    return {
        "status": "ready",
        "has_data": True,
        "scenario_id": scenario["id"],
        "scenario_name": scenario["name"],
        "filter_zone_id": zone_id,
        "total_zones_analyzed": len(zones_to_analyze),
        "severity_distribution": sev_counts,
        "risk_metrics": {
            "average_risk": avg_risk,
            "maximum_risk": max_risk,
            "minimum_risk": min_risk,
        },
        "zones": zones_to_analyze,
    }


def get_resource_analytics(
    scenario_id: int | None = None,
    zone_id: str | None = None,
) -> dict[str, Any]:
    """Compute resource demand, allocation, utilization, and unmet demand analytics."""
    stored_resources = get_all_resources()
    scenario, err = resolve_active_scenario(scenario_id)

    if err:
        return {"status": "error", "message": err, "has_data": False}

    if not scenario:
        return {
            "status": "no_scenarios_saved",
            "message": "Zero saved scenarios available in database.",
            "has_data": False,
            "stored_resources_inventory": {
                "total_units": len(stored_resources),
                "types": {
                    r["type"]: sum(1 for item in stored_resources if item["type"] == r["type"])
                    for r in stored_resources
                },
            },
            "dispatch_analytics": None,
        }

    opt_res = optimize_emergency_resources(
        rainfall_mmh=scenario["rainfall_mm_per_hour"],
        water_level_m=scenario["water_level_meters"],
        drainage_efficiency_pct=scenario["drainage_efficiency_pct"],
        diffusion_iterations=scenario["diffusion_iterations"],
    )

    base = opt_res["baseline_strategy"]
    opt = opt_res["optimized_strategy"]
    pool = opt_res["resource_pool"]

    # If zone_id is requested, extract zone demand and allocation
    zone_demand_data = None
    if zone_id and isinstance(zone_id, str):
        target_id = zone_id.strip().upper()
        matched = [zd for zd in opt_res["zones_demand"] if zd["zone_id"].upper() == target_id]
        if matched:
            zone_demand_data = matched[0]

    # Category comparisons: demand, baseline allocated, opt allocated, unmet
    categories = ["rescue_teams", "ambulances", "rescue_boats", "supply_units", "shelter_capacity"]
    category_analytics = []

    for cat in categories:
        dem = opt["total_demanded"].get(cat, 0)
        base_alloc = base["total_allocated"].get(cat, 0)
        opt_alloc = opt["total_allocated"].get(cat, 0)
        unmet = opt["unmet_demand"].get(cat, 0)
        stock = pool.get(cat, 0)
        util_pct = opt["utilization"].get(f"{cat}_pct", 0.0)

        category_analytics.append({
            "category": cat,
            "stockpile_capacity": stock,
            "total_demanded": dem,
            "allocated_baseline": base_alloc,
            "allocated_optimized": opt_alloc,
            "unmet_demand": unmet,
            "utilization_pct": util_pct,
        })

    return {
        "status": "ready",
        "has_data": True,
        "scenario_id": scenario["id"],
        "scenario_name": scenario["name"],
        "filter_zone_id": zone_id,
        "resource_pool": pool,
        "categories": category_analytics,
        "baseline_summary": {
            "demand_coverage_pct": base["demand_coverage_pct"],
            "shelter_coverage_pct": base["shelter_coverage_pct"],
            "total_simulated_travel_km": base["total_simulated_travel_km"],
        },
        "optimized_summary": {
            "demand_coverage_pct": opt["demand_coverage_pct"],
            "shelter_coverage_pct": opt["shelter_coverage_pct"],
            "total_simulated_travel_km": opt["total_simulated_travel_km"],
        },
        "comparison": opt_res["comparison"],
        "zone_demand_detail": zone_demand_data,
        "hubs": opt_res["hubs"],
    }


def compare_saved_scenarios(scenario_id_1: int, scenario_id_2: int) -> dict[str, Any]:
    """Perform side-by-side comparative analytics between two saved SQLite scenarios."""
    scen_1 = get_digital_twin_scenario_by_id(scenario_id_1)
    if not scen_1:
        return {"status": "error", "message": f"Scenario {scenario_id_1} not found.", "has_data": False}

    scen_2 = get_digital_twin_scenario_by_id(scenario_id_2)
    if not scen_2:
        return {"status": "error", "message": f"Scenario {scenario_id_2} not found.", "has_data": False}

    # Run simulations for both
    res_1 = evaluate_digital_twin_simulation(
        rainfall_mmh=scen_1["rainfall_mm_per_hour"],
        water_level_m=scen_1["water_level_meters"],
        drainage_efficiency_pct=scen_1["drainage_efficiency_pct"],
        diffusion_iterations=scen_1["diffusion_iterations"],
    )
    res_2 = evaluate_digital_twin_simulation(
        rainfall_mmh=scen_2["rainfall_mm_per_hour"],
        water_level_m=scen_2["water_level_meters"],
        drainage_efficiency_pct=scen_2["drainage_efficiency_pct"],
        diffusion_iterations=scen_2["diffusion_iterations"],
    )

    opt_1 = optimize_emergency_resources(
        rainfall_mmh=scen_1["rainfall_mm_per_hour"],
        water_level_m=scen_1["water_level_meters"],
        drainage_efficiency_pct=scen_1["drainage_efficiency_pct"],
        diffusion_iterations=scen_1["diffusion_iterations"],
    )
    opt_2 = optimize_emergency_resources(
        rainfall_mmh=scen_2["rainfall_mm_per_hour"],
        water_level_m=scen_2["water_level_meters"],
        drainage_efficiency_pct=scen_2["drainage_efficiency_pct"],
        diffusion_iterations=scen_2["diffusion_iterations"],
    )

    # Zone comparisons
    z1_map = {z["id"]: z for z in res_1["zones"]}
    z2_map = {z["id"]: z for z in res_2["zones"]}

    zone_diffs = []
    for z_id in SYNTHETIC_ZONES:
        z1 = z1_map[z_id]
        z2 = z2_map[z_id]
        delta_risk = round(z2["simulated_risk"] - z1["simulated_risk"], 1)

        zone_diffs.append({
            "zone_id": z_id,
            "zone_name": z1["name"],
            "scenario_1_risk": z1["simulated_risk"],
            "scenario_2_risk": z2["simulated_risk"],
            "delta_risk": delta_risk,
            "scenario_1_severity": z1["severity"],
            "scenario_2_severity": z2["severity"],
        })

    # Summary deltas
    s1_summary = res_1["summary"]
    s2_summary = res_2["summary"]

    delta_exposed = s2_summary["simulated_exposed_population"] - s1_summary["simulated_exposed_population"]
    delta_disrupted_roads = s2_summary["disrupted_roads_count"] - s1_summary["disrupted_roads_count"]
    delta_affected_infra = s2_summary["affected_infrastructure_count"] - s1_summary["affected_infrastructure_count"]
    delta_coverage = round(
        opt_2["optimized_strategy"]["demand_coverage_pct"] - opt_1["optimized_strategy"]["demand_coverage_pct"],
        1,
    )

    return {
        "status": "ready",
        "has_data": True,
        "scenario_1": {
            "id": scen_1["id"],
            "name": scen_1["name"],
            "parameters": {
                "rainfall_mm_per_hour": scen_1["rainfall_mm_per_hour"],
                "water_level_meters": scen_1["water_level_meters"],
                "drainage_efficiency_pct": scen_1["drainage_efficiency_pct"],
                "diffusion_iterations": scen_1["diffusion_iterations"],
            },
            "summary": s1_summary,
            "coverage_pct": opt_1["optimized_strategy"]["demand_coverage_pct"],
        },
        "scenario_2": {
            "id": scen_2["id"],
            "name": scen_2["name"],
            "parameters": {
                "rainfall_mm_per_hour": scen_2["rainfall_mm_per_hour"],
                "water_level_meters": scen_2["water_level_meters"],
                "drainage_efficiency_pct": scen_2["drainage_efficiency_pct"],
                "diffusion_iterations": scen_2["diffusion_iterations"],
            },
            "summary": s2_summary,
            "coverage_pct": opt_2["optimized_strategy"]["demand_coverage_pct"],
        },
        "deltas": {
            "rainfall_delta_mmh": round(scen_2["rainfall_mm_per_hour"] - scen_1["rainfall_mm_per_hour"], 1),
            "water_level_delta_m": round(scen_2["water_level_meters"] - scen_1["water_level_meters"], 2),
            "drainage_delta_pct": round(scen_2["drainage_efficiency_pct"] - scen_1["drainage_efficiency_pct"], 1),
            "delta_exposed_population": delta_exposed,
            "delta_disrupted_roads": delta_disrupted_roads,
            "delta_affected_infrastructure": delta_affected_infra,
            "delta_demand_coverage_pct": delta_coverage,
        },
        "zone_comparisons": zone_diffs,
    }


def export_analytics_csv(
    scenario_id: int | None = None,
    zone_id: str | None = None,
) -> str:
    """Generate real CSV representation of analytics data.
    
    If scenarios exist, exports zone risks and resource demands.
    If no scenarios exist, exports genuine stored incidents from SQLite.
    """
    output = io.StringIO()
    writer = csv.writer(output)

    scenario, _ = resolve_active_scenario(scenario_id)

    if scenario:
        # Export simulated scenario zone analytics
        writer.writerow([
            "Scenario_ID",
            "Scenario_Name",
            "Zone_ID",
            "Zone_Name",
            "Elevation_M",
            "Population",
            "Simulated_Risk",
            "Severity",
            "Exposed_Population",
            "Demanded_Teams",
            "Allocated_Teams",
            "Demanded_Boats",
            "Allocated_Boats",
            "Demanded_Ambulances",
            "Allocated_Ambulances",
            "Demanded_Supplies",
            "Allocated_Supplies",
            "Demanded_Shelter",
            "Allocated_Shelter",
            "Unmet_Demand_Total",
        ])

        dt_res = evaluate_digital_twin_simulation(
            rainfall_mmh=scenario["rainfall_mm_per_hour"],
            water_level_m=scenario["water_level_meters"],
            drainage_efficiency_pct=scenario["drainage_efficiency_pct"],
            diffusion_iterations=scenario["diffusion_iterations"],
        )

        opt_res = optimize_emergency_resources(
            rainfall_mmh=scenario["rainfall_mm_per_hour"],
            water_level_m=scenario["water_level_meters"],
            drainage_efficiency_pct=scenario["drainage_efficiency_pct"],
            diffusion_iterations=scenario["diffusion_iterations"],
        )

        demand_map = {d["zone_id"]: d for d in opt_res["zones_demand"]}
        alloc_map = {a["zone_id"]: a for a in opt_res["optimized_strategy"]["allocations"]}

        for z in dt_res["zones"]:
            if zone_id and isinstance(zone_id, str) and z["id"].upper() != zone_id.strip().upper():
                continue

            z_id = z["id"]
            d = demand_map.get(z_id, {})
            a = alloc_map.get(z_id, {})

            dem_teams = d.get("needed_rescue_teams", 0)
            alloc_teams = a.get("allocated_rescue_teams", 0)

            dem_boats = d.get("needed_rescue_boats", 0)
            alloc_boats = a.get("allocated_rescue_boats", 0)

            dem_amb = d.get("needed_ambulances", 0)
            alloc_amb = a.get("allocated_ambulances", 0)

            dem_sup = d.get("needed_supply_units", 0)
            alloc_sup = a.get("allocated_supply_units", 0)

            dem_she = d.get("needed_shelter_beds", 0)
            alloc_she = a.get("allocated_shelter_capacity", 0)

            unmet = max(0, dem_teams - alloc_teams) + \
                    max(0, dem_boats - alloc_boats) + \
                    max(0, dem_amb - alloc_amb) + \
                    max(0, dem_sup - alloc_sup) + \
                    max(0, dem_she - alloc_she)

            writer.writerow([
                scenario["id"],
                scenario["name"],
                z_id,
                z["name"],
                z.get("elevation_m", 0.0),
                z.get("population_density", 0),
                z["simulated_risk"],
                z["severity"],
                int(round(z.get("population_density", 0) * (z["simulated_risk"] / 100.0))),
                dem_teams,
                alloc_teams,
                dem_boats,
                alloc_boats,
                dem_amb,
                alloc_amb,
                dem_sup,
                alloc_sup,
                dem_she,
                alloc_she,
                unmet,
            ])
    else:
        # Fallback to exporting real stored incidents
        writer.writerow([
            "Incident_ID",
            "Location",
            "Disaster",
            "Crisis_Score",
            "Severity",
            "Status",
            "Coordinates_Available",
            "Created_At",
        ])

        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT id, location, disaster, crisis_score, severity, status, coordinates_available, created_at
                FROM incidents
                ORDER BY id ASC
            """)
            rows = cursor.fetchall()

        for r in rows:
            writer.writerow([
                r["id"],
                r["location"],
                r["disaster"],
                r["crisis_score"],
                r["severity"],
                r["status"],
                bool(r["coordinates_available"]),
                r["created_at"],
            ])

    return output.getvalue()
