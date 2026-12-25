"""Modular Multi-Disaster Engine for CrisisMind.

Defines canonical disaster categories, disaster-specific indicator extractors,
explainable hazard scoring strategies, and simulated resource requirements
for Flood, Fire, Earthquake, and Cyclone emergency incidents.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
import re
from typing import Any

CANONICAL_DISASTERS = ("Flood", "Fire", "Earthquake", "Cyclone")

DISASTER_ALIASES: dict[str, str] = {
    # Flood aliases
    "flood": "Flood",
    "flooding": "Flood",
    "flash flood": "Flood",
    "inundation": "Flood",
    "waterlogging": "Flood",
    "submergence": "Flood",
    "water": "Flood",
    # Fire aliases
    "fire": "Fire",
    "wildfire": "Fire",
    "blaze": "Fire",
    "smoke": "Fire",
    "inferno": "Fire",
    "flame": "Fire",
    "chemical fire": "Fire",
    # Earthquake aliases
    "earthquake": "Earthquake",
    "quake": "Earthquake",
    "tremor": "Earthquake",
    "aftershock": "Earthquake",
    "seismic": "Earthquake",
    "collapse": "Earthquake",
    "rubble": "Earthquake",
    # Cyclone aliases
    "cyclone": "Cyclone",
    "storm": "Cyclone",
    "hurricane": "Cyclone",
    "typhoon": "Cyclone",
    "gale": "Cyclone",
    "tornado": "Cyclone",
    "super cyclone": "Cyclone",
    # Hindi and Marathi Multilingual Voice aliases
    "बाढ़": "Flood",
    "पूर": "Flood",
    "आग": "Fire",
    "भूकंप": "Earthquake",
    "वादळ": "Cyclone",
    "तूफान": "Cyclone",
}

DISASTER_ICONS: dict[str, str] = {
    "Flood": "🌊",
    "Fire": "🔥",
    "Earthquake": "🏚️",
    "Cyclone": "🌀",
}


def normalize_disaster_type(value: Any, default: str = "Flood") -> str:
    """Normalize arbitrary disaster strings to canonical title-cased names."""
    if not isinstance(value, str) or not value.strip():
        return default
    text = value.strip().lower()
    if text in ("auto-detect", "auto", "detect", "all"):
        return default
    for alias, canonical in DISASTER_ALIASES.items():
        if alias in text:
            return canonical
    for canonical in CANONICAL_DISASTERS:
        if canonical.lower() == text:
            return canonical
    return default


def detect_disaster_from_text(text: str) -> str:
    """Classify the most likely disaster category using weighted keyword matching."""
    lower = text.lower()
    
    # Priority counts for distinct signals (supporting English, Hindi, and Marathi terms)
    scores = {
        "Fire": len(re.findall(r"\b(fire|flames?|smoke|burn(?:ing)?|blaze|inferno|combust|hazmat)\b|आग|धुआं|ज्वाला", lower)),
        "Earthquake": len(re.findall(r"\b(earthquake|quake|tremor|aftershock|seismic|rubble|cracked wall|collapsed building|fissure)\b|भूकंप|धक्के|पडझड", lower)),
        "Cyclone": len(re.findall(r"\b(cyclone|hurricane|typhoon|gale|wind gust|fallen tree|uprooted|flying debris|storm surge)\b|वादळ|चक्रीवादळ|तूफान|चक्रीय", lower)),
        "Flood": len(re.findall(r"\b(flood(?:ing)?|submerged?|water level|overflow(?:ing)?|inundat|rising water|waterlogged)\b|बाढ़|पूर|जलजमाव|पाणी", lower)),
    }

    best_disaster, best_score = max(scores.items(), key=lambda item: item[1])
    return best_disaster if best_score > 0 else "Flood"


@dataclass
class HazardExtractionResult:
    road_status: str
    hazard_condition: str
    indicators: list[str] = field(default_factory=list)
    structural_damage: str = "Not reported"


class DisasterStrategy(ABC):
    """Abstract base strategy for disaster-specific indicator extraction and scoring."""

    @property
    @abstractmethod
    def disaster_type(self) -> str:
        """Canonical title-cased disaster name."""
        pass

    @property
    @abstractmethod
    def icon(self) -> str:
        """Emoji icon representing the disaster."""
        pass

    @abstractmethod
    def extract_hazards(self, text: str) -> HazardExtractionResult:
        """Extract road accessibility and hazard-specific conditions from report text."""
        pass

    @abstractmethod
    def score_hazard_impact(self, road_status: str, hazard_condition: str) -> tuple[int, list[str]]:
        """Calculate explainable hazard impact score (max 10 points) and reasons."""
        pass

    @abstractmethod
    def extract_severity(self, text: str, urgency: str, hazard_condition: str) -> tuple[str, list[str]]:
        """Calibrate incident severity (Low, Moderate, High, Critical) with explainable reasons."""
        pass

    @abstractmethod
    def get_resource_needs(self, analysis: Any, crisis_score: int) -> list[tuple[str, str, int]]:
        """Return ranked list of (resource_type, reason, suitability_priority)."""
        pass

    @abstractmethod
    def get_simulation_parameters(self) -> list[dict[str, Any]]:
        """Return configurable What-If parameters and presets for this disaster."""
        pass


class FloodStrategy(DisasterStrategy):
    """Strategy for urban flood and inundation emergencies."""

    @property
    def disaster_type(self) -> str:
        return "Flood"

    @property
    def icon(self) -> str:
        return "🌊"

    def extract_hazards(self, text: str) -> HazardExtractionResult:
        road_blocked = ["road blocked", "blocked road", "bridge blocked", "inaccessible", "vehicles unable to pass", "submerged", "submerged road", "road completely submerged", "road submerged"]
        road_flooded = ["flooded roads", "roads flooded", "roads are flooded", "road flooded", "road is flooded", "submerged roads"]
        home_flooding = ["water entering houses", "water is entering houses", "water entering homes", "water is entering homes", "houses flooded", "homes flooded"]
        rising_water = ["rising water", "water level increasing", "water level rising"]

        indicators: list[str] = []
        if any(p in text for p in road_blocked):
            road_status = "Blocked"
            indicators.append("blocked roads")
        elif any(p in text for p in road_flooded):
            road_status = "Blocked"
            indicators.append("flooded roads")
        elif "access restricted" in text:
            road_status = "Restricted"
            indicators.append("restricted access")
        else:
            road_status = "Not reported"

        if any(p in text for p in home_flooding):
            hazard_condition = "Flooded homes"
            indicators.append("water entering houses")
        elif any(p in text for p in rising_water):
            hazard_condition = "Rising water"
            indicators.append("rising water")
        elif any(term in text for term in ["flood", "flooding", "inundat"]):
            hazard_condition = "Flooded"
            indicators.append("flooding")
        elif "waterlogging" in text:
            hazard_condition = "Waterlogged"
            indicators.append("waterlogging")
        elif any(p in text for p in ["heavy rain", "heavy rainfall", "severe rain", "cloudburst"]):
            hazard_condition = "Heavy rainfall"
            indicators.append("heavy rainfall")
        else:
            hazard_condition = "Not reported"

        return HazardExtractionResult(
            road_status=road_status,
            hazard_condition=hazard_condition,
            indicators=indicators,
            structural_damage="Not reported",
        )

    def score_hazard_impact(self, road_status: str, hazard_condition: str) -> tuple[int, list[str]]:
        if road_status == "Blocked":
            return 9, ["Response access may be blocked by floodwaters"]
        if road_status == "Restricted":
            return 7, ["Response access is restricted by waterlogging"]
        if hazard_condition in ("Flooded homes", "Rising water"):
            return 6, ["Active floodwater impeding ground movement"]
        return 0, []

    def extract_severity(self, text: str, urgency: str, hazard_condition: str) -> tuple[str, list[str]]:
        severe_flooding = ["flash flood", "severe flooding", "homes submerged", "buildings submerged"]
        if any(p in text for p in severe_flooding) or (urgency == "Very High" and hazard_condition == "Flooded"):
            return "Critical", ["critical flood conditions"]
        if hazard_condition in ["Flooded homes", "Rising water", "Flooded"]:
            return "High", ["significant flood conditions"]
        if hazard_condition in ["Waterlogged", "Heavy rainfall"]:
            return "Moderate", ["moderate flood conditions"]
        return "Low", []

    def get_resource_needs(self, analysis: Any, crisis_score: int) -> list[tuple[str, str, int]]:
        needs: list[tuple[str, str, int]] = []
        is_blocked = getattr(analysis, "road_status", "") == "Blocked"
        hazard = getattr(analysis, "hazard_condition", "")
        vulnerable = set(getattr(analysis, "vulnerable_people", []))

        if is_blocked or hazard in {"Flooded", "Flooded homes", "Rising water"}:
            needs.append(("Rescue Boat", "Flooded conditions make water rescue the most suitable response.", 100))
        needs.append(("Rescue Team", "Flood response requires an on-site rescue and assessment team.", 90))

        if vulnerable.intersection({"elderly", "injured", "infants", "pregnant women", "disabled people"}):
            needs.append(("Medical Team", "Vulnerable people may require medical assessment and support.", 85))

        if is_blocked:
            needs.append(("Road Clearance Team", "Blocked access requires flood clearance support.", 80))

        people = getattr(analysis, "people_at_risk", None)
        if people is not None and people >= 20:
            needs.append(("Emergency Supply Vehicle", "High victim count requires extra emergency flood supplies.", 65))

        if hazard == "Flooded homes" and crisis_score <= 75:
            needs.append(("Shelter Support Team", "Flooded homes require temporary community shelter.", 60))

        return needs if crisis_score > 75 else needs[:2]

    def get_simulation_parameters(self) -> list[dict[str, Any]]:
        return [
            {"id": "water_condition", "label": "Water Condition", "options": ["Flooded homes", "Rising water", "Flooded", "Waterlogged", "Heavy rainfall", "Receding"]},
            {"id": "road_status", "label": "Road Status", "options": ["Blocked", "Restricted", "Open", "Not reported"]},
        ]


class FireStrategy(DisasterStrategy):
    """Strategy for urban structure, industrial, and wildfire emergencies."""

    @property
    def disaster_type(self) -> str:
        return "Fire"

    @property
    def icon(self) -> str:
        return "🔥"

    def extract_hazards(self, text: str) -> HazardExtractionResult:
        road_blocked = ["road blocked", "blocked by fire", "dense smoke on road", "inaccessible", "trapped by fire", "cut off", "cut off by flames", "stairs cut off", "exit stairs cut off", "exit cut off"]
        road_restricted = ["thick smoke", "heat radiating", "restricted access", "debris on road"]
        active_blaze = ["active blaze", "flames spreading", "raging fire", "fire spreading fast", "building on fire", "warehouse fire", "chemical fire"]
        heavy_smoke = ["heavy smoke", "dense smoke", "toxic smoke", "suffocating smoke", "black smoke"]

        indicators: list[str] = []
        if any(p in text for p in road_blocked):
            road_status = "Blocked"
            indicators.append("access cut off by fire or smoke")
        elif any(p in text for p in road_restricted):
            road_status = "Restricted"
            indicators.append("access restricted by smoke/heat")
        else:
            road_status = "Not reported"

        if any(p in text for p in active_blaze):
            hazard_condition = "Active blaze"
            indicators.append("rapidly spreading fire")
        elif any(p in text for p in heavy_smoke):
            hazard_condition = "Heavy smoke"
            indicators.append("dense smoke inhalation hazard")
        elif any(w in text for w in ["fire", "flame", "blaze"]):
            hazard_condition = "Contained fire"
            indicators.append("fire reported")
        else:
            hazard_condition = "Smoldering"
            indicators.append("smoke/smoldering debris")

        return HazardExtractionResult(
            road_status=road_status,
            hazard_condition=hazard_condition,
            indicators=indicators,
            structural_damage="Fire damage" if "Active blaze" in hazard_condition else "Not reported",
        )

    def score_hazard_impact(self, road_status: str, hazard_condition: str) -> tuple[int, list[str]]:
        if road_status == "Blocked" or hazard_condition == "Active blaze":
            return 10, ["Active fire or dense smoke cutting off exit routes"]
        if road_status == "Restricted" or hazard_condition == "Heavy smoke":
            return 8, ["Inhalation and radiant heat restricting responder access"]
        return 4, ["Fire containment perimeter in place"]

    def extract_severity(self, text: str, urgency: str, hazard_condition: str) -> tuple[str, list[str]]:
        critical_fire = ["trapped by flames", "explosion", "chemical fire", "roof collapse", "people on roof", "gas leak"]
        if (hazard_condition == "Active blaze" and ("trapped" in text or urgency in ("High", "Very High"))) or any(p in text for p in critical_fire):
            return "Critical", ["critical fire spread threatening human lives"]
        if hazard_condition in ["Active blaze", "Heavy smoke"]:
            return "High", ["significant structural fire with smoke hazards"]
        if hazard_condition == "Contained fire":
            return "Moderate", ["localized fire incident"]
        return "Low", ["minor smoldering incident"]

    def get_resource_needs(self, analysis: Any, crisis_score: int) -> list[tuple[str, str, int]]:
        needs: list[tuple[str, str, int]] = []
        hazard = getattr(analysis, "hazard_condition", "")
        vulnerable = set(getattr(analysis, "vulnerable_people", []))

        needs.append(("Fire Brigade", "Active fire suppression and water tender dispatch required.", 100))

        if "chemical" in hazard.lower() or "toxic" in str(getattr(analysis, "key_risk_indicators", [])):
            needs.append(("HazMat Team", "Hazardous fumes and materials require specialized HazMat mitigation.", 95))

        if vulnerable.intersection({"injured", "elderly", "children", "infants"}):
            needs.append(("Ambulance", "Trauma and burn care required for exposed victims.", 90))

        needs.append(("Rescue Team", "Search and evacuation team needed to clear affected building.", 85))

        people = getattr(analysis, "people_at_risk", None)
        if people is not None and people >= 15:
            needs.append(("Evacuation Transport", "Displaced residents require emergency evacuation transport.", 70))

        return needs if crisis_score > 75 else needs[:2]

    def get_simulation_parameters(self) -> list[dict[str, Any]]:
        return [
            {"id": "hazard_condition", "label": "Fire Condition", "options": ["Active blaze", "Heavy smoke", "Contained fire", "Smoldering"]},
            {"id": "road_status", "label": "Road Status", "options": ["Blocked", "Restricted", "Open", "Not reported"]},
        ]


class EarthquakeStrategy(DisasterStrategy):
    """Strategy for seismic, building collapse, and structural emergencies."""

    @property
    def disaster_type(self) -> str:
        return "Earthquake"

    @property
    def icon(self) -> str:
        return "🏚️"

    def extract_hazards(self, text: str) -> HazardExtractionResult:
        road_blocked = ["road blocked", "rubble on road", "fissure", "bridge collapsed", "inaccessible", "cracked road"]
        road_restricted = ["debris", "damaged asphalt", "restricted access", "aftershocks shaking"]
        collapse = ["building collapsed", "structure collapsed", "trapped under rubble", "slab collapsed", "roof fell", "pancake collapse"]
        severe_cracks = ["severe cracks", "walls tilted", "structural damage", "foundation damaged", "gas line leak"]

        indicators: list[str] = []
        if any(p in text for p in road_blocked):
            road_status = "Blocked"
            indicators.append("road blocked by rubble/fissures")
        elif any(p in text for p in road_restricted):
            road_status = "Restricted"
            indicators.append("debris impeding heavy vehicles")
        else:
            road_status = "Not reported"

        if any(p in text for p in collapse):
            hazard_condition = "Building collapse"
            structural_damage = "Collapsed"
            indicators.append("structural collapse with trapped victims")
        elif any(p in text for p in severe_cracks):
            hazard_condition = "Severe structural damage"
            structural_damage = "Severe"
            indicators.append("severe structural compromise")
        elif any(w in text for w in ["tremor", "aftershock", "quake"]):
            hazard_condition = "Aftershock threat"
            structural_damage = "Moderate"
            indicators.append("ongoing seismic aftershocks")
        else:
            hazard_condition = "Minor shaking"
            structural_damage = "Low"
            indicators.append("seismic tremor felt")

        return HazardExtractionResult(
            road_status=road_status,
            hazard_condition=hazard_condition,
            indicators=indicators,
            structural_damage=structural_damage,
        )

    def score_hazard_impact(self, road_status: str, hazard_condition: str) -> tuple[int, list[str]]:
        if hazard_condition == "Building collapse" or road_status == "Blocked":
            return 10, ["Heavy rubble and collapsed structures obstructing search access"]
        if hazard_condition == "Severe structural damage" or road_status == "Restricted":
            return 8, ["Compromised buildings present secondary collapse hazard"]
        if hazard_condition == "Aftershock threat":
            return 6, ["Ongoing aftershocks present operational danger"]
        return 3, ["Minor structural debris reported"]

    def extract_severity(self, text: str, urgency: str, hazard_condition: str) -> tuple[str, list[str]]:
        critical_quake = ["trapped under rubble", "trapped under concrete", "trapped under slabs", "pancake collapse", "multiple casualties", "gas explosion", "unstable slab", "collapsed into rubble"]
        if any(p in text for p in critical_quake) or (urgency in ("High", "Very High") and hazard_condition == "Building collapse"):
            return "Critical", ["catastrophic structural collapse with trapped survivors"]
        if hazard_condition in ["Building collapse", "Severe structural damage"]:
            return "High", ["severe structural damage requiring technical rescue"]
        if hazard_condition == "Aftershock threat":
            return "Moderate", ["aftershocks endangering unstable structures"]
        return "Low", ["minor seismic tremor with no major collapse"]

    def get_resource_needs(self, analysis: Any, crisis_score: int) -> list[tuple[str, str, int]]:
        needs: list[tuple[str, str, int]] = []
        hazard = getattr(analysis, "hazard_condition", "")
        vulnerable = set(getattr(analysis, "vulnerable_people", []))

        needs.append(("USAR Team", "Urban Search & Rescue (USAR) specialized in collapsed structures.", 100))
        needs.append(("Canine Unit", "K-9 search units to detect trapped victims buried in rubble.", 95))
        needs.append(("Ambulance", "Trauma medical teams for crush syndrome and stabilization.", 90))

        if hazard in ("Building collapse", "Severe structural damage"):
            needs.append(("Structural Assessment Team", "Civil engineers to assess secondary collapse danger.", 80))

        needs.append(("Road Clearance Team", "Heavy excavators to clear collapsed building debris.", 75))

        return needs if crisis_score > 75 else needs[:2]

    def get_simulation_parameters(self) -> list[dict[str, Any]]:
        return [
            {"id": "hazard_condition", "label": "Structural Condition", "options": ["Building collapse", "Severe structural damage", "Aftershock threat", "Minor shaking"]},
            {"id": "road_status", "label": "Road Status", "options": ["Blocked", "Restricted", "Open", "Not reported"]},
        ]


class CycloneStrategy(DisasterStrategy):
    """Strategy for severe tropical cyclones, gale storms, and storm surge."""

    @property
    def disaster_type(self) -> str:
        return "Cyclone"

    @property
    def icon(self) -> str:
        return "🌀"

    def extract_hazards(self, text: str) -> HazardExtractionResult:
        road_blocked = ["road blocked", "fallen trees", "uprooted trees", "power lines down", "inaccessible", "blocked by debris", "blocking main road", "blocking road", "downed power lines", "downed high-tension"]
        road_restricted = ["debris everywhere", "metal sheets flying", "strong wind gusts", "partially blocked"]
        storm_surge = ["storm surge", "coastal flood", "sea water entering", "high tidal waves"]
        severe_gale = ["extreme wind", "roofs blown off", "tin roofs flying", "trees falling", "heavy downpour", "cyclonic winds"]

        indicators: list[str] = []
        if any(p in text for p in road_blocked):
            road_status = "Blocked"
            indicators.append("roads blocked by fallen trees/poles")
        elif any(p in text for p in road_restricted):
            road_status = "Restricted"
            indicators.append("flying debris restricting movement")
        else:
            road_status = "Not reported"

        if any(p in text for p in storm_surge):
            hazard_condition = "Storm surge"
            indicators.append("coastal storm surge and inundation")
        elif any(p in text for p in severe_gale):
            hazard_condition = "Extreme gale winds"
            indicators.append("extreme gale winds and flying debris")
        elif any(w in text for w in ["cyclone", "hurricane", "storm"]):
            hazard_condition = "High winds"
            indicators.append("cyclonic wind and rain")
        else:
            hazard_condition = "Squall"
            indicators.append("strong squalls")

        return HazardExtractionResult(
            road_status=road_status,
            hazard_condition=hazard_condition,
            indicators=indicators,
            structural_damage="Roof damage" if "blown off" in text else "Not reported",
        )

    def score_hazard_impact(self, road_status: str, hazard_condition: str) -> tuple[int, list[str]]:
        if road_status == "Blocked":
            return 9, ["Uprooted trees and live power lines blocking emergency transit"]
        if hazard_condition == "Storm surge":
            return 9, ["Storm surge inundating evacuation routes"]
        if road_status == "Restricted" or hazard_condition == "Extreme gale winds":
            return 7, ["Flying projectile debris and wind gusts threatening personnel"]
        return 4, ["Storm squalls with manageable route clearance"]

    def extract_severity(self, text: str, urgency: str, hazard_condition: str) -> tuple[str, list[str]]:
        critical_cyclone = ["storm surge", "roofs blown off", "electrocution risk", "homes demolished", "massive tree falls"]
        if any(p in text for p in critical_cyclone) or (urgency == "Very High" and hazard_condition == "Extreme gale winds"):
            return "Critical", ["severe destructive cyclone with lethal debris hazards"]
        if hazard_condition in ["Storm surge", "Extreme gale winds"]:
            return "High", ["destructive cyclonic winds and tree uprooting"]
        if hazard_condition == "High winds":
            return "Moderate", ["tropical storm conditions with localized damage"]
        return "Low", ["moderate squall conditions"]

    def get_resource_needs(self, analysis: Any, crisis_score: int) -> list[tuple[str, str, int]]:
        needs: list[tuple[str, str, int]] = []
        is_blocked = getattr(analysis, "road_status", "") == "Blocked"
        hazard = getattr(analysis, "hazard_condition", "")
        vulnerable = set(getattr(analysis, "vulnerable_people", []))

        needs.append(("Tree Clearance Crew", "Tree cutting chainsaws and cranes to clear blocked arterial roads.", 100))

        if is_blocked or "power" in str(getattr(analysis, "key_risk_indicators", [])):
            needs.append(("Emergency Power Unit", "Generator trucks and line crews to isolate severed electrical lines.", 90))

        needs.append(("Evacuation Transport", "High-capacity buses to evacuate families from vulnerable tin-roof dwellings.", 85))

        if vulnerable.intersection({"injured", "elderly", "infants"}):
            needs.append(("Ambulance", "Emergency medical transport for storm trauma and cut injuries.", 80))

        if hazard == "Storm surge":
            needs.append(("Rescue Boat", "Shallow-draft boats for coastal surge water rescue.", 85))

        needs.append(("Shelter Support Team", "Distribution of tarpaulins and dry rations at relief shelters.", 70))

        return needs if crisis_score > 75 else needs[:2]

    def get_simulation_parameters(self) -> list[dict[str, Any]]:
        return [
            {"id": "hazard_condition", "label": "Cyclone Condition", "options": ["Storm surge", "Extreme gale winds", "High winds", "Squall"]},
            {"id": "road_status", "label": "Road Status", "options": ["Blocked", "Restricted", "Open", "Not reported"]},
        ]


# Strategy registry
_STRATEGIES: dict[str, DisasterStrategy] = {
    "Flood": FloodStrategy(),
    "Fire": FireStrategy(),
    "Earthquake": EarthquakeStrategy(),
    "Cyclone": CycloneStrategy(),
}


def get_disaster_strategy(disaster_type: str) -> DisasterStrategy:
    """Retrieve strategy implementation for the given disaster type, defaulting to Flood."""
    canonical = normalize_disaster_type(disaster_type)
    return _STRATEGIES.get(canonical, _STRATEGIES["Flood"])


def list_supported_disasters() -> list[dict[str, str]]:
    """Return catalog of supported disasters with icons."""
    return [
        {"type": canonical, "icon": DISASTER_ICONS.get(canonical, "⚠️")}
        for canonical in CANONICAL_DISASTERS
    ]
