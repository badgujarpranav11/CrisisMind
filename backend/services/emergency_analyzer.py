"""Deterministic NLP-style extraction for multi-disaster emergency reports.

Supports canonical disasters: Flood, Fire, Earthquake, and Cyclone using
modular disaster strategies with transparent explainable rules.
"""

from dataclasses import asdict, dataclass, field
import re
from typing import Any

from services.disaster_engine import (
    CANONICAL_DISASTERS,
    detect_disaster_from_text,
    get_disaster_strategy,
    normalize_disaster_type,
)


@dataclass
class EmergencyAnalysis:
    disaster_type: str = "Flood"
    people_at_risk: int | None = None
    people_at_risk_estimated: bool = False
    people_at_risk_unit: str | None = None
    vulnerable_people: list[str] = field(default_factory=list)
    urgency: str = "Low"
    severity: str = "Low"
    road_status: str = "Not reported"
    hazard_condition: str = "Not reported"
    water_condition: str = "Not reported"
    structural_damage: str = "Not reported"
    key_risk_indicators: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def contains_any(text: str, phrases: list[str]) -> bool:
    return any(phrase in text for phrase in phrases)


def has_unnegated_phrase(text: str, phrase: str) -> bool:
    """Avoid treating phrases such as 'no one is trapped' as urgent."""
    negated_patterns = [
        rf"no (?:one |people |person )?(?:is |are )?{re.escape(phrase)}",
        rf"not {re.escape(phrase)}",
        rf"without (?:any )?{re.escape(phrase)}",
    ]
    return phrase in text and not any(re.search(pattern, text) for pattern in negated_patterns)


def extract_people_at_risk(text: str) -> tuple[int | None, bool, str | None, list[str]]:
    """Extract explicit counts first; use labelled estimates only when needed."""
    person_match = re.search(r"\b(\d{1,4})\s+(people|persons|residents|individuals|occupants|victims|citizens|workers|laborers|staff|patients|लोग|नागरिक|लोक)\b", text)
    if person_match:
        count = int(person_match.group(1))
        return count, False, "people", [f"{count} people reported"]

    family_match = re.search(r"\b(\d{1,4})\s+(famil(?:y|ies))\b", text)
    if family_match:
        count = int(family_match.group(1))
        return count, True, "families", [f"{count} families reported; individual count is estimated"]

    estimates = [
        (["many people", "large number of people", "scores of people"], 15, "people", "Many people reported; count is estimated"),
        (["crowded area", "crowded building", "crowded"], 20, "people", "Crowded area reported; count is estimated"),
        (["several people", "several residents"], 6, "people", "Several people reported; count is estimated"),
        (["several families", "families need assistance", "families need help"], 6, "families", "Several families reported; count is estimated"),
        (["few people", "small group"], 3, "people", "Small group reported; count is estimated"),
    ]
    for phrases, estimate, unit, reason in estimates:
        if contains_any(text, phrases):
            return estimate, True, unit, [reason]

    return None, False, None, []


def extract_vulnerable_people(text: str) -> tuple[list[str], list[str]]:
    groups = {
        "elderly": ["elderly", "senior", "older adult", "grandparents", "वृद्ध", "वयस्कर", "बुजुर्ग"],
        "children": ["children", "child", "toddler", "students", "school", "मुले", "बच्चे", "बालक"],
        "infants": ["infant", "baby", "newborn", "शिशु", "बाळ"],
        "injured": ["injured", "injury", "wounded", "burn victim", "fracture", "bleeding", "जखमी", "घायल"],
        "disabled people": ["disabled", "disability", "wheelchair", "bedridden", "दिव्यांग", "अपंग"],
        "pregnant women": ["pregnant", "expectant mother", "गर्भवती"],
    }
    detected = [group for group, phrases in groups.items() if contains_any(text, phrases)]
    indicators = [f"{group} reported" for group in detected]
    return detected, indicators


def extract_urgency(text: str) -> tuple[str, list[str]]:
    very_high = [
        "immediate danger", "life threatening", "life-threatening", "rescue needed",
        "need rescue", "critical emergency", "may collapse", "trapped by fire",
        "gas leak", "burning alive", "drowning", "तातडीने", "तुरंत आवश्यकता", "बचाव बोटी",
    ]
    high = ["trapped", "stranded", "rising water", "missing", "emergency", "surrounded by flames", "buried", "फंसे", "अडकले", "तात्काळ", "तुरंत"]
    moderate = ["need assistance", "need help", "assistance needed", "injured", "smoke spreading", "debris", "evacuation", "evacuate", "needing evacuation", "मदद", "मदत"]

    if contains_any(text, very_high):
        return "Very High", ["immediate danger"]

    detected_high = [phrase for phrase in high if has_unnegated_phrase(text, phrase)]
    if len(detected_high) >= 2:
        return "Very High", ["multiple urgent conditions"]
    if detected_high:
        return "High", ["people trapped" if "trapped" in detected_high else detected_high[0]]
    if contains_any(text, moderate):
        return "Moderate", ["assistance requested"]
    return "Low", []


def extract_conditions(text: str) -> tuple[str, str, list[str]]:
    """Legacy helper for flood condition extraction preserving exact signature."""
    strategy = get_disaster_strategy("Flood")
    res = strategy.extract_hazards(text)
    return res.road_status, res.hazard_condition, res.indicators


def extract_severity(text: str, urgency: str, water_condition: str) -> tuple[str, list[str]]:
    """Legacy helper for flood severity extraction preserving exact signature."""
    strategy = get_disaster_strategy("Flood")
    return strategy.extract_severity(text, urgency, water_condition)


def extract_emergency_information(
    description: str,
    disaster_hint: str = "Auto-Detect",
) -> EmergencyAnalysis:
    """Extract a structured, explainable interpretation of an emergency report.
    
    If disaster_hint is Auto-Detect, classifies the disaster from keywords.
    Otherwise enforces the requested canonical disaster strategy.
    """
    text = description.lower()
    
    if not disaster_hint or disaster_hint == "Auto-Detect":
        disaster_type = detect_disaster_from_text(text)
    else:
        disaster_type = normalize_disaster_type(disaster_hint)

    strategy = get_disaster_strategy(disaster_type)

    people_at_risk, estimated, unit, people_indicators = extract_people_at_risk(text)
    vulnerable_people, vulnerable_indicators = extract_vulnerable_people(text)
    urgency, urgency_indicators = extract_urgency(text)
    
    hazard_res = strategy.extract_hazards(text)
    road_status = hazard_res.road_status
    hazard_condition = hazard_res.hazard_condition
    structural_damage = hazard_res.structural_damage
    
    # Preserve legacy water_condition for Flood
    water_condition = hazard_condition if disaster_type == "Flood" else "Not reported"

    severity, severity_indicators = strategy.extract_severity(text, urgency, hazard_condition)

    indicators = (
        people_indicators
        + vulnerable_indicators
        + urgency_indicators
        + hazard_res.indicators
        + severity_indicators
    )
    unique_indicators = list(dict.fromkeys(indicators))

    return EmergencyAnalysis(
        disaster_type=disaster_type,
        people_at_risk=people_at_risk,
        people_at_risk_estimated=estimated,
        people_at_risk_unit=unit,
        vulnerable_people=vulnerable_people,
        urgency=urgency,
        severity=severity,
        road_status=road_status,
        hazard_condition=hazard_condition,
        water_condition=water_condition,
        structural_damage=structural_damage,
        key_risk_indicators=unique_indicators,
    )
