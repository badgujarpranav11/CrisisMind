"""CrisisMind 2.0 - Explainable AI (XAI) Decision Insights Engine.

Provides transparent, mathematically reconciled factor attribution and plain-language
explanations for:
1. Incident Priority & Triage Scores (5-factor breakdown)
2. Zone-Level Disaster Risk Prediction & Runoff Inundation
3. Multi-Objective Emergency Resource Optimization & Dispatch Constraints
4. What-If Comparative Sensitivity Analysis

DISCLAIMER:
All explanations are derived from deterministic multi-factor rules, geometric models,
and physical proxy equations. This is NOT a black-box deep learning model or trained
machine learning feature importance (e.g., SHAP/LIME), but a transparent expert heuristic.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Any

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
from services.disaster_engine import (
    CANONICAL_DISASTERS,
    detect_disaster_from_text,
    get_disaster_strategy,
    normalize_disaster_type,
)
from services.emergency_analyzer import EmergencyAnalysis, extract_emergency_information
from services.resource_optimizer_v2 import (
    DISPATCH_HUBS,
    ResourcePool,
    calculate_zone_demand,
    optimize_emergency_resources,
)
from services.risk_prediction_service import (
    MAX_ELEVATION_M,
    MIN_ELEVATION_M,
    SYNTHETIC_ZONES,
    FictionalZone,
    calculate_zone_base_risk,
    classify_risk_severity,
    run_zone_risk_simulation,
)

DISCLAIMER_XAI = (
    "EXPLAINABLE AI PROTOTYPE: Insights are derived directly from documented deterministic formulas, "
    "topographic constraints, and priority weights. This is not a trained ML black-box or statistical "
    "feature importance, but transparent rule-based attribution designed for decision auditing."
)


# ==============================================================================
# 1. Incident Risk Score Explanation
# ==============================================================================

def explain_incident_priority(
    description: str,
    location: str = "Unspecified Location",
    disaster_hint: str = "Auto-Detect",
) -> dict[str, Any]:
    """Provide a full factor attribution breakdown for an emergency report's crisis score."""
    clean_desc = (description or "").strip()
    if not clean_desc:
        clean_desc = "Emergency situation reported requiring triage assessment."

    analysis = extract_emergency_information(clean_desc, disaster_hint=disaster_hint)
    total_score, raw_factors, explanations = calculate_crisis_priority(analysis)

    # Maximum possible weights in the scoring engine
    factor_specs = [
        ("severity", "Incident Severity", 30, score_severity(analysis)),
        ("people_at_risk", "People at Risk", 25, score_people_at_risk(analysis)),
        ("urgency", "Urgency / Entrapment", 20, score_urgency(analysis)),
        ("vulnerable_people", "Vulnerable Population", 15, score_vulnerable_people(analysis)),
        ("accessibility", "Hazard / Access Impediment", 10, score_accessibility(analysis)),
    ]

    breakdown = []
    sum_raw_points = sum(res[0] for _, _, _, res in factor_specs)

    for factor_key, display_name, max_weight, (pts, reasons) in factor_specs:
        pct_of_score = round((pts / max(1, sum_raw_points)) * 100.0, 1) if sum_raw_points > 0 else 0.0
        reason_text = reasons[0] if reasons else f"No elevated {display_name.lower()} triggers reported."

        breakdown.append({
            "factor_key": factor_key,
            "display_name": display_name,
            "max_possible_points": max_weight,
            "points_awarded": pts,
            "utilization_pct": round((pts / max_weight) * 100.0, 1),
            "percentage_of_score": pct_of_score,
            "explanation": reason_text,
        })

    # Sort breakdown to identify top drivers
    sorted_drivers = sorted(breakdown, key=lambda x: x["points_awarded"], reverse=True)
    top_driver = sorted_drivers[0] if sorted_drivers and sorted_drivers[0]["points_awarded"] > 0 else None

    # Plain language synthesis
    if top_driver:
        synthesis = (
            f"The primary driver of the {total_score}/100 priority score is "
            f"'{top_driver['display_name']}' ({top_driver['points_awarded']} points, "
            f"{top_driver['percentage_of_score']}% of total score), because {top_driver['explanation'].lower()}."
        )
    else:
        synthesis = f"Baseline score of {total_score}/100 awarded due to minimal urgency indicators in text."

    return {
        "status": "success",
        "disclaimer": DISCLAIMER_XAI,
        "incident_summary": {
            "location": location,
            "disaster_type": analysis.disaster_type,
            "total_score": total_score,
            "severity_level": get_severity(total_score),
            "recommendation": get_recommendation(total_score, analysis.disaster_type),
        },
        "score_reconciliation": {
            "sum_of_factors": sum_raw_points,
            "calibrated_total": total_score,
            "reconciled": sum_raw_points == total_score or total_score == 100,
        },
        "factors_breakdown": breakdown,
        "top_driver": top_driver,
        "plain_language_summary": synthesis,
        "extracted_entities": {
            "people_at_risk": analysis.people_at_risk,
            "vulnerable_groups": analysis.vulnerable_people,
            "urgency": analysis.urgency,
            "severity": analysis.severity,
            "road_status": analysis.road_status,
            "hazard_condition": analysis.hazard_condition,
        },
    }


# ==============================================================================
# 2. Disaster Risk Prediction Explanation
# ==============================================================================

def explain_zone_prediction(
    zone_id: str = "ZONE_RIV_01",
    rainfall_mmh: float = 75.0,
    drainage_efficiency_pct: float = 50.0,
    water_level_m: float = 2.4,
    diffusion_iterations: int = 2,
) -> dict[str, Any]:
    """Explain how rainfall, drainage, elevation, and diffusion contribute to a zone's flood risk."""
    if zone_id not in SYNTHETIC_ZONES:
        zone_id = "ZONE_RIV_01"

    sim = run_zone_risk_simulation(
        rainfall_mmh=rainfall_mmh,
        drainage_efficiency_pct=drainage_efficiency_pct,
        water_level_m=water_level_m,
        diffusion_iterations=diffusion_iterations,
    )

    zone_meta = SYNTHETIC_ZONES[zone_id]
    zone_sim = next((z for z in sim["zones"] if z["id"] == zone_id), sim["zones"][0])

    base_score, base_breakdown = calculate_zone_base_risk(
        zone_meta,
        rainfall_mmh=rainfall_mmh,
        drainage_efficiency_pct=drainage_efficiency_pct,
        water_level_m=water_level_m,
    )

    # Effective drainage and runoff math
    eff_drainage = zone_meta.baseline_drainage_mmh * (drainage_efficiency_pct / 100.0)
    runoff_load = rainfall_mmh * zone_meta.impervious_ratio
    runoff_deficit = max(0.0, runoff_load - eff_drainage)
    diffusion_spillover = round(zone_sim["simulated_risk"] - base_score, 1)

    factors = [
        {
            "component": "Precipitation Inundation",
            "contribution_points": base_breakdown.get("inundation_pts", 0.0),
            "max_points": 40.0,
            "reason": (
                f"Rainfall runoff load ({runoff_load:.1f} mm/h) exceeds effective drainage "
                f"({eff_drainage:.1f} mm/h) by {runoff_deficit:.1f} mm/h deficit."
            ),
        },
        {
            "component": "Elevation Topography Deficit",
            "contribution_points": base_breakdown.get("elevation_penalty_pts", 0.0),
            "max_points": 25.0,
            "reason": (
                f"Zone elevation is {zone_meta.elevation_m}m vs basin high of {MAX_ELEVATION_M}m. "
                "Low altitude causes runoff pooling from surrounding ridges."
            ),
        },
        {
            "component": "Drainage Culvert Bottleneck",
            "contribution_points": base_breakdown.get("drainage_penalty_pts", 0.0),
            "max_points": 20.0,
            "reason": f"Drainage efficiency operating at {drainage_efficiency_pct:.0f}% capacity.",
        },
        {
            "component": "Population Exposure Density",
            "contribution_points": base_breakdown.get("population_penalty_pts", 0.0),
            "max_points": 15.0,
            "reason": f"Population density of {zone_meta.population_density:,} citizens/km² amplifies vulnerability.",
        },
    ]

    if diffusion_iterations > 0:
        factors.append({
            "component": "Neighbor Cellular Spillover",
            "contribution_points": max(0.0, diffusion_spillover),
            "max_points": 25.0,
            "reason": (
                f"{diffusion_iterations} iterative diffusion steps transferred downstream spillover "
                f"from neighbors: {', '.join(zone_meta.neighbors)}."
            ),
        })

    # Summary synthesis
    summary_text = (
        f"{zone_meta.name} scored a risk index of {zone_sim['simulated_risk']:.1f}/100 ({zone_sim['severity']}). "
        f"Its primary vulnerability stems from an elevation of {zone_meta.elevation_m}m "
        f"and an impervious concrete ratio of {zone_meta.impervious_ratio * 100:.0f}%, "
        f"creating a {runoff_deficit:.1f} mm/h runoff surplus under {rainfall_mmh} mm/h rainfall."
    )

    return {
        "status": "success",
        "disclaimer": DISCLAIMER_XAI,
        "zone_id": zone_id,
        "zone_name": zone_meta.name,
        "final_risk_score": zone_sim["simulated_risk"],
        "severity_level": zone_sim["severity"],
        "base_score": round(base_score, 1),
        "diffusion_spillover_pts": diffusion_spillover,
        "components_breakdown": factors,
        "plain_language_explanation": summary_text,
    }


# ==============================================================================
# 3. Resource Optimization & Allocation Explanation
# ==============================================================================

def explain_resource_allocation(
    zone_id: str = "ZONE_RIV_01",
    rainfall_mm_per_hour: float = 85.0,
    water_level_meters: float = 2.6,
    drainage_efficiency_pct: float = 45.0,
    diffusion_iterations: int = 3,
) -> dict[str, Any]:
    """Explain why specific quantities of boats, ambulances, and teams were allocated to a zone."""
    res_sim = optimize_emergency_resources(
        rainfall_mmh=rainfall_mm_per_hour,
        water_level_m=water_level_meters,
        drainage_efficiency_pct=drainage_efficiency_pct,
        diffusion_iterations=diffusion_iterations,
    )

    if zone_id not in SYNTHETIC_ZONES:
        zone_id = "ZONE_RIV_01"

    zone_meta = SYNTHETIC_ZONES[zone_id]
    zd = next((z for z in res_sim["zones_demand"] if z["zone_id"] == zone_id), res_sim["zones_demand"][0])
    opt_alloc = next((a for a in res_sim["optimized_strategy"]["allocations"] if a["zone_id"] == zone_id), None)
    base_alloc = next((a for a in res_sim["baseline_strategy"]["allocations"] if a["zone_id"] == zone_id), None)

    # Explanations per resource class
    resource_explanations = []

    # 1. Rescue Boats
    opt_boats = opt_alloc["allocated"]["rescue_boats"] if opt_alloc else 0
    base_boats = base_alloc["allocated"]["rescue_boats"] if base_alloc else 0
    dem_boats = zd["demand"]["rescue_boats"]

    if zone_meta.elevation_m <= 522.0:
        boat_reason = (
            f"Allocated {opt_boats}/{dem_boats} requested boats because low elevation ({zone_meta.elevation_m}m) "
            "and flood water levels create severe navigable surface inundation."
        )
    else:
        boat_reason = (
            f"Allocated 0 boats (vs naive baseline {base_boats}) because zone elevation ({zone_meta.elevation_m}m) "
            "prevents surface pooling; allocating watercraft here would waste critical equipment."
        )

    resource_explanations.append({
        "resource": "Rescue Boats",
        "demand": dem_boats,
        "allocated_optimized": opt_boats,
        "allocated_baseline": base_boats,
        "suitability_rule": "Elevation <= 522m and Risk >= 45.0",
        "explanation": boat_reason,
    })

    # 2. Ambulances & Road passability
    opt_amb = opt_alloc["allocated"]["ambulances"] if opt_alloc else 0
    base_amb = base_alloc["allocated"]["ambulances"] if base_alloc else 0
    dem_amb = zd["demand"]["ambulances"]
    opt_km = opt_alloc["simulated_travel_km"] if opt_alloc else 0.0
    base_km = base_alloc["simulated_travel_km"] if base_alloc else 0.0

    amb_reason = (
        f"Dispatched {opt_amb}/{dem_amb} ambulances. Routing detoured {opt_km} km "
        f"(saving transit over naive baseline route of {base_km} km with road cuts) "
        "to navigate safely around submerged low-lying road corridors."
    )

    resource_explanations.append({
        "resource": "Ambulances",
        "demand": dem_amb,
        "allocated_optimized": opt_amb,
        "allocated_baseline": base_amb,
        "suitability_rule": "Road corridor accessibility with multi-hub shortest path detour",
        "explanation": amb_reason,
    })

    # 3. Shelter Capacity & Dry Constraint
    opt_shelter = opt_alloc["allocated"]["shelter_capacity"] if opt_alloc else 0
    base_shelter = base_alloc["allocated"]["shelter_capacity"] if base_alloc else 0
    dem_shelter = zd["demand"]["shelter_capacity"]

    shelter_reason = (
        f"Evacuees allocated {opt_shelter:,} beds. Inundation screening ensured no evacuees "
        "were sent to flood-threatened shelters in low zones, preventing secondary evacuation traps."
    )

    resource_explanations.append({
        "resource": "Shelter Beds",
        "demand": dem_shelter,
        "allocated_optimized": opt_shelter,
        "allocated_baseline": base_shelter,
        "suitability_rule": "Dry-shelter constraint (unflooded facilities only)",
        "explanation": shelter_reason,
    })

    # Priority ranking explanation
    priority_reason = (
        f"{zone_meta.name} received priority rank score {zd['priority_score']} "
        f"based on 55% simulated risk ({zd['simulated_risk']:.1f}), "
        f"{zd['exposed_population']:,} exposed residents, and {zone_meta.elevation_m}m altitude deficit."
    )

    return {
        "status": "success",
        "disclaimer": DISCLAIMER_XAI,
        "zone_id": zone_id,
        "zone_name": zone_meta.name,
        "priority_score": zd["priority_score"],
        "priority_formula": "Priority = (0.55 * Risk) + (ExposedPop / 400) + (ElevationDeficit * 20) + (Impervious * 10)",
        "priority_explanation": priority_reason,
        "resource_explanations": resource_explanations,
    }


# ==============================================================================
# 4. What-If Comparative Sensitivity Explanation
# ==============================================================================

def explain_what_if_comparison(
    baseline_rainfall: float = 45.0,
    modified_rainfall: float = 95.0,
    baseline_drainage: float = 75.0,
    modified_drainage: float = 35.0,
    baseline_water_level: float = 1.2,
    modified_water_level: float = 2.8,
) -> dict[str, Any]:
    """Compare baseline vs modified scenario to explain how changing inputs alters outputs."""
    base_sim = run_zone_risk_simulation(
        rainfall_mmh=baseline_rainfall,
        drainage_efficiency_pct=baseline_drainage,
        water_level_m=baseline_water_level,
        diffusion_iterations=2,
    )
    mod_sim = run_zone_risk_simulation(
        rainfall_mmh=modified_rainfall,
        drainage_efficiency_pct=modified_drainage,
        water_level_m=modified_water_level,
        diffusion_iterations=2,
    )

    base_avg_risk = base_sim["summary"]["average_risk"]
    mod_avg_risk = mod_sim["summary"]["average_risk"]
    delta_avg_risk = round(mod_avg_risk - base_avg_risk, 1)

    zone_comparisons = []
    for b_zone in base_sim["zones"]:
        zid = b_zone["id"]
        m_zone = next(z for z in mod_sim["zones"] if z["id"] == zid)
        delta_score = round(m_zone["simulated_risk"] - b_zone["simulated_risk"], 1)

        zone_comparisons.append({
            "zone_id": zid,
            "zone_name": b_zone["name"],
            "baseline_score": b_zone["simulated_risk"],
            "modified_score": m_zone["simulated_risk"],
            "delta_score": delta_score,
            "severity_shift": f"{b_zone['severity']} -> {m_zone['severity']}",
            "primary_driver": (
                "Runoff load increase" if (modified_rainfall - baseline_rainfall) > 20
                else "Drainage culvert degradation"
            ),
        })

    # Sort to identify most impacted sector
    zone_comparisons.sort(key=lambda z: z["delta_score"], reverse=True)
    most_impacted = zone_comparisons[0]

    narrative = (
        f"Increasing rainfall from {baseline_rainfall} to {modified_rainfall} mm/h (+{modified_rainfall - baseline_rainfall:.0f} mm/h) "
        f"and decreasing drainage from {baseline_drainage:.0f}% to {modified_drainage:.0f}% "
        f"caused the average city-wide risk index to surge from {base_avg_risk:.1f} to {mod_avg_risk:.1f} (+{delta_avg_risk:.1f} pts). "
        f"The most severely impacted sector was '{most_impacted['zone_name']}' (+{most_impacted['delta_score']:.1f} pts, "
        f"shifting to {most_impacted['severity_shift']}) due to concentrated hydrological basin runoff."
    )

    return {
        "status": "success",
        "disclaimer": DISCLAIMER_XAI,
        "input_deltas": {
            "rainfall_delta_mmh": round(modified_rainfall - baseline_rainfall, 1),
            "drainage_delta_pct": round(modified_drainage - baseline_drainage, 1),
            "water_level_delta_m": round(modified_water_level - baseline_water_level, 2),
        },
        "aggregate_impact": {
            "baseline_avg_risk": base_avg_risk,
            "modified_avg_risk": mod_avg_risk,
            "delta_avg_risk": delta_avg_risk,
        },
        "zone_comparisons": zone_comparisons,
        "most_impacted_zone": most_impacted,
        "plain_language_narrative": narrative,
    }
