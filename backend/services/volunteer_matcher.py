"""Disaster-specific skill matching and safety advisory engine for CrisisMind.

Evaluates approved, available volunteers against incident disaster requirements
(Flood, Fire, Earthquake, Cyclone), geographic proximity, and field safety protocols.

SAFETY PROTOCOL & SIMULATION NOTICE:
1. Untrained volunteers are strictly excluded from hazardous structural fire entry,
   collapsed building void search, and swiftwater rescue.
2. Recommendations are advisory decision-support suggestions for authorized dispatchers.
3. Every suggestion carries simulation disclaimers and human authorization safeguards.
"""

from typing import Any
import math
from database import list_volunteers


DISASTER_SKILL_PROFILES: dict[str, dict[str, Any]] = {
    "Flood": {
        "primary_skills": ["boat_support", "evacuation_support"],
        "supporting_skills": ["first_aid", "logistics", "shelter_support", "communications"],
        "safety_advisories": [
            "WATER RESCUE RESTRICTION: Swiftwater transit and boat deployment require certified marine handlers.",
            "SHORELINE OPERATIONS: Non-marine certified volunteers must remain at designated shoreline evacuation collection points.",
        ],
    },
    "Fire": {
        "primary_skills": ["evacuation_support", "first_aid"],
        "supporting_skills": ["logistics", "communications", "technical_support"],
        "safety_advisories": [
            "STRUCTURAL ENTRY PROHIBITED: Untrained personnel are strictly excluded from structural entry or active fire perimeters.",
            "PERIMETER STAGING ONLY: Volunteer tasks restricted to outer evacuation guidance, hydration, and medical triage staging.",
        ],
    },
    "Earthquake": {
        "primary_skills": ["first_aid", "shelter_support"],
        "supporting_skills": ["logistics", "communications", "technical_support", "evacuation_support"],
        "safety_advisories": [
            "COLLAPSE RISK EXCLUSION: Untrained volunteers are prohibited from entering damaged structures or void spaces.",
            "RELIEF CAMP FOCUS: Tasks restricted to open-field triage centers, shelter distribution, and casualty tracking.",
        ],
    },
    "Cyclone": {
        "primary_skills": ["debris_clearance", "shelter_support"],
        "supporting_skills": ["evacuation_support", "first_aid", "logistics", "communications"],
        "safety_advisories": [
            "ELECTRICAL HAZARD CAUTION: Debris clearance crews must verify power line isolation before clearing trees or roads.",
            "HIGH WIND CAUTION: Outdoor clearance work must cease during gale gusts and active squalls.",
        ],
    },
}

DEFAULT_SAFETY_ADVISORY = [
    "ADVISORY NOTICE: Volunteer suggestions are decision-support aids for commander evaluation.",
    "PERSONAL SAFETY: All field personnel must operate in minimum pairs with protective equipment.",
]


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance between two GPS coordinates in kilometers."""
    radius_earth_km = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2.0) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(dlon / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return radius_earth_km * c


def match_volunteers_for_incident(
    incident: dict[str, Any],
    max_recommendations: int = 10,
) -> list[dict[str, Any]]:
    """Rank approved and available volunteers against an emergency incident.

    Args:
        incident: Incident dictionary with 'disaster', 'latitude', 'longitude', 'severity'.
        max_recommendations: Max candidate matches to return.

    Returns:
        List of recommended volunteer matches sorted by match score.
    """
    raw_disaster = incident.get("disaster", "Flood")
    norm_disaster = str(raw_disaster).strip().title()
    profile = DISASTER_SKILL_PROFILES.get(norm_disaster, DISASTER_SKILL_PROFILES["Flood"])

    primary_skills = set(profile["primary_skills"])
    supporting_skills = set(profile["supporting_skills"])
    disaster_advisories = profile["safety_advisories"]

    incident_lat = incident.get("latitude")
    incident_lon = incident.get("longitude")
    has_coords = incident_lat is not None and incident_lon is not None

    # Fetch candidate pool: approved and available volunteers only
    candidate_volunteers = list_volunteers(
        status_filter="approved",
        availability_filter="available",
        mask_contact=True,
    )

    ranked_candidates: list[dict[str, Any]] = []

    for volunteer in candidate_volunteers:
        # Exclude volunteers already engaged in active tasks
        if volunteer.get("active_assignments_count", 0) > 0:
            continue

        vol_skills = set(volunteer.get("skills", []))
        matched_primary = sorted(list(vol_skills.intersection(primary_skills)))
        matched_supporting = sorted(list(vol_skills.intersection(supporting_skills)))
        all_matched_skills = matched_primary + [s for s in matched_supporting if s not in matched_primary]

        # Calculate skill score (base 0 to 65 points)
        skill_score = 0
        if matched_primary:
            skill_score += 35
            if len(matched_primary) > 1:
                skill_score += 10
        skill_score += min(len(matched_supporting) * 12, 24)

        # Calculate proximity score (0 to 30 points)
        distance_km: float | None = None
        proximity_score = 12  # Neutral default when coordinates missing

        vol_lat = volunteer.get("latitude")
        vol_lon = volunteer.get("longitude")
        if has_coords and vol_lat is not None and vol_lon is not None:
            try:
                distance_km = round(haversine_km(float(incident_lat), float(incident_lon), float(vol_lat), float(vol_lon)), 1)
                if distance_km <= 5.0:
                    proximity_score = 30
                elif distance_km <= 15.0:
                    proximity_score = 22
                elif distance_km <= 30.0:
                    proximity_score = 14
                else:
                    proximity_score = 5
            except Exception:
                distance_km = None
                proximity_score = 10

        # Calculate total match score clamped to 15 - 95
        raw_score = skill_score + proximity_score
        # Bonus for relevant certifications
        certs = volunteer.get("certifications", "").lower()
        if "cert" in certs or "medic" in certs or "rescue" in certs or "licen" in certs:
            raw_score += 5

        match_score = max(15, min(95, raw_score))

        # Explainable reasoning
        reasons = []
        if matched_primary:
            reasons.append(f"High-priority skills matched: {', '.join(s.replace('_', ' ').title() for s in matched_primary)}")
        if matched_supporting:
            reasons.append(f"Supporting skills: {', '.join(s.replace('_', ' ').title() for s in matched_supporting)}")
        if distance_km is not None:
            reasons.append(f"Approx. {distance_km} km from incident service area")
        elif volunteer.get("service_area"):
            reasons.append(f"Service Area: {volunteer.get('service_area')}")
        if volunteer.get("certifications"):
            reasons.append(f"Certifications: {volunteer.get('certifications')}")

        ranked_candidates.append({
            "volunteer_id": volunteer["id"],
            "display_name": volunteer["display_name"],
            "service_area": volunteer["service_area"],
            "approximate_distance_km": distance_km,
            "match_score": match_score,
            "matched_skills": all_matched_skills,
            "reasons": reasons,
            "safety_advisories": disaster_advisories,
            "status": volunteer["status"],
            "availability": volunteer["availability"],
            "certifications": volunteer.get("certifications", ""),
            "notes": volunteer.get("notes", ""),
            "is_simulation": True,
            "disclaimer": "DEMO / SIMULATION ONLY: Volunteer skill recommendation for authorized emergency decision support. No real dispatch occurs.",
        })

    # Sort descending by match score, then distance
    ranked_candidates.sort(
        key=lambda x: (
            -x["match_score"],
            x["approximate_distance_km"] if x["approximate_distance_km"] is not None else 999.0,
        )
    )

    return ranked_candidates[:max_recommendations]

