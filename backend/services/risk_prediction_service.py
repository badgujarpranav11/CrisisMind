"""CrisisMind 2.0 - Zone-Level Disaster Risk Prediction & Diffusion Service.

Implements deterministic heuristic risk index calculation and neighbor-based
cellular risk diffusion modeling for urban flood scenarios.

DISCLAIMER:
This is an experimental decision-support heuristic simulation, NOT an official
meteorological forecast or trained machine learning model.
"""

from dataclasses import dataclass, field
import math
from typing import Any


@dataclass(frozen=True)
class FictionalZone:
    """Definition of a synthetic demonstration zone."""
    id: str
    name: str
    latitude: float
    longitude: float
    elevation_m: float
    area_sq_km: float
    population_density: int
    impervious_ratio: float  # Concrete / asphalt runoff coefficient (0.0 to 1.0)
    baseline_drainage_mmh: float  # mm/hour capacity under standard maintenance
    neighbors: tuple[str, ...]
    description: str


# 8 Synthetic demonstration zones modeling an urban river basin (e.g. Pune / Mula-Mutha)
SYNTHETIC_ZONES: dict[str, FictionalZone] = {
    "ZONE_RIV_01": FictionalZone(
        id="ZONE_RIV_01",
        name="Riverfront Lowlands",
        latitude=18.5285,
        longitude=73.8742,
        elevation_m=510.0,
        area_sq_km=3.2,
        population_density=28000,
        impervious_ratio=0.85,
        baseline_drainage_mmh=35.0,
        neighbors=("ZONE_OLD_02", "ZONE_BRG_03"),
        description="Low-lying flood plain adjacent to the main river confluence. Highly prone to waterlogging.",
    ),
    "ZONE_OLD_02": FictionalZone(
        id="ZONE_OLD_02",
        name="Old City Core",
        latitude=18.5167,
        longitude=73.8562,
        elevation_m=530.0,
        area_sq_km=4.8,
        population_density=45000,
        impervious_ratio=0.92,
        baseline_drainage_mmh=25.0,
        neighbors=("ZONE_RIV_01", "ZONE_BRG_03", "ZONE_SUB_05"),
        description="Dense heritage residential alleys with narrow underground drainage culverts.",
    ),
    "ZONE_BRG_03": FictionalZone(
        id="ZONE_BRG_03",
        name="Bund Garden Confluence",
        latitude=18.5362,
        longitude=73.8821,
        elevation_m=512.0,
        area_sq_km=2.9,
        population_density=18000,
        impervious_ratio=0.75,
        baseline_drainage_mmh=40.0,
        neighbors=("ZONE_RIV_01", "ZONE_OLD_02", "ZONE_TECH_04", "ZONE_IND_06"),
        description="Key vehicular bridge junction and weir gates vulnerable to river cresting.",
    ),
    "ZONE_TECH_04": FictionalZone(
        id="ZONE_TECH_04",
        name="Tech Park Basin",
        latitude=18.5510,
        longitude=73.9350,
        elevation_m=525.0,
        area_sq_km=5.5,
        population_density=35000,
        impervious_ratio=0.88,
        baseline_drainage_mmh=45.0,
        neighbors=("ZONE_BRG_03", "ZONE_IND_06", "ZONE_CNL_07"),
        description="High-density commercial IT sector with extensive concrete surface runoff.",
    ),
    "ZONE_SUB_05": FictionalZone(
        id="ZONE_SUB_05",
        name="Suburban Ridge",
        latitude=18.4980,
        longitude=73.8340,
        elevation_m=580.0,
        area_sq_km=6.2,
        population_density=22000,
        impervious_ratio=0.55,
        baseline_drainage_mmh=50.0,
        neighbors=("ZONE_OLD_02", "ZONE_HILL_08"),
        description="Elevated suburban terrain with natural gravity drainage into lower valleys.",
    ),
    "ZONE_IND_06": FictionalZone(
        id="ZONE_IND_06",
        name="Industrial East",
        latitude=18.5190,
        longitude=73.9280,
        elevation_m=518.0,
        area_sq_km=4.1,
        population_density=15000,
        impervious_ratio=0.80,
        baseline_drainage_mmh=30.0,
        neighbors=("ZONE_BRG_03", "ZONE_TECH_04", "ZONE_CNL_07"),
        description="Manufacturing warehouses and logistics facilities with chemical contamination vulnerability.",
    ),
    "ZONE_CNL_07": FictionalZone(
        id="ZONE_CNL_07",
        name="Canal Junction",
        latitude=18.5020,
        longitude=73.8950,
        elevation_m=522.0,
        area_sq_km=3.7,
        population_density=31000,
        impervious_ratio=0.70,
        baseline_drainage_mmh=35.0,
        neighbors=("ZONE_TECH_04", "ZONE_IND_06", "ZONE_HILL_08"),
        description="Earthen irrigation canal embankment crossing vulnerable to breach during heavy surge.",
    ),
    "ZONE_HILL_08": FictionalZone(
        id="ZONE_HILL_08",
        name="Foothill Slopes",
        latitude=18.4750,
        longitude=73.8500,
        elevation_m=620.0,
        area_sq_km=7.0,
        population_density=12000,
        impervious_ratio=0.35,
        baseline_drainage_mmh=60.0,
        neighbors=("ZONE_SUB_05", "ZONE_CNL_07"),
        description="Forested upland slopes. Natural drainage buffer that sheds water rapidly toward lower zones.",
    ),
}

MIN_ELEVATION_M = 510.0
MAX_ELEVATION_M = 620.0
MAX_POPULATION_DENSITY = 45000.0


def classify_risk_severity(score: float) -> str:
    """Classify a 0-100 score into a standard CrisisMind disaster severity tier."""
    if score >= 80.0:
        return "Critical"
    if score >= 60.0:
        return "High"
    if score >= 30.0:
        return "Moderate"
    return "Low"


def calculate_zone_base_risk(
    zone: FictionalZone,
    rainfall_mmh: float,
    drainage_efficiency_pct: float,
    water_level_m: float,
) -> tuple[float, dict[str, float]]:
    """Compute the deterministic 0-100 baseline risk index for an individual zone.

    FORMULA BREAKDOWN:
    1. Effective Drainage = baseline_drainage_mmh * (drainage_efficiency_pct / 100.0)
    2. Effective Precipitation Runoff = rainfall_mmh * zone.impervious_ratio
    3. Runoff Deficit = max(0.0, Effective Precipitation Runoff - Effective Drainage)
    4. Elevation Deficit: Lower zones trap pooling water:
       Elevation Ratio = (MAX_ELEVATION - zone.elevation) / (MAX_ELEVATION - MIN_ELEVATION) [0.0 to 1.0]
    5. Inundation Factor (up to 40 pts):
       (Runoff Deficit * 0.45) + (water_level_m * 8.0) * (0.5 + 0.5 * Elevation Ratio)
    6. Elevation Penalty (up to 25 pts): Elevation Ratio * 25.0
    7. Drainage Bottleneck (up to 20 pts):
       max(0.0, (1.0 - (Effective Drainage / max(1.0, baseline_drainage))) * 20.0)
    8. Population Exposure (up to 15 pts): (population_density / MAX_POPULATION) * 15.0

    Total Base Score = clamp(Inundation + Elevation + Drainage + Exposure, 0.0, 100.0)
    """
    # 1. Drainage effectiveness
    efficiency = max(0.0, min(100.0, float(drainage_efficiency_pct))) / 100.0
    effective_drainage = zone.baseline_drainage_mmh * efficiency

    # 2. Precipitation runoff surplus
    runoff_load = max(0.0, float(rainfall_mmh)) * zone.impervious_ratio
    runoff_deficit = max(0.0, runoff_load - effective_drainage)

    # 3. Elevation factor
    elevation_span = max(1.0, MAX_ELEVATION_M - MIN_ELEVATION_M)
    elevation_ratio = max(0.0, min(1.0, (MAX_ELEVATION_M - zone.elevation_m) / elevation_span))

    # 4. Inundation component (water accumulation)
    surge_component = max(0.0, float(water_level_m)) * 7.5
    raw_inundation = (runoff_deficit * 0.45 + surge_component) * (0.4 + 0.6 * elevation_ratio)
    factor_inundation = round(min(40.0, max(0.0, raw_inundation)), 2)

    # 5. Elevation deficit penalty (low ground pooling)
    factor_elevation = round(elevation_ratio * 25.0, 2)

    # 6. Drainage capacity bottleneck
    drainage_impairment = max(0.0, 1.0 - efficiency)
    factor_drainage = round(drainage_impairment * 20.0, 2)

    # 7. Population exposure vulnerability
    pop_ratio = min(1.0, zone.population_density / MAX_POPULATION_DENSITY)
    factor_population = round(pop_ratio * 15.0, 2)

    # Raw sum
    raw_sum = factor_inundation + factor_elevation + factor_drainage + factor_population
    base_score = round(max(0.0, min(100.0, raw_sum)), 1)

    factors = {
        "inundation_surge": factor_inundation,
        "elevation_deficit": factor_elevation,
        "drainage_deficit": factor_drainage,
        "population_exposure": factor_population,
        "diffusion_spillover": 0.0,
    }
    return base_score, factors


def simulate_risk_diffusion(
    zones_map: dict[str, FictionalZone],
    base_scores: dict[str, float],
    base_factors: dict[str, dict[str, float]],
    iterations: int = 1,
    diffusion_rate: float = 0.28,
) -> tuple[dict[str, float], dict[str, dict[str, float]]]:
    """Simulate neighbor-based risk diffusion across the zone adjacency network.

    Water and flood risk flow downhill or expand outwards from saturated zones.
    If an adjacent zone j has a higher risk than zone i, a portion of that risk
    spills over into zone i, modulated by the elevation difference.

    DIFFUSION EQUATION:
    For zone i and each neighbor j in neighbors(i):
      Gradient = max(0.0, Risk[j] - Risk[i])
      Topographic Flow Multiplier = 1.0 + (Elevation[j] - Elevation[i]) / 100.0
      Spillover = Gradient * diffusion_rate * clamp(Topographic Flow Multiplier, 0.4, 2.0)
    Total Diffusion Adjustment = Average Spillover across neighbors
    New Risk[i] = clamp(Current Risk[i] + Total Diffusion Adjustment, 0.0, 100.0)
    """
    current_scores = dict(base_scores)
    # Deep copy factors
    current_factors = {
        zid: dict(factors)
        for zid, factors in base_factors.items()
    }

    bounded_iterations = max(0, min(5, int(iterations)))

    for step in range(bounded_iterations):
        next_scores: dict[str, float] = {}
        for zone_id, zone in zones_map.items():
            neighbors = [zones_map[nid] for nid in zone.neighbors if nid in zones_map]
            if not neighbors:
                next_scores[zone_id] = current_scores[zone_id]
                continue

            spillovers = []
            for neighbor in neighbors:
                risk_diff = max(0.0, current_scores[neighbor.id] - current_scores[zone_id])
                if risk_diff > 0:
                    elev_diff = neighbor.elevation_m - zone.elevation_m
                    # Downhill flows faster (multiplier > 1.0), uphill flows slower (multiplier < 1.0)
                    topographic_mod = max(0.4, min(2.0, 1.0 + (elev_diff / 100.0)))
                    spillover = risk_diff * diffusion_rate * topographic_mod
                    spillovers.append(spillover)
                else:
                    spillovers.append(0.0)

            avg_spillover = sum(spillovers) / len(spillovers) if spillovers else 0.0
            new_score = round(max(0.0, min(100.0, current_scores[zone_id] + avg_spillover)), 1)
            next_scores[zone_id] = new_score

            # Update diffusion factor tracking
            accumulated_diffusion = round(current_factors[zone_id].get("diffusion_spillover", 0.0) + avg_spillover, 2)
            current_factors[zone_id]["diffusion_spillover"] = min(35.0, accumulated_diffusion)

        current_scores = next_scores

    return current_scores, current_factors


def generate_zone_advisory(zone: FictionalZone, score: float, diffused_delta: float) -> str:
    """Generate deterministic advisory text based on risk factors and elevation."""
    severity = classify_risk_severity(score)
    if severity == "Critical":
        return f"CRITICAL: Extreme inundation imminent at {zone.elevation_m:.0f}m elevation. High downhill accumulation. Evacuation staging advised."
    if severity == "High":
        if diffused_delta > 5.0:
            return f"HIGH: Risk elevated by +{diffused_delta:.1f} due to spillover from adjacent upstream sectors. Drainage backflow likely."
        return f"HIGH: Drainage capacity exceeded. Low-lying areas vulnerable to pooling."
    if severity == "Moderate":
        return f"MODERATE: Localized waterlogging on road networks. Monitor river weir levels."
    return f"LOW: Stormwater containment stable. Adequate elevation buffer ({zone.elevation_m:.0f}m)."


def run_zone_risk_simulation(
    rainfall_mmh: float = 45.0,
    drainage_efficiency_pct: float = 70.0,
    water_level_m: float = 1.0,
    diffusion_iterations: int = 1,
    zone_overrides: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Execute complete deterministic zone risk prediction and diffusion pipeline."""
    # 1. Compute baseline risk for all zones
    base_scores: dict[str, float] = {}
    base_factors: dict[str, dict[str, float]] = {}

    for zone_id, zone in SYNTHETIC_ZONES.items():
        score, factors = calculate_zone_base_risk(
            zone=zone,
            rainfall_mmh=rainfall_mmh,
            drainage_efficiency_pct=drainage_efficiency_pct,
            water_level_m=water_level_m,
        )
        base_scores[zone_id] = score
        base_factors[zone_id] = factors

    # 2. Run neighbor risk diffusion if iterations > 0
    simulated_scores, final_factors = simulate_risk_diffusion(
        zones_map=SYNTHETIC_ZONES,
        base_scores=base_scores,
        base_factors=base_factors,
        iterations=diffusion_iterations,
    )

    # 3. Assemble structured zone output
    zone_results = []
    severities_count = {"Low": 0, "Moderate": 0, "High": 0, "Critical": 0}
    highest_zone_id = None
    highest_score = -1.0

    for zone_id, zone in SYNTHETIC_ZONES.items():
        base_s = base_scores[zone_id]
        sim_s = simulated_scores[zone_id]
        delta = round(sim_s - base_s, 1)
        severity = classify_risk_severity(sim_s)
        severities_count[severity] += 1

        if sim_s > highest_score:
            highest_score = sim_s
            highest_zone_id = zone_id

        advisory = generate_zone_advisory(zone, sim_s, delta)

        zone_results.append({
            "id": zone.id,
            "name": zone.name,
            "latitude": zone.latitude,
            "longitude": zone.longitude,
            "elevation_m": zone.elevation_m,
            "population_density": zone.population_density,
            "impervious_ratio": zone.impervious_ratio,
            "neighbors": list(zone.neighbors),
            "description": zone.description,
            "baseline_risk": base_s,
            "simulated_risk": sim_s,
            "risk_delta": delta,
            "severity": severity,
            "factors": final_factors[zone_id],
            "advisory": advisory,
        })

    avg_risk = round(sum(simulated_scores.values()) / max(1, len(simulated_scores)), 1)

    return {
        "model_type": "heuristic_cellular_diffusion",
        "disclaimer": "EXPERIMENTAL SIMULATION — NOT AN OFFICIAL DISASTER FORECAST. Heuristic decision-support simulation for competition and planning purposes.",
        "parameters": {
            "rainfall_mm_per_hour": rainfall_mmh,
            "drainage_efficiency_pct": drainage_efficiency_pct,
            "water_level_meters": water_level_m,
            "diffusion_iterations": diffusion_iterations,
        },
        "zones": zone_results,
        "summary": {
            "total_zones": len(zone_results),
            "average_risk": avg_risk,
            "critical_zones_count": severities_count["Critical"],
            "high_zones_count": severities_count["High"],
            "moderate_zones_count": severities_count["Moderate"],
            "low_zones_count": severities_count["Low"],
            "highest_risk_zone_id": highest_zone_id,
            "highest_risk_zone_name": SYNTHETIC_ZONES[highest_zone_id].name if highest_zone_id else None,
            "highest_risk_score": highest_score,
        },
    }

