"""Voice-driven structured information extraction service for CrisisMind 3.0.

Provides multilingual extraction of emergency incident parameters from confirmed
voice transcripts in Marathi (mr-IN), Hindi (hi-IN), and Indian English (en-IN).

Uses Gemini 2.5 Flash structured JSON extraction with deterministic rule-based
multilingual fallback logic when AI is unconfigured or unreachable.
"""

from __future__ import annotations

import json
import logging
import os
import re
from typing import Any

from pydantic import BaseModel, Field

from security import sanitize_input_text
from services.disaster_engine import (
    CANONICAL_DISASTERS,
    detect_disaster_from_text,
    normalize_disaster_type,
)
from services.emergency_analyzer import (
    extract_people_at_risk,
    extract_urgency,
    extract_vulnerable_people,
)

logger = logging.getLogger("crisismind.voice_extraction")

# Optional Gemini import
try:
    from google import genai
except ImportError:
    genai = None

DEFAULT_VOICE_MODEL = "gemini-2.5-flash"


class VoiceExtractedData(BaseModel):
    disaster_type: str | None = Field(default=None, description="Classified disaster: Flood, Fire, Earthquake, Cyclone, or null")
    location: str | None = Field(default=None, description="Extracted physical location or landmark, or null if unmentioned")
    incident_description: str = Field(..., description="Fact-checked concise summary of the reported incident")
    people_affected: int | None = Field(default=None, description="Count of people affected, or null if unmentioned (never assume 0)")
    people_trapped: int | None = Field(default=None, description="Count of people trapped/stranded, or null if unmentioned")
    vulnerable_people: list[str] = Field(default_factory=list, description="Vulnerable demographic groups mentioned")
    urgency: str = Field(default="Low", description="Urgency triage level: Low, Moderate, High, Very High")
    road_accessibility: str | None = Field(default=None, description="Road access status: Blocked, Impassable, Flooded, Clear, or null")
    missing_information: list[str] = Field(default_factory=list, description="Critical incident parameters missing from transcript")
    clarification_questions: list[str] = Field(default_factory=list, description="Targeted clarification questions in transcript language")
    confidence: float = Field(default=0.7, ge=0.0, le=1.0, description="Extraction confidence score (0.0 to 1.0)")
    provider: str = Field(default="deterministic_fallback", description="'gemini' or 'deterministic_fallback'")
    raw_transcript: str = Field(..., description="Original voice transcript text")
    language: str = Field(default="en-IN", description="Language used for extraction")


# ------------------------------------------------------------------------------
# Clarification Question Templates by Language
# ------------------------------------------------------------------------------
CLARIFICATION_TEMPLATES: dict[str, dict[str, str]] = {
    "mr-IN": {
        "location": "कृपया मदतीसाठी नेमके ठिकाण, गाव, रस्ता किंवा जवळचा लँडमार्क सांगा.",
        "people_affected": "किती लोक किंवा कुटुंबे बाधित किंवा मदतीच्या प्रतीक्षेत आहेत?",
        "people_trapped": "कोणी नागरिक, वृद्ध किंवा लहान मुले अडकले आहेत का?",
        "disaster_type": "नेमकी कोणती आपत्ती घडली आहे (पूर, आग, भूकंप, वादळ)?",
        "road_accessibility": "तेथील रस्ता किंवा वाहतूक मार्ग सुरू आहे की बंद आहे?",
    },
    "hi-IN": {
        "location": "कृपया सहायता के लिए सटीक स्थान, क्षेत्र, सड़क या निकटतम लैंडमार्क बताएं।",
        "people_affected": "कितने लोग या परिवार प्रभावित या संकट में हैं?",
        "people_trapped": "क्या कोई नागरिक, बुजुर्ग या बच्चे फंसे हुए हैं?",
        "disaster_type": "सटीक रूप से कौन सी आपदा है (बाढ़, आग, भूकंप, चक्रवात)?",
        "road_accessibility": "क्या वहां का सड़क मार्ग चालू है या अवरुद्ध है?",
    },
    "en-IN": {
        "location": "Please specify the exact location, neighborhood, street, or nearest landmark.",
        "people_affected": "Approximately how many people or families are affected or in need of help?",
        "people_trapped": "Are there any residents, elderly, or children trapped?",
        "disaster_type": "What specific disaster is occurring (Flood, Fire, Earthquake, Cyclone)?",
        "road_accessibility": "Are the roads leading to this location passable or blocked?",
    },
}


def _get_clarification_question(lang_code: str, missing_field: str) -> str:
    lang = "mr-IN" if "mr" in lang_code else ("hi-IN" if "hi" in lang_code else "en-IN")
    tpl = CLARIFICATION_TEMPLATES.get(lang, CLARIFICATION_TEMPLATES["en-IN"])
    return tpl.get(missing_field, f"Please provide more information regarding {missing_field}.")


# ------------------------------------------------------------------------------
# Multilingual Location Extraction Heuristics
# ------------------------------------------------------------------------------
KNOWN_LOCATIONS = [
    # Maharashtra / Pune / Mumbai
    "warje", "kothrud", "shivajinagar", "hadapsar", "hinjawadi", "swargate",
    "deccan", "katraj", "camp", "pune station", "pune", "mumbai", "dadar",
    "kurla", "bandra", "andheri", "thane", "navi mumbai", "nashik", "nagpur",
    "kolhapur", "solapur", "sangli", "satara",
    # Devanagari Maharashtra
    "वारजे", "कोथरूड", "शिवाजीनगर", "हडपसर", "हिंजवडी", "स्वारगेट",
    "डेक्कन", "कात्रज", "पुणे", "मुंबई", "दादर", "कुर्ला", "वांद्रे",
    "अंधेरी", "ठाणे", "नवी मुंबई", "नाशिक", "नागपूर", "कोल्हापूर",
    "सांगली", "सातारा",
    # Delhi / NCR
    "connaught place", "chandni chowk", "rohini", "dwarka", "lajpat nagar",
    "saket", "noida", "gurugram", "delhi", "new delhi",
    "कनॉट प्लेस", "चांदनी चौक", "रोहिणी", "द्वारका", "लाजपत नगर", "दिल्ली", "नई दिल्ली",
]


def clean_location_candidate(candidate: str) -> str | None:
    """Clean and validate extracted location candidates."""
    if not candidate:
        return None
    # Strip sentences after period, question mark, exclamation mark, semicolon, or newline
    cand = re.split(r"[\.\?\!\n;]", candidate)[0].strip(" ,.-")
    if len(cand) < 2:
        return None
    if re.match(r"^(unknown|none|na|null|नाही|माहित नाही)$", cand, re.IGNORECASE):
        return None
    # Strip leading genitive / city postposition particles like 'पुण्यातील ' or 'पुणे के '
    cand = re.sub(r"^(?:पुण्यातील|मुंबईतील|दिल्लीतील|शहरातील)\s+", "", cand).strip()
    cand = re.sub(r"^(?:पुणे\s+के|मुंबई\s+के|दिल्ली\s+के)\s+", "", cand).strip()
    return cand


def extract_location_from_text(text: str) -> str | None:
    """Extract location name from multilingual text, returning None if unmentioned.
    
    Never invents or hallucinates a location.
    """
    clean = text.strip()
    lower = clean.lower()

    # 1. Check known explicit prefixes like "Location: Pune" or "ठिकाण: वारजे"
    prefix_patterns = [
        r"\b(?:location|address|place|area|site)\b\s*(?:is|:|=|-)?\s*([A-Za-z0-9\u0900-\u097F\s,.-]{2,50}?)(?:\.|\n|$|,|;)",
        r"\b(?:ठिकाण|पत्ता|जागा|परिसर)\b\s*(?:आहे|:|:|=|-)?\s*([A-Za-z0-9\u0900-\u097F\s,.-]{2,50}?)(?:\.|\n|$|,|;)",
        r"\b(?:स्थान|जगह|क्षेत्र|इलाका)\b\s*(?:है|:|:|=|-)?\s*([A-Za-z0-9\u0900-\u097F\s,.-]{2,50}?)(?:\.|\n|$|,|;)",
    ]
    for pattern in prefix_patterns:
        match = re.search(pattern, clean, re.IGNORECASE)
        if match:
            candidate = clean_location_candidate(match.group(1))
            if candidate and len(candidate) >= 3:
                return candidate

    # 2. Check prepositional patterns in English: "at Warje", "near Connaught Place", "in Kothrud"
    en_patterns = [
        r"\b(?:at|near|near to|around|from)\s+([A-Z][a-zA-Z0-9\s.-]{2,40}?)(?=(?:,\s*|\.\s*|\s+(?:in\s+[A-Z]|and|with|there|water|flood|fire|people|road|building)|$))",
        r"\b(?:at|in|near|near to|around|from)\s+([a-zA-Z0-9\s.-]{3,35}?)(?=\s+(?:nadi|river|road|area|station|bridge|colony|nagar|chowk|wadi|pura)\b)",
        r"\b(?:in)\s+([A-Z][a-zA-Z0-9\s.-]{2,30}?)(?=(?:,\s*|\.\s*|\s+(?:and|with|there|water|flood|fire|people|road|building)|$))",
    ]
    for pattern in en_patterns:
        match = re.search(pattern, clean)
        if match:
            candidate = clean_location_candidate(match.group(1))
            if candidate and len(candidate) >= 3:
                return candidate

    # 3. Check Marathi spatial postpositions: "वारजे येथे", "कोथरूड भागात", "पुण्यात", "नदीकाठी"
    mr_patterns = [
        r"([A-Za-z0-9\u0900-\u097F\s.-]{2,35}?)(?:जवळ|येथे|परिसरात|भागात|रोडवर|गावात|नदीकाठी)",
        r"([A-Za-z0-9\u0900-\u097F\s.-]{2,30}?)\s+(?:येथे|जवळ|परिसरात|भागात|रोडवर|गावात|नदीकाठी)",
        r"([A-Za-z0-9\u0900-\u097F\s.-]{2,30}?)(?:त|मध्ये)\s+(?:पूर|पाणी|आग|घरात|अडकले|मदत)",
    ]
    for pattern in mr_patterns:
        match = re.search(pattern, clean)
        if match:
            candidate = clean_location_candidate(match.group(1))
            if candidate and len(candidate) >= 2 and candidate not in {"घरा", "गावा", "रस्त्या", "पाण्या", "स्थानका"}:
                if candidate.endswith("स्थानका"):
                    candidate = candidate[:-1]
                return candidate

    # 4. Check Hindi spatial postpositions: "वारजे के पास", "रोहिणी में", "कनॉट प्लेस पर"
    hi_patterns = [
        r"([A-Za-z0-9\u0900-\u097F\s.-]{2,40}?)\s+(?:के पास|इलाके में|क्षेत्र में|रोड पर|गांव में|में|पर)",
    ]
    for pattern in hi_patterns:
        match = re.search(pattern, clean)
        if match:
            candidate = clean_location_candidate(match.group(1))
            if candidate and len(candidate) >= 2 and candidate not in {"घर", "सड़क", "पानी", "आग", "बस"}:
                return candidate

    # 5. Check against known cities and landmarks
    for loc in KNOWN_LOCATIONS:
        if loc in lower:
            # Return title-cased matched segment
            return loc.title()

    return None


# ------------------------------------------------------------------------------
# People Trapped Extraction
# ------------------------------------------------------------------------------
def extract_people_trapped(text: str) -> int | None:
    """Extract explicit count of trapped people, returning None if unmentioned."""
    # "5 people are trapped", "3 citizens trapped"
    en_match = re.search(
        r"(\d{1,4})\s+(?:people|persons|residents|citizens|families|individuals|victims|लोक|लोग|नागरिक)\s+(?:are\s+)?(?:trapped|stranded|surrounded|अडकले|फंसे)",
        text,
        re.IGNORECASE,
    )
    if en_match:
        return int(en_match.group(1))

    # "trapped 5 people", "अडकले आहेत ५ लोक"
    rev_match = re.search(
        r"(?:trapped|stranded|अडकले|फंसे)\s+(?:आहेत|हैं|are)?\s*(\d{1,4})",
        text,
        re.IGNORECASE,
    )
    if rev_match:
        return int(rev_match.group(1))

    # Marathi/Hindi postpositioned count: "५ लोक अडकले", "१० लोग फंसे"
    in_match = re.search(
        r"(\d{1,4})\s*(?:लोक|लोग|नागरिक|जण|व्यक्ति)?\s*(?:अडकले|फंसे|वाहून)",
        text,
    )
    if in_match:
        return int(in_match.group(1))

    # General trapped mention without count
    if any(k in text.lower() for k in ["trapped", "stranded", "अडकले", "फंसे"]):
        count, _, _, _ = extract_people_at_risk(text)
        if count is not None:
            return count

    return None


# ------------------------------------------------------------------------------
# Road Accessibility Extraction
# ------------------------------------------------------------------------------
def extract_road_accessibility(text: str) -> str | None:
    """Extract reported road accessibility, returning None if unmentioned."""
    lower = text.lower()

    blocked_patterns = [
        r"\broad(?:s)?\s+(?:is\s+|are\s+)?(?:completely\s+)?(?:blocked|closed|cut off|impassable)\b",
        r"\b(?:blocked|impassable|closed)\s+road(?:s)?\b",
        r"\btraffic\s+(?:is\s+)?(?:stopped|halted|gridlocked)\b",
        r"\bbridge\s+(?:collapsed|washed away|underwater)\b",
        r"सड़क\s+(?:पूरी\s+तरह\s+|भी\s+)?(?:बंद|अवरुद्ध|बाधित)\b",
        r"रास्ता\s+(?:पूरी\s+तरह\s+|भी\s+)?(?:बंद|अवरुद्ध|बाधित)\b",
        r"मार्ग\s+(?:पूरी\s+तरह\s+|भी\s+)?(?:अवरुद्ध|बंद|बाधित)\b",
        r"यातायात\s+(?:पूरी\s+तरह\s+|भी\s+)?(?:ठप्प|बाधित|बंद)\b",
        r"पुल\s+(?:टूट|बह|खच|धंस)\b",
        r"रस्ता\s+(?:पूर्णपणे\s+|सुद्धा\s+)?(?:बंद|वाहून|खचला|अवरुद्ध)\b",
        r"रस्ते\s+(?:पूर्णपणे\s+|सुद्धा\s+)?(?:बंद|वाहून|खचले|अवरुद्ध)\b",
        r"मार्ग\s+(?:पूर्णपणे\s+|सुद्धा\s+)?(?:बंद|ठप्प)\b",
        r"वाहतूक\s+(?:पूर्णपणे\s+|सुद्धा\s+)?(?:ठप्प|बंद)\b",
        r"पूल\s+(?:खचला|वाहून|पडला|कोसळला)\b",
        r"\broad\s+blocked\b", r"\broads\s+blocked\b", r"\broad\s+is\s+blocked\b", r"\broad\s+closed\b",
        r"\bimpassable\b", r"रस्ता\s+बंद", r"रास्ता\s+बंद", r"सड़क\s+बंद",
    ]
    flooded_patterns = [
        r"\broad\s+(?:is\s+)?flooded\b", r"\broad\s+underwater\b", r"\bwaterlogged\b",
        r"\bwater\s+on\s+(?:the\s+)?road\b", r"\bwater\s+on\s+(?:the\s+)?street\b",
        r"पाण्याखाली\s+रस्ता", r"रस्त्यावर\s+पाणी", r"सड़क\s+पर\s+पानी", r"जलभराव",
    ]
    clear_patterns = [
        r"\broad\s+(?:is\s+)?clear\b", r"\broad\s+open\b", r"\bpassable\b",
        r"रस्ता\s+सुरू", r"रस्ता\s+मोकळा", r"रास्ता\s+खुला", r"सड़क\s+खुली",
    ]

    for p in blocked_patterns:
        if re.search(p, lower):
            return "Blocked"
    for p in flooded_patterns:
        if re.search(p, lower):
            return "Flooded"
    for p in clear_patterns:
        if re.search(p, lower):
            return "Clear"

    return None


# ------------------------------------------------------------------------------
# Deterministic Multilingual Fallback Extractor
# ------------------------------------------------------------------------------
def extract_voice_fallback(transcript: str, language: str = "en-IN") -> VoiceExtractedData:
    """Deterministic, rule-based extraction for English, Marathi, and Hindi."""
    clean_text = sanitize_input_text(transcript)
    text_lower = clean_text.lower()

    # 1. Disaster classification
    disaster = detect_disaster_from_text(text_lower)
    # Check if text really contains emergency terms or is gibberish
    generic_emergency_terms = [
        "flood", "fire", "earthquake", "cyclone", "water", "flame", "smoke",
        "trapped", "help", "emergency", "danger", "rescue", "ambulance",
        "पूर", "पाणी", "आग", "भूकंप", "वादळ", "मदत", "अडकले", "धोका",
        "बाढ़", "आग", "भूकंप", "तूफान", "सहायता", "फंसे", "खतरा",
    ]
    is_emergency_related = any(k in text_lower for k in generic_emergency_terms)
    disaster_type = disaster if is_emergency_related else None

    # 2. Location
    location = extract_location_from_text(clean_text)

    # 3. People affected & trapped
    people_affected, _, _, _ = extract_people_at_risk(text_lower)
    people_trapped = extract_people_trapped(text_lower)

    # 4. Vulnerable groups
    vulnerable_people, _ = extract_vulnerable_people(text_lower)

    # 5. Urgency
    urgency, _ = extract_urgency(text_lower)

    # 6. Road accessibility
    road_accessibility = extract_road_accessibility(clean_text)

    # 7. Missing Information
    missing_fields: list[str] = []
    if not location:
        missing_fields.append("location")
    if people_affected is None:
        missing_fields.append("people_affected")
    if road_accessibility is None:
        missing_fields.append("road_accessibility")
    if disaster_type is None:
        missing_fields.append("disaster_type")

    # 8. Clarification Questions
    clarification_questions = [
        _get_clarification_question(language, field) for field in missing_fields
    ]

    # 9. Confidence scoring heuristic
    confidence = 0.85
    if not is_emergency_related:
        confidence = 0.25
    else:
        if location is None:
            confidence -= 0.20
        if people_affected is None:
            confidence -= 0.10
        if road_accessibility is None:
            confidence -= 0.05
    confidence = round(max(0.1, min(confidence, 0.95)), 2)

    return VoiceExtractedData(
        disaster_type=disaster_type,
        location=location,
        incident_description=clean_text,
        people_affected=people_affected,
        people_trapped=people_trapped,
        vulnerable_people=vulnerable_people,
        urgency=urgency,
        road_accessibility=road_accessibility,
        missing_information=missing_fields,
        clarification_questions=clarification_questions,
        confidence=confidence,
        provider="deterministic_fallback",
        raw_transcript=clean_text,
        language=language,
    )


# ------------------------------------------------------------------------------
# Gemini 2.5 Flash Structured JSON Extraction
# ------------------------------------------------------------------------------
GEMINI_VOICE_SCHEMA = {
    "type": "object",
    "properties": {
        "disaster_type": {
            "type": ["string", "null"],
            "enum": ["Flood", "Fire", "Earthquake", "Cyclone", None],
        },
        "location": {"type": ["string", "null"]},
        "incident_description": {"type": "string"},
        "people_affected": {"type": ["integer", "null"]},
        "people_trapped": {"type": ["integer", "null"]},
        "vulnerable_people": {
            "type": "array",
            "items": {"type": "string"},
        },
        "urgency": {
            "type": "string",
            "enum": ["Low", "Moderate", "High", "Very High"],
        },
        "road_accessibility": {
            "type": ["string", "null"],
            "enum": ["Blocked", "Flooded", "Impassable", "Clear", None],
        },
        "missing_information": {
            "type": "array",
            "items": {"type": "string"},
        },
        "clarification_questions": {
            "type": "array",
            "items": {"type": "string"},
        },
        "confidence": {"type": "number"},
    },
    "required": [
        "incident_description",
        "vulnerable_people",
        "urgency",
        "missing_information",
        "clarification_questions",
        "confidence",
    ],
}


def _gemini_voice_prompt(transcript: str, language: str) -> str:
    lang_name = "Marathi" if "mr" in language else ("Hindi" if "hi" in language else "Indian English")
    return f"""You are an emergency triage analyst at CrisisMind. Extract structured incident facts from the following citizen voice transcript spoken in {lang_name} ({language}).

STRICT FACTUAL INTEGRITY RULES:
1. NEVER invent, hallucinate, or assume missing information.
2. If location or landmark is NOT explicitly mentioned, location MUST be null.
3. If the count of people affected is not mentioned, people_affected MUST be null. NEVER return 0 if unmentioned.
4. If people trapped is not mentioned, people_trapped MUST be null.
5. disaster_type must be strictly one of: Flood, Fire, Earthquake, Cyclone, or null.
6. vulnerable_people: list only mentioned groups (e.g., elderly, children, infants, injured, disabled, pregnant).
7. road_accessibility: Blocked, Flooded, Impassable, Clear, or null.
8. missing_information: List keys that are critically absent (e.g., 'location', 'people_affected', 'road_accessibility').
9. clarification_questions: 1 to 3 polite, clear questions written in the citizen's language ({lang_name}) asking for the missing info.
10. confidence: A float between 0.0 and 1.0 based on clarity and completeness.

Citizen Voice Transcript:
\"\"\"{transcript}\"\"\"
"""


def extract_voice_with_gemini(transcript: str, language: str = "en-IN") -> VoiceExtractedData | None:
    """Attempt extraction via Gemini 2.5 Flash, returning None on failure."""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key or genai is None:
        return None

    try:
        client = genai.Client(api_key=api_key)
        model = os.getenv("GEMINI_MODEL", DEFAULT_VOICE_MODEL)
        response = client.models.generate_content(
            model=model,
            contents=_gemini_voice_prompt(transcript, language),
            config={
                "temperature": 0.1,
                "response_mime_type": "application/json",
                "response_json_schema": GEMINI_VOICE_SCHEMA,
            },
        )
        parsed = getattr(response, "parsed", None)
        if parsed is None:
            parsed = json.loads(response.text)
        elif hasattr(parsed, "model_dump"):
            parsed = parsed.model_dump()

        if not isinstance(parsed, dict):
            return None

        # Clean and validate fields
        disaster = parsed.get("disaster_type")
        if disaster:
            disaster = normalize_disaster_type(disaster)

        location = parsed.get("location")
        if location and isinstance(location, str):
            location = location.strip()
            if location.lower() in {"null", "none", "unknown", "n/a", "नाही", "माहित नाही"}:
                location = None

        people_affected = parsed.get("people_affected")
        if people_affected is not None:
            try:
                people_affected = int(people_affected)
                if people_affected < 0:
                    people_affected = None
            except (ValueError, TypeError):
                people_affected = None

        people_trapped = parsed.get("people_trapped")
        if people_trapped is not None:
            try:
                people_trapped = int(people_trapped)
                if people_trapped < 0:
                    people_trapped = None
            except (ValueError, TypeError):
                people_trapped = None

        raw_conf = parsed.get("confidence", 0.8)
        try:
            confidence = round(max(0.0, min(float(raw_conf), 1.0)), 2)
        except (ValueError, TypeError):
            confidence = 0.75

        vulnerable = [str(v) for v in parsed.get("vulnerable_people", []) if isinstance(v, str)]
        missing = [str(m) for m in parsed.get("missing_information", []) if isinstance(m, str)]
        questions = [str(q) for q in parsed.get("clarification_questions", []) if isinstance(q, str)]

        urgency = parsed.get("urgency", "Moderate")
        if urgency not in {"Low", "Moderate", "High", "Very High"}:
            urgency = "Moderate"

        road = parsed.get("road_accessibility")
        if road and road not in {"Blocked", "Flooded", "Impassable", "Clear"}:
            road = None

        desc = parsed.get("incident_description") or transcript

        return VoiceExtractedData(
            disaster_type=disaster,
            location=location,
            incident_description=desc,
            people_affected=people_affected,
            people_trapped=people_trapped,
            vulnerable_people=vulnerable,
            urgency=urgency,
            road_accessibility=road,
            missing_information=missing,
            clarification_questions=questions,
            confidence=confidence,
            provider="gemini",
            raw_transcript=transcript,
            language=language,
        )
    except Exception as exc:
        logger.warning("Gemini voice extraction failed: %s. Using deterministic fallback.", exc)
        return None


# ------------------------------------------------------------------------------
# Unified Voice Information Extraction Pipeline
# ------------------------------------------------------------------------------
def extract_voice_information(transcript: str, language: str = "en-IN") -> VoiceExtractedData:
    """Analyze and extract structured emergency facts from voice transcript.
    
    1. Validates and sanitizes input.
    2. Tries Gemini structured extraction.
    3. Seamlessly falls back to deterministic multilingual rule engine.
    """
    clean_text = sanitize_input_text(transcript)
    if not clean_text or len(clean_text) < 3:
        raise ValueError("Transcript is empty or too short to extract emergency incident information.")

    clean_lang = language.strip() if language else "en-IN"

    # Try Gemini AI first
    ai_result = extract_voice_with_gemini(clean_text, clean_lang)
    if ai_result:
        return ai_result

    # Fallback to deterministic engine
    return extract_voice_fallback(clean_text, clean_lang)
