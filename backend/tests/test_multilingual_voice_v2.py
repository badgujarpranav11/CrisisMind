"""Automated tests for CrisisMind 2.0 Multilingual Voice Reporting (Phase 5).

Verifies multi-lingual transcription ingestion, Devanagari keyword classification
(English, Hindi, Marathi), UTF-8 text preservation, and triage scoring integration.
"""

import pytest
from pydantic import ValidationError
from database import get_db_connection
from services.disaster_engine import (
    detect_disaster_from_text,
    normalize_disaster_type,
)
from routers.analysis import analyze_report, EmergencyReport


def test_multilingual_disaster_detection_hindi():
    """Verify Hindi transcripts detect correct disaster categories under Auto-Detect."""
    hindi_flood_report = "यमुना नदी का जलस्तर बढ़ गया है और निचले इलाकों में बाढ़ आ गई है।"
    assert detect_disaster_from_text(hindi_flood_report) == "Flood"

    hindi_fire_report = "इमारत में भयानक आग लग गई है और चारों तरफ घना धुआं फैल रहा है।"
    assert detect_disaster_from_text(hindi_fire_report) == "Fire"

    hindi_quake_report = "तेज भूकंप के झटके महसूस हुए हैं और दीवारें गिर गई हैं।"
    assert detect_disaster_from_text(hindi_quake_report) == "Earthquake"

    hindi_cyclone_report = "तटीय क्षेत्र में भयंकर तूफान और तेज हवाएं चल रही हैं।"
    assert detect_disaster_from_text(hindi_cyclone_report) == "Cyclone"


def test_multilingual_disaster_detection_marathi():
    """Verify Marathi transcripts detect correct disaster categories under Auto-Detect."""
    marathi_flood_report = "मुळा-मुठा नदीला मोठा पूर आला आहे आणि अनेक घरे पाण्यात बुडाली आहेत."
    assert detect_disaster_from_text(marathi_flood_report) == "Flood"

    marathi_fire_report = "कारखान्यामध्ये अचानक भीषण आग लागली आहे आणि ज्वाला उसळत आहेत."
    assert detect_disaster_from_text(marathi_fire_report) == "Fire"

    marathi_quake_report = "जमीन हादरली असून तीव्र भूकंपामुळे जुन्या इमारतींची पडझड झाली आहे."
    assert detect_disaster_from_text(marathi_quake_report) == "Earthquake"

    marathi_cyclone_report = "किनारपट्टीवर चक्रीवादळ आले असून झाडे उन्मळून पडली आहेत आणि मोठे वादळ आहे."
    assert detect_disaster_from_text(marathi_cyclone_report) == "Cyclone"


def test_disaster_alias_normalization_multilingual():
    """Verify Hindi and Marathi disaster terms normalize to canonical English categories."""
    assert normalize_disaster_type("बाढ़") == "Flood"
    assert normalize_disaster_type("पूर") == "Flood"
    assert normalize_disaster_type("आग") == "Fire"
    assert normalize_disaster_type("भूकंप") == "Earthquake"
    assert normalize_disaster_type("वादळ") == "Cyclone"
    assert normalize_disaster_type("तूफान") == "Cyclone"


def test_marathi_voice_incident_end_to_end_analysis():
    """Verify a Marathi voice report generates explainable triage output and saves to SQLite."""
    marathi_report_text = (
        "पुणे डेक्कन जिमखाना येथे नदीला पूर आला असून 15 नागरिक पुराच्या पाण्यात अडकले आहेत. "
        "रस्ता पूर्णपणे पाण्याखाली गेला आहे आणि तात्काळ बचाव बोटींची गरज आहे."
    )

    report = EmergencyReport(
        location="Deccan Gymkhana, Pune",
        description=marathi_report_text,
        disaster_type="Auto-Detect",
    )

    result = analyze_report(report)
    assert result["success"] is True
    assert result["disaster"] == "Flood"
    assert result["crisis_score"] > 30
    assert "Deccan Gymkhana" in result["location"]

    # Verify SQLite persisted the exact Marathi Unicode text without mojibake
    with get_db_connection() as conn:
        row = conn.execute(
            "SELECT description FROM incidents WHERE id = ?",
            (result["id"],),
        ).fetchone()
        assert row is not None
        assert "पूर आला असून 15 नागरिक" in row["description"]


def test_hindi_voice_incident_end_to_end_analysis():
    """Verify a Hindi voice report generates explainable triage output and saves to SQLite."""
    hindi_report_text = (
        "चांदनी चौक दिल्ली में भीषण आग लगी है। 20 लोग ऊपरी मंजिल पर फंसे हुए हैं। "
        "धुआं बहुत घना है और दमकल की तुरंत आवश्यकता है।"
    )

    report = EmergencyReport(
        location="Chandni Chowk, Old Delhi",
        description=hindi_report_text,
        disaster_type="Auto-Detect",
    )

    result = analyze_report(report)
    assert result["success"] is True
    assert result["disaster"] == "Fire"
    assert result["crisis_score"] > 30

    with get_db_connection() as conn:
        row = conn.execute(
            "SELECT description FROM incidents WHERE id = ?",
            (result["id"],),
        ).fetchone()
        assert row is not None
        assert "भीषण आग लगी है" in row["description"]


def test_english_voice_incident_end_to_end_analysis():
    """Verify standard Indian English voice transcript is analyzed and scored correctly."""
    english_voice_text = (
        "Rising flood water in residential lowlands. 8 people including elderly residents "
        "are trapped on rooftop. Access road completely submerged."
    )

    report = EmergencyReport(
        location="Kalyan West, Maharashtra",
        description=english_voice_text,
        disaster_type="Flood",
    )

    result = analyze_report(report)
    assert result["success"] is True
    assert result["disaster"] == "Flood"
    assert result["crisis_score"] >= 60
    assert result["severity"] in ("High", "Critical")


def test_empty_or_too_short_voice_report_rejected():
    """Verify input validation ensures descriptions must meet minimum length criteria."""
    with pytest.raises(ValidationError):
        EmergencyReport(
            location="Mumbai",
            description="short",  # < 10 chars fails min_length validation
            disaster_type="Auto-Detect",
        )
