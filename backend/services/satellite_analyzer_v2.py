"""CrisisMind 2.0 - Experimental Satellite & Aerial Image Analysis Service.

Prototype optical pixel segmentation for candidate surface water and flood pooling
on standard 3-band RGB satellite and drone aerial photography.

IMPORTANT DISCLAIMER:
This module is an experimental optical image-processing prototype. It does NOT
use synthetic-aperture radar (SAR) or calibrated multispectral Near-Infrared (NIR)
NDWI bands. Color-based pixel segmentation is an exploratory proxy and does NOT
constitute ground-truth disaster assessment or certified flood boundaries.
"""

from __future__ import annotations

import base64
import io
import math
from typing import Any

import numpy as np
from PIL import Image, UnidentifiedImageError

SUPPORTED_FORMATS = {"JPEG", "PNG"}
SUPPORTED_MIME_TYPES = {"image/jpeg", "image/png"}
MAX_IMAGE_SIZE_BYTES = 12 * 1024 * 1024  # 12 MB
MAX_PREVIEW_DIMENSION = 1280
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

DISCLAIMER_TEXT = (
    "EXPERIMENTAL PROTOTYPE: Visible optical RGB pixel classification for research and competition "
    "demonstration. Does not constitute calibrated multispectral satellite flood boundaries, SAR "
    "radar penetration, or certified disaster damage assessment."
)


def compute_aspect_ratio(width: int, height: int) -> str:
    """Compute simplified aspect ratio string (e.g. '16:9', '4:3', '1:1')."""
    if width <= 0 or height <= 0:
        return "1:1"
    gcd_val = math.gcd(width, height)
    simplified_w = width // gcd_val
    simplified_h = height // gcd_val
    
    # Common standard ratios
    ratio = width / height
    if abs(ratio - 16 / 9) < 0.05:
        return "16:9"
    if abs(ratio - 4 / 3) < 0.05:
        return "4:3"
    if abs(ratio - 1.0) < 0.05:
        return "1:1"
    if abs(ratio - 3 / 2) < 0.05:
        return "3:2"
    if abs(ratio - 21 / 9) < 0.05:
        return "21:9"

    if simplified_w < 50 and simplified_h < 50:
        return f"{simplified_w}:{simplified_h}"
    return f"{round(ratio, 2)}:1"


def analyze_satellite_image(
    image_bytes: bytes,
    filename: str = "satellite_capture.png",
    sensitivity: float = 1.0,
) -> dict[str, Any]:
    """Validate, compute optical statistics, and segment candidate water-like regions.

    Args:
        image_bytes: Raw binary bytes of uploaded image.
        filename: Client filename for telemetry.
        sensitivity: Sensitivity multiplier for water detection heuristics (0.5 to 1.5).

    Returns:
        Structured dictionary with image dimensions, color metrics, candidate water %
        and base64 encoded preview images.
    """
    if not image_bytes:
        raise ValueError("The uploaded image file is empty.")

    if len(image_bytes) > MAX_IMAGE_SIZE_BYTES:
        max_mb = MAX_IMAGE_SIZE_BYTES / (1024 * 1024)
        raise ValueError(f"Image exceeds maximum allowed size of {max_mb:.0f} MB.")

    try:
        # Verify magic bytes before parsing
        verify_magic_bytes(image_bytes, SUPPORTED_FORMATS)

        # Load and verify Pillow image
        raw_image = Image.open(io.BytesIO(image_bytes))
        image_format = raw_image.format
        if image_format not in SUPPORTED_FORMATS:
            raise ValueError(f"Unsupported format '{image_format}'. Please upload a JPG or PNG image.")

        orig_width, orig_height = raw_image.size
        if orig_width * orig_height > MAX_IMAGE_PIXELS:
            raise ValueError(
                f"Image dimensions ({orig_width}x{orig_height}) exceed maximum allowed limit of {MAX_IMAGE_PIXELS} pixels (decompression bomb protection)."
            )

        if orig_width < 10 or orig_height < 10:
            raise ValueError("Image dimensions are too small to perform analysis.")

        raw_image.load()  # Force load pixel data to detect corruption early

        # Convert to RGB mode
        rgb_image = raw_image.convert("RGB")
    except Image.DecompressionBombError as dbe:
        raise ValueError("Image exceeds decompression bomb pixel safety threshold.") from dbe
    except (UnidentifiedImageError, OSError, ValueError) as err:
        err_msg = str(err) if isinstance(err, ValueError) else "The uploaded file is not a valid or readable image."
        raise ValueError(err_msg) from err

    # Scale image for fast responsive analysis if very large
    analysis_image = rgb_image
    is_downscaled = False
    if max(orig_width, orig_height) > MAX_PREVIEW_DIMENSION:
        scale_factor = MAX_PREVIEW_DIMENSION / max(orig_width, orig_height)
        new_w = max(10, int(orig_width * scale_factor))
        new_h = max(10, int(orig_height * scale_factor))
        analysis_image = rgb_image.resize((new_w, new_h), Image.Resampling.BILINEAR)
        is_downscaled = True

    proc_width, proc_height = analysis_image.size
    total_pixels = proc_width * proc_height

    # Convert to NumPy array
    img_np = np.array(analysis_image, dtype=np.float32)
    R = img_np[:, :, 0]
    G = img_np[:, :, 1]
    B = img_np[:, :, 2]

    # --- 1. Compute Basic Color Statistics ---
    mean_r = float(np.mean(R))
    mean_g = float(np.mean(G))
    mean_b = float(np.mean(B))
    std_r = float(np.std(R))
    std_g = float(np.std(G))
    std_b = float(np.std(B))

    # Perceived luminance (ITU-R BT.601)
    luminance = 0.299 * R + 0.587 * G + 0.114 * B
    mean_brightness = float(np.mean(luminance))
    contrast = float(np.std(luminance))

    # HSV Saturation calculation
    max_c = np.maximum(np.maximum(R, G), B)
    min_c = np.minimum(np.minimum(R, G), B)
    delta_c = max_c - min_c
    with np.errstate(divide="ignore", invalid="ignore"):
        sat = np.where(max_c > 0, delta_c / max_c, 0.0)
    mean_saturation = float(np.mean(sat))

    # Dominant channel determination
    if mean_b > mean_r * 1.08 and mean_b > mean_g * 1.05:
        dominant_channel = "Blue"
    elif mean_g > mean_r * 1.08 and mean_g > mean_b * 1.05:
        dominant_channel = "Green"
    elif mean_r > mean_g * 1.08 and mean_r > mean_b * 1.08:
        dominant_channel = "Red"
    else:
        dominant_channel = "Balanced / Neutral"

    # --- 2. Heuristic Optical Water Segmentation ---
    # Clamp sensitivity factor
    sens = max(0.5, min(1.5, float(sensitivity)))

    # Exclusion 1: Bright clouds, white rooftops, specular solar glare
    cloud_specular_mask = (R > 235) & (G > 235) & (B > 235)

    # Exclusion 2: Extreme black shadow / occlusion
    deep_shadow_mask = (R < 15) & (G < 15) & (B < 15)

    # Exclusion 3: Dense green vegetation (Excess Green Index: ExG = 2G - R - B)
    exg = 2.0 * G - R - B
    vegetation_mask = (exg > 25.0) & (G > R)

    # Sub-rule A: Clear / Deep Surface Water
    # High blue/cyan dominance, strong red optical absorption
    blue_mult = 1.12 / sens
    clear_water_mask = (
        (B >= blue_mult * R)
        & (B >= 0.95 * G)
        & (R < 145.0 * sens)
        & (B > 35.0)
        & ~cloud_specular_mask
        & ~deep_shadow_mask
        & ~vegetation_mask
    )

    # Sub-rule B: Turbid / Silt-Laden / Muddy Floodwater
    # Higher green-blue than dry earth, lower saturation, moderate luminance
    sum_rgb = R + G + B
    with np.errstate(divide="ignore", invalid="ignore"):
        blue_ratio = np.where(sum_rgb > 0, B / sum_rgb, 0.0)
    
    turbid_water_mask = (
        ((G >= 1.05 * R) | (B >= 1.02 * R))
        & (luminance >= 28.0)
        & (luminance <= 165.0 * sens)
        & (sat < 0.38)
        & (blue_ratio >= (0.31 / sens))
        & ~clear_water_mask
        & ~cloud_specular_mask
        & ~deep_shadow_mask
        & ~vegetation_mask
    )

    # Composite candidate water mask
    composite_water_mask = clear_water_mask | turbid_water_mask

    candidate_pixels = int(np.sum(composite_water_mask))
    candidate_pct = round(float(candidate_pixels) / float(total_pixels) * 100.0, 2)
    clear_water_pct = round(float(np.sum(clear_water_mask)) / float(total_pixels) * 100.0, 2)
    turbid_water_pct = round(float(np.sum(turbid_water_mask)) / float(total_pixels) * 100.0, 2)

    # Classification tiering
    if candidate_pct < 2.0:
        tier = "Minimal or Trace Aquatic Signal"
        severity = "Low"
    elif candidate_pct < 10.0:
        tier = "Localized Water Pooling / Waterway"
        severity = "Moderate"
    elif candidate_pct < 25.0:
        tier = "Moderate Surface Water Coverage"
        severity = "High"
    else:
        tier = "Extensive Candidate Inundation Pattern"
        severity = "Critical"

    # --- 3. Render Highlighted Overlay Preview & Binary Mask ---
    # Overlay: Blend electric cyan tint (0, 210, 255) with 50% alpha over water pixels
    overlay_np = np.array(analysis_image, dtype=np.uint8)
    
    # Cyan highlight for candidate water
    overlay_np[composite_water_mask, 0] = np.uint8(
        overlay_np[composite_water_mask, 0] * 0.45 + 0 * 0.55
    )
    overlay_np[composite_water_mask, 1] = np.uint8(
        overlay_np[composite_water_mask, 1] * 0.45 + 210 * 0.55
    )
    overlay_np[composite_water_mask, 2] = np.uint8(
        overlay_np[composite_water_mask, 2] * 0.45 + 255 * 0.55
    )

    overlay_img = Image.fromarray(overlay_np)
    overlay_buf = io.BytesIO()
    overlay_img.save(overlay_buf, format="PNG", optimize=True)
    preview_base64 = f"data:image/png;base64,{base64.b64encode(overlay_buf.getvalue()).decode('ascii')}"

    # Binary Mask: High contrast dark canvas with cyan water mask
    mask_np = np.zeros((proc_height, proc_width, 3), dtype=np.uint8)
    mask_np[:, :] = [13, 17, 23]  # Dark theme background #0d1117
    mask_np[clear_water_mask] = [0, 210, 255]     # Electric cyan
    mask_np[turbid_water_mask] = [56, 139, 253]   # Deep ocean blue
    
    mask_img = Image.fromarray(mask_np)
    mask_buf = io.BytesIO()
    mask_img.save(mask_buf, format="PNG", optimize=True)
    mask_base64 = f"data:image/png;base64,{base64.b64encode(mask_buf.getvalue()).decode('ascii')}"

    return {
        "status": "success",
        "disclaimer": DISCLAIMER_TEXT,
        "filename": filename,
        "file_size_bytes": len(image_bytes),
        "dimensions": {
            "width": orig_width,
            "height": orig_height,
            "total_pixels": orig_width * orig_height,
            "aspect_ratio": compute_aspect_ratio(orig_width, orig_height),
            "processed_width": proc_width,
            "processed_height": proc_height,
            "was_downscaled": is_downscaled,
        },
        "candidate_water": {
            "pixel_count": candidate_pixels,
            "percentage": candidate_pct,
            "classification_tier": tier,
            "severity_level": severity,
            "sub_types": {
                "clear_deep_water_pct": clear_water_pct,
                "turbid_silty_water_pct": turbid_water_pct,
            },
        },
        "color_statistics": {
            "mean_rgb": [round(mean_r, 1), round(mean_g, 1), round(mean_b, 1)],
            "std_rgb": [round(std_r, 1), round(std_g, 1), round(std_b, 1)],
            "mean_brightness": round(mean_brightness, 1),
            "contrast": round(contrast, 1),
            "mean_saturation": round(mean_saturation, 3),
            "dominant_channel": dominant_channel,
        },
        "methodology": {
            "algorithm": "Visible Band Optical Water Segmentation (VBOWS Heuristic)",
            "description": (
                "Spectral proxy applying visible blue-to-red dominance, red absorption thresholding, "
                "turbid silt differential detection, and excess green vegetation exclusion masking."
            ),
            "rules_applied": [
                f"Rule 1: Blue-Cyan Dominance (B >= {1.12/sens:.2f} * R and B >= 0.95 * G)",
                f"Rule 2: Red Spectral Absorption (R < {145.0 * sens:.1f}) for aquatic body surface",
                "Rule 3: Turbid / Silt-Laden Inundation (G/B differential with low saturation)",
                "Rule 4: Bright Specular / Cloud Glare Masking (R, G, B > 235)",
                "Rule 5: Excess Green Index (ExG > 25) Vegetation Canopy Exclusion",
                "Rule 6: Deep Shadow Exclusion (R, G, B < 15)",
            ],
            "sensitivity_applied": sens,
        },
        "preview_image_base64": preview_base64,
        "mask_image_base64": mask_base64,
    }
