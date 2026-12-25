"""CrisisMind 2.0 - Digital Twin City Infrastructure Sandbox Service.

Models synthetic urban topology, road connectivity, critical infrastructure
(hospitals, shelters, bridges, fire, rescue), and evaluates cascading impacts
using the Phase 1 Disaster Risk Prediction engine.

DISCLAIMER:
FICTIONAL DIGITAL TWIN — EDUCATIONAL SIMULATION ONLY.
NOT REAL-TIME FLOOD DATA OR VERIFIED EVACUATION GUIDANCE.
"""

from dataclasses import dataclass
from typing import Any

from services.risk_prediction_service import (
    SYNTHETIC_ZONES,
    FictionalZone,
    run_zone_risk_simulation,
)


@dataclass(frozen=True)
class InfrastructureAsset:
    """Fictional critical infrastructure asset within a city zone."""
    id: str
    name: str
    category: str  # 'hospital', 'shelter', 'bridge', 'fire_station', 'rescue_center'
    zone_id: str
    latitude: float
    longitude: float
    capacity: int  # beds for hospitals, evacuees for shelters, vehicles for fire/rescue
    elevation_m: float
    criticality: str  # 'critical', 'high', 'moderate'
    threshold_metric: float  # water level or risk threshold causing failure/compromise
    description: str


@dataclass(frozen=True)
class RoadSegment:
    """Synthetic roadway connection between two city zones."""
    id: str
    name: str
    source_zone_id: str
    target_zone_id: str
    distance_km: float
    base_elevation_m: float
    flood_water_threshold_m: float  # River surge level at which roadway/culvert is submerged
    road_class: str  # 'arterial', 'expressway', 'bridge_causeway', 'collector'


# 15 Fictional Infrastructure Assets across the 8 zones
SYNTHETIC_INFRASTRUCTURE: dict[str, InfrastructureAsset] = {
    # Hospitals
    "HOSP_01": InfrastructureAsset(
        id="HOSP_01",
        name="Sassoon Central Trauma Center",
        category="hospital",
        zone_id="ZONE_OLD_02",
        latitude=18.5175,
        longitude=73.8580,
        capacity=650,
        elevation_m=530.0,
        criticality="critical",
        threshold_metric=80.0,
        description="Level-1 urban trauma hospital with emergency power generators and multi-specialty ICUs.",
    ),
    "HOSP_02": InfrastructureAsset(
        id="HOSP_02",
        name="Riverfront Memorial Clinic",
        category="hospital",
        zone_id="ZONE_RIV_01",
        latitude=18.5290,
        longitude=73.8730,
        capacity=280,
        elevation_m=510.0,
        criticality="high",
        threshold_metric=65.0,
        description="Lowland community medical center highly susceptible to basement and ground-floor flooding.",
    ),
    "HOSP_03": InfrastructureAsset(
        id="HOSP_03",
        name="Tech Corridor Multispecialty",
        category="hospital",
        zone_id="ZONE_TECH_04",
        latitude=18.5490,
        longitude=73.9320,
        capacity=420,
        elevation_m=526.0,
        criticality="high",
        threshold_metric=75.0,
        description="Modern tertiary hospital serving the eastern commercial and residential districts.",
    ),

    # Emergency Shelters
    "SHELTER_01": InfrastructureAsset(
        id="SHELTER_01",
        name="Bund Garden Relief Pavilion",
        category="shelter",
        zone_id="ZONE_BRG_03",
        latitude=18.5350,
        longitude=73.8810,
        capacity=800,
        elevation_m=513.0,
        criticality="high",
        threshold_metric=70.0,
        description="Municipal flood staging pavilion with emergency cots, water purification, and soup kitchen.",
    ),
    "SHELTER_02": InfrastructureAsset(
        id="SHELTER_02",
        name="Ridge High School Evacuation Center",
        category="shelter",
        zone_id="ZONE_SUB_05",
        latitude=18.4990,
        longitude=73.8360,
        capacity=1500,
        elevation_m=580.0,
        criticality="critical",
        threshold_metric=85.0,
        description="Elevated suburban gymnasium complex offering safe high-ground refuge for river valley evacuees.",
    ),
    "SHELTER_03": InfrastructureAsset(
        id="SHELTER_03",
        name="Foothill Sports Complex Relief Hub",
        category="shelter",
        zone_id="ZONE_HILL_08",
        latitude=18.4760,
        longitude=73.8520,
        capacity=2200,
        elevation_m=620.0,
        criticality="critical",
        threshold_metric=90.0,
        description="Highland multi-purpose arena designated as the primary regional long-term displacement shelter.",
    ),
    "SHELTER_04": InfrastructureAsset(
        id="SHELTER_04",
        name="Canal Community Center",
        category="shelter",
        zone_id="ZONE_CNL_07",
        latitude=18.5035,
        longitude=73.8965,
        capacity=650,
        elevation_m=522.0,
        criticality="moderate",
        threshold_metric=72.0,
        description="Local neighborhood shelter serving residents along the irrigation canal embankment.",
    ),

    # Bridges & Weirs
    "BRIDGE_01": InfrastructureAsset(
        id="BRIDGE_01",
        name="Bund Garden Weir Bridge",
        category="bridge",
        zone_id="ZONE_BRG_03",
        latitude=18.5370,
        longitude=73.8835,
        capacity=4,  # Lanes
        elevation_m=512.0,
        criticality="critical",
        threshold_metric=2.0,  # 2.0m river water level causes deck overtopping
        description="Strategic 4-lane bridge spanning the main river weir. Primary conduit for emergency vehicles.",
    ),
    "BRIDGE_02": InfrastructureAsset(
        id="BRIDGE_02",
        name="Old City Low-Level Culvert Overpass",
        category="bridge",
        zone_id="ZONE_RIV_01",
        latitude=18.5250,
        longitude=73.8680,
        capacity=2,
        elevation_m=511.0,
        criticality="high",
        threshold_metric=1.4,  # Submerged at 1.4m surge
        description="Low-clearance stone culvert crossing frequent backwater flood line.",
    ),
    "BRIDGE_03": InfrastructureAsset(
        id="BRIDGE_03",
        name="Canal Sluice Aqueduct Crossing",
        category="bridge",
        zone_id="ZONE_CNL_07",
        latitude=18.5015,
        longitude=73.8940,
        capacity=2,
        elevation_m=522.0,
        criticality="high",
        threshold_metric=2.4,
        description="Reinforced concrete crossing over main agricultural supply canal.",
    ),

    # Fire Stations
    "FIRE_01": InfrastructureAsset(
        id="FIRE_01",
        name="Central Fire Brigade HQ",
        category="fire_station",
        zone_id="ZONE_OLD_02",
        latitude=18.5150,
        longitude=73.8540,
        capacity=8,  # Tender vehicles
        elevation_m=532.0,
        criticality="critical",
        threshold_metric=82.0,
        description="Main municipal fire control room with heavy extraction gear and decontamination units.",
    ),
    "FIRE_02": InfrastructureAsset(
        id="FIRE_02",
        name="East Industrial Fire Post",
        category="fire_station",
        zone_id="ZONE_IND_06",
        latitude=18.5180,
        longitude=73.9260,
        capacity=5,
        elevation_m=518.0,
        criticality="high",
        threshold_metric=78.0,
        description="Specialized chemical foam and heavy pumping unit positioned near industrial chemical plants.",
    ),

    # Rescue Centers
    "RESCUE_01": InfrastructureAsset(
        id="RESCUE_01",
        name="NDRF River Water Rescue Base",
        category="rescue_center",
        zone_id="ZONE_RIV_01",
        latitude=18.5310,
        longitude=73.8760,
        capacity=12,  # Zodiac inflatable motorized boats
        elevation_m=510.5,
        criticality="critical",
        threshold_metric=85.0,
        description="Staging post for specialized aquatic rescue personnel, inflatable boats, and sonar gear.",
    ),
    "RESCUE_02": InfrastructureAsset(
        id="RESCUE_02",
        name="Foothill Logistics & Air Evac Base",
        category="rescue_center",
        zone_id="ZONE_HILL_08",
        latitude=18.4730,
        longitude=73.8480,
        capacity=20,  # All-terrain rescue vehicles
        elevation_m=622.0,
        criticality="critical",
        threshold_metric=92.0,
        description="Highland helicopter landing pad and regional disaster logistics stockpile warehouse.",
    ),
    "RESCUE_03": InfrastructureAsset(
        id="RESCUE_03",
        name="Tech Park Quick Response Unit",
        category="rescue_center",
        zone_id="ZONE_TECH_04",
        latitude=18.5520,
        longitude=73.9380,
        capacity=6,
        elevation_m=526.0,
        criticality="moderate",
        threshold_metric=80.0,
        description="Paramedic ambulance hub and communications relay for the eastern sector.",
    ),
}

# 11 Synthetic Road Connections between the 8 zones
SYNTHETIC_ROADS: list[RoadSegment] = [
    RoadSegment(
        id="ROAD_01",
        name="Riverfront Arterial Causeway",
        source_zone_id="ZONE_RIV_01",
        target_zone_id="ZONE_BRG_03",
        distance_km=2.1,
        base_elevation_m=510.5,
        flood_water_threshold_m=1.5,
        road_class="arterial",
    ),
    RoadSegment(
        id="ROAD_02",
        name="Heritage Bridge Corridor",
        source_zone_id="ZONE_RIV_01",
        target_zone_id="ZONE_OLD_02",
        distance_km=2.4,
        base_elevation_m=518.0,
        flood_water_threshold_m=1.8,
        road_class="bridge_causeway",
    ),
    RoadSegment(
        id="ROAD_03",
        name="Old Town Relief Expressway",
        source_zone_id="ZONE_OLD_02",
        target_zone_id="ZONE_SUB_05",
        distance_km=3.2,
        base_elevation_m=545.0,
        flood_water_threshold_m=3.5,
        road_class="expressway",
    ),
    RoadSegment(
        id="ROAD_04",
        name="Bund Garden Weir Causeway",
        source_zone_id="ZONE_OLD_02",
        target_zone_id="ZONE_BRG_03",
        distance_km=3.0,
        base_elevation_m=515.0,
        flood_water_threshold_m=1.6,
        road_class="arterial",
    ),
    RoadSegment(
        id="ROAD_05",
        name="Tech Corridor Highway",
        source_zone_id="ZONE_BRG_03",
        target_zone_id="ZONE_TECH_04",
        distance_km=5.6,
        base_elevation_m=520.0,
        flood_water_threshold_m=2.2,
        road_class="expressway",
    ),
    RoadSegment(
        id="ROAD_06",
        name="East Industrial Bypass",
        source_zone_id="ZONE_BRG_03",
        target_zone_id="ZONE_IND_06",
        distance_km=4.8,
        base_elevation_m=514.0,
        flood_water_threshold_m=1.7,
        road_class="arterial",
    ),
    RoadSegment(
        id="ROAD_07",
        name="Silicon IT Link Road",
        source_zone_id="ZONE_TECH_04",
        target_zone_id="ZONE_IND_06",
        distance_km=3.6,
        base_elevation_m=522.0,
        flood_water_threshold_m=2.4,
        road_class="collector",
    ),
    RoadSegment(
        id="ROAD_08",
        name="Canal Feeder Avenue",
        source_zone_id="ZONE_TECH_04",
        target_zone_id="ZONE_CNL_07",
        distance_km=5.9,
        base_elevation_m=523.0,
        flood_water_threshold_m=2.5,
        road_class="collector",
    ),
    RoadSegment(
        id="ROAD_09",
        name="Industrial Canal Sluice Road",
        source_zone_id="ZONE_IND_06",
        target_zone_id="ZONE_CNL_07",
        distance_km=3.8,
        base_elevation_m=519.0,
        flood_water_threshold_m=2.0,
        road_class="arterial",
    ),
    RoadSegment(
        id="ROAD_10",
        name="Southern Ridge Highway",
        source_zone_id="ZONE_SUB_05",
        target_zone_id="ZONE_HILL_08",
        distance_km=3.5,
        base_elevation_m=600.0,
        flood_water_threshold_m=4.5,
        road_class="expressway",
    ),
    RoadSegment(
        id="ROAD_11",
        name="Canal Foothill Connector",
        source_zone_id="ZONE_CNL_07",
        target_zone_id="ZONE_HILL_08",
        distance_km=5.1,
        base_elevation_m=560.0,
        flood_water_threshold_m=3.8,
        road_class="collector",
    ),
]


def get_city_infrastructure_model() -> dict[str, Any]:
    """Return the complete static digital twin model (zones, roads, infrastructure)."""
    zones_payload = [
        {
            "id": z.id,
            "name": z.name,
            "latitude": z.latitude,
            "longitude": z.longitude,
            "elevation_m": z.elevation_m,
            "area_sq_km": z.area_sq_km,
            "population": z.population_density,
            "impervious_ratio": z.impervious_ratio,
            "baseline_drainage_mmh": z.baseline_drainage_mmh,
            "neighbors": list(z.neighbors),
            "description": z.description,
        }
        for z in SYNTHETIC_ZONES.values()
    ]

    infra_payload = [
        {
            "id": asset.id,
            "name": asset.name,
            "category": asset.category,
            "zone_id": asset.zone_id,
            "latitude": asset.latitude,
            "longitude": asset.longitude,
            "capacity": asset.capacity,
            "elevation_m": asset.elevation_m,
            "criticality": asset.criticality,
            "threshold_metric": asset.threshold_metric,
            "description": asset.description,
        }
        for asset in SYNTHETIC_INFRASTRUCTURE.values()
    ]

    roads_payload = [
        {
            "id": r.id,
            "name": r.name,
            "source_zone_id": r.source_zone_id,
            "target_zone_id": r.target_zone_id,
            "distance_km": r.distance_km,
            "base_elevation_m": r.base_elevation_m,
            "flood_water_threshold_m": r.flood_water_threshold_m,
            "road_class": r.road_class,
            "source_coords": [SYNTHETIC_ZONES[r.source_zone_id].latitude, SYNTHETIC_ZONES[r.source_zone_id].longitude],
            "target_coords": [SYNTHETIC_ZONES[r.target_zone_id].latitude, SYNTHETIC_ZONES[r.target_zone_id].longitude],
        }
        for r in SYNTHETIC_ROADS
    ]

    total_pop = sum(z.population_density for z in SYNTHETIC_ZONES.values())
    total_shelter_cap = sum(a.capacity for a in SYNTHETIC_INFRASTRUCTURE.values() if a.category == "shelter")
    total_hosp_beds = sum(a.capacity for a in SYNTHETIC_INFRASTRUCTURE.values() if a.category == "hospital")

    return {
        "status": "success",
        "city_name": "ResQGrid Metro Demonstration Basin",
        "total_population": total_pop,
        "total_shelter_capacity": total_shelter_cap,
        "total_hospital_beds": total_hosp_beds,
        "zones_count": len(zones_payload),
        "infrastructure_count": len(infra_payload),
        "roads_count": len(roads_payload),
        "zones": zones_payload,
        "infrastructure": infra_payload,
        "roads": roads_payload,
        "disclaimer": "FICTIONAL DIGITAL TWIN — EDUCATIONAL SIMULATION ONLY. NOT REAL-TIME FLOOD DATA OR VERIFIED EVACUATION GUIDANCE.",
    }


def evaluate_digital_twin_simulation(
    rainfall_mmh: float = 45.0,
    water_level_m: float = 1.0,
    drainage_efficiency_pct: float = 70.0,
    diffusion_iterations: int = 1,
) -> dict[str, Any]:
    """Execute the Digital Twin simulation pipeline using Phase 1 hydrological risk scores."""
    # 1. Run Phase 1 risk simulation
    risk_results = run_zone_risk_simulation(
        rainfall_mmh=rainfall_mmh,
        drainage_efficiency_pct=drainage_efficiency_pct,
        water_level_m=water_level_m,
        diffusion_iterations=diffusion_iterations,
    )

    zone_risk_map = {z["id"]: z for z in risk_results["zones"]}

    # 2. Evaluate Zone Impacts & Exposed Population
    total_exposed_population = 0
    affected_zones = []

    for z_id, z_data in zone_risk_map.items():
        sim_risk = z_data["simulated_risk"]
        zone_pop = z_data["population_density"]
        exposed_in_zone = int(round(zone_pop * (sim_risk / 100.0)))
        total_exposed_population += exposed_in_zone

        is_affected = sim_risk >= 60.0
        if is_affected:
            affected_zones.append({
                "id": z_id,
                "name": z_data["name"],
                "simulated_risk": sim_risk,
                "severity": z_data["severity"],
                "exposed_population": exposed_in_zone,
            })

    # 3. Evaluate Road Disruption
    evaluated_roads = []
    disrupted_roads_count = 0
    caution_roads_count = 0
    open_roads_count = 0

    for road in SYNTHETIC_ROADS:
        z_src = zone_risk_map.get(road.source_zone_id, {})
        z_tgt = zone_risk_map.get(road.target_zone_id, {})
        r_src = z_src.get("simulated_risk", 0.0)
        r_tgt = z_tgt.get("simulated_risk", 0.0)
        avg_risk = round((r_src + r_tgt) / 2.0, 1)

        is_water_breached = water_level_m >= road.flood_water_threshold_m
        is_risk_disrupted = avg_risk >= 65.0

        if is_water_breached or is_risk_disrupted:
            status = "disrupted"
            passability_pct = 0
            reason = "Submerged roadway / culvert overtopped" if is_water_breached else "Severe adjacent waterlogging"
            disrupted_roads_count += 1
        elif avg_risk >= 45.0 or water_level_m >= (road.flood_water_threshold_m * 0.75):
            status = "caution"
            passability_pct = 50
            reason = "Partial pooling; emergency 4x4 vehicles only"
            caution_roads_count += 1
        else:
            status = "open"
            passability_pct = 100
            reason = "Clear transit corridor"
            open_roads_count += 1

        evaluated_roads.append({
            "id": road.id,
            "name": road.name,
            "source_zone_id": road.source_zone_id,
            "target_zone_id": road.target_zone_id,
            "distance_km": road.distance_km,
            "road_class": road.road_class,
            "status": status,
            "passability_pct": passability_pct,
            "average_risk": avg_risk,
            "reason": reason,
            "source_coords": [SYNTHETIC_ZONES[road.source_zone_id].latitude, SYNTHETIC_ZONES[road.source_zone_id].longitude],
            "target_coords": [SYNTHETIC_ZONES[road.target_zone_id].latitude, SYNTHETIC_ZONES[road.target_zone_id].longitude],
        })

    # 4. Evaluate Infrastructure Asset Status
    evaluated_infra = []
    available_shelters_count = 0
    available_shelter_capacity = 0
    compromised_hospitals_count = 0
    strained_hospitals_count = 0
    closed_bridges_count = 0

    for asset in SYNTHETIC_INFRASTRUCTURE.values():
        z_data = zone_risk_map.get(asset.zone_id, {})
        z_risk = z_data.get("simulated_risk", 0.0)

        # Asset specific logic
        if asset.category == "hospital":
            if z_risk >= 80.0:
                status = "compromised"
                effective_capacity = int(asset.capacity * 0.3)
                status_desc = "Operating on backup generator; ground floor triage evacuated."
                compromised_hospitals_count += 1
            elif z_risk >= 60.0:
                status = "strained"
                effective_capacity = int(asset.capacity * 0.7)
                status_desc = "High casualty surge; external access road partially inundated."
                strained_hospitals_count += 1
            else:
                status = "operational"
                effective_capacity = asset.capacity
                status_desc = "Fully operational with normal bed intake capacity."

        elif asset.category == "shelter":
            if z_risk >= asset.threshold_metric:
                status = "inaccessible_or_flooded"
                effective_capacity = 0
                status_desc = "Shelter grounds flooded. Evacuees must be diverted to higher elevation."
            else:
                status = "available"
                effective_capacity = asset.capacity
                status_desc = f"Dry and accessible; ready to house {asset.capacity} evacuees."
                available_shelters_count += 1
                available_shelter_capacity += asset.capacity

        elif asset.category == "bridge":
            if water_level_m >= asset.threshold_metric or z_risk >= 70.0:
                status = "closed_submerged"
                effective_capacity = 0
                status_desc = f"Bridge deck closed due to water surge ({water_level_m:.1f}m ≥ {asset.threshold_metric:.1f}m limit)."
                closed_bridges_count += 1
            else:
                status = "open"
                effective_capacity = asset.capacity
                status_desc = "Bridge clear for both civilian and emergency vehicular transit."

        elif asset.category in ("fire_station", "rescue_center"):
            if z_risk >= asset.threshold_metric:
                status = "relocated_staged"
                effective_capacity = asset.capacity
                status_desc = "Apparatus relocated to safe high-ground staging post."
            else:
                status = "operational"
                effective_capacity = asset.capacity
                status_desc = "Active and responding to sector rescue dispatches."
        else:
            status = "operational"
            effective_capacity = asset.capacity
            status_desc = "Normal status."

        evaluated_infra.append({
            "id": asset.id,
            "name": asset.name,
            "category": asset.category,
            "zone_id": asset.zone_id,
            "latitude": asset.latitude,
            "longitude": asset.longitude,
            "base_capacity": asset.capacity,
            "effective_capacity": effective_capacity,
            "elevation_m": asset.elevation_m,
            "status": status,
            "status_description": status_desc,
            "zone_risk": z_risk,
        })

    # 5. Baseline Comparison (Gentle 15mm/h, 90% drainage, 0.3m water, 0 diffusion)
    baseline_exposed = 38400  # Predetermined standard baseline exposed population
    baseline_disrupted_roads = 0
    baseline_affected_infra = 0
    baseline_shelter_cap = 5150

    total_affected_infra = (
        compromised_hospitals_count
        + strained_hospitals_count
        + closed_bridges_count
        + (len([a for a in evaluated_infra if a["category"] == "shelter" and a["status"] != "available"]))
    )

    summary = {
        "affected_zones_count": len(affected_zones),
        "total_zones": len(SYNTHETIC_ZONES),
        "total_population": sum(z.population_density for z in SYNTHETIC_ZONES.values()),
        "simulated_exposed_population": total_exposed_population,
        "disrupted_roads_count": disrupted_roads_count,
        "caution_roads_count": caution_roads_count,
        "open_roads_count": open_roads_count,
        "total_roads": len(SYNTHETIC_ROADS),
        "affected_infrastructure_count": total_affected_infra,
        "compromised_hospitals_count": compromised_hospitals_count,
        "strained_hospitals_count": strained_hospitals_count,
        "closed_bridges_count": closed_bridges_count,
        "available_shelters_count": available_shelters_count,
        "available_shelter_capacity": available_shelter_capacity,
    }

    comparison = {
        "baseline_exposed_population": baseline_exposed,
        "delta_exposed_population": total_exposed_population - baseline_exposed,
        "baseline_disrupted_roads": baseline_disrupted_roads,
        "delta_disrupted_roads": disrupted_roads_count - baseline_disrupted_roads,
        "baseline_available_shelter_capacity": baseline_shelter_cap,
        "delta_available_shelter_capacity": available_shelter_capacity - baseline_shelter_cap,
    }

    return {
        "model_type": "fictional_digital_twin_sandbox",
        "disclaimer": "FICTIONAL DIGITAL TWIN — EDUCATIONAL SIMULATION ONLY. NOT REAL-TIME FLOOD DATA OR VERIFIED EVACUATION GUIDANCE.",
        "parameters": {
            "rainfall_mm_per_hour": rainfall_mmh,
            "water_level_meters": water_level_m,
            "drainage_efficiency_pct": drainage_efficiency_pct,
            "diffusion_iterations": diffusion_iterations,
        },
        "zones": risk_results["zones"],
        "roads": evaluated_roads,
        "infrastructure": evaluated_infra,
        "affected_zones": affected_zones,
        "summary": summary,
        "comparison": comparison,
    }
