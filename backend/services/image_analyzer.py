"""Conservative prototype image assessment for demonstration only.

This service verifies images and inspects small-scale colour statistics. It is
not a trained model and cannot reliably identify flooding or emergency damage.
"""

from io import BytesIO

from PIL import Image, UnidentifiedImageError


SUPPORTED_FORMATS = {"JPEG", "PNG", "WEBP"}
MAX_IMAGE_SIZE_BYTES = 5 * 1024 * 1024


def no_image_analysis() -> dict:
    return {
        "image_analyzed": False,
        "analysis_mode": "Prototype Computer Vision",
        "flood_detected": "Not assessed",
        "water_level": "Not assessed",
        "road_visibility": "Not assessed",
        "building_exposure": "Not assessed",
        "visual_risk": "Not assessed",
        "confidence": 0.0,
        "note": "No image was uploaded. Prototype computer-vision analysis was not performed.",
    }


def analyze_image(image_bytes: bytes) -> dict:
    """Validate an image and return a deliberately limited prototype signal."""
    try:
        image = Image.open(BytesIO(image_bytes))
        image_format = image.format
        if image_format not in SUPPORTED_FORMATS:
            raise ValueError("Upload a JPG, PNG, or WEBP image.")

        rgb_image = image.convert("RGB")
    except (UnidentifiedImageError, OSError, ValueError) as error:
        message = str(error) if isinstance(error, ValueError) else "The uploaded file is not a valid supported image."
        raise ValueError(message) from error

    thumbnail = rgb_image.copy()
    thumbnail.thumbnail((64, 64))
    pixels = list(thumbnail.getdata())
    pixel_count = max(len(pixels), 1)
    blue_dominant_pixels = sum(
        blue > red * 1.15 and blue > green * 1.05
        for red, green, blue in pixels
    )
    blue_dominance_ratio = blue_dominant_pixels / pixel_count

    # This is only a visual colour signal, not flood detection. Keeping the
    # confidence low makes the prototype limitation visible in the API/UI.
    has_elevated_visual_signal = blue_dominance_ratio >= 0.35
    visual_risk = "Elevated visual signal" if has_elevated_visual_signal else "No elevated visual signal"

    return {
        "image_analyzed": True,
        "analysis_mode": "Prototype Computer Vision",
        "flood_detected": "Unconfirmed",
        "water_level": "Not assessed",
        "road_visibility": "Not assessed",
        "building_exposure": "Not assessed",
        "visual_risk": visual_risk,
        "confidence": 0.25 if has_elevated_visual_signal else 0.15,
        "image_format": image_format,
        "image_width": rgb_image.width,
        "image_height": rgb_image.height,
        "note": "Prototype visual assessment based on basic image properties only; it cannot reliably detect floods or emergency conditions.",
    }


def get_visual_risk_adjustment(image_analysis: dict) -> tuple[int, str | None]:
    """Return a transparent supporting adjustment without changing core factors."""
    if image_analysis["visual_risk"] == "Elevated visual signal":
        return 5, "Prototype visual signal added +5 to the final priority score."
    return 0, None
