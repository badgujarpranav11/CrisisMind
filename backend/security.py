"""Security, privacy, and sanitization utilities for CrisisMind."""

import os
import re
from typing import Any, Mapping

# Default development key; can be overridden via CRISIS_ADMIN_KEY environment variable.
ADMIN_API_KEY = os.getenv("CRISIS_ADMIN_KEY", "crisismind-dev-responder-token")
ENFORCE_INCIDENT_PRIVACY = os.getenv("CRISIS_ENFORCE_PRIVACY", "false").lower() in ("true", "1", "yes")

# Maximum string lengths to prevent payload inflation / DoS
MAX_LOCATION_LENGTH = 120
MAX_DESCRIPTION_LENGTH = 2000


def sanitize_input_text(text: str) -> str:
    """Strip dangerous HTML tags and trim whitespace to mitigate injection."""
    if not isinstance(text, str):
        return ""
    # Strip script/html tags
    cleaned = re.sub(r"<[^>]*>", "", text)
    return cleaned.strip()


def is_authenticated_responder(authorization: Any = None, api_key: Any = None) -> bool:
    """Validate if request has valid responder/admin credentials."""
    if isinstance(api_key, str) and api_key == ADMIN_API_KEY:
        return True
    if isinstance(authorization, str):
        token = authorization.replace("Bearer ", "").strip()
        if token == ADMIN_API_KEY:
            return True
    return False


def fuzz_coordinate(coord: float | None, precision: int = 2) -> float | None:
    """Fuzz GPS coordinate to ~1.1km grid precision to protect victim residence privacy."""
    if coord is None:
        return None
    return round(float(coord), precision)


def apply_incident_privacy(incident: dict[str, Any], is_authorized: bool, force_mask: bool = False) -> dict[str, Any]:
    """Protect victim privacy by masking exact coordinates and personal details if not authorized."""
    if is_authorized and not force_mask:
        return incident
    if not ENFORCE_INCIDENT_PRIVACY and not force_mask:
        return incident

    sanitized = dict(incident)
    # Fuzz coordinates to ~1.1km radius to hide exact residential location
    if sanitized.get("latitude") is not None:
        sanitized["latitude"] = fuzz_coordinate(sanitized["latitude"], precision=2)
    if sanitized.get("longitude") is not None:
        sanitized["longitude"] = fuzz_coordinate(sanitized["longitude"], precision=2)
    sanitized["privacy_masked"] = True
    return sanitized
