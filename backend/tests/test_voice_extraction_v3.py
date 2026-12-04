"""Test suite for CrisisMind 3.0 Voice AI Extraction & Deterministic Fallback.

Verifies:
- English, Hindi, and Marathi structured factual extraction
- Handling of missing location (never hallucinated)
- Handling of missing people count (never assumed to be zero)
- Unclear and gibberish transcript handling
- Empty and invalid input rejection (422 / ValueError)
- Gemini integration and seamless deterministic fallback
- Input sanitization (XSS and HTML tag removal)
- Direct router endpoint validation
"""

from unittest.mock import MagicMock, patch
import pytest
from fastapi import HTTPException

from routers.voice import VoiceExtractionRequest, extract_voice_emergency_data
from services.voice_extraction_service import (
    VoiceExtractedData,
    extract_location_from_text,
    extract_people_trapped,
    extract_road_accessibility,
    extract_voice_fallback,
    extract_voice_information,
    extract_voice_with_gemini,
)


def test_english_voice_extraction():
    """Verify structured factual extraction from an English voice transcript."""
    transcript = (
        "Severe fire broke out near Connaught Place. Approximately 10 people are trapped "
        "on the second floor including elderly residents and children. The road is blocked by fallen debris."
    )
    result = extract_voice_fallback(transcript, language="en-IN")

    assert result.disaster_type == "Fire"
    assert result.location is not None
    assert "connaught place" in result.location.lower()
    assert result.people_affected == 10
    assert result.people_trapped == 10
    assert "elderly" in result.vulnerable_people
    assert "children" in result.vulnerable_people
    assert result.road_accessibility == "Blocked"
    assert result.urgency in {"High", "Very High"}
    assert result.confidence >= 0.7
    assert result.provider == "deterministic_fallback"


def test_hindi_voice_extraction():
    """Verify structured factual extraction from a Hindi voice transcript."""
    transcript = (
        "कनॉट प्लेस के पास भारी आग लगी है, 8 लोग फंसे हैं और बुजुर्ग भी हैं। सड़क बंद है तुरंत मदद चाहिए।"
    )
    result = extract_voice_fallback(transcript, language="hi-IN")

    assert result.disaster_type == "Fire"
    assert result.location is not None
    assert result.people_affected == 8
    assert result.people_trapped == 8
    assert "elderly" in result.vulnerable_people
    assert result.road_accessibility == "Blocked"
    assert result.urgency in {"High", "Very High"}
    assert result.language == "hi-IN"


def test_marathi_voice_extraction():
    """Verify structured factual extraction from a Marathi voice transcript."""
    transcript = (
        "वारजे पुण्यात नदीचे पाणी घरात शिरले आहे, ५ लोक अडकले आहेत, लहान मुले आहेत आणि रस्ता बंद आहे."
    )
    result = extract_voice_fallback(transcript, language="mr-IN")

    assert result.disaster_type == "Flood"
    assert result.location is not None
    assert "वारजे" in result.location or "warje" in result.location.lower() or "पुणे" in result.location or "pune" in result.location.lower()
    assert result.people_affected == 5
    assert result.people_trapped == 5
    assert "children" in result.vulnerable_people
    assert result.road_accessibility == "Blocked"
    assert result.urgency in {"High", "Very High"}
    assert result.language == "mr-IN"


def test_missing_location_not_hallucinated():
    """Verify that if no location is mentioned, location is None and clarification is requested."""
    transcript = "Water level is rising rapidly into homes, 4 residents trapped inside. Need rescue boats."
    result = extract_voice_fallback(transcript, language="en-IN")

    assert result.location is None
    assert "location" in result.missing_information
    assert any("location" in q.lower() or "landmark" in q.lower() for q in result.clarification_questions)
    assert result.people_affected == 4


def test_missing_people_count_not_assumed_zero():
    """Verify that if people count is not mentioned, people_affected is None (never 0)."""
    transcript = "Severe cyclone winds at Marine Drive, trees uprooted and power lines down everywhere."
    result = extract_voice_fallback(transcript, language="en-IN")

    assert result.disaster_type == "Cyclone"
    assert result.people_affected is None
    assert result.people_trapped is None
    assert "people_affected" in result.missing_information
    assert any("how many people" in q.lower() or "families" in q.lower() for q in result.clarification_questions)


def test_unclear_transcript_handling():
    """Verify that unclear or non-emergency voice transcripts yield low confidence and null disaster."""
    transcript = "Hello mic check one two three testing sound system"
    result = extract_voice_fallback(transcript, language="en-IN")

    assert result.disaster_type is None
    assert result.location is None
    assert result.people_affected is None
    assert result.confidence <= 0.4
    assert "disaster_type" in result.missing_information
    assert "location" in result.missing_information


def test_empty_transcript_validation():
    """Verify that empty or whitespace-only transcript raises ValueError."""
    with pytest.raises(ValueError, match="empty or too short"):
        extract_voice_information("   ")


def test_too_short_transcript_validation():
    """Verify that transcript with fewer than 3 characters raises ValueError."""
    with pytest.raises(ValueError, match="empty or too short"):
        extract_voice_information("ok")


def test_gemini_failure_deterministic_fallback():
    """Verify that when Gemini extraction fails or raises an error, fallback is used seamlessly."""
    with patch("services.voice_extraction_service.extract_voice_with_gemini", return_value=None):
        result = extract_voice_information(
            transcript="Heavy flood in Warje, 6 people trapped and road blocked",
            language="en-IN",
        )
        assert result.provider == "deterministic_fallback"
        assert result.disaster_type == "Flood"
        assert result.people_affected == 6
        assert result.people_trapped == 6
        assert result.road_accessibility == "Blocked"


def test_gemini_success_mock():
    """Verify that when Gemini structured extraction succeeds, provider is gemini."""
    mock_gemini_data = VoiceExtractedData(
        disaster_type="Fire",
        location="Connaught Place",
        incident_description="Commercial building fire near Connaught Place.",
        people_affected=12,
        people_trapped=4,
        vulnerable_people=["elderly"],
        urgency="High",
        road_accessibility="Blocked",
        missing_information=[],
        clarification_questions=[],
        confidence=0.92,
        provider="gemini",
        raw_transcript="Fire at Connaught Place",
        language="en-IN",
    )
    with patch("services.voice_extraction_service.extract_voice_with_gemini", return_value=mock_gemini_data):
        result = extract_voice_information("Fire at Connaught Place", language="en-IN")
        assert result.provider == "gemini"
        assert result.disaster_type == "Fire"
        assert result.location == "Connaught Place"
        assert result.confidence == 0.92


def test_api_voice_extract_endpoint_success():
    """Verify POST /api/v3/voice/extract endpoint returns valid structured JSON."""
    with patch("services.voice_extraction_service.extract_voice_with_gemini", return_value=None):
        payload = VoiceExtractionRequest(
            transcript="वारजे पुण्यात नदीचे पाणी घरात शिरले आहे, ५ लोक अडकले आहेत",
            language="mr-IN",
        )
        data = extract_voice_emergency_data(payload)
        assert data.disaster_type == "Flood"
        assert data.people_affected == 5
        assert data.people_trapped == 5
        assert data.language == "mr-IN"
        assert data.raw_transcript != ""
        assert data.confidence > 0.0
        assert isinstance(data.missing_information, list)
        assert isinstance(data.clarification_questions, list)


def test_api_voice_extract_endpoint_validation_error():
    """Verify POST /api/v3/voice/extract rejects empty transcript with 422."""
    with pytest.raises((HTTPException, ValueError)):
        payload = VoiceExtractionRequest(transcript="   ", language="en-IN")
        extract_voice_emergency_data(payload)


def test_sanitization_strips_html():
    """Verify that dangerous HTML tags are stripped during voice extraction."""
    xss_transcript = "<script>alert('pwned')</script>Heavy fire in Warje with 3 people trapped."
    result = extract_voice_fallback(xss_transcript, language="en-IN")
    assert "<script>" not in result.raw_transcript
    assert "</script>" not in result.raw_transcript
    assert result.disaster_type == "Fire"
    assert result.people_affected == 3


# ---------------------------------------------------------------------------
# Phase 5B.1 Regression Tests: Multilingual Location & Road Accessibility
# ---------------------------------------------------------------------------

def test_phase5b1_english_flood_regression():
    """Verify clean location and road accessibility on English flood transcript."""
    transcript = (
        "Heavy flooding at Swargate bus station in Pune. Water level is waist deep and 4 people are stranded on the bus roof. Road is blocked."
    )
    result = extract_voice_fallback(transcript, language="en-IN")
    assert result.disaster_type == "Flood"
    assert result.location == "Swargate bus station"
    assert result.people_affected == 4
    assert result.people_trapped == 4
    assert result.road_accessibility == "Blocked"
    assert "road_accessibility" not in result.missing_information


def test_phase5b1_hindi_flood_regression():
    """Verify clean location and road accessibility on Hindi flood transcript."""
    transcript = (
        "पुणे के स्वारगेट बस स्टैंड पर भयंकर बाढ़ आ गई है। पानी कमर तक भर गया है और 4 नागरिक बस की छत पर फंसे हुए हैं। सड़क पूरी तरह बंद है।"
    )
    result = extract_voice_fallback(transcript, language="hi-IN")
    assert result.disaster_type == "Flood"
    assert result.location == "स्वारगेट बस स्टैंड"
    assert result.people_affected == 4
    assert result.people_trapped == 4
    assert result.road_accessibility == "Blocked"
    assert "road_accessibility" not in result.missing_information


def test_phase5b1_marathi_flood_regression():
    """Verify clean location and road accessibility on Marathi flood transcript."""
    transcript = (
        "पुण्यातील स्वारगेट बस स्थानकाजवळ प्रचंड पूर आला आहे. 4 नागरिक बसच्या छतावर अडकले आहेत. रस्ता पूर्णपणे बंद आहे."
    )
    result = extract_voice_fallback(transcript, language="mr-IN")
    assert result.disaster_type == "Flood"
    assert result.location == "स्वारगेट बस स्थानक"
    assert result.people_affected == 4
    assert result.people_trapped == 4
    assert result.road_accessibility == "Blocked"
    assert "road_accessibility" not in result.missing_information


@pytest.mark.parametrize("phrase,expected", [
    ("The main road is completely blocked by water", "Blocked"),
    ("Bridge collapsed due to river overflow", "Blocked"),
    ("Traffic is halted because road closed", "Blocked"),
    ("सड़क पूरी तरह बंद है कोई गाड़ी नहीं जा सकती", "Blocked"),
    ("रास्ता बंद है और पुल टूट गया", "Blocked"),
    ("यातायात पूरी तरह ठप्प है", "Blocked"),
    ("रस्ता पूर्णपणे बंद आहे आणि पूल वाहून गेला", "Blocked"),
    ("वाहतूक ठप्प झाली असून रस्ते बंद आहेत", "Blocked"),
    ("Water on the road is ankle deep", "Flooded"),
    ("सड़क पर पानी भर गया है", "Flooded"),
    ("रस्त्यावर पाणी साचले आहे", "Flooded"),
    ("The emergency access road is clear and passable", "Clear"),
    ("सड़क खुली है एम्बुलेंस आ सकती है", "Clear"),
    ("रस्ता सुरू असून मदत पोहोचू शकते", "Clear"),
])
def test_phase5b1_road_accessibility_variants(phrase, expected):
    """Verify multilingual road accessibility variants across EN, HI, MR."""
    assert extract_road_accessibility(phrase) == expected


def test_phase5b1_road_accessibility_negative_case():
    """Verify road accessibility returns None when no road state is described."""
    transcript = "Heavy flash flood inside homes, 5 people stranded on terrace."
    assert extract_road_accessibility(transcript) is None
    result = extract_voice_fallback(transcript, language="en-IN")
    assert result.road_accessibility is None
    assert "road_accessibility" in result.missing_information


def test_phase5b1_location_missing_clarification():
    """Verify that absent location returns None and requests clarification without inventing text."""
    transcript = "There is a massive fire here and 3 people are trapped."
    loc = extract_location_from_text(transcript)
    assert loc is None
    result = extract_voice_fallback(transcript, language="en-IN")
    assert result.location is None
    assert "location" in result.missing_information
    assert any("location" in q.lower() or "landmark" in q.lower() for q in result.clarification_questions)

