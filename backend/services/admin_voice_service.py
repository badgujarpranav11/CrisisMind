"""CrisisMind 3.0 — Read-Only Admin Voice Assistant Service.

Provides safe, multilingual, read-only operational intelligence for authenticated
commanders, responders, and administrators in Marathi (mr-IN), Hindi (hi-IN),
and Indian English (en-IN).

STRICT SAFETY & ZERO-MUTATION RULES:
1. The assistant is strictly read-only.
2. NEVER execute database writes, status changes, assignments, or approvals.
3. Any mutating attempt returns:
   "This action cannot be performed through the voice assistant. Please use the authorized manual workflow."
4. Never speak citizen phone numbers, tokens, passwords, private notes, or reviewer names.
"""

from __future__ import annotations

from datetime import datetime, timezone
import logging
import re
from typing import Any

from pydantic import BaseModel, Field

import database
from security import sanitize_input_text
from services import analytics_service

logger = logging.getLogger("crisismind.admin_voice")

# Standard prohibited operation message (mandated by CrisisMind security protocol)
PROHIBITED_ACTION_MSG_EN = (
    "This action cannot be performed through the voice assistant. Please use the authorized manual workflow."
)
PROHIBITED_ACTION_MSG_MR = (
    "ही कृती व्हॉइस असिस्टंटद्वारे करता येत नाही. कृपया अधिकृत मॅन्युअल वर्कफ्लो वापरा."
)
PROHIBITED_ACTION_MSG_HI = (
    "यह क्रिया वॉयस असिस्टेंट के माध्यम से नहीं की जा सकती। कृपया अधिकृत मैन्युअल वर्कफ़्लो का उपयोग करें।"
)

# Prohibited action patterns (mutating requests)
PROHIBITED_PATTERNS = [
    # English
    r"\b(approve|reject|accept|deny|cancel|delete|remove|purge|wipe)\b",
    r"\b(dispatch|deploy|assign|allocate|send)\b",
    r"\b(update|change status|mark as|modify|edit)\b",
    r"\b(create user|reset password|elevate|grant role)\b",
    # Marathi
    r"(मंजूर|नाकार|रद्द|हटव|काढून टाका|डिलीट|बदला|पाठवा|नेमणूक|तैनात|डिस्पॅच)",
    # Hindi
    r"(स्वीकार|मंजूर|अस्वीकार|रद्द|हटा|डिलीट|बदलो|भेजो|सौंपो|तैनात|आवंटित|डिस्पैच)",
]

# Intent classification patterns (ordered by specificity)
INTENT_PATTERNS: dict[str, list[str]] = {
    "coordination_telemetry": [
        # English
        r"status of resources?",
        r"resource.*status",
        r"status.*resource",
        r"coordination telemetry",
        r"\btelemetry\b",
        r"resources? available",
        r"available resources?",
        r"active assignments?",
        r"volunteer count",
        r"how many resources",
        # Marathi
        r"संसाधनांची स्थिती",
        r"संसाधन.*स्थिती",
        r"साधनांची स्थिती",
        r"उपलब्ध साधने",
        r"उपलब्ध संसाधने",
        r"संसाधने किती आहेत",
        r"संसाधने",
        r"टेलीमेट्री",
        r"स्वयंसेवक.*संख्या",
        # Hindi
        r"संसाधनों की स्थिति",
        r"संसाधन.*स्थिति",
        r"रिसोर्स.*स्थिति",
        r"उपलब्ध संसाधन",
        r"संसाधन कितने हैं",
        r"रिसोर्स",
        r"स्वयंसेवकों की संख्या",
    ],
    "pending_reviews": [
        r"pending review",
        r"how many review",
        r"reviews pending",
        r"human review",
        r"unapproved",
        r"waiting for review",
        r"किती.*पुनरावलोकन",
        r"प्रलंबित रिव्ह्यू",
        r"रिव्ह्यू.*किती",
        r"मानवी पुनरावलोकन",
        r"लंबित समीक्षा",
        r"पेंडिंग.*रिव्यू",
        r"कितने.*रिव्यू",
    ],
    "critical_incidents": [
        r"critical incident",
        r"high priority",
        r"most severe",
        r"urgent incident",
        r"highest risk",
        r"severe emergency",
        r"गंभीर.*आपत्ती",
        r"गंभीर.*घटना",
        r"उच्च प्राधान्य",
        r"तात्काळ",
        r"गंभीर मामले",
        r"गंभीर.*घटनाएं",
        r"उच्च प्राथमिकता",
    ],
    "analytics_summary": [
        r"analytics",
        r"average crisis score",
        r"risk breakdown",
        r"disaster distribution",
        r"analytics summary",
        r"विश्लेषण",
        r"अ‍ॅनालिटिक्स",
        r"सरासरी स्कोअर",
        r"एनालिटिक्स",
        r"औसत स्कोर",
        r"जोखिम वितरण",
    ],
    "activity_logs": [
        r"recent activity",
        r"activity log",
        r"audit log",
        r"what happened recently",
        r"recent action",
        r"अलीकडील घडामोडी",
        r"अ‍ॅक्टिव्हिटी लॉग",
        r"हाल की गतिविधियां",
        r"ऑडिट लॉग",
    ],
    "incident_summary": [
        r"how many.*incident",
        r"incident.*count",
        r"incident.*summary",
        r"total.*incident",
        r"all.*incident",
        r"active.*incident",
        r"incident.*status",
        r"incident.*overview",
        r"किती.*आपत्ती",
        r"घटनांची संख्या",
        r"एकूण.*घटना",
        r"आपत्ती.*सारांश",
        r"आपत्ती.*स्थिती",
        r"घटना.*स्थिती",
        r"कितनी.*घटना",
        r"कुल.*घटना",
        r"घटना.*सारांश",
        r"आपदा.*संख्या",
        r"घटनाओं की संख्या",
        r"आपदा.*स्थिति",
    ],
}


class AdminVoiceQueryResult(BaseModel):
    answer: str = Field(..., description="Visible textual answer on screen")
    spoken_text: str = Field(..., description="Sanitized text for audio speech synthesis")
    intent: str = Field(..., description="Identified read-only intent name")
    language: str = Field(..., description="Locale code (mr-IN, hi-IN, en-IN)")
    timestamp: str = Field(..., description="ISO 8601 generation timestamp")
    is_prohibited: bool = Field(default=False, description="True if query attempted a prohibited action")
    data: dict[str, Any] | None = Field(default=None, description="Structured query data for UI cards")


def normalize_language_code(lang: str) -> str:
    """Normalize language code to one of mr-IN, hi-IN, en-IN."""
    clean = (lang or "").strip().lower()
    if clean.startswith("mr"):
        return "mr-IN"
    if clean.startswith("hi"):
        return "hi-IN"
    return "en-IN"


def is_prohibited_action(query: str) -> bool:
    """Detect whether query attempts a prohibited mutating operation."""
    lowered = query.lower()
    for pattern in PROHIBITED_PATTERNS:
        if re.search(pattern, lowered, re.IGNORECASE):
            return True
    return False


def classify_voice_intent(query: str) -> str:
    """Classify the spoken query into an authorized read-only intent or 'unknown'."""
    lowered = query.lower()
    for intent, patterns in INTENT_PATTERNS.items():
        for pattern in patterns:
            if re.search(pattern, lowered, re.IGNORECASE):
                return intent
    return "unknown"


def _build_prohibited_response(language: str) -> AdminVoiceQueryResult:
    """Generate standardized rejection for prohibited mutating operations."""
    now_iso = datetime.now(timezone.utc).isoformat()
    if language == "mr-IN":
        answer = f"{PROHIBITED_ACTION_MSG_MR} ({PROHIBITED_ACTION_MSG_EN})"
        spoken = PROHIBITED_ACTION_MSG_MR
    elif language == "hi-IN":
        answer = f"{PROHIBITED_ACTION_MSG_HI} ({PROHIBITED_ACTION_MSG_EN})"
        spoken = PROHIBITED_ACTION_MSG_HI
    else:
        answer = PROHIBITED_ACTION_MSG_EN
        spoken = PROHIBITED_ACTION_MSG_EN

    return AdminVoiceQueryResult(
        answer=answer,
        spoken_text=spoken,
        intent="prohibited_action",
        language=language,
        timestamp=now_iso,
        is_prohibited=True,
        data={
            "prohibited": True,
            "rule": "Zero-Autonomous-Mutation",
            "message": PROHIBITED_ACTION_MSG_EN,
        },
    )


def _handle_incident_summary(language: str) -> AdminVoiceQueryResult:
    """Compile incident summary without PII."""
    now_iso = datetime.now(timezone.utc).isoformat()
    all_incidents = database.get_all_incidents()
    total = len(all_incidents)

    severity_counts: dict[str, int] = {}
    disaster_counts: dict[str, int] = {}
    scores: list[int] = []

    for inc in all_incidents:
        sev = inc.get("severity") or "Unknown"
        dis = inc.get("disaster") or "General"
        score = inc.get("crisis_score")
        if score is not None:
            scores.append(score)
        severity_counts[sev] = severity_counts.get(sev, 0) + 1
        disaster_counts[dis] = disaster_counts.get(dis, 0) + 1

    avg_score = round(sum(scores) / max(1, len(scores)), 1) if scores else 0.0
    critical_count = severity_counts.get("Critical", 0)
    high_count = severity_counts.get("High", 0)

    if language == "mr-IN":
        answer = (
            f"एकूण {total} आपत्ती नोंदी आहेत. "
            f"गंभीर (Critical): {critical_count}, उच्च (High): {high_count}. "
            f"सरासरी क्रायसिस स्कोअर {avg_score} आहे. मुख्य आपत्ती प्रकार: {', '.join(f'{k} ({v})' for k, v in disaster_counts.items())}."
        )
        spoken = f"सिस्टममध्ये एकूण {total} आपत्ती नोंदी आहेत. {critical_count} गंभीर आणि {high_count} उच्च प्राधान्याच्या घटना आहेत. सरासरी क्रायसिस स्कोअर {avg_score} आहे."
    elif language == "hi-IN":
        answer = (
            f"कुल {total} आपदा घटनाएं दर्ज हैं। "
            f"गंभीर (Critical): {critical_count}, उच्च (High): {high_count}। "
            f"औसत क्राइसिस स्कोर {avg_score} है। प्रमुख आपदा प्रकार: {', '.join(f'{k} ({v})' for k, v in disaster_counts.items())}।"
        )
        spoken = f"सिस्टम में कुल {total} आपदा घटनाएं दर्ज हैं। {critical_count} गंभीर और {high_count} उच्च प्राथमिकता वाली घटनाएं हैं। औसत क्राइसिस स्कोर {avg_score} है।"
    else:
        answer = (
            f"There are {total} total incidents recorded in the system. "
            f"Severity breakdown: {critical_count} Critical, {high_count} High, "
            f"{severity_counts.get('Moderate', 0)} Moderate, {severity_counts.get('Low', 0)} Low. "
            f"The average crisis score is {avg_score}. Top disaster types: {', '.join(f'{k} ({v})' for k, v in disaster_counts.items())}."
        )
        spoken = (
            f"There are {total} total incidents recorded. {critical_count} are critical and {high_count} are high priority. "
            f"The average crisis score across all incidents is {avg_score}."
        )

    return AdminVoiceQueryResult(
        answer=answer,
        spoken_text=spoken,
        intent="incident_summary",
        language=language,
        timestamp=now_iso,
        is_prohibited=False,
        data={
            "total_incidents": total,
            "average_crisis_score": avg_score,
            "severity_distribution": severity_counts,
            "disaster_distribution": disaster_counts,
        },
    )


def _handle_critical_incidents(language: str) -> AdminVoiceQueryResult:
    """Retrieve and summarize critical/high-priority incidents."""
    now_iso = datetime.now(timezone.utc).isoformat()
    all_incidents = database.get_all_incidents()
    high_priority = [
        inc for inc in all_incidents
        if (inc.get("severity") in ("Critical", "High")) or ((inc.get("crisis_score") or 0) >= 70)
    ]

    count = len(high_priority)
    top_items = high_priority[:5]
    summary_data = []

    for inc in top_items:
        # Sanitize location to city/zone level without exact resident addresses
        loc = sanitize_input_text(inc.get("location", "Unknown Location"))[:60]
        summary_data.append({
            "incident_id": inc.get("id"),
            "disaster": inc.get("disaster"),
            "severity": inc.get("severity"),
            "crisis_score": inc.get("crisis_score"),
            "location": loc,
        })

    if count == 0:
        if language == "mr-IN":
            answer = "सध्या प्रणालीमध्ये कोणतीही गंभीर किंवा उच्च प्राधान्याची आपत्ती नोंद नाही."
            spoken = "सध्या प्रणालीमध्ये कोणतीही गंभीर आपत्ती नोंद नाही."
        elif language == "hi-IN":
            answer = "वर्तमान में सिस्टम में कोई गंभीर या उच्च प्राथमिकता वाली आपदा दर्ज नहीं है।"
            spoken = "वर्तमान में सिस्टम में कोई गंभीर आपदा दर्ज नहीं है।"
        else:
            answer = "There are currently no Critical or High severity incidents recorded in the system."
            spoken = "There are currently no critical or high severity incidents."
    else:
        sample_locs = ", ".join({item["location"] for item in summary_data if item["location"]})
        if language == "mr-IN":
            answer = (
                f"सध्या {count} गंभीर किंवा उच्च प्राधान्य आपत्ती नोंदी आहेत. "
                f"प्रमुख ठिकाणे: {sample_locs}. सर्वोच्च जोखीम: {summary_data[0]['disaster']} ({summary_data[0]['location']}), स्कोअर {summary_data[0]['crisis_score']}."
            )
            spoken = f"सध्या प्रणालीमध्ये {count} गंभीर आपत्ती नोंदी आहेत. प्रमुख ठिकाणे आहेत: {sample_locs}."
        elif language == "hi-IN":
            answer = (
                f"वर्तमान में {count} गंभीर या उच्च प्राथमिकता वाली आपदाएं सक्रिय हैं। "
                f"प्रमुख क्षेत्र: {sample_locs}। उच्चतम जोखिम: {summary_data[0]['disaster']} ({summary_data[0]['location']}), स्कोर {summary_data[0]['crisis_score']}।"
            )
            spoken = f"वर्तमान में सिस्टम में {count} गंभीर आपदाएं सक्रिय हैं। प्रमुख क्षेत्र हैं: {sample_locs}।"
        else:
            answer = (
                f"There are currently {count} Critical or High priority incidents. "
                f"Key affected areas include {sample_locs}. "
                f"Highest risk: {summary_data[0]['disaster']} at {summary_data[0]['location']} with crisis score {summary_data[0]['crisis_score']}."
            )
            spoken = (
                f"There are currently {count} critical or high priority incidents requiring attention. "
                f"Key affected areas include {sample_locs}."
            )

    return AdminVoiceQueryResult(
        answer=answer,
        spoken_text=spoken,
        intent="critical_incidents",
        language=language,
        timestamp=now_iso,
        is_prohibited=False,
        data={
            "critical_count": count,
            "top_incidents": summary_data,
        },
    )


def _handle_pending_reviews(language: str) -> AdminVoiceQueryResult:
    """Retrieve pending human coordination reviews."""
    now_iso = datetime.now(timezone.utc).isoformat()
    telemetry = database.get_coordination_summary_telemetry()
    rev_stats = telemetry.get("reviews", {})
    pending_count = rev_stats.get("pending_review", 0)
    under_review = rev_stats.get("under_review", 0)
    total_reviews = rev_stats.get("total", 0)

    if language == "mr-IN":
        answer = (
            f"सध्या {pending_count} आपत्ती मानवी पुनरावलोकनासाठी (Pending Review) प्रलंबित आहेत. "
            f"एकूण {total_reviews} रिव्ह्यू नोंदींपैकी {under_review} सध्या तपासणीखाली आहेत. "
            "सुरक्षा नियमांनुसार, मानवी मंजुरीशिवाय कोणतीही कृती केली जात नाही."
        )
        spoken = f"सध्या {pending_count} आपत्ती पुनरावलोकनासाठी प्रलंबित आहेत. मानवी मंजुरीशिवाय कोणतीही कृती स्वयंचलितपणे होत नाही."
    elif language == "hi-IN":
        answer = (
            f"वर्तमान में {pending_count} आपदाएं मानवीय समीक्षा (Pending Review) के लिए लंबित हैं। "
            f"कुल {total_reviews} समीक्षाओं में से {under_review} वर्तमान में प्रक्रियाधीन हैं। "
            "सुरक्षा मानकों के तहत, मानव अनुमोदन के बिना कोई भी कार्रवाई स्वतः निष्पादित नहीं की जाती।"
        )
        spoken = f"वर्तमान में {pending_count} आपदाएं समीक्षा के लिए लंबित हैं। मानव अनुमोदन के बिना कोई भी कार्रवाई स्वतः नहीं होती।"
    else:
        answer = (
            f"There are currently {pending_count} incident reviews pending human sign-off. "
            f"Out of {total_reviews} total reviews, {under_review} are actively under review. "
            "CrisisMind zero-autonomous-dispatch safety controls require verified commander approval before any simulated response plan proceeds."
        )
        spoken = (
            f"There are currently {pending_count} incident reviews pending human sign-off. "
            "Safety controls require human approval before any response plan proceeds."
        )

    return AdminVoiceQueryResult(
        answer=answer,
        spoken_text=spoken,
        intent="pending_reviews",
        language=language,
        timestamp=now_iso,
        is_prohibited=False,
        data={
            "pending_review_count": pending_count,
            "under_review_count": under_review,
            "total_reviews": total_reviews,
        },
    )


def _handle_coordination_telemetry(language: str) -> AdminVoiceQueryResult:
    """Retrieve operational telemetry and resource status."""
    now_iso = datetime.now(timezone.utc).isoformat()
    telemetry = database.get_coordination_summary_telemetry()
    res = telemetry.get("resources", {})
    assign = telemetry.get("assignments", {})
    vols = telemetry.get("volunteers", {})

    avail_res = res.get("available", 0)
    total_res = res.get("total", 0)
    active_assign = assign.get("active_simulated", 0)
    approved_vols = vols.get("approved", 0)

    if language == "mr-IN":
        answer = (
            f"समन्वय टेलीमेट्री: {total_res} पैकी {avail_res} संसाधने उपलब्ध आहेत. "
            f"सध्या {active_assign} सिम्युलेटेड असाइनमेंट्स सक्रिय आहेत आणि {approved_vols} सत्यापित स्वयंसेवक नोंदणीकृत आहेत. "
            "(टीप: सर्व आपत्कालीन असाइनमेंट्स निर्णय-समर्थन सिम्युलेशन स्वरूपाच्या आहेत.)"
        )
        spoken = f"{total_res} पैकी {avail_res} संसाधने उपलब्ध आहेत. {active_assign} सिम्युलेटेड असाइनमेंट्स सक्रिय आहेत आणि {approved_vols} सत्यापित स्वयंसेवक उपलब्ध आहेत."
    elif language == "hi-IN":
        answer = (
            f"समन्वय टेलीमेट्री: {total_res} में से {avail_res} संसाधन उपलब्ध हैं। "
            f"वर्तमान में {active_assign} सिम्युलेटेड असाइनमेंट सक्रिय हैं और {approved_vols} सत्यापित स्वयंसेवक पंजीकृत हैं। "
            "(सूचना: सभी असाइनमेंट निर्णय-समर्थन सिमुलेशन हैं।)"
        )
        spoken = f"{total_res} में से {avail_res} संसाधन उपलब्ध हैं। {active_assign} सिम्युलेटेड असाइनमेंट सक्रिय हैं और {approved_vols} सत्यापित स्वयंसेवक उपलब्ध हैं।"
    else:
        answer = (
            f"Coordination Telemetry: {avail_res} of {total_res} resources are currently available. "
            f"There are {active_assign} active simulated task assignments and {approved_vols} vetted volunteers in the registry. "
            "Notice: All coordination center assignments are strictly simulated for educational decision-support modeling."
        )
        spoken = (
            f"{avail_res} of {total_res} resources are currently available. "
            f"There are {active_assign} active simulated assignments and {approved_vols} approved volunteers."
        )

    return AdminVoiceQueryResult(
        answer=answer,
        spoken_text=spoken,
        intent="coordination_telemetry",
        language=language,
        timestamp=now_iso,
        is_prohibited=False,
        data={
            "resources_available": avail_res,
            "resources_total": total_res,
            "active_simulated_assignments": active_assign,
            "approved_volunteers": approved_vols,
        },
    )


def _handle_analytics_summary(language: str) -> AdminVoiceQueryResult:
    """Retrieve aggregated analytics data."""
    now_iso = datetime.now(timezone.utc).isoformat()
    summary = analytics_service.get_analytics_summary()
    counts = summary.get("database_counts", {})
    real = summary.get("real_incidents", {})

    total_inc = counts.get("incidents", 0)
    total_res = counts.get("resources", 0)
    avg_score = real.get("average_crisis_score", 0.0)
    sev_dist = real.get("severity_distribution", {})

    if language == "mr-IN":
        answer = (
            f"स्मार्ट अ‍ॅनालिटिक्स सारांश: एकूण {total_inc} आपत्ती, {total_res} संसाधने. "
            f"सरासरी क्रायसिस स्कोअर: {avg_score}. "
            f"गंभीरता वाटप: {', '.join(f'{k}: {v}' for k, v in sev_dist.items())}."
        )
        spoken = f"स्मार्ट अ‍ॅनालिटिक्स सारांश: एकूण {total_inc} आपत्ती आणि {total_res} संसाधने आहेत. सरासरी क्रायसिस स्कोअर {avg_score} आहे."
    elif language == "hi-IN":
        answer = (
            f"स्मार्ट एनालिटिक्स सारांश: कुल {total_inc} आपदाएं, {total_res} संसाधन। "
            f"औसत क्राइसिस स्कोर: {avg_score}। "
            f"गंभीरता वितरण: {', '.join(f'{k}: {v}' for k, v in sev_dist.items())}।"
        )
        spoken = f"स्मार्ट एनालिटिक्स सारांश: कुल {total_inc} आपदाएं और {total_res} संसाधन हैं। औसत क्राइसिस स्कोर {avg_score} है।"
    else:
        answer = (
            f"Smart Analytics Summary: {total_inc} recorded incidents, {total_res} resources across the network. "
            f"Average crisis severity score is {avg_score}. "
            f"Severity breakdown: {', '.join(f'{k}: {v}' for k, v in sev_dist.items())}."
        )
        spoken = (
            f"Smart analytics summary: {total_inc} recorded incidents with an average crisis score of {avg_score}."
        )

    return AdminVoiceQueryResult(
        answer=answer,
        spoken_text=spoken,
        intent="analytics_summary",
        language=language,
        timestamp=now_iso,
        is_prohibited=False,
        data={
            "database_counts": counts,
            "real_incidents": real,
        },
    )


def _handle_activity_logs(language: str) -> AdminVoiceQueryResult:
    """Summarize recent activity logs without exposing private actor identities."""
    now_iso = datetime.now(timezone.utc).isoformat()
    logs_result = database.get_coordination_activity_logs(limit=5)
    items = logs_result.get("items", [])
    total_logs = logs_result.get("total", 0)

    recent_actions = [item.get("action", "ACTION") for item in items]

    if language == "mr-IN":
        answer = (
            f"एकूण {total_logs} ऑडिट नोंदी आहेत. "
            f"अलीकडील {len(items)} घडामोडी: {', '.join(recent_actions)}. सर्व नोंदी सुरक्षित आणि अपरिवर्तनीय आहेत."
        )
        spoken = f"एकूण {total_logs} ऑडिट नोंदी आहेत. अलीकडील {len(items)} घडामोडी नोंदवल्या गेल्या आहेत."
    elif language == "hi-IN":
        answer = (
            f"कुल {total_logs} ऑडिट लॉग दर्ज हैं। "
            f"हाल की {len(items)} गतिविधियां: {', '.join(recent_actions)}। सभी लॉग सुरक्षित एवं अपरिवर्तनीय हैं।"
        )
        spoken = f"कुल {total_logs} ऑडिट लॉग दर्ज हैं। हाल की {len(items)} गतिविधियां दर्ज की गई हैं।"
    else:
        answer = (
            f"There are {total_logs} total immutable audit records. "
            f"Recent {len(items)} events logged: {', '.join(recent_actions)}. Full audit trails are stored in the database."
        )
        spoken = f"There are {total_logs} audit records. The last {len(items)} events have been recorded."

    return AdminVoiceQueryResult(
        answer=answer,
        spoken_text=spoken,
        intent="activity_logs",
        language=language,
        timestamp=now_iso,
        is_prohibited=False,
        data={
            "total_audit_records": total_logs,
            "recent_actions": recent_actions,
        },
    )


def _handle_unknown_query(query: str, language: str) -> AdminVoiceQueryResult:
    """Provide helpful instructions when the question cannot be answered safely."""
    now_iso = datetime.now(timezone.utc).isoformat()
    if language == "mr-IN":
        answer = (
            "मी एक केवळ वाचनीय (read-only) प्रशासकीय व्हॉइस असिस्टंट आहे. "
            "तुम्ही खालील माहिती विचारू शकता:\n"
            "• 'एकूण आपत्ती किती आहेत?' (Incident Summary)\n"
            "• 'गंभीर आपत्ती कोणत्या आहेत?' (Critical Incidents)\n"
            "• 'किती पुनरावलोकने प्रलंबित आहेत?' (Pending Reviews)\n"
            "• 'संसाधनांची स्थिती काय आहे?' (Coordination Telemetry)\n"
            "• 'अ‍ॅनालिटिक्स सारांश दाखवा' (Analytics Summary)"
        )
        spoken = "मी एक केवळ वाचनीय प्रशासकीय व्हॉइस असिस्टंट आहे. आपण एकूण आपत्ती, गंभीर घटना, प्रलंबित रिव्ह्यू किंवा संसाधन स्थितीबद्दल विचारू शकता."
    elif language == "hi-IN":
        answer = (
            "मैं एक केवल पठनीय (read-only) प्रशासनिक वॉयस असिस्टेंट हूँ। "
            "आप निम्न विषयों पर प्रश्न पूछ सकते हैं:\n"
            "• 'कुल कितनी आपदा घटनाएं हैं?' (Incident Summary)\n"
            "• 'गंभीर घटनाएं दिखाएं' (Critical Incidents)\n"
            "• 'कितने रिव्यू पेंडिंग हैं?' (Pending Reviews)\n"
            "• 'संसाधन स्थिति क्या है?' (Coordination Telemetry)\n"
            "• 'एनालिटिक्स सारांश दिखाएं' (Analytics Summary)"
        )
        spoken = "मैं एक केवल पठनीय प्रशासनिक वॉयस असिस्टेंट हूँ। आप कुल घटनाएं, गंभीर आपदाएं, लंबित रिव्यू या संसाधन स्थिति के बारे में पूछ सकते हैं।"
    else:
        answer = (
            "I am a read-only administrative voice assistant. I can answer questions about:\n"
            "• Incident summary and counts ('How many incidents are recorded?')\n"
            "• High priority incidents ('What are the critical incidents?')\n"
            "• Pending human reviews ('How many reviews are pending?')\n"
            "• Coordination telemetry and resources ('What is the resource status?')\n"
            "• Analytics and risk distributions ('Give me an analytics summary')\n\n"
            "Notice: To approve reviews or allocate resources, please use the manual interface."
        )
        spoken = (
            "I am a read-only voice assistant. You can ask for incident summaries, critical incidents, "
            "pending reviews, or coordination telemetry. How can I help?"
        )

    return AdminVoiceQueryResult(
        answer=answer,
        spoken_text=spoken,
        intent="unknown",
        language=language,
        timestamp=now_iso,
        is_prohibited=False,
        data={"suggested_queries": [
            "How many incidents are recorded?",
            "What are the critical incidents?",
            "How many reviews are pending?",
            "What is the coordination telemetry?",
            "Give me an analytics summary",
        ]},
    )


def process_admin_voice_query(query: str, language: str = "en-IN") -> AdminVoiceQueryResult:
    """Process an authorized responder/admin voice query and return structured intelligence.

    Strictly read-only: Mutating operations are rejected unconditionally.
    """
    clean_query = sanitize_input_text(query)[:1000]
    norm_lang = normalize_language_code(language)

    if not clean_query or len(clean_query.strip()) < 3:
        raise ValueError("Admin voice query must contain at least 3 characters.")

    # 1. Prohibited mutating action check (top priority)
    if is_prohibited_action(clean_query):
        logger.warning("Prohibited mutating action blocked in admin voice query: %s", clean_query)
        return _build_prohibited_response(norm_lang)

    # 2. Intent classification
    intent = classify_voice_intent(clean_query)
    logger.info("Admin voice query matched intent '%s' (lang: %s)", intent, norm_lang)

    if intent == "incident_summary":
        return _handle_incident_summary(norm_lang)
    elif intent == "critical_incidents":
        return _handle_critical_incidents(norm_lang)
    elif intent == "pending_reviews":
        return _handle_pending_reviews(norm_lang)
    elif intent == "coordination_telemetry":
        return _handle_coordination_telemetry(norm_lang)
    elif intent == "analytics_summary":
        return _handle_analytics_summary(norm_lang)
    elif intent == "activity_logs":
        return _handle_activity_logs(norm_lang)
    else:
        return _handle_unknown_query(clean_query, norm_lang)
