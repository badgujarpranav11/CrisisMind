"""Gemini Vision multi-disaster emergency-image assessment with a safe mock fallback."""

import json
import os
from pathlib import Path
from typing import Any

try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv(*_args: Any, **_kwargs: Any) -> bool:
        return False

try:
    from google import genai
    from google.genai import types
except ImportError:  # The endpoint remains available with mock analysis.
    genai = None
    types = None


load_dotenv(Path(__file__).resolve().parents[1] / ".env")

DEFAULT_MODEL = "gemini-2.5-flash"

RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "damage_level": {"type": "string"},
        "flood_probability": {"type": "number"},
        "people_visible": {"type": "integer"},
        "vehicles_visible": {"type": "integer"},
        "road_blocked": {"type": "boolean"},
        "buildings_affected": {"type": "integer"},
        "visual_severity": {"type": "string"},
        "confidence": {"type": "number"},
        "reasoning": {"type": "array", "items": {"type": "string"}},
    },
    "required": [
        "damage_level",
        "flood_probability",
        "people_visible",
        "vehicles_visible",
        "road_blocked",
        "buildings_affected",
        "visual_severity",
        "confidence",
        "reasoning",
    ],
}


def _prompt() -> str:
    return """You are a certified emergency-image analyst specializing in multi-disaster triage (Flood, Fire, Earthquake, Cyclone).
Examine this image only for visible emergency-response signals:
- Flood: visible submergence, standing water, submerged vehicles.
- Fire: visible flames, active blaze, smoke plumes, charred structures.
- Earthquake: visible rubble, structural collapse, wall fissures, debris piles.
- Cyclone: visible wind damage, uprooted trees, downed power poles, roof destruction.

Return JSON only, with no markdown, commentary, or fields outside the requested schema.
Use conservative estimates. Count only visibly discernible people, vehicles, and affected buildings.
If a signal cannot be determined from the image, use 0 or "Not assessed" and explain why in reasoning.
Use severity values Low, Moderate, High, or Critical.
Confidence and hazard probability must be numbers from 0 to 100."""


def _string_list(value: Any) -> list[str] | None:
    if not isinstance(value, list):
        return None
    cleaned = [item.strip() for item in value if isinstance(item, str) and item.strip()]
    return cleaned if len(cleaned) == len(value) else None


def _number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _non_negative_integer(value: Any) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return None
    return value


def _validate_response(value: Any) -> dict[str, Any] | None:
    if not isinstance(value, dict):
        return None

    for field in ("damage_level", "visual_severity"):
        if not isinstance(value.get(field), str) or not value[field].strip():
            return None

    if not isinstance(value.get("road_blocked"), bool):
        return None

    flood_probability = _number(value.get("flood_probability"))
    confidence = _number(value.get("confidence"))
    if flood_probability is None or confidence is None:
        return None

    counts = {
        field: _non_negative_integer(value.get(field))
        for field in ("people_visible", "vehicles_visible", "buildings_affected")
    }
    if any(count is None for count in counts.values()):
        return None

    reasoning = _string_list(value.get("reasoning"))
    if reasoning is None:
        return None

    return {
        "damage_level": value["damage_level"].strip(),
        "flood_probability": round(max(0, min(flood_probability, 100))),
        "people_visible": counts["people_visible"],
        "vehicles_visible": counts["vehicles_visible"],
        "road_blocked": value["road_blocked"],
        "buildings_affected": counts["buildings_affected"],
        "visual_severity": value["visual_severity"].strip(),
        "confidence": round(max(0, min(confidence, 100))),
        "reasoning": reasoning,
    }


def mock_vision_analysis() -> dict[str, Any]:
    """Return the stable schema when Gemini Vision is unavailable."""
    return {
        "damage_level": "Not assessed",
        "flood_probability": 0,
        "people_visible": 0,
        "vehicles_visible": 0,
        "road_blocked": False,
        "buildings_affected": 0,
        "visual_severity": "Not assessed",
        "confidence": 0,
        "reasoning": ["Gemini Vision is unavailable, so no AI visual assessment was produced."],
    }


def analyze_image_with_gemini(image_bytes: bytes, mime_type: str) -> dict[str, Any] | None:
    """Return a validated Gemini Vision result, or None to trigger the mock fallback."""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key or genai is None or types is None:
        return None

    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=os.getenv("GEMINI_VISION_MODEL", os.getenv("GEMINI_MODEL", DEFAULT_MODEL)),
            contents=[_prompt(), types.Part.from_bytes(data=image_bytes, mime_type=mime_type)],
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
        # Vision API and network failures must never break the emergency dashboard.
        return None
