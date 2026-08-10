"""Prototype recommendation engine using simulated emergency resources only."""

from math import asin, cos, radians, sin, sqrt

from services.emergency_analyzer import EmergencyAnalysis


# Simulated hackathon data. These resources are not connected to real services.
SIMULATED_RESOURCES = [
    {"id": "RB-02", "name": "Rescue Boat 02", "type": "Rescue Boat", "latitude": 28.6214, "longitude": 77.1971, "status": "Available", "capacity": 10},
    {"id": "RB-03", "name": "Rescue Boat 03", "type": "Rescue Boat", "latitude": 28.6352, "longitude": 77.2154, "status": "Standby", "capacity": 8},
    {"id": "RT-01", "name": "Rescue Team 01", "type": "Rescue Team", "latitude": 28.6246, "longitude": 77.2028, "status": "Available", "capacity": 12},
    {"id": "RT-02", "name": "Rescue Team 02", "type": "Rescue Team", "latitude": 28.6042, "longitude": 77.2062, "status": "Available", "capacity": 10},
    {"id": "MT-01", "name": "Medical Team 01", "type": "Medical Team", "latitude": 28.6178, "longitude": 77.1948, "status": "Available", "capacity": 6},
    {"id": "AM-01", "name": "Ambulance 01", "type": "Ambulance", "latitude": 28.6086, "longitude": 77.2181, "status": "Available", "capacity": 3},
    {"id": "RC-02", "name": "Road Clearance Team 02", "type": "Road Clearance Team", "latitude": 28.6298, "longitude": 77.1994, "status": "Available", "capacity": 8},
    {"id": "ES-01", "name": "Emergency Supply Vehicle 01", "type": "Emergency Supply Vehicle", "latitude": 28.6012, "longitude": 77.1965, "status": "Available", "capacity": 20},
    {"id": "SS-01", "name": "Shelter Support Team 01", "type": "Shelter Support Team", "latitude": 28.6271, "longitude": 77.2201, "status": "Available", "capacity": 15},
]

# This is a fixed, simulated reference point for demo distance calculations.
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
    needs = []
    flood_conditions = analysis.water_condition in {"Flooded", "Flooded homes", "Rising water"}

    if analysis.disaster_type == "Flood" and (analysis.road_status == "Blocked" or flood_conditions):
        needs.append(("Rescue Boat", "Flooded conditions make water rescue the most suitable response.", 100))

    if analysis.disaster_type == "Flood":
        needs.append(("Rescue Team", "Flood response requires an on-site rescue and assessment team.", 90))

    medical_groups = {"elderly", "injured", "infants", "pregnant women", "disabled people"}
    if medical_groups.intersection(analysis.vulnerable_people):
        needs.append(("Medical Team", "Vulnerable people may require medical assessment and support.", 85))

    if analysis.road_status == "Blocked":
        needs.append(("Road Clearance Team", "Blocked access may delay response teams and requires clearance support.", 80))

    if analysis.people_at_risk is not None and analysis.people_at_risk >= 20:
        needs.append(("Emergency Supply Vehicle", "The reported number of people may require additional emergency supplies.", 65))

    if analysis.water_condition == "Flooded homes" and crisis_score <= 75:
        needs.append(("Shelter Support Team", "Flooded homes may require temporary shelter support.", 60))

    if not needs:
        needs.append(("Rescue Team", "A field team can assess the reported flood conditions.", 50))

    # Critical reports receive the core multi-resource response; other reports
    # are intentionally limited to the two strongest suitable recommendations.
    return needs if crisis_score > 75 else needs[:2]


def select_resource(resource_type: str, suitability_priority: int) -> tuple[dict, float, int] | None:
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


def recommend_resources(analysis: EmergencyAnalysis, crisis_score: int) -> tuple[list[dict], str]:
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

    resource_types = [recommendation["resource_type"].lower() for recommendation in recommendations]
    if len(resource_types) == 1:
        summary = f"{recommendations[0]['resource_type']} is the top simulated response based on the reported conditions."
    else:
        summary = f"Simulated {', '.join(resource_types[:-1])}, and {resource_types[-1]} support are prioritized for this incident."
    return recommendations, summary
