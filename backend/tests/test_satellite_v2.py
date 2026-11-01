"""Automated test suite for CrisisMind 2.0 Satellite & Aerial Image Analysis (Phase 4)."""

import io
import numpy as np
from PIL import Image
import pytest
from fastapi import HTTPException

from database import get_db_connection
from routers.satellite_v2 import (
    analyze_satellite_capture,
    get_satellite_module_info,
)
from services.satellite_analyzer_v2 import (
    MAX_IMAGE_SIZE_BYTES,
    analyze_satellite_image,
    compute_aspect_ratio,
)


class DummyUploadFile:
    """Mock FastAPI UploadFile for testing router validation and processing."""

    def __init__(self, filename: str, content_type: str, data: bytes):
        self.filename = filename
        self.content_type = content_type
        self.file = io.BytesIO(data)

    def read(self, size: int = -1) -> bytes:
        return self.file.read(size)


def create_test_image_bytes(
    width: int = 120,
    height: int = 80,
    format_type: str = "PNG",
    fill_color: tuple[int, int, int] = (100, 100, 100),
    water_rect: tuple[int, int, int, int] | None = None,
) -> bytes:
    """Helper to generate in-memory image bytes with optional synthetic water region."""
    arr = np.zeros((height, width, 3), dtype=np.uint8)
    arr[:, :] = fill_color
    if water_rect:
        x1, y1, x2, y2 = water_rect
        # Distinct aquatic blue-cyan: low red (30), high blue (200), moderate green (110)
        arr[y1:y2, x1:x2] = (30, 110, 200)

    img = Image.fromarray(arr)
    buf = io.BytesIO()
    img.save(buf, format=format_type)
    return buf.getvalue()


def test_satellite_module_info_endpoint():
    """Verify GET /api/v2/satellite/info returns operational metadata."""
    data = get_satellite_module_info()
    assert data["status"] == "online"
    assert "disclaimer" in data
    assert "JPEG" in data["supported_formats"]
    assert "PNG" in data["supported_formats"]
    assert "VBOWS" in data["algorithm"]
    assert len(data["features"]) >= 3


def test_analyze_valid_png_with_water():
    """Verify valid PNG with a synthetic water body produces correct dimensions and candidate %."""
    # 200x100 = 20,000 pixels. Water box 50x40 = 2,000 pixels (10%).
    img_bytes = create_test_image_bytes(
        width=200,
        height=100,
        format_type="PNG",
        fill_color=(140, 120, 100),
        water_rect=(25, 20, 75, 60),
    )
    upload = DummyUploadFile(filename="aerial_test.png", content_type="image/png", data=img_bytes)

    data = analyze_satellite_capture(file=upload, sensitivity=1.0)

    assert data["status"] == "success"
    assert "disclaimer" in data
    assert data["dimensions"]["width"] == 200
    assert data["dimensions"]["height"] == 100
    assert data["dimensions"]["total_pixels"] == 20000
    assert data["dimensions"]["aspect_ratio"] == "2:1"

    # Candidate water should be approximately 10%
    candidate_pct = data["candidate_water"]["percentage"]
    assert 9.0 <= candidate_pct <= 11.0
    assert data["candidate_water"]["pixel_count"] == 2000
    assert "preview_image_base64" in data
    assert data["preview_image_base64"].startswith("data:image/png;base64,")
    assert "mask_image_base64" in data
    assert data["mask_image_base64"].startswith("data:image/png;base64,")


def test_analyze_valid_jpeg_dry_landscape():
    """Verify dry terrain with no water yields zero or minimal candidate water percentage."""
    # Dry desert/urban soil: high red, low blue
    img_bytes = create_test_image_bytes(
        width=150,
        height=150,
        format_type="JPEG",
        fill_color=(190, 140, 80),
        water_rect=None,
    )
    upload = DummyUploadFile(filename="desert_scene.jpg", content_type="image/jpeg", data=img_bytes)

    data = analyze_satellite_capture(file=upload, sensitivity=1.0)
    assert data["candidate_water"]["percentage"] <= 1.0
    assert data["candidate_water"]["severity_level"] == "Low"
    assert data["color_statistics"]["dominant_channel"] == "Red"


def test_unsupported_file_type_rejected():
    """Verify non-image formats like text or pdf are rejected with 400 Bad Request."""
    upload = DummyUploadFile(filename="telemetry.txt", content_type="text/plain", data=b"plain text coordinates")
    with pytest.raises(HTTPException) as exc_info:
        analyze_satellite_capture(file=upload, sensitivity=1.0)
    assert exc_info.value.status_code == 400
    assert "Unsupported file format" in exc_info.value.detail


def test_corrupted_image_rejected_safely():
    """Verify malformed/corrupted byte sequence does not crash backend and returns 400."""
    corrupted_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDRcorruptedcontent"
    upload = DummyUploadFile(filename="corrupt.png", content_type="image/png", data=corrupted_bytes)
    with pytest.raises(HTTPException) as exc_info:
        analyze_satellite_capture(file=upload, sensitivity=1.0)
    assert exc_info.value.status_code == 400
    assert "not a valid" in exc_info.value.detail.lower() or "broken" in exc_info.value.detail.lower()


def test_empty_image_rejected():
    """Verify zero-length image is rejected with 400."""
    upload = DummyUploadFile(filename="empty.jpg", content_type="image/jpeg", data=b"")
    with pytest.raises(HTTPException) as exc_info:
        analyze_satellite_capture(file=upload, sensitivity=1.0)
    assert exc_info.value.status_code == 400
    assert "empty" in exc_info.value.detail.lower()


def test_oversized_image_rejected():
    """Verify payload exceeding MAX_IMAGE_SIZE_BYTES is rejected with 400."""
    oversized = b"0" * (MAX_IMAGE_SIZE_BYTES + 2048)
    upload = DummyUploadFile(filename="massive.png", content_type="image/png", data=oversized)
    with pytest.raises(HTTPException) as exc_info:
        analyze_satellite_capture(file=upload, sensitivity=1.0)
    assert exc_info.value.status_code == 400
    assert "exceeds" in exc_info.value.detail.lower()


def test_aspect_ratio_computation_accuracy():
    """Verify aspect ratio simplifications for common resolutions."""
    assert compute_aspect_ratio(1920, 1080) == "16:9"
    assert compute_aspect_ratio(800, 600) == "4:3"
    assert compute_aspect_ratio(500, 500) == "1:1"
    assert compute_aspect_ratio(300, 200) == "3:2"


def test_candidate_percentage_bounds_and_statistics():
    """Directly test service function to verify all boundaries [0.0, 100.0] and metrics."""
    # Fully flooded tile: 100% blue water
    all_water_bytes = create_test_image_bytes(
        width=80,
        height=80,
        format_type="PNG",
        fill_color=(20, 80, 220),
    )
    result = analyze_satellite_image(all_water_bytes, filename="all_water.png", sensitivity=1.2)

    assert 0.0 <= result["candidate_water"]["percentage"] <= 100.0
    assert result["candidate_water"]["percentage"] >= 95.0
    assert result["candidate_water"]["classification_tier"] == "Extensive Candidate Inundation Pattern"
    assert len(result["color_statistics"]["mean_rgb"]) == 3
    assert result["color_statistics"]["mean_brightness"] >= 0.0
    assert result["color_statistics"]["contrast"] >= 0.0
    assert 0.0 <= result["color_statistics"]["mean_saturation"] <= 1.0
    assert len(result["methodology"]["rules_applied"]) >= 4


def test_database_incidents_preserved_during_satellite_analysis():
    """Verify running satellite image analysis performs zero mutation on existing SQLite records."""
    with get_db_connection() as conn:
        before_incidents = conn.execute("SELECT COUNT(*) FROM incidents").fetchone()[0]
        before_volunteers = conn.execute("SELECT COUNT(*) FROM volunteers").fetchone()[0]

    # Perform analysis
    img_bytes = create_test_image_bytes(width=60, height=60, format_type="PNG")
    upload = DummyUploadFile(filename="check_db.png", content_type="image/png", data=img_bytes)
    res = analyze_satellite_capture(file=upload, sensitivity=1.0)
    assert res["status"] == "success"

    with get_db_connection() as conn:
        after_incidents = conn.execute("SELECT COUNT(*) FROM incidents").fetchone()[0]
        after_volunteers = conn.execute("SELECT COUNT(*) FROM volunteers").fetchone()[0]

    assert before_incidents == after_incidents, "Incident count must not change"
    assert before_volunteers == after_volunteers, "Volunteer count must not change"
