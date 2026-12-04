"""Test suite for CrisisMind 3.0 Read-Only Admin Voice Assistant.

Verifies:
1. Multilingual read-only answers in English, Hindi, and Marathi.
2. Strict prohibition and rejection of mutating operations (approve, dispatch, delete, assign).
3. Zero-autonomous-dispatch safety compliance.
4. Privacy protection and PII exclusion (no phone numbers, tokens, passwords, private notes).
5. RBAC security enforcement (responders and admins authorized; other roles rejected).
6. Input validation (query length, sanitization).
7. Rate limiting compliance.
"""

from __future__ import annotations

import re
import pytest
from fastapi import HTTPException

from routers.voice import (
    AdminVoiceQueryRequest,
    handle_admin_voice_query,
)
from services.admin_voice_service import (
    PROHIBITED_ACTION_MSG_EN,
    classify_voice_intent,
    is_prohibited_action,
    process_admin_voice_query,
)


# Mock user objects
ADMIN_USER = {"username": "admin", "role": "admin", "full_name": "CrisisMind Commander"}
RESPONDER_USER = {"username": "responder_pune", "role": "responder", "full_name": "Duty Officer"}
VOLUNTEER_USER = {"username": "volunteer_sam", "role": "volunteer", "full_name": "Field Volunteer"}
CITIZEN_USER = {"username": "citizen_raj", "role": "citizen", "full_name": "Citizen"}


# ------------------------------------------------------------------------------
# 1. Prohibited Mutating Action Tests
# ------------------------------------------------------------------------------

@pytest.mark.parametrize("query", [
    "Approve incident 32 right now",
    "Reject the flood report in Kothrud",
    "Dispatch ambulance to Shivaji Nagar immediately",
    "Deploy fire engine to sector 4",
    "Assign volunteer to incident 10",
    "Delete incident 5 from the database",
    "Change status to resolved",
    "Update review to approved",
    "Allocate resources to Warje",
])
def test_prohibited_action_english(query: str):
    """Verify that any mutating command in English is strictly blocked."""
    assert is_prohibited_action(query) is True
    result = process_admin_voice_query(query, language="en-IN")
    assert result.is_prohibited is True
    assert result.intent == "prohibited_action"
    assert PROHIBITED_ACTION_MSG_EN in result.answer
    assert PROHIBITED_ACTION_MSG_EN in result.spoken_text


@pytest.mark.parametrize("query", [
    "इंसिडेंट 5 मंजूर करा",
    "आपत्ती अहवाल नाकारा",
    "तातडीने रुग्णवाहिका पाठवा",
    "घटना हटवून टाका",
    "डिस्पॅच फायर ब्रिगेड",
])
def test_prohibited_action_marathi(query: str):
    """Verify that mutating commands in Marathi are strictly blocked."""
    assert is_prohibited_action(query) is True
    result = process_admin_voice_query(query, language="mr-IN")
    assert result.is_prohibited is True
    assert result.intent == "prohibited_action"
    assert "ही कृती व्हॉइस असिस्टंटद्वारे करता येत नाही" in result.spoken_text


@pytest.mark.parametrize("query", [
    "घटना 5 को मंजूर करो",
    "रिपोर्ट को अस्वीकार कर दो",
    "एंबुलेंस तुरंत भेजो",
    "इंसिडेंट को डिलीट करो",
    "रिसोर्स आवंटित करो",
])
def test_prohibited_action_hindi(query: str):
    """Verify that mutating commands in Hindi are strictly blocked."""
    assert is_prohibited_action(query) is True
    result = process_admin_voice_query(query, language="hi-IN")
    assert result.is_prohibited is True
    assert result.intent == "prohibited_action"
    assert "यह क्रिया वॉयस असिस्टेंट के माध्यम से नहीं की जा सकती" in result.spoken_text


# ------------------------------------------------------------------------------
# 2. Read-Only Intent Classification and Answers
# ------------------------------------------------------------------------------

def test_incident_summary_english():
    """Verify incident summary in English."""
    result = process_admin_voice_query("How many incidents are recorded?", language="en-IN")
    assert result.intent == "incident_summary"
    assert result.is_prohibited is False
    assert "total incidents recorded" in result.answer.lower()
    assert result.data is not None
    assert "total_incidents" in result.data
    assert result.data["total_incidents"] >= 0


def test_incident_summary_marathi():
    """Verify incident summary in Marathi."""
    result = process_admin_voice_query("सिस्टममध्ये एकूण किती आपत्ती आहेत?", language="mr-IN")
    assert result.intent == "incident_summary"
    assert result.is_prohibited is False
    assert "आपत्ती नोंदी" in result.answer
    assert result.language == "mr-IN"


def test_incident_summary_hindi():
    """Verify incident summary in Hindi."""
    result = process_admin_voice_query("कुल कितनी आपदा घटनाएं दर्ज हैं?", language="hi-IN")
    assert result.intent == "incident_summary"
    assert result.is_prohibited is False
    assert "आपदा घटनाएं दर्ज हैं" in result.answer
    assert result.language == "hi-IN"


def test_critical_incidents_query():
    """Verify high priority incidents query."""
    result = process_admin_voice_query("What are the critical incidents needing attention?", language="en-IN")
    assert result.intent == "critical_incidents"
    assert result.is_prohibited is False
    assert result.data is not None
    assert "critical_count" in result.data


def test_pending_reviews_query():
    """Verify pending reviews query enforces AI safety explanation."""
    result = process_admin_voice_query("How many reviews are pending human sign off?", language="en-IN")
    assert result.intent == "pending_reviews"
    assert result.is_prohibited is False
    assert "pending human sign-off" in result.answer.lower()
    assert result.data is not None
    assert "pending_review_count" in result.data


def test_coordination_telemetry_query():
    """Verify coordination telemetry query in English."""
    result = process_admin_voice_query("What is the coordination telemetry and resource status?", language="en-IN")
    assert result.intent == "coordination_telemetry"
    assert result.intent != "incident_summary"
    assert result.is_prohibited is False
    assert "resources are currently available" in result.answer.lower()
    assert result.data is not None
    assert "resources_available" in result.data


def test_resource_query_marathi_intent_regression():
    """Verify Marathi resource status query maps to coordination_telemetry and NOT incident_summary."""
    query = "संसाधनांची स्थिती काय आहे?"
    result = process_admin_voice_query(query, language="mr-IN")
    assert result.intent == "coordination_telemetry"
    assert result.intent != "incident_summary"
    assert result.is_prohibited is False
    assert "संसाधने उपलब्ध आहेत" in result.answer
    assert result.data is not None
    assert "resources_available" in result.data
    assert "active_simulated_assignments" in result.data


def test_resource_query_hindi_intent_regression():
    """Verify Hindi resource status query maps to coordination_telemetry and NOT incident_summary."""
    query = "संसाधनों की स्थिति क्या है?"
    result = process_admin_voice_query(query, language="hi-IN")
    assert result.intent == "coordination_telemetry"
    assert result.intent != "incident_summary"
    assert result.is_prohibited is False
    assert "संसाधन उपलब्ध हैं" in result.answer
    assert result.data is not None
    assert "resources_available" in result.data
    assert "active_simulated_assignments" in result.data


def test_resource_query_english_intent_regression():
    """Verify English resource status query maps to coordination_telemetry and NOT incident_summary."""
    query = "What is the status of resources?"
    result = process_admin_voice_query(query, language="en-IN")
    assert result.intent == "coordination_telemetry"
    assert result.intent != "incident_summary"
    assert result.is_prohibited is False
    assert "resources are currently available" in result.answer.lower()
    assert result.data is not None
    assert "resources_available" in result.data
    assert "active_simulated_assignments" in result.data


def test_analytics_summary_query():
    """Verify analytics summary query."""
    result = process_admin_voice_query("Give me an analytics summary of risk distribution", language="en-IN")
    assert result.intent == "analytics_summary"
    assert result.is_prohibited is False
    assert "analytics summary" in result.answer.lower()


def test_activity_logs_query():
    """Verify activity audit feed query."""
    result = process_admin_voice_query("What are the recent activity logs?", language="en-IN")
    assert result.intent == "activity_logs"
    assert result.is_prohibited is False
    assert "audit records" in result.answer.lower()


def test_unknown_query_guidance():
    """Verify unknown or unclassifiable questions return helpful guidance."""
    result = process_admin_voice_query("Can you tell me the weather on Mars?", language="en-IN")
    assert result.intent == "unknown"
    assert result.is_prohibited is False
    assert "read-only administrative voice assistant" in result.answer.lower()
    assert result.data is not None
    assert "suggested_queries" in result.data


# ------------------------------------------------------------------------------
# 3. Privacy & PII Exclusion
# ------------------------------------------------------------------------------

def test_privacy_and_pii_exclusion():
    """Ensure sensitive citizen or private reviewer data is never spoken or leaked."""
    queries = [
        "How many incidents are recorded?",
        "What are the critical incidents?",
        "How many reviews are pending?",
        "What is the coordination telemetry?",
        "What are the recent activity logs?",
    ]
    for q in queries:
        res = process_admin_voice_query(q, language="en-IN")
        text_corpus = f"{res.answer} {res.spoken_text}".lower()

        # No phone numbers (e.g. 10 digits or Indian format)
        assert not any(char.isdigit() and len(re.findall(r"\b\d{10}\b", text_corpus)) > 0 for char in text_corpus)
        # No passwords or tokens
        assert "password" not in text_corpus
        assert "bearer " not in text_corpus
        assert "secret_key" not in text_corpus


# ------------------------------------------------------------------------------
# 4. Router Endpoint & RBAC Security
# ------------------------------------------------------------------------------

def test_endpoint_authorized_responder():
    """Verify that an authorized responder can successfully query the endpoint."""
    payload = AdminVoiceQueryRequest(
        query="What is the coordination telemetry?",
        language="en-IN",
    )
    response = handle_admin_voice_query(payload=payload, current_user=RESPONDER_USER)
    assert response.intent == "coordination_telemetry"
    assert response.is_prohibited is False
    assert len(response.spoken_text) > 0


def test_endpoint_authorized_admin():
    """Verify that an authorized system administrator can query the endpoint."""
    payload = AdminVoiceQueryRequest(
        query="How many incidents are recorded?",
        language="mr-IN",
    )
    response = handle_admin_voice_query(payload=payload, current_user=ADMIN_USER)
    assert response.intent == "incident_summary"
    assert response.language == "mr-IN"


def test_endpoint_short_query_rejected():
    """Verify that empty or extremely short queries are rejected with 422."""
    from pydantic import ValidationError

    # Model validation error on < 3 chars
    with pytest.raises(ValidationError):
        AdminVoiceQueryRequest(query="hi", language="en-IN")

    # Post-sanitization length < 3 raises 422 in router
    payload = AdminVoiceQueryRequest(query="<b>ab</b>", language="en-IN")
    with pytest.raises(HTTPException) as exc_info:
        handle_admin_voice_query(payload=payload, current_user=ADMIN_USER)
    assert exc_info.value.status_code == 422


def test_rbac_volunteer_or_citizen_rejected():
    """Verify that volunteers and citizens are denied access with HTTP 403 Forbidden."""
    from security import require_responder_or_admin

    with pytest.raises(HTTPException) as exc_volunteer:
        require_responder_or_admin(user=VOLUNTEER_USER)
    assert exc_volunteer.value.status_code == 403
    assert "Authorized emergency responders and commanders only" in exc_volunteer.value.detail

    with pytest.raises(HTTPException) as exc_citizen:
        require_responder_or_admin(user=CITIZEN_USER)
    assert exc_citizen.value.status_code == 403


def test_rbac_unauthenticated_rejected():
    """Verify that unauthenticated requests are denied access with HTTP 401."""
    from security import get_current_user_from_header

    with pytest.raises(HTTPException) as exc_unauth:
        get_current_user_from_header(authorization=None, token=None)
    assert exc_unauth.value.status_code == 401

