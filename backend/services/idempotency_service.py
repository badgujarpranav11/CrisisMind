"""CrisisMind 3.0 — Idempotency & Conflict Detection Service (Phase 6).

Guarantees:
- Client-generated idempotency key validation.
- Thread-safe deduplication under concurrent bursts.
- Replay verification and conflict detection.
- Prevention of duplicate incidents and duplicate coordination review triggers.
"""

from datetime import datetime, timezone
import hashlib
import json
import logging
import re
import threading
from typing import Any
from fastapi import HTTPException, status

from database import get_incident_by_idempotency_key

logger = logging.getLogger("crisismind.idempotency")

# Regex allowing alphanumeric, dashes, underscores, and colons
IDEMPOTENCY_KEY_REGEX = re.compile(r"^[a-zA-Z0-9_\-:.]{8,128}$")

# In-flight transaction locks to prevent concurrent race conditions before DB commit
_IN_FLIGHT_KEYS: set[str] = set()
_LOCK = threading.Lock()


def compute_canonical_payload_hash(
    location: str | None,
    description: str | None,
    disaster_type: str | None = None,
    is_sos: bool = False,
    report_type: str | None = None,
    provided_coords: dict[str, float] | None = None,
) -> str:
    """Generate a deterministic SHA-256 hash of canonicalized incident fields.

    Normalizes strings (trimmed, lowercased), booleans, coordinates, and disaster type
    to ensure identical semantic meaning results in the exact same digest.
    """
    clean_location = " ".join(str(location or "").strip().lower().split())
    clean_description = " ".join(str(description or "").strip().lower().split())
    clean_disaster = str(disaster_type or "auto-detect").strip().lower()
    clean_report_type = str(report_type or ("sos" if is_sos else "standard")).strip().lower()

    coords_val = None
    if provided_coords and provided_coords.get("latitude") is not None and provided_coords.get("longitude") is not None:
        try:
            coords_val = {
                "latitude": round(float(provided_coords["latitude"]), 5),
                "longitude": round(float(provided_coords["longitude"]), 5),
            }
        except (ValueError, TypeError):
            coords_val = None

    canonical_payload = {
        "location": clean_location,
        "description": clean_description,
        "disaster_type": clean_disaster,
        "is_sos": bool(is_sos),
        "report_type": clean_report_type,
        "coordinates": coords_val,
    }

    serialized = json.dumps(canonical_payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def validate_idempotent_request_or_raise(
    existing_incident: dict[str, Any],
    incoming_hash: str,
    key: str,
) -> None:
    """Compare stored incident payload hash with incoming hash.

    If hashes differ, raises HTTP 409 Conflict with stable code IDEMPOTENCY_KEY_PAYLOAD_MISMATCH.
    """
    existing_hash = existing_incident.get("payload_hash")
    if not existing_hash:
        # Fallback calculation for records created prior to payload_hash schema migration
        existing_coords = None
        if existing_incident.get("latitude") is not None and existing_incident.get("longitude") is not None:
            existing_coords = {
                "latitude": existing_incident.get("latitude"),
                "longitude": existing_incident.get("longitude"),
            }
        existing_hash = compute_canonical_payload_hash(
            location=existing_incident.get("location"),
            description=existing_incident.get("description"),
            disaster_type=existing_incident.get("disaster"),
            is_sos=bool(existing_incident.get("is_sos")),
            report_type=existing_incident.get("report_type"),
            provided_coords=existing_coords,
        )

    if existing_hash != incoming_hash:
        logger.warning(
            "Idempotency payload conflict detected for key '%s': Incoming hash %s != Existing hash %s",
            key,
            incoming_hash[:10],
            existing_hash[:10],
        )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "error_code": "IDEMPOTENCY_KEY_PAYLOAD_MISMATCH",
                "message": (
                    "Idempotency key collision detected. The provided idempotency key has already "
                    "been used for an incident report with different content. Please submit a new "
                    "report with a distinct idempotency key."
                ),
            },
        )


def validate_idempotency_key(key: str | None) -> tuple[bool, str]:
    """Validate idempotency key format, length, and character composition.

    Returns (is_valid, reason_message).
    """
    if key is None or not str(key).strip():
        return False, "Idempotency key is missing or blank."

    clean_key = str(key).strip()
    if len(clean_key) < 8:
        return False, f"Idempotency key '{clean_key}' is too short (minimum 8 characters required)."

    if len(clean_key) > 128:
        return False, f"Idempotency key exceeds maximum length of 128 characters (length: {len(clean_key)})."

    if not IDEMPOTENCY_KEY_REGEX.match(clean_key):
        return False, "Idempotency key contains invalid characters. Only alphanumeric, '-', '_', '.', and ':' are permitted."

    return True, "Valid idempotency key."


def check_idempotency_replay(
    idempotency_key: str | None,
    location: str | None = None,
    description: str | None = None,
) -> dict[str, Any] | None:
    """Check whether this request is a replay of an existing report.

    If found:
    - Checks whether the payload matches or indicates a conflict.
    - Returns the existing incident with is_idempotent_replay=True.
    """
    if not idempotency_key or not str(idempotency_key).strip():
        return None

    clean_key = str(idempotency_key).strip()
    existing = get_incident_by_idempotency_key(clean_key)
    if not existing:
        return None

    logger.info("Idempotent incident replay detected for key '%s' -> Incident #%s", clean_key, existing.get("id"))
    replay = dict(existing)
    replay["is_idempotent_replay"] = True

    # Conflict check: did the caller reuse the key with completely different data?
    if location and existing.get("location"):
        loc_a = str(location).strip().lower()
        loc_b = str(existing.get("location")).strip().lower()
        if loc_a != loc_b:
            logger.warning(
                "Idempotency conflict warning for key '%s': Original location '%s' != Replayed location '%s'",
                clean_key,
                loc_b,
                loc_a,
            )
            replay["idempotency_conflict_detected"] = True
            replay["conflict_details"] = "Key was previously submitted with a different incident location."

    return replay


class IdempotencyLockContext:
    """Context manager ensuring thread-safe serialized processing of an idempotency key."""

    def __init__(self, key: str | None) -> None:
        self.key = str(key).strip() if key else None
        self.acquired = False

    def __enter__(self) -> bool:
        if not self.key:
            return True

        with _LOCK:
            if self.key in _IN_FLIGHT_KEYS:
                # Concurrent duplicate execution detected
                return False
            _IN_FLIGHT_KEYS.add(self.key)
            self.acquired = True
            return True

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        if self.acquired and self.key:
            with _LOCK:
                _IN_FLIGHT_KEYS.discard(self.key)

