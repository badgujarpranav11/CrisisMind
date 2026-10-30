"""Tests for image validation, Pillow inspection, and vision analysis."""

import io
from PIL import Image
import pytest

from services.image_analyzer import analyze_image, no_image_analysis
from services.vision_service import mock_vision_analysis


def create_test_image_bytes(format_name="JPEG", size=(100, 100), color=(128, 128, 128)) -> bytes:
    """Generate in-memory valid image bytes for testing."""
    image = Image.new("RGB", size, color=color)
    buffer = io.BytesIO()
    image.save(buffer, format=format_name)
    return buffer.getvalue()


def test_analyze_image_valid_jpeg():
    raw_bytes = create_test_image_bytes("JPEG", size=(200, 150))
    analysis = analyze_image(raw_bytes)

    assert analysis["image_analyzed"] is True
    assert analysis["image_format"] == "JPEG"
    assert analysis["image_width"] == 200
    assert analysis["image_height"] == 150


def test_analyze_image_corrupted_bytes():
    corrupted_bytes = b"NotARealImageBytesData12345"
    with pytest.raises(ValueError, match="valid"):
        analyze_image(corrupted_bytes)


def test_no_image_analysis_fallback():
    fallback = no_image_analysis()
    assert fallback["image_analyzed"] is False
    assert fallback["visual_risk"] == "Not assessed"


def test_mock_vision_analysis_fallback():
    vision = mock_vision_analysis()
    assert "damage_level" in vision
    assert "visual_severity" in vision
    assert vision["damage_level"] == "Not assessed"
    assert vision["flood_probability"] == 0
    assert isinstance(vision["reasoning"], list)
