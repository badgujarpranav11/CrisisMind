"""CrisisMind 2.0 - Satellite & Aerial Image Analysis API Router (Phase 4)."""

import logging
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from security import require_responder_or_admin

from services.satellite_analyzer_v2 import (
    DISCLAIMER_TEXT,
    MAX_IMAGE_SIZE_BYTES,
    SUPPORTED_MIME_TYPES,
    analyze_satellite_image,
)

logger = logging.getLogger("crisismind.satellite_v2")

router = APIRouter(prefix="/api/v2/satellite", tags=["Satellite & Aerial Vision (v2)"])


@router.get("/info")
def get_satellite_module_info() -> dict[str, Any]:
    """Return operational metadata and constraints for the Satellite Image Analysis module."""
    return {
        "status": "online",
        "module": "Satellite & Aerial Optical Vision Lab (Phase 4)",
        "disclaimer": DISCLAIMER_TEXT,
        "supported_formats": ["JPEG", "JPG", "PNG"],
        "supported_mimes": list(SUPPORTED_MIME_TYPES),
        "max_file_size_mb": MAX_IMAGE_SIZE_BYTES / (1024 * 1024),
        "algorithm": "Visible Band Optical Water Segmentation (VBOWS Heuristic)",
        "features": [
            "Optical water-like pixel segmentation",
            "Color channel distribution and variance",
            "Vegetation and cloud exclusion filters",
            "High-contrast mask and blended overlay rendering",
        ],
    }


@router.post("/analyze")
def analyze_satellite_capture(
    file: UploadFile = File(..., description="Aerial or satellite imagery file (JPG, JPEG, PNG)"),
    sensitivity: float = Form(default=1.0, ge=0.5, le=1.5, description="Optical sensitivity multiplier"),
    current_user: dict[str, Any] = Depends(require_responder_or_admin),
) -> dict[str, Any]:
    """Analyze an uploaded satellite or aerial image for candidate surface water pooling."""
    if not file or not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No image file was provided for satellite analysis.",
        )

    # Validate Content-Type / File Extension
    content_type = file.content_type or ""
    lower_filename = file.filename.lower()
    valid_extensions = (".jpg", ".jpeg", ".png")
    
    if content_type not in SUPPORTED_MIME_TYPES and not lower_filename.endswith(valid_extensions):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file format '{content_type or 'unknown'}'. Please upload a JPG or PNG image.",
        )

    # Read bytes synchronously from underlying file
    try:
        if hasattr(file, "file") and hasattr(file.file, "read"):
            image_bytes = file.file.read(MAX_IMAGE_SIZE_BYTES + 1)
        elif hasattr(file, "read"):
            image_bytes = file.read(MAX_IMAGE_SIZE_BYTES + 1)
        else:
            raise ValueError("Invalid file handle provided.")
    except Exception as read_err:
        logger.error("Failed to read uploaded satellite file: %s", read_err)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to read the uploaded image file.",
        ) from read_err

    if len(image_bytes) > MAX_IMAGE_SIZE_BYTES:
        max_mb = MAX_IMAGE_SIZE_BYTES / (1024 * 1024)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Uploaded image exceeds the maximum allowed size of {max_mb:.0f} MB.",
        )

    if not image_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The uploaded image file is empty (0 bytes).",
        )

    # Coerce sensitivity if passed as Form field object in direct testing
    try:
        sens_val = float(sensitivity)
    except (TypeError, ValueError):
        sens_val = 1.0

    try:
        result = analyze_satellite_image(
            image_bytes=image_bytes,
            filename=file.filename,
            sensitivity=sens_val,
        )
        return result
    except ValueError as val_err:
        logger.warning("Satellite analysis validation error: %s", val_err)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(val_err),
        ) from val_err
    except Exception as exc:
        logger.exception("Unexpected error during satellite image processing: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred while processing the satellite imagery.",
        ) from exc
