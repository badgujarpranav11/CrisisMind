"""Deterministic NLP-style extraction for simulated urban flood reports.

This module intentionally uses transparent rules. A future ML or LLM extractor
can return the same EmergencyAnalysis structure without changing the API or the
priority scoring engine.
"""

from dataclasses import asdict, dataclass, field
import re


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
    water_condition: str = "Not reported"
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
    person_match = re.search(r"\b(\d{1,4})\s+(people|persons|residents|individuals)\b", text)
    if person_match:
        count = int(person_match.group(1))
        return count, False, "people", [f"{count} people reported"]

    family_match = re.search(r"\b(\d{1,4})\s+(famil(?:y|ies))\b", text)
    if family_match:
        count = int(family_match.group(1))
        return count, True, "families", [f"{count} families reported; individual count is estimated"]

    estimates = [
        (["many people", "large number of people"], 15, "people", "Many people reported; count is estimated"),
        (["crowded area", "crowded"], 20, "people", "Crowded area reported; count is estimated"),
        (["several people", "several residents"], 6, "people", "Several people reported; count is estimated"),
        (["several families", "families need assistance", "families need help"], 6, "families", "Several families reported; count is estimated"),
    ]
    for phrases, estimate, unit, reason in estimates:
        if contains_any(text, phrases):
            return estimate, True, unit, [reason]

    return None, False, None, []


def extract_vulnerable_people(text: str) -> tuple[list[str], list[str]]:
    groups = {
        "elderly": ["elderly", "senior", "older adult"],
        "children": ["children", "child"],
        "infants": ["infant", "baby"],
        "injured": ["injured", "injury", "wounded"],
        "disabled people": ["disabled", "disability", "wheelchair"],
        "pregnant women": ["pregnant", "expectant mother"],
    }
    detected = [group for group, phrases in groups.items() if contains_any(text, phrases)]
    indicators = [f"{group} reported" for group in detected]
    return detected, indicators


def extract_urgency(text: str) -> tuple[str, list[str]]:
    very_high = ["immediate danger", "life threatening", "life-threatening", "rescue needed", "need rescue"]
    high = ["trapped", "stranded", "rising water", "missing", "emergency"]
    moderate = ["need assistance", "need help", "assistance needed", "injured"]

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
    road_blocked = ["road blocked", "blocked road", "bridge blocked", "inaccessible", "vehicles unable to pass"]
    road_flooded = ["flooded roads", "roads flooded", "roads are flooded", "road flooded", "road is flooded", "submerged roads"]
    home_flooding = [
        "water entering houses",
        "water is entering houses",
        "water entering homes",
        "water is entering homes",
        "houses flooded",
        "homes flooded",
    ]
    rising_water = ["rising water", "water level increasing", "water level rising"]

    indicators = []
    if contains_any(text, road_blocked):
        road_status = "Blocked"
        indicators.append("blocked roads")
    elif contains_any(text, road_flooded):
        road_status = "Blocked"
        indicators.append("flooded roads")
    elif "access restricted" in text:
        road_status = "Restricted"
        indicators.append("restricted access")
    else:
        road_status = "Not reported"

    if contains_any(text, home_flooding):
        water_condition = "Flooded homes"
        indicators.append("water entering houses")
    elif contains_any(text, rising_water):
        water_condition = "Rising water"
        indicators.append("rising water")
    elif contains_any(text, ["flood", "flooding", "inundat"]):
        water_condition = "Flooded"
        indicators.append("flooding")
    elif "waterlogging" in text:
        water_condition = "Waterlogged"
        indicators.append("waterlogging")
    elif contains_any(text, ["heavy rain", "heavy rainfall", "severe rain", "cloudburst"]):
        water_condition = "Heavy rainfall"
        indicators.append("heavy rainfall")
    else:
        water_condition = "Not reported"

    return road_status, water_condition, indicators


def extract_severity(text: str, urgency: str, water_condition: str) -> tuple[str, list[str]]:
    severe_flooding = ["flash flood", "severe flooding", "homes submerged", "buildings submerged"]
    if contains_any(text, severe_flooding) or (urgency == "Very High" and water_condition == "Flooded"):
        return "Critical", ["critical flood conditions"]
    if water_condition in ["Flooded homes", "Rising water", "Flooded"]:
        return "High", ["significant flood conditions"]
    if water_condition in ["Waterlogged", "Heavy rainfall"]:
        return "Moderate", ["moderate flood conditions"]
    return "Low", []


def extract_emergency_information(description: str) -> EmergencyAnalysis:
    """Extract a structured, explainable interpretation of a demo report."""
    text = description.lower()
    people_at_risk, estimated, unit, people_indicators = extract_people_at_risk(text)
    vulnerable_people, vulnerable_indicators = extract_vulnerable_people(text)
    urgency, urgency_indicators = extract_urgency(text)
    road_status, water_condition, condition_indicators = extract_conditions(text)
    severity, severity_indicators = extract_severity(text, urgency, water_condition)

    indicators = people_indicators + vulnerable_indicators + urgency_indicators + condition_indicators + severity_indicators
    unique_indicators = list(dict.fromkeys(indicators))

    return EmergencyAnalysis(
        disaster_type="Flood",
        people_at_risk=people_at_risk,
        people_at_risk_estimated=estimated,
        people_at_risk_unit=unit,
        vulnerable_people=vulnerable_people,
        urgency=urgency,
        severity=severity,
        road_status=road_status,
        water_condition=water_condition,
        key_risk_indicators=unique_indicators,
    )
