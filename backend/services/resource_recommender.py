"""Prototype recommendation engine using simulated multi-disaster emergency resources.

These resources are strictly simulated decision-support data for demonstrations
and are NOT connected to real 911/112 municipal dispatch systems.
"""

from math import asin, cos, radians, sin, sqrt
from typing import Any

from services.disaster_engine import get_disaster_strategy
from services.emergency_analyzer import EmergencyAnalysis

# Simulated resources catalog covering Flood, Fire, Earthquake, and Cyclone scenarios.
SIMULATED_RESOURCES: list[dict[str, Any]] = [
    # Flood Resources
    {"id": "RB-02", "name": "Rescue Boat 02", "type": "Rescue Boat", "latitude": 28.6214, "longitude": 77.1971, "status": "Available", "capacity": 10},
    {"id": "RB-03", "name": "Rescue Boat 03", "type": "Rescue Boat", "latitude": 28.6352, "longitude": 77.2154, "status": "Standby", "capacity": 8},
    {"id": "RT-01", "name": "Rescue Team 01", "type": "Rescue Team", "latitude": 28.6246, "longitude": 77.2028, "status": "Available", "capacity": 12},
    {"id": "RT-02", "name": "Rescue Team 02", "type": "Rescue Team", "latitude": 28.6042, "longitude": 77.2062, "status": "Available", "capacity": 10},
    {"id": "MT-01", "name": "Medical Team 01", "type": "Medical Team", "latitude": 28.6178, "longitude": 77.1948, "status": "Available", "capacity": 6},
    {"id": "AM-01", "name": "Ambulance 01", "type": "Ambulance", "latitude": 28.6086, "longitude": 77.2181, "status": "Available", "capacity": 3},
    {"id": "RC-02", "name": "Road Clearance Team 02", "type": "Road Clearance Team", "latitude": 28.6298, "longitude": 77.1994, "status": "Available", "capacity": 8},
    {"id": "ES-01", "name": "Emergency Supply Vehicle 01", "type": "Emergency Supply Vehicle", "latitude": 28.6012, "longitude": 77.1965, "status": "Available", "capacity": 20},
    {"id": "SS-01", "name": "Shelter Support Team 01", "type": "Shelter Support Team", "latitude": 28.6271, "longitude": 77.2201, "status": "Available", "capacity": 15},

    # Fire Resources
    {"id": "FB-01", "name": "Fire Tender 01", "type": "Fire Brigade", "latitude": 28.6150, "longitude": 77.2090, "status": "Available", "capacity": 8},
    {"id": "FB-02", "name": "Fire Brigade Heavy Pump 02", "type": "Fire Brigade", "latitude": 28.6320, "longitude": 77.2180, "status": "Standby", "capacity": 10},
    {"id": "HM-01", "name": "HazMat Chemical Response Unit 01", "type": "HazMat Team", "latitude": 28.6250, "longitude": 77.1950, "status": "Available", "capacity": 6},
    {"id": "TA-01", "name": "Trauma Ambulance 01", "type": "Ambulance", "latitude": 28.6180, "longitude": 77.2120, "status": "Available", "capacity": 4},

    # Earthquake Resources
    {"id": "USAR-01", "name": "USAR Structural Search Unit 01", "type": "USAR Team", "latitude": 28.6280, "longitude": 77.2050, "status": "Available", "capacity": 15},
    {"id": "K9-01", "name": "K-9 Canine Search Squad 01", "type": "Canine Unit", "latitude": 28.6200, "longitude": 77.2010, "status": "Available", "capacity": 4},
    {"id": "SE-01", "name": "Structural Collapse Engineering Team", "type": "Structural Assessment Team", "latitude": 28.6310, "longitude": 77.1980, "status": "Available", "capacity": 6},

    # Cyclone Resources
    {"id": "TC-01", "name": "Tree & Debris Clearance Crew 01", "type": "Tree Clearance Crew", "latitude": 28.6120, "longitude": 77.2040, "status": "Available", "capacity": 12},
    {"id": "EP-01", "name": "Emergency Mobile Generator Unit 01", "type": "Emergency Power Unit", "latitude": 28.6240, "longitude": 77.2150, "status": "Available", "capacity": 8},
    {"id": "EV-01", "name": "High-Capacity Evacuation Carrier 01", "type": "Evacuation Transport", "latitude": 28.6300, "longitude": 77.2080, "status": "Available", "capacity": 40},
]

DEMO_INCIDENT_COORDINATES = {"latitude": 28.6229, "longitude": 77.1980}


def haversine_distance_km(latitude_one: float, longitude_one: float, latitude_two: float, longitude_two: float) -> float:
    """Return an approximate distance between two simulated coordinate pairs."""
    earth_radius_km = 6371.0
    latitude_delta = radians(latitude_two - latitude_one)
    longitude_delta = radians(longitude_two - longitude_one)
    haversine_value = (
        sin(latitude_delta / 2) ** 2
        + cos(radians(latitude_one)) * cos(radians(latitude_two)) * sin(longitude_delta / 2) ** 2
    )
    return earth_radius_km * 2 * asin(sqrt(haversine_value))


def get_resource_needs(analysis: EmergencyAnalysis, crisis_score: int) -> list[tuple[str, str, int]]:
    """Return resource types, reasons, and suitability priorities for this report."""
    strategy = get_disaster_strategy(analysis.disaster_type)
    return strategy.get_resource_needs(analysis, crisis_score)


def select_resource(resource_type: str, suitability_priority: int) -> tuple[dict[str, Any], float, int] | None:
    candidates = [resource for resource in SIMULATED_RESOURCES if resource["type"] == resource_type]
    if not candidates:
        return None

    ranked_candidates = []
    for resource in candidates:
        distance = haversine_distance_km(
            DEMO_INCIDENT_COORDINATES["latitude"],
            DEMO_INCIDENT_COORDINATES["longitude"],
            resource["latitude"],
            resource["longitude"],
        )
        availability_score = 20 if resource["status"] == "Available" else 5
        ranking_score = suitability_priority + availability_score - min(distance, 20)
        ranked_candidates.append((resource, distance, ranking_score))

    return max(ranked_candidates, key=lambda candidate: candidate[2])


def recommend_resources(analysis: EmergencyAnalysis, crisis_score: int) -> tuple[list[dict[str, Any]], str]:
    """Return ranked simulated resources with transparent, demo-only reasons."""
    recommendations = []
    for resource_type, reason, suitability_priority in get_resource_needs(analysis, crisis_score):
        selected = select_resource(resource_type, suitability_priority)
        if selected is None:
            continue

        resource, distance, _ = selected
        recommendations.append({
            "resource_id": resource["id"],
            "resource_name": resource["name"],
            "resource_type": resource["type"],
            "distance_km": round(distance, 1),
            "distance_label": "Approx. demo distance",
            "status": resource["status"],
            "reason": reason,
            "latitude": resource["latitude"],
            "longitude": resource["longitude"],
        })

    if not recommendations:
        return [], "No simulated resource recommendation is available for this report."

    resource_types = [recommendation["resource_type"] for recommendation in recommendations]
    if len(resource_types) == 1:
        summary = f"{resource_types[0]} is the top simulated response based on the reported {analysis.disaster_type.lower()} conditions."
    else:
        summary = f"Simulated {', '.join(resource_types[:-1])}, and {resource_types[-1]} support are prioritized for this {analysis.disaster_type.lower()} incident."
    return recommendations, summary
