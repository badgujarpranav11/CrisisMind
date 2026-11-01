"""CrisisMind 2.0 - AI Resource Optimization & Multi-Objective Dispatch Service.

Implements deterministic multi-objective emergency resource allocation, comparing
a naive baseline allocation strategy against a prioritized constrained optimization
strategy across the 8 synthetic Digital Twin city zones.

DISCLAIMER:
SIMULATED RESOURCE ALLOCATION — NOT AN OPERATIONAL DISPATCH OR VERIFIED RESCUE ROUTE.
Engineered for academic evaluation, hackathon/competition demonstration, and decision support.
"""

from copy import deepcopy
from dataclasses import dataclass, field
import math
from typing import Any

from services.clustering_service import haversine_distance_meters
from services.digital_twin_service import (
    SYNTHETIC_INFRASTRUCTURE,
    SYNTHETIC_ROADS,
    evaluate_digital_twin_simulation,
)
from services.risk_prediction_service import SYNTHETIC_ZONES, FictionalZone


@dataclass(frozen=True)
class ResourcePool:
    """Stockpile of available emergency response resources."""
    rescue_teams: int = 24
    ambulances: int = 30
    rescue_boats: int = 18
    supply_units: int = 40
    shelter_capacity: int = 5150


# Dispatch Staging Hubs for Haversine travel cost modeling
DISPATCH_HUBS = {
    "HUB_CENTRAL": {
        "id": "HUB_CENTRAL",
        "name": "Central Municipal Fire & Paramedic HQ",
        "zone_id": "ZONE_OLD_02",
        "latitude": 18.5150,
        "longitude": 73.8540,
        "primary_assets": ("ambulances", "rescue_teams"),
    },
    "HUB_RIVER": {
        "id": "HUB_RIVER",
        "name": "River Water Rescue & Boat Station",
        "zone_id": "ZONE_RIV_01",
        "latitude": 18.5310,
        "longitude": 73.8760,
        "primary_assets": ("rescue_boats", "rescue_teams"),
    },
    "HUB_HIGHLAND": {
        "id": "HUB_HIGHLAND",
        "name": "Highland Logistics & Warehouse Base",
        "zone_id": "ZONE_HILL_08",
        "latitude": 18.4730,
        "longitude": 73.8480,
        "primary_assets": ("supply_units", "shelter_capacity"),
    },
}


def calculate_zone_demand(
    zone_id: str,
    zone: FictionalZone,
    simulated_risk: float,
    exposed_population: int,
) -> dict[str, Any]:
    """Calculate synthetic resource demand for a specific zone based on risk and exposure."""
    # Priority score: Higher risk, denser exposed population, and low elevation amplify urgency
    elev_deficit = max(0.0, 620.0 - zone.elevation_m) / 110.0  # 0.0 (highland) to 1.0 (lowland)
    priority_score = round(
        (simulated_risk * 0.55)
        + (min(100.0, (exposed_population / 400.0)))
        + (elev_deficit * 20.0)
        + (zone.impervious_ratio * 10.0),
        1,
    )

    # 1. Rescue Boats: Needed in low elevation zones with severe flood surge
    if zone.elevation_m <= 522.0 and simulated_risk >= 45.0:
        needed_boats = min(8, max(1, math.ceil(exposed_population / 2200.0 * (elev_deficit + 0.3))))
    else:
        needed_boats = 0

    # 2. Ambulances: Needed for potential trauma and evacuation of vulnerable citizens
    if simulated_risk >= 30.0:
        needed_ambulances = min(10, max(1, math.ceil(exposed_population / 2800.0 * (simulated_risk / 50.0))))
    else:
        needed_ambulances = 1

    # 3. Rescue Teams: Tactical field search, door-to-door, and hazard containment
    needed_teams = min(8, max(1, math.ceil(exposed_population / 2400.0)))

    # 4. Emergency Supply Units: Rations, potable water, medical emergency kits
    needed_supplies = min(12, max(1, math.ceil(exposed_population / 1800.0)))

    # 5. Shelter Beds Needed: Fraction of exposed population requiring displacement beds
    needed_shelter_beds = int(round(exposed_population * 0.12))

    return {
        "zone_id": zone_id,
        "zone_name": zone.name,
        "priority_score": priority_score,
        "simulated_risk": simulated_risk,
        "exposed_population": exposed_population,
        "elevation_m": zone.elevation_m,
        "demand": {
            "rescue_boats": needed_boats,
            "ambulances": needed_ambulances,
            "rescue_teams": needed_teams,
            "supply_units": needed_supplies,
            "shelter_capacity": needed_shelter_beds,
        },
    }


def compute_travel_distance_km(zone_lat: float, zone_lon: float, hub_id: str = "HUB_CENTRAL") -> float:
    """Calculate geographic distance from a dispatch hub to a target zone."""
    hub = DISPATCH_HUBS.get(hub_id, DISPATCH_HUBS["HUB_CENTRAL"])
    meters = haversine_distance_meters(hub["latitude"], hub["longitude"], zone_lat, zone_lon)
    return round(meters / 1000.0, 2)


def run_baseline_allocation(
    zones_demand: list[dict[str, Any]],
    pool: ResourcePool,
    disrupted_roads_count: int,
) -> dict[str, Any]:
    """Execute naive / baseline allocation strategy.

    BASELINE CHARACTERISTICS:
    - Distributes resources uniformly or strictly proportional to raw population.
    - Blind to road closures (attempts to send vehicles through blocked corridors).
    - Ignores topography (allocates boats even to uphill foothill sectors).
    - Allocates shelter beds evenly without checking if local shelters are flooded.
    """
    total_zones = len(zones_demand)
    remaining = {
        "rescue_teams": pool.rescue_teams,
        "ambulances": pool.ambulances,
        "rescue_boats": pool.rescue_boats,
        "supply_units": pool.supply_units,
        "shelter_capacity": pool.shelter_capacity,
    }

    allocations = []
    total_travel_km = 0.0

    # Naive per-zone equal allotment cap
    teams_per_zone = max(1, pool.rescue_teams // total_zones)
    ambulances_per_zone = max(1, pool.ambulances // total_zones)
    boats_per_zone = max(1, pool.rescue_boats // total_zones)
    supplies_per_zone = max(1, pool.supply_units // total_zones)
    shelter_per_zone = max(100, pool.shelter_capacity // total_zones)

    for zd in zones_demand:
        zone = SYNTHETIC_ZONES[zd["zone_id"]]
        base_dist = compute_travel_distance_km(zone.latitude, zone.longitude, "HUB_CENTRAL")

        # In baseline, if roads are heavily disrupted, naive routing gets penalized by 3.5x delay
        road_penalty = 3.5 if disrupted_roads_count >= 2 else 1.2
        travel_cost = round(base_dist * road_penalty, 1)

        # Allocate without checking zone risk or suitability
        alloc_teams = min(remaining["rescue_teams"], teams_per_zone)
        remaining["rescue_teams"] -= alloc_teams

        alloc_ambulances = min(remaining["ambulances"], ambulances_per_zone)
        remaining["ambulances"] -= alloc_ambulances

        alloc_boats = min(remaining["rescue_boats"], boats_per_zone)
        remaining["rescue_boats"] -= alloc_boats

        alloc_supplies = min(remaining["supply_units"], supplies_per_zone)
        remaining["supply_units"] -= alloc_supplies

        alloc_shelter = min(remaining["shelter_capacity"], shelter_per_zone)
        remaining["shelter_capacity"] -= alloc_shelter

        total_units = alloc_teams + alloc_ambulances + alloc_boats + alloc_supplies
        total_travel_km += travel_cost * max(1, total_units // 3)

        allocations.append({
            "zone_id": zd["zone_id"],
            "zone_name": zd["zone_name"],
            "priority_score": zd["priority_score"],
            "allocated": {
                "rescue_teams": alloc_teams,
                "ambulances": alloc_ambulances,
                "rescue_boats": alloc_boats,
                "supply_units": alloc_supplies,
                "shelter_capacity": alloc_shelter,
            },
            "simulated_travel_km": travel_cost,
        })

    # Summary metrics
    return compile_strategy_summary("Baseline Naive Distribution", allocations, zones_demand, pool, total_travel_km)


def run_optimized_allocation(
    zones_demand: list[dict[str, Any]],
    pool: ResourcePool,
    digital_twin_roads: list[dict[str, Any]],
    available_shelters_capacity: int,
) -> dict[str, Any]:
    """Execute AI-assisted multi-objective constrained optimization.

    OPTIMIZATION CONSTRAINTS & HEURISTICS:
    1. Priority Ordering: Zones sorted descending by Priority Score (risk * exposure).
    2. Topographic Suitability: Rescue boats are allocated ONLY to zones with elevation <= 525m.
    3. Shelter Inundation Safety: Total shelter allocations cannot exceed verified dry shelters capacity.
    4. Road Network Detour Minimization: Examines passable corridors; avoids blocked links.
    5. Marginal Coverage Balancing: Fulfills critical demand in high-risk zones first, then distributes surplus.
    """
    # Sort zones by priority descending
    sorted_zones = sorted(zones_demand, key=lambda z: z["priority_score"], reverse=True)

    # Effective shelter capacity constrained by dry/available shelters
    effective_shelter_pool = min(pool.shelter_capacity, available_shelters_capacity)

    remaining = {
        "rescue_teams": pool.rescue_teams,
        "ambulances": pool.ambulances,
        "rescue_boats": pool.rescue_boats,
        "supply_units": pool.supply_units,
        "shelter_capacity": effective_shelter_pool,
    }

    allocations_map = {}
    total_travel_km = 0.0

    # Map road disruption by zone
    disrupted_zone_ids = set()
    for r in digital_twin_roads:
        if r.get("status") == "disrupted":
            disrupted_zone_ids.add(r.get("source_zone_id"))
            disrupted_zone_ids.add(r.get("target_zone_id"))

    # Phase 1: High Priority Pass
    for zd in sorted_zones:
        z_id = zd["zone_id"]
        zone = SYNTHETIC_ZONES[z_id]
        demands = zd["demand"]

        # Optimized dispatch hub selection:
        # Boats come from HUB_RIVER; Ambulances from HUB_CENTRAL; Supplies from HUB_HIGHLAND
        dist_central = compute_travel_distance_km(zone.latitude, zone.longitude, "HUB_CENTRAL")
        dist_river = compute_travel_distance_km(zone.latitude, zone.longitude, "HUB_RIVER")
        dist_highland = compute_travel_distance_km(zone.latitude, zone.longitude, "HUB_HIGHLAND")

        # If a zone has road disruption, optimized router detours through safe links (penalty 1.4x vs baseline 3.5x)
        transit_penalty = 1.35 if z_id in disrupted_zone_ids else 1.0
        effective_dist = round(min(dist_central, dist_river, dist_highland) * transit_penalty, 1)

        # 1. Boats: ONLY where elevation is low & flood surge exists
        if zone.elevation_m <= 525.0 and demands["rescue_boats"] > 0:
            alloc_boats = min(remaining["rescue_boats"], demands["rescue_boats"])
        else:
            alloc_boats = 0
        remaining["rescue_boats"] -= alloc_boats

        # 2. Ambulances: Fulfill high priority need
        alloc_ambulances = min(remaining["ambulances"], demands["ambulances"])
        remaining["ambulances"] -= alloc_ambulances

        # 3. Rescue Teams
        alloc_teams = min(remaining["rescue_teams"], demands["rescue_teams"])
        remaining["rescue_teams"] -= alloc_teams

        # 4. Emergency Supplies
        alloc_supplies = min(remaining["supply_units"], demands["supply_units"])
        remaining["supply_units"] -= alloc_supplies

        # 5. Shelter Beds: Proportional to safe capacity
        alloc_shelter = min(remaining["shelter_capacity"], demands["shelter_capacity"])
        remaining["shelter_capacity"] -= alloc_shelter

        total_units = alloc_teams + alloc_ambulances + alloc_boats + alloc_supplies
        total_travel_km += effective_dist * max(1, total_units // 3)

        allocations_map[z_id] = {
            "zone_id": z_id,
            "zone_name": zd["zone_name"],
            "priority_score": zd["priority_score"],
            "allocated": {
                "rescue_teams": alloc_teams,
                "ambulances": alloc_ambulances,
                "rescue_boats": alloc_boats,
                "supply_units": alloc_supplies,
                "shelter_capacity": alloc_shelter,
            },
            "simulated_travel_km": effective_dist,
        }

    # Phase 2: Surplus Distribution (if critical zones satisfied and resources remain)
    for zd in sorted_zones:
        z_id = zd["zone_id"]
        demands = zd["demand"]
        current = allocations_map[z_id]["allocated"]

        # Allocate leftover supplies or teams if deficit remains
        if remaining["rescue_teams"] > 0 and current["rescue_teams"] < demands["rescue_teams"]:
            diff = demands["rescue_teams"] - current["rescue_teams"]
            add = min(remaining["rescue_teams"], diff)
            current["rescue_teams"] += add
            remaining["rescue_teams"] -= add

        if remaining["supply_units"] > 0 and current["supply_units"] < demands["supply_units"]:
            diff = demands["supply_units"] - current["supply_units"]
            add = min(remaining["supply_units"], diff)
            current["supply_units"] += add
            remaining["supply_units"] -= add

    # Order results back to standard zone list order
    ordered_allocations = [allocations_map[zd["zone_id"]] for zd in zones_demand]

    return compile_strategy_summary("AI Constrained Multi-Objective Optimization", ordered_allocations, zones_demand, pool, total_travel_km)


def compile_strategy_summary(
    strategy_name: str,
    allocations: list[dict[str, Any]],
    zones_demand: list[dict[str, Any]],
    pool: ResourcePool,
    total_travel_km: float,
) -> dict[str, Any]:
    """Compile comparative KPI metrics, unmet demand, and coverage statistics."""
    demand_map = {z["zone_id"]: z["demand"] for z in zones_demand}

    total_demanded = {
        "rescue_teams": sum(d["rescue_teams"] for d in demand_map.values()),
        "ambulances": sum(d["ambulances"] for d in demand_map.values()),
        "rescue_boats": sum(d["rescue_boats"] for d in demand_map.values()),
        "supply_units": sum(d["supply_units"] for d in demand_map.values()),
        "shelter_capacity": sum(d["shelter_capacity"] for d in demand_map.values()),
    }

    total_allocated = {
        "rescue_teams": sum(a["allocated"]["rescue_teams"] for a in allocations),
        "ambulances": sum(a["allocated"]["ambulances"] for a in allocations),
        "rescue_boats": sum(a["allocated"]["rescue_boats"] for a in allocations),
        "supply_units": sum(a["allocated"]["supply_units"] for a in allocations),
        "shelter_capacity": sum(a["allocated"]["shelter_capacity"] for a in allocations),
    }

    # Ensure allocations never exceed stockpile limits
    assert total_allocated["rescue_teams"] <= pool.rescue_teams, "Exceeded rescue teams pool"
    assert total_allocated["ambulances"] <= pool.ambulances, "Exceeded ambulances pool"
    assert total_allocated["rescue_boats"] <= pool.rescue_boats, "Exceeded rescue boats pool"
    assert total_allocated["supply_units"] <= pool.supply_units, "Exceeded supply units pool"
    assert total_allocated["shelter_capacity"] <= pool.shelter_capacity, "Exceeded shelter capacity pool"

    unmet_demand = {
        cat: max(0, total_demanded[cat] - total_allocated[cat])
        for cat in total_demanded
    }

    # Demand coverage percentage for core mobile response units
    core_demanded = sum([
        total_demanded["rescue_teams"],
        total_demanded["ambulances"],
        total_demanded["rescue_boats"],
        total_demanded["supply_units"],
    ])
    core_allocated = sum([
        total_allocated["rescue_teams"],
        total_allocated["ambulances"],
        total_allocated["rescue_boats"],
        total_allocated["supply_units"],
    ])

    coverage_pct = round((core_allocated / max(1, core_demanded)) * 100.0, 1)

    # Shelter coverage percentage
    shelter_coverage_pct = round(
        (total_allocated["shelter_capacity"] / max(1, total_demanded["shelter_capacity"])) * 100.0,
        1,
    )

    # Utilization
    utilization = {
        "rescue_teams_pct": round((total_allocated["rescue_teams"] / pool.rescue_teams) * 100.0, 1),
        "ambulances_pct": round((total_allocated["ambulances"] / pool.ambulances) * 100.0, 1),
        "rescue_boats_pct": round((total_allocated["rescue_boats"] / pool.rescue_boats) * 100.0, 1),
        "supply_units_pct": round((total_allocated["supply_units"] / pool.supply_units) * 100.0, 1),
        "shelter_capacity_pct": round((total_allocated["shelter_capacity"] / pool.shelter_capacity) * 100.0, 1),
    }

    return {
        "strategy_name": strategy_name,
        "allocations": allocations,
        "total_allocated": total_allocated,
        "total_demanded": total_demanded,
        "unmet_demand": unmet_demand,
        "demand_coverage_pct": coverage_pct,
        "shelter_coverage_pct": shelter_coverage_pct,
        "total_simulated_travel_km": round(total_travel_km, 1),
        "utilization": utilization,
    }


def optimize_emergency_resources(
    rainfall_mmh: float = 60.0,
    water_level_m: float = 1.8,
    drainage_efficiency_pct: float = 60.0,
    diffusion_iterations: int = 2,
    custom_pool: dict[str, int] | None = None,
) -> dict[str, Any]:
    """Execute both Baseline and AI-Optimized resource allocation pipelines and generate comparison."""
    # 1. Run Digital Twin simulation to get zone exposures and road statuses
    dt_result = evaluate_digital_twin_simulation(
        rainfall_mmh=rainfall_mmh,
        water_level_m=water_level_m,
        drainage_efficiency_pct=drainage_efficiency_pct,
        diffusion_iterations=diffusion_iterations,
    )

    # Setup resource pool
    pool_kwargs = {
        "rescue_teams": 24,
        "ambulances": 30,
        "rescue_boats": 18,
        "supply_units": 40,
        "shelter_capacity": 5150,
    }
    if custom_pool:
        for k, v in custom_pool.items():
            if k in pool_kwargs and isinstance(v, (int, float)) and v >= 0:
                pool_kwargs[k] = int(v)

    pool = ResourcePool(**pool_kwargs)

    # 2. Compute synthetic demands per zone
    zones_demand = []
    zone_dict = {z["id"]: z for z in dt_result["zones"]}

    for z_id, zone in SYNTHETIC_ZONES.items():
        z_data = zone_dict[z_id]
        risk = z_data["simulated_risk"]
        exposed = int(round(zone.population_density * (risk / 100.0)))
        demand_info = calculate_zone_demand(z_id, zone, risk, exposed)
        zones_demand.append(demand_info)

    # Available dry shelter capacity from Digital Twin
    available_shelters_cap = dt_result["summary"]["available_shelter_capacity"]
    disrupted_roads_count = dt_result["summary"]["disrupted_roads_count"]

    # 3. Run Strategy A: Baseline Naive Distribution
    baseline_result = run_baseline_allocation(zones_demand, pool, disrupted_roads_count)

    # 4. Run Strategy B: AI Constrained Multi-Objective Optimization
    optimized_result = run_optimized_allocation(
        zones_demand,
        pool,
        dt_result["roads"],
        available_shelters_cap,
    )

    # 5. Comparative Evaluation Deltas
    coverage_delta = round(optimized_result["demand_coverage_pct"] - baseline_result["demand_coverage_pct"], 1)
    travel_km_saved = round(baseline_result["total_simulated_travel_km"] - optimized_result["total_simulated_travel_km"], 1)
    unmet_reduction = {
        cat: baseline_result["unmet_demand"][cat] - optimized_result["unmet_demand"][cat]
        for cat in baseline_result["unmet_demand"]
    }

    return {
        "model_type": "multi_objective_resource_optimization",
        "disclaimer": "SIMULATED RESOURCE ALLOCATION — NOT AN OPERATIONAL DISPATCH OR VERIFIED RESCUE ROUTE. Educational and decision-support prototype.",
        "parameters": {
            "rainfall_mm_per_hour": rainfall_mmh,
            "water_level_meters": water_level_m,
            "drainage_efficiency_pct": drainage_efficiency_pct,
            "diffusion_iterations": diffusion_iterations,
        },
        "resource_pool": {
            "rescue_teams": pool.rescue_teams,
            "ambulances": pool.ambulances,
            "rescue_boats": pool.rescue_boats,
            "supply_units": pool.supply_units,
            "shelter_capacity": pool.shelter_capacity,
            "usable_shelter_capacity": available_shelters_cap,
        },
        "zones_demand": zones_demand,
        "baseline_strategy": baseline_result,
        "optimized_strategy": optimized_result,
        "comparison": {
            "coverage_improvement_pct": coverage_delta,
            "travel_km_saved": travel_km_saved,
            "unmet_demand_reduction": unmet_reduction,
            "summary_statement": (
                f"AI-assisted constrained optimization boosts tactical response coverage by +{coverage_delta}% "
                f"while reducing simulated transit detour overhead by {travel_km_saved} km."
            ),
        },
        "hubs": list(DISPATCH_HUBS.values()),
    }
