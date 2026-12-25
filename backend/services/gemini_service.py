"""Gemini-powered emergency intelligence with a safe no-AI fallback signal."""

import json
import os
import re
from pathlib import Path
from typing import Any

from services.disaster_engine import CANONICAL_DISASTERS, normalize_disaster_type

try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv(*_args: Any, **_kwargs: Any) -> bool:
        return False

try:
    from google import genai
except ImportError:  # Keep the API usable if dependencies are not installed yet.
    genai = None


load_dotenv(Path(__file__).resolve().parents[1] / ".env")

DEFAULT_MODEL = "gemini-2.5-flash"

RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "disaster_type": {"type": "string", "enum": ["Flood", "Fire", "Earthquake", "Cyclone"]},
        "severity": {"type": "string"},
        "people_at_risk": {"type": "string"},
        "urgency": {"type": "string"},
        "recommended_resources": {"type": "array", "items": {"type": "string"}},
        "recommended_actions": {"type": "array", "items": {"type": "string"}},
        "reasoning": {"type": "array", "items": {"type": "string"}},
        "confidence": {"type": "number"},
        "estimated_response_time": {"type": "string"},
    },
    "required": [
        "disaster_type",
        "severity",
        "people_at_risk",
        "urgency",
        "recommended_resources",
        "recommended_actions",
        "reasoning",
        "confidence",
        "estimated_response_time",
    ],
}


def _prompt(location: str, description: str) -> str:
    return f"""You are an emergency-intelligence analyst specializing in rapid triage across Flood, Fire, Earthquake, and Cyclone disasters.
Assess the report below for emergency-response planning.
Classify disaster_type as exactly one of: Flood, Fire, Earthquake, Cyclone.
Return JSON only, with no markdown, commentary, or fields outside the requested schema.

Use concise, operational wording. Severity must be one of Low, Moderate, High, Critical. Confidence must be a number from 0 to 100.

Location: {location}
Emergency report: {description}
"""


def _string_list(value: Any) -> list[str] | None:
    if not isinstance(value, list):
        return None
    cleaned = [item.strip() for item in value if isinstance(item, str) and item.strip()]
    return cleaned if len(cleaned) == len(value) else None


def _validate_response(value: Any) -> dict[str, Any] | None:
    if not isinstance(value, dict):
        return None

    required_strings = ["disaster_type", "severity", "people_at_risk", "urgency", "estimated_response_time"]
    if any(not isinstance(value.get(field), str) or not value[field].strip() for field in required_strings):
        return None

    lists = {
        field: _string_list(value.get(field))
        for field in ("recommended_resources", "recommended_actions", "reasoning")
    }
    if any(items is None for items in lists.values()):
        return None

    try:
        confidence = float(value["confidence"])
    except (TypeError, ValueError):
        return None

    severity = value["severity"].strip().title()
    if severity not in {"Low", "Moderate", "High", "Critical"}:
        return None

    canonical_disaster = normalize_disaster_type(value["disaster_type"])

    return {
        "disaster_type": canonical_disaster,
        "severity": severity,
        "people_at_risk": value["people_at_risk"].strip(),
        "urgency": value["urgency"].strip(),
        "recommended_resources": lists["recommended_resources"],
        "recommended_actions": lists["recommended_actions"],
        "reasoning": lists["reasoning"],
        "confidence": round(max(0.0, min(confidence, 100.0)), 1),
        "estimated_response_time": value["estimated_response_time"].strip(),
        "provider": "gemini",
    }


def analyze_emergency_with_gemini(location: str, description: str) -> dict[str, Any] | None:
    """Return a validated Gemini response, or None to trigger the deterministic fallback."""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key or genai is None:
        return None

    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=os.getenv("GEMINI_MODEL", DEFAULT_MODEL),
            contents=_prompt(location, description),
            config={
                "temperature": 0.1,
                "response_mime_type": "application/json",
                "response_json_schema": RESPONSE_SCHEMA,
            },
        )
        parsed = getattr(response, "parsed", None)
        if parsed is None:
            parsed = json.loads(response.text)
        elif hasattr(parsed, "model_dump"):
            parsed = parsed.model_dump()
        return _validate_response(parsed)
    except Exception:
        # A network or service issue with Gemini must never prevent incident intake.
        return None
