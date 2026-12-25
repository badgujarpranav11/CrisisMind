"""Critical-incident alert creation and optional server-side Firestore storage."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
from typing import Any
from uuid import uuid4

try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv(*_args: Any, **_kwargs: Any) -> bool:
        return False

try:
    import firebase_admin
    from firebase_admin import credentials, firestore
except ImportError:
    firebase_admin = None
    credentials = None
    firestore = None


load_dotenv(Path(__file__).resolve().parents[1] / ".env")

ALERT_LEVELS = {
    "LOW": {"icon": "●", "color": "#269d69", "priority": 4},
    "MODERATE": {"icon": "▲", "color": "#d8ad1f", "priority": 3},
    "HIGH": {"icon": "⚠", "color": "#e77f24", "priority": 2},
    "CRITICAL": {"icon": "✦", "color": "#d74754", "priority": 1},
}


def _alert_level(crisis_score: int, risk_level: str | None) -> str:
    normalized_risk = str(risk_level or "").upper()
    if normalized_risk in ALERT_LEVELS:
        return normalized_risk
    if crisis_score >= 76:
        return "CRITICAL"
    if crisis_score >= 51:
        return "HIGH"
    if crisis_score >= 26:
        return "MODERATE"
    return "LOW"


def _firestore_client():
    """Return an Admin Firestore client only when server credentials are configured."""
    if firebase_admin is None or credentials is None or firestore is None:
        return None
    try:
        try:
            app = firebase_admin.get_app()
        except ValueError:
            service_account_file = os.getenv("FIREBASE_SERVICE_ACCOUNT_FILE")
            service_account_json = os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON")
            if service_account_file:
                app = firebase_admin.initialize_app(credentials.Certificate(service_account_file))
            elif service_account_json:
                app = firebase_admin.initialize_app(credentials.Certificate(json.loads(service_account_json)))
            else:
                return None
        return firestore.client(app)
    except Exception:
        return None


def store_alert_in_firestore(alert: dict[str, Any]) -> bool:
    """Persist an alert server-side when Firebase Admin is available; never raise to callers."""
    try:
        client = _firestore_client()
        alert_id = str(alert.get("alert_id", "")).strip()
        if client is None or not alert_id:
            return False
        client.collection("alerts").document(alert_id).set({**alert, "firestore_stored": True}, merge=True)
        return True
    except Exception:
        return False


def create_alert(
    crisis_score: int,
    risk_level: str | None,
    location: str,
    disaster_type: str,
    recommendation: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Create a structured alert with a unique ID and UTC timestamp."""
    severity = _alert_level(crisis_score, risk_level)
    level = ALERT_LEVELS[severity]
    recommended_resource = (recommendation or {}).get("recommended_resource")
    message = f"{severity.title()} {disaster_type or 'emergency'} incident reported at {location or 'an unspecified location'}."
    if recommended_resource:
        message = f"{message} Dispatch recommendation: {recommended_resource}."
    return {
        "alert_id": f"ALT-{uuid4().hex[:12].upper()}",
        "severity": severity,
        "icon": level["icon"],
        "color": level["color"],
        "priority": level["priority"],
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "crisis_score": crisis_score,
        "location": location,
        "disaster_type": disaster_type,
        "message": message,
        "recommendation": recommendation or None,
        "read": False,
        "firestore_stored": False,
    }


def trigger_emergency_alert(
    crisis_score: int,
    risk_level: str | None,
    location: str,
    disaster_type: str,
    recommendation: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Trigger emergency mode only at the mandated critical score threshold."""
    if crisis_score < 80:
        return None
    alert = create_alert(crisis_score, risk_level, location, disaster_type, recommendation)
    alert["firestore_stored"] = store_alert_in_firestore(alert)
    return alert
