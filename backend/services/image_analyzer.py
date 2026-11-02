"""Conservative prototype image assessment for multi-disaster demonstration.

This service validates images and inspects pixel colour/contrast heuristics for
water submergence, fire/smoke hues, and structural debris. It is not a trained
deep-learning model and returns explicit disclaimers for all evaluations.
"""

from io import BytesIO
from typing import Any

from PIL import Image, UnidentifiedImageError

SUPPORTED_FORMATS = {"JPEG", "PNG", "WEBP"}
MAX_IMAGE_SIZE_BYTES = 5 * 1024 * 1024
MAX_IMAGE_PIXELS = 25_000_000
Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS


def verify_magic_bytes(image_bytes: bytes, allowed_formats: set[str] = SUPPORTED_FORMATS) -> str:
    """Validate image magic bytes to prevent file extension spoofing."""
    if len(image_bytes) < 12:
        raise ValueError("The uploaded image file is truncated or corrupt.")

    detected: str | None = None
    if image_bytes.startswith(b"\xff\xd8\xff"):
        detected = "JPEG"
    elif image_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        detected = "PNG"
    elif image_bytes.startswith(b"RIFF") and image_bytes[8:12] == b"WEBP":
        detected = "WEBP"
    else:
        raise ValueError("Invalid image file format or corrupted file signature (magic bytes mismatch).")

    if detected not in allowed_formats:
        raise ValueError(f"Image format '{detected}' is not allowed. Supported formats: {', '.join(sorted(allowed_formats))}.")

    return detected


def no_image_analysis() -> dict[str, Any]:
    return {
        "image_analyzed": False,
        "analysis_mode": "Prototype Multi-Disaster Computer Vision",
        "hazard_detected": "Not assessed",
        "flood_detected": "Not assessed",
        "fire_detected": "Not assessed",
        "structural_damage_detected": "Not assessed",
        "water_level": "Not assessed",
        "road_visibility": "Not assessed",
        "building_exposure": "Not assessed",
        "visual_risk": "Not assessed",
        "confidence": 0.0,
        "note": "No image was uploaded. Prototype multi-disaster visual assessment was not performed.",
    }


def analyze_image(image_bytes: bytes, disaster_hint: str = "Flood") -> dict[str, Any]:
    """Validate an image and return a deliberately limited prototype multi-hazard signal."""
    if not image_bytes:
        return no_image_analysis()

    if len(image_bytes) > MAX_IMAGE_SIZE_BYTES:
        max_mb = MAX_IMAGE_SIZE_BYTES / (1024 * 1024)
        raise ValueError(f"Image exceeds maximum allowed size of {max_mb:.0f} MB.")

    verify_magic_bytes(image_bytes, SUPPORTED_FORMATS)

    try:
        image = Image.open(BytesIO(image_bytes))
        image_format = image.format
        if image_format not in SUPPORTED_FORMATS:
            raise ValueError("Upload a JPG, PNG, or WEBP image.")

        orig_width, orig_height = image.size
        if orig_width * orig_height > MAX_IMAGE_PIXELS:
            raise ValueError(
                f"Image dimensions ({orig_width}x{orig_height}) exceed maximum allowed limit of {MAX_IMAGE_PIXELS} pixels (decompression bomb protection)."
            )

        rgb_image = image.convert("RGB")
    except Image.DecompressionBombError as dbe:
        raise ValueError("Image exceeds decompression bomb pixel safety threshold.") from dbe
    except (UnidentifiedImageError, OSError, ValueError) as error:
        message = str(error) if isinstance(error, ValueError) else "The uploaded file is not a valid supported image."
        raise ValueError(message) from error

    thumbnail = rgb_image.copy()
    thumbnail.thumbnail((64, 64))
    pixels = list(thumbnail.getdata())
    pixel_count = max(len(pixels), 1)

    # Heuristic 1: Water / Flood blue-dominance
    blue_dominant_pixels = sum(
        blue > red * 1.15 and blue > green * 1.05
        for red, green, blue in pixels
    )
    blue_ratio = blue_dominant_pixels / pixel_count

    # Heuristic 2: Fire / Smoke red-orange dominance
    fire_dominant_pixels = sum(
        red > green * 1.25 and red > blue * 1.35 and red > 100
        for red, green, blue in pixels
    )
    fire_ratio = fire_dominant_pixels / pixel_count

    # Heuristic 3: Structural rubble / debris (grayscale-heavy low saturation with high contrast)
    debris_pixels = sum(
        abs(red - green) < 15 and abs(green - blue) < 15 and 30 < red < 200
        for red, green, blue in pixels
    )
    debris_ratio = debris_pixels / pixel_count

    has_elevated_signal = False
    detected_hazard = "Unconfirmed"
    signal_descriptor = "No elevated visual signal"

    if fire_ratio >= 0.20:
        has_elevated_signal = True
        detected_hazard = "Elevated fire / smoke hue"
        signal_descriptor = "Elevated visual signal"
    elif blue_ratio >= 0.35:
        has_elevated_signal = True
        detected_hazard = "Elevated water / flood blue signal"
        signal_descriptor = "Elevated visual signal"
    elif debris_ratio >= 0.50 and disaster_hint in ("Earthquake", "Cyclone"):
        has_elevated_signal = True
        detected_hazard = "Elevated rubble / debris pattern"
        signal_descriptor = "Elevated visual signal"
    elif blue_ratio >= 0.25:
        has_elevated_signal = True
        detected_hazard = "Possible surface water signal"
        signal_descriptor = "Elevated visual signal"

    return {
        "image_analyzed": True,
        "analysis_mode": "Prototype Multi-Disaster Computer Vision",
        "hazard_detected": detected_hazard,
        "flood_detected": "Elevated" if blue_ratio >= 0.35 else "Unconfirmed",
        "fire_detected": "Elevated" if fire_ratio >= 0.20 else "Unconfirmed",
        "structural_damage_detected": "Elevated" if debris_ratio >= 0.50 else "Unconfirmed",
        "water_level": "High" if blue_ratio >= 0.45 else ("Moderate" if blue_ratio >= 0.30 else "Not assessed"),
        "road_visibility": "Restricted" if has_elevated_signal else "Not assessed",
        "building_exposure": "Exposed" if has_elevated_signal else "Not assessed",
        "visual_risk": signal_descriptor,
        "confidence": 0.25 if has_elevated_signal else 0.15,
        "image_format": image_format,
        "image_width": rgb_image.width,
        "image_height": rgb_image.height,
        "note": "Prototype visual assessment based on basic image properties only; it cannot reliably detect floods, fires, structural collapse, or emergency conditions.",
    }


def get_visual_risk_adjustment(image_analysis: dict) -> tuple[int, str | None]:
    """Return a transparent supporting adjustment (+5) without changing core factors."""
    if image_analysis.get("visual_risk") == "Elevated visual signal":
        hazard = image_analysis.get("hazard_detected", "emergency condition")
        return 5, f"Prototype visual signal ({hazard.lower()}) added +5 to the final priority score."
    return 0, None
