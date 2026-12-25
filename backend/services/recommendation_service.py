"""Data-driven smart emergency-resource recommendations for the CrisisMind demo."""

import json
import math
from pathlib import Path
import re
from typing import Any

from services.resource_recommender import SIMULATED_RESOURCES

RESOURCE_FILE = Path(__file__).resolve().parents[1] / "data" / "resources.json"
EARTH_RADIUS_KM = 6371.0


def haversine_distance_km(latitude_one: float, longitude_one: float, latitude_two: float, longitude_two: float) -> float:
    """Return the great-circle distance between two valid coordinates."""
    latitude_delta = math.radians(latitude_two - latitude_one)
    longitude_delta = math.radians(longitude_two - longitude_one)
    haversine_value = (
        math.sin(latitude_delta / 2) ** 2
        + math.cos(math.radians(latitude_one)) * math.cos(math.radians(latitude_two)) * math.sin(longitude_delta / 2) ** 2
    )
    return EARTH_RADIUS_KM * 2 * math.asin(math.sqrt(haversine_value))


def _number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _people_count(value: Any) -> int:
    if isinstance(value, int) and value >= 0:
        return value
    match = re.search(r"\d+", str(value or ""))
    if match:
        return int(match.group())
    labels = {"very high": 50, "high": 25, "moderate": 10, "medium": 10, "low": 3}
    text = str(value or "").lower()
    return next((count for label, count in labels.items() if label in text), 0)


def _load_resources() -> list[dict[str, Any]]:
    """Load valid demo assets, combining persistent and simulated fallback resources."""
    try:
        resources = json.loads(RESOURCE_FILE.read_text(encoding="utf-8"))
        if isinstance(resources, list) and len(resources) > 0:
            return [resource for resource in resources if isinstance(resource, dict)]
    except (OSError, ValueError, TypeError):
        pass
    return SIMULATED_RESOURCES


def _required_resource_type(disaster_type: Any, risk_level: Any, people_at_risk: int) -> str:
    disaster = str(disaster_type or "").lower()
    risk = str(risk_level or "").upper()
    if "fire" in disaster:
        return "Fire Brigade"
    if "earthquake" in disaster or "quake" in disaster or "collapse" in disaster:
        return "USAR Team" if risk in {"HIGH", "CRITICAL"} else "Ambulance"
    if "cyclone" in disaster or "storm" in disaster or "wind" in disaster:
        return "Tree Clearance Crew" if risk in {"HIGH", "CRITICAL"} else "Shelter"
    if any(term in disaster for term in ("medical", "health", "injury", "accident")):
        return "Ambulance"
    if people_at_risk >= 60 or ("evacuation" in disaster and risk in {"HIGH", "CRITICAL"}):
        return "Shelter"
    if any(term in disaster for term in ("flood", "water")):
        return "Rescue Boat"
    return "Ambulance" if risk == "CRITICAL" else "Shelter"


def _eta(distance_km: float | None, resource_type: str) -> str:
    if distance_km is None:
        return "ETA unavailable"
    speeds_kmh = {
        "Ambulance": 40,
        "Fire Brigade": 35,
        "Rescue Boat": 20,
        "Shelter": 30,
        "USAR Team": 30,
        "Tree Clearance Crew": 25,
        "Emergency Power Unit": 25,
    }
    minutes = max(5, math.ceil(distance_km / speeds_kmh.get(resource_type, 30) * 60))
    return f"{minutes} minutes"


def _reason(disaster_type: Any, risk_level: Any, road_blocked: bool, resource_type: str, people_at_risk: int) -> str:
    disaster = str(disaster_type or "emergency").strip().title()
    if resource_type == "Rescue Boat":
        suffix = " with blocked roads" if road_blocked else " requiring water-rescue capability"
        return f"{disaster} detected{suffix}; a Rescue Boat is the most suitable available resource."
    if resource_type == "Fire Brigade":
        return "Fire emergency detected; Fire Brigade is the most suitable available resource."
    if resource_type == "USAR Team":
        return "Structural collapse or earthquake detected; USAR search teams prioritized for victim extrication."
    if resource_type == "Tree Clearance Crew":
        return "Cyclone damage or blocked roads detected; Tree Clearance Crew prioritized."
    if resource_type == "Ambulance":
        return "Medical response is prioritized; the nearest suitable Ambulance was selected."
    if resource_type == "Shelter":
        return f"{people_at_risk} people may require evacuation support; Shelter capacity is prioritized."
    return f"{str(risk_level or 'Active').title()} incident matched to the most suitable available resource."


def _unavailable_recommendation(required_type: str, reason: str) -> dict[str, Any]:
    return {
        "recommended_resource": required_type,
        "resource_id": None,
        "distance_km": None,
        "eta": "ETA unavailable",
        "reason": reason,
    }


def recommend_best_resource(
    incident_latitude: Any,
    incident_longitude: Any,
    disaster_type: Any,
    risk_level: Any,
    people_at_risk: Any,
    *,
    priority_rank: Any = None,
    road_blocked: bool = False,
) -> dict[str, Any]:
    """Find the single closest matching available resource."""
    people_count = _people_count(people_at_risk)
    required_type = _required_resource_type(disaster_type, risk_level, people_count)
    reason = _reason(disaster_type, risk_level, road_blocked, required_type, people_count)

    latitude = _number(incident_latitude)
    longitude = _number(incident_longitude)
    if latitude is None or longitude is None:
        return _unavailable_recommendation(required_type, reason)

    resources = _load_resources()
    candidates = [
        resource for resource in resources
        if resource.get("type") == required_type
        and resource.get("available", resource.get("status") == "Available")
    ]
    if not candidates:
        # Fallback to any resource of the same type even if standby
        candidates = [resource for resource in resources if resource.get("type") == required_type]
    if not candidates:
        # Fallback to general rescue team or ambulance
        candidates = [
            resource for resource in resources
            if resource.get("type") in ("Ambulance", "Rescue Team", "Rescue Boat", "Fire Brigade")
        ]
    if not candidates:
        return _unavailable_recommendation(required_type, reason)

    ranked: list[tuple[float, dict[str, Any]]] = []
    for candidate in candidates:
        res_lat = _number(candidate.get("latitude"))
        res_lon = _number(candidate.get("longitude"))
        if res_lat is not None and res_lon is not None:
            dist = haversine_distance_km(latitude, longitude, res_lat, res_lon)
            ranked.append((dist, candidate))

    if not ranked:
        return _unavailable_recommendation(required_type, reason)

    best_distance, best_resource = min(ranked, key=lambda pair: pair[0])
    return {
        "recommended_resource": best_resource.get("type", required_type),
        "resource_id": best_resource.get("id"),
        "distance_km": round(best_distance, 1),
        "eta": _eta(best_distance, best_resource.get("type", required_type)),
        "reason": reason,
    }
