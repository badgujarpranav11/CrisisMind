"""Spatiotemporal duplicate incident detection, clustering, and conflict analysis service."""

from datetime import datetime, timezone
import math
import os
import re
from typing import Any

# Configurable spatial radius and temporal window
DEFAULT_SPATIAL_RADIUS_METERS = float(os.getenv("CRISIS_CLUSTER_RADIUS_METERS", "500.0"))
DEFAULT_TEMPORAL_WINDOW_SECONDS = float(os.getenv("CRISIS_CLUSTER_TIME_WINDOW_SEC", "1800.0"))  # 30 mins

STOP_WORDS = {
    "a", "about", "above", "after", "again", "against", "all", "am", "an", "and", "any", "are",
    "as", "at", "be", "because", "been", "before", "being", "below", "between", "both", "but",
    "by", "could", "did", "do", "does", "doing", "down", "during", "each", "few", "for", "from",
    "further", "had", "has", "have", "having", "he", "her", "here", "hers", "herself", "him",
    "himself", "his", "how", "i", "if", "in", "into", "is", "it", "its", "itself", "just", "me",
    "more", "most", "my", "myself", "no", "nor", "not", "now", "of", "off", "on", "once", "only",
    "or", "other", "our", "ours", "ourselves", "out", "over", "own", "s", "same", "she", "should",
    "so", "some", "such", "than", "that", "the", "their", "theirs", "them", "themselves", "then",
    "there", "these", "they", "this", "those", "through", "to", "too", "under", "until", "up",
    "very", "was", "we", "were", "what", "when", "where", "which", "while", "who", "whom", "why",
    "will", "with", "would", "you", "your", "yours", "yourself", "yourselves",
}

CRITICAL_EMERGENCY_KEYWORDS = {
    # Flood keywords
    "submerged", "submergence", "flood", "flooded", "flooding", "water", "overflow", "overflowing", "inundat",
    # Fire keywords
    "fire", "flames", "smoke", "blaze", "burn", "burning", "hazmat", "inferno", "combust",
    # Earthquake keywords
    "earthquake", "quake", "tremor", "aftershock", "seismic", "rubble", "fissure", "slab",
    # Cyclone keywords
    "cyclone", "gale", "hurricane", "storm", "surge", "uprooted", "wind", "gust",
    # Common emergency elements
    "trapped", "stranded", "stuck", "roof", "rooftop", "elderly", "infant", "child", "children",
    "injured", "pregnant", "medical", "hospital", "ambulance", "rescue", "boat", "blocked",
    "debris", "collapsed", "power", "electrical", "wire", "cable", "pole", "bus", "car", "vehicle",
}


def haversine_distance_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate geographic great-circle distance between two GPS coordinates in meters."""
    R = 6371000.0  # Earth radius in meters
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return R * c


def normalize_text_tokens(text: str) -> set[str]:
    """Normalize text into lowercase alphanumeric keyword tokens excluding stop words."""
    if not isinstance(text, str):
        return set()
    cleaned = re.sub(r"[^a-zA-Z0-9\s]", " ", text.lower())
    tokens = {word for word in cleaned.split() if len(word) > 2 and word not in STOP_WORDS}
    return tokens


def parse_iso_timestamp(timestamp_str: str | None) -> datetime:
    """Parse ISO-8601 string or fallback to current UTC time."""
    if not timestamp_str or not isinstance(timestamp_str, str):
        return datetime.now(timezone.utc)
    try:
        # Handle 'Z' suffix
        normalized = timestamp_str.replace("Z", "+00:00")
        return datetime.fromisoformat(normalized)
    except Exception:
        return datetime.now(timezone.utc)


def calculate_token_similarity(text1: str, text2: str) -> tuple[float, set[str]]:
    """Compute Jaccard token overlap between two descriptions and return shared emergency keywords."""
    tokens1 = normalize_text_tokens(text1)
    tokens2 = normalize_text_tokens(text2)

    if not tokens1 or not tokens2:
        return 0.0, set()

    intersection = tokens1.intersection(tokens2)
    union = tokens1.union(tokens2)
    jaccard = len(intersection) / len(union) if union else 0.0

    shared_emergency_terms = intersection.intersection(CRITICAL_EMERGENCY_KEYWORDS)
    return round(jaccard, 3), shared_emergency_terms


def detect_report_conflicts(incident_a: dict[str, Any], incident_b: dict[str, Any]) -> list[str]:
    """Identify operational discrepancies between two linked or candidate reports."""
    conflicts: list[str] = []

    # Severity divergence
    sev_a = str(incident_a.get("severity") or "Moderate").title()
    sev_b = str(incident_b.get("severity") or "Moderate").title()
    score_a = incident_a.get("crisis_score") or 0
    score_b = incident_b.get("crisis_score") or 0

    if sev_a != sev_b and abs(score_a - score_b) >= 20:
        conflicts.append(
            f"Severity divergence: Report #{incident_a.get('id')} assessed as {sev_a} ({score_a}/100) "
            f"vs Report #{incident_b.get('id')} assessed as {sev_b} ({score_b}/100)."
        )

    # People at risk divergence
    nlp_a = incident_a.get("analysis") or {}
    nlp_b = incident_b.get("analysis") or {}
    people_a = nlp_a.get("people_at_risk")
    people_b = nlp_b.get("people_at_risk")
    if (
        people_a is not None
        and people_b is not None
        and abs(people_a - people_b) >= 5
    ):
        conflicts.append(
            f"Discrepancy in estimated victims: Report #{incident_a.get('id')} reported {people_a} people "
            f"vs Report #{incident_b.get('id')} reported {people_b} people at risk."
        )

    # Road accessibility status divergence
    road_a = nlp_a.get("road_status")
    road_b = nlp_b.get("road_status")
    if road_a and road_b and road_a != road_b and "not reported" not in (road_a.lower(), road_b.lower()):
        conflicts.append(
            f"Conflicting road accessibility: Report #{incident_a.get('id')} reported road is '{road_a}' "
            f"vs Report #{incident_b.get('id')} reported road is '{road_b}'."
        )

    return conflicts


def evaluate_duplicate_candidate(
    new_report: dict[str, Any],
    existing_report: dict[str, Any],
    max_radius_meters: float = DEFAULT_SPATIAL_RADIUS_METERS,
    max_time_window_sec: float = DEFAULT_TEMPORAL_WINDOW_SECONDS,
) -> dict[str, Any]:
    """Evaluate whether two emergency reports likely represent the same incident.

    Returns explainable heuristic match score, match tier, human-readable reasons,
    and operational conflict warnings.
    """
    reasons: list[str] = []
    disaster_a = str(new_report.get("disaster") or "").strip().lower()
    disaster_b = str(existing_report.get("disaster") or "").strip().lower()

    # 1. Disaster Category Check
    disaster_match = bool(disaster_a and disaster_b and (disaster_a in disaster_b or disaster_b in disaster_a))
    if not disaster_match:
        return {
            "is_duplicate_candidate": False,
            "match_confidence": 0,
            "match_tier": "UNRELATED",
            "distance_meters": None,
            "time_delta_minutes": None,
            "reasons": [f"Different disaster categories: '{new_report.get('disaster')}' vs '{existing_report.get('disaster')}'."],
            "conflicts": [],
        }

    # 2. Spatiotemporal Distance Check
    has_coords_a = new_report.get("coordinates_available") and new_report.get("latitude") is not None
    has_coords_b = existing_report.get("coordinates_available") and existing_report.get("latitude") is not None

    distance_m = None
    spatial_score = 0.0

    if has_coords_a and has_coords_b:
        distance_m = haversine_distance_meters(
            float(new_report["latitude"]),
            float(new_report["longitude"]),
            float(existing_report["latitude"]),
            float(existing_report["longitude"]),
        )

        if distance_m <= max_radius_meters:
            # Linear decay from 100 at 0m to 50 at max_radius_meters
            spatial_score = 100.0 - (50.0 * (distance_m / max_radius_meters))
            reasons.append(
                f"Within {round(distance_m)}m (threshold: {int(max_radius_meters)}m)."
            )
        else:
            reasons.append(
                f"Location is {round(distance_m)}m away, exceeding {int(max_radius_meters)}m threshold."
            )
    else:
        # Fallback to text address similarity if GPS coordinates missing
        loc_sim, shared_loc_tokens = calculate_token_similarity(
            str(new_report.get("location") or ""),
            str(existing_report.get("location") or ""),
        )
        if loc_sim >= 0.4:
            spatial_score = 65.0
            reasons.append(
                f"Coordinates missing; matched on location text similarity ({int(loc_sim * 100)}%)."
            )
        else:
            reasons.append("Exact GPS coordinates unavailable and location texts do not match.")

    # 3. Temporal Proximity Check
    time_a = parse_iso_timestamp(new_report.get("created_at"))
    time_b = parse_iso_timestamp(existing_report.get("created_at"))
    time_delta_sec = abs((time_a - time_b).total_seconds())
    time_delta_min = round(time_delta_sec / 60.0, 1)

    temporal_score = 0.0
    if time_delta_sec <= max_time_window_sec:
        # Linear decay from 100 down to 60 over 30 mins
        temporal_score = 100.0 - (40.0 * (time_delta_sec / max_time_window_sec))
        reasons.append(f"Reported {time_delta_min} mins apart (threshold: {int(max_time_window_sec / 60)} mins).")
    else:
        reasons.append(f"Reported {time_delta_min} mins apart, exceeding {int(max_time_window_sec / 60)} min window.")

    # 4. Description Content Overlap Check
    desc_sim, shared_terms = calculate_token_similarity(
        str(new_report.get("description") or ""),
        str(existing_report.get("description") or ""),
    )
    content_score = min(desc_sim * 180.0, 100.0)
    if shared_terms:
        reasons.append(f"Shared emergency keywords: {', '.join(sorted(shared_terms))}.")

    # Status check: Resolved incidents are penalized
    status_b = str(existing_report.get("status") or "reported").lower()
    status_penalty = 25 if status_b == "resolved" else 0
    if status_penalty > 0:
        reasons.append("Existing incident was already resolved; potential recurring event.")

    # Composite Transparent Heuristic Score (0-100)
    # Weights: Spatial 45%, Temporal 30%, Content 25%
    if (distance_m is not None and distance_m > max_radius_meters) or (time_delta_sec > max_time_window_sec):
        # Outside hard spatiotemporal thresholds
        confidence = max(0, int(0.2 * spatial_score + 0.2 * temporal_score + 0.1 * content_score - status_penalty))
    else:
        confidence = max(
            0,
            int(
                (0.45 * spatial_score)
                + (0.30 * temporal_score)
                + (0.25 * content_score)
                - status_penalty
            ),
        )

    confidence = min(confidence, 100)

    # Classify candidate tier
    if confidence >= 70:
        match_tier = "HIGH_CONFIDENCE_DUPLICATE"
        is_candidate = True
    elif confidence >= 40:
        match_tier = "POSSIBLE_DUPLICATE"
        is_candidate = True
    else:
        match_tier = "UNRELATED"
        is_candidate = False

    conflicts = detect_report_conflicts(new_report, existing_report)

    return {
        "is_duplicate_candidate": is_candidate,
        "match_confidence": confidence,
        "match_tier": match_tier,
        "distance_meters": round(distance_m, 1) if distance_m is not None else None,
        "time_delta_minutes": time_delta_min,
        "reasons": reasons,
        "conflicts": conflicts,
    }

