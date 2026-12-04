"""Initialize and seed an isolated Avishkar demonstration SQLite database.

Safety guarantees:
- Refuses to target the primary operational database (backend/crisismind.db) or
  preserved verification snapshots.
- Generates unique random credentials at runtime unless overridden by explicit
  environment variables, and never hardcodes secrets in repository source.
- Creates only 'responder' and 'volunteer' accounts (no admin/commander roles).
"""

from __future__ import annotations

import argparse
import os
import secrets
import sys
from datetime import datetime, timezone
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DEMO_DB = BACKEND_DIR / "crisismind_avishkar_demo.db"
PROTECTED_DB_NAMES = {
    "crisismind.db",
    "crisismind_demo_verify_7c1.db",
}


def _validate_target_db(db_path: Path) -> Path:
    resolved = db_path.resolve()
    if resolved.name.lower() in PROTECTED_DB_NAMES or resolved == (BACKEND_DIR / "crisismind.db").resolve():
        raise SystemExit(
            f"REFUSED: '{resolved}' is a protected database. Specify an isolated path via --db."
        )
    return resolved


def _upsert_demo_user(username: str, password: str, role: str, full_name: str) -> None:
    """Create or update a non-admin demo user with freshly salted PBKDF2 credentials."""
    if role.lower() in ("admin", "commander"):
        raise ValueError("Demo setup script does not permit admin or commander accounts.")

    from database import get_db_connection
    from security import hash_password

    pwd_hash, salt = hash_password(password)
    now_iso = datetime.now(timezone.utc).isoformat()
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM users WHERE username = ?", (username,))
        existing = cursor.fetchone()
        if existing:
            cursor.execute(
                """
                UPDATE users
                SET password_hash = ?, salt = ?, role = ?, full_name = ?
                WHERE username = ?
                """,
                (pwd_hash, salt, role, full_name, username),
            )
        else:
            cursor.execute(
                """
                INSERT INTO users (username, password_hash, salt, role, full_name, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (username, pwd_hash, salt, role, full_name, now_iso),
            )
        conn.commit()


def _seed_demo_records() -> dict[str, int]:
    """Populate realistic clearly labeled synthetic demonstration records if DB is empty."""
    from database import (
        attach_incident_to_cluster,
        create_cluster,
        create_volunteer,
        get_all_incidents,
        list_digital_twin_scenarios,
        save_digital_twin_scenario,
        save_incident,
    )
    from services.digital_twin_service import evaluate_digital_twin_simulation

    existing_incidents = get_all_incidents()
    incidents_created = 0
    clusters_created = 0
    volunteers_created = 0
    scenarios_created = 0

    if len(existing_incidents) == 0:
        demo_incidents = [
            {
                "location": "Mutha Riverfront Sector 1, Pune",
                "latitude": 18.5158,
                "longitude": 73.8419,
                "coordinates_available": True,
                "description": "[SYNTHETIC DEMO] Severe basement and ground-floor flooding near riverside bund; 14 residents stranded on first floor requiring swift-water boat evacuation.",
                "disaster": "Flood",
                "crisis_score": 92,
                "severity": "Critical",
                "status": "responding",
                "is_sos": True,
                "report_type": "sos",
                "factors": {"victim_risk": 38, "infrastructure_exposure": 26, "hazard_intensity": 28},
                "explanation": [
                    "Stranded civilians reported inside flooded residential block",
                    "Immediate proximity to overflowing Mutha riverfront gauge",
                    "Multiple access bottlenecks slowing ambulance approach",
                ],
                "recommendation": "Dispatch 2 NDRF inflatable rescue boats and 1 ALS ambulance immediately.",
                "recommended_resources": ["Rescue Boat Unit", "ALS Ambulance", "Life Jacket Cache"],
                "resource_summary": "Priority swift-water boat extraction + medical triage",
                "tracking_token": "CM-AVK-FL01",
            },
            {
                "location": "Bund Garden Low Bridge Confluence, Pune",
                "latitude": 18.5402,
                "longitude": 73.8841,
                "coordinates_available": True,
                "description": "[SYNTHETIC DEMO] Flash runoff overflowing storm drains across approach road; commuter bus stalled in knee-deep water.",
                "disaster": "Flood",
                "crisis_score": 84,
                "severity": "High",
                "status": "reported",
                "is_sos": False,
                "factors": {"victim_risk": 30, "infrastructure_exposure": 29, "hazard_intensity": 25},
                "explanation": [
                    "Active public transit vehicle immobilized in rising water",
                    "Bridge arterial disruption threatens downstream response routing",
                ],
                "recommendation": "Deploy mobile flood pump unit and traffic diversion patrol.",
                "recommended_resources": ["Mobile Flood Pump", "Traffic Barrier Unit"],
                "resource_summary": "Roadway dewatering + passenger extraction",
                "tracking_token": "CM-AVK-FL02",
            },
            {
                "location": "Kasba Old Core Lane 4, Pune",
                "latitude": 18.5236,
                "longitude": 73.8567,
                "coordinates_available": True,
                "description": "[SYNTHETIC DEMO] Transformer short-circuit ignited warehouse timber annex; dense smoke affecting adjacent tenement.",
                "disaster": "Fire",
                "crisis_score": 88,
                "severity": "Critical",
                "status": "responding",
                "is_sos": True,
                "report_type": "sos",
                "factors": {"victim_risk": 34, "infrastructure_exposure": 28, "hazard_intensity": 26},
                "explanation": [
                    "Active structural fire in congested timber/residential zone",
                    "Electrical transformer hazard requires power isolation before suppression",
                ],
                "recommendation": "Deploy 2 Hazmat fire tenders and coordinate MSEDCL feeder shutdown.",
                "recommended_resources": ["Fire Tender", "Hazmat Breathing Apparatus", "Ambulance"],
                "resource_summary": "Dual fire tender suppression + smoke evacuation",
                "tracking_token": "CM-AVK-FR01",
            },
            {
                "location": "Kasba Timber Depot South Gate, Pune",
                "latitude": 18.5241,
                "longitude": 73.8573,
                "coordinates_available": True,
                "description": "[SYNTHETIC DEMO] Secondary smoke plume and heat embers drifting toward neighbouring medical dispensary roof.",
                "disaster": "Fire",
                "crisis_score": 76,
                "severity": "High",
                "status": "verified",
                "is_sos": False,
                "factors": {"victim_risk": 26, "infrastructure_exposure": 27, "hazard_intensity": 23},
                "explanation": [
                    "Ember propagation close to primary event coordinates",
                    "Nearby medical dispensary roof exposure",
                ],
                "recommendation": "Assign perimeter cooling hose line and verify dispensary evacuation.",
                "recommended_resources": ["Fire Tender", "Thermal Camera Team"],
                "resource_summary": "Exposure protection and ember containment",
                "tracking_token": "CM-AVK-FR02",
            },
            {
                "location": "Hinjewadi Tech Basin Substation, Pune",
                "latitude": 18.5913,
                "longitude": 73.7389,
                "coordinates_available": True,
                "description": "[SYNTHETIC DEMO] Culvert blockage causing localized waterlogging around IT campus backup generator yard.",
                "disaster": "Flood",
                "crisis_score": 68,
                "severity": "Moderate",
                "status": "reported",
                "is_sos": False,
                "factors": {"victim_risk": 18, "infrastructure_exposure": 28, "hazard_intensity": 22},
                "explanation": [
                    "Critical power substation yard facing drainage backflow",
                    "Medium occupant exposure during shift handover",
                ],
                "recommendation": "Dispatch de-watering pump and civil drainage clearing team.",
                "recommended_resources": ["Mobile Flood Pump", "Civil Engineering Crew"],
                "resource_summary": "Substation dewatering protection",
                "tracking_token": "CM-AVK-FL03",
            },
            {
                "location": "Katraj Foothill Slope B, Pune",
                "latitude": 18.4486,
                "longitude": 73.8588,
                "coordinates_available": True,
                "description": "[SYNTHETIC DEMO] Minor seismic tremor cracking Retaining Wall 3 near hill-cut apartment row; residents gathering outdoors.",
                "disaster": "Earthquake",
                "crisis_score": 74,
                "severity": "High",
                "status": "verified",
                "is_sos": False,
                "factors": {"victim_risk": 27, "infrastructure_exposure": 25, "hazard_intensity": 22},
                "explanation": [
                    "Structural cracks reported along hillside retaining wall",
                    "Precautionary evacuation inspection required before re-entry",
                ],
                "recommendation": "Dispatch structural assessment team and temporary shelter coordinator.",
                "recommended_resources": ["USAR Structural Team", "Emergency Tent Kit"],
                "resource_summary": "Structural stability triage + perimeter cordon",
                "tracking_token": "CM-AVK-EQ01",
            },
            {
                "location": "Hadapsar Industrial East Sector 6",
                "latitude": 18.5089,
                "longitude": 73.9259,
                "coordinates_available": True,
                "description": "[SYNTHETIC DEMO] High-velocity squall gusts tore roofing sheet across loading bay; 2 workers sustained minor injuries.",
                "disaster": "Cyclone",
                "crisis_score": 64,
                "severity": "Moderate",
                "status": "responding",
                "is_sos": False,
                "factors": {"victim_risk": 22, "infrastructure_exposure": 21, "hazard_intensity": 21},
                "explanation": [
                    "Localized wind damage causing debris blockage",
                    "2 injured workers require first-aid transport",
                ],
                "recommendation": "Dispatch BLS ambulance and debris clearance chainsaw unit.",
                "recommended_resources": ["BLS Ambulance", "Debris Clearance Team"],
                "resource_summary": "Injury transport + debris clearance",
                "tracking_token": "CM-AVK-CY01",
            },
            {
                "location": "Mutha Canal Junction Lock 2",
                "latitude": 18.5094,
                "longitude": 73.8521,
                "coordinates_available": True,
                "description": "[SYNTHETIC DEMO] Fallen banyan branch partially obstructing canal sluice gate; water level rising 15 cm/hr.",
                "disaster": "Flood",
                "crisis_score": 71,
                "severity": "High",
                "status": "resolved",
                "is_sos": False,
                "factors": {"victim_risk": 20, "infrastructure_exposure": 27, "hazard_intensity": 24},
                "explanation": [
                    "Sluice obstruction elevates upstream flood risk if left uncleared",
                ],
                "recommendation": "Tree crane and sluice gate inspection cleared obstruction.",
                "recommended_resources": ["Utility Crane"],
                "resource_summary": "Resolved sluice obstruction",
                "tracking_token": "CM-AVK-FL04",
            },
        ]

        saved_records = [save_incident(item) for item in demo_incidents]
        incidents_created = len(saved_records)

        # Link related riverside flood and Kasba fire pairs into clusters
        flood_cluster = create_cluster(
            title="Mutha-Bund Corridor Flood Surge (Synthetic Demo)",
            disaster="Flood",
            primary_latitude=saved_records[0]["latitude"],
            primary_longitude=saved_records[0]["longitude"],
            severity="Critical",
            crisis_score=92,
            confirmed_by="setup_avishkar_demo",
        )
        if flood_cluster and flood_cluster.get("id"):
            attach_incident_to_cluster(
                incident_id=saved_records[0]["id"],
                cluster_id=flood_cluster["id"],
                match_confidence=94.0,
                cluster_status="confirmed",
                reviewer="setup_avishkar_demo",
                notes="Primary SOS riverside flood report",
            )
            attach_incident_to_cluster(
                incident_id=saved_records[1]["id"],
                cluster_id=flood_cluster["id"],
                match_confidence=86.5,
                cluster_status="suggested",
                reviewer="setup_avishkar_demo",
                notes="Corridor runoff report along downstream link",
            )
            clusters_created += 1

        fire_cluster = create_cluster(
            title="Kasba Core Electrical Fire & Smoke Plume (Synthetic Demo)",
            disaster="Fire",
            primary_latitude=saved_records[2]["latitude"],
            primary_longitude=saved_records[2]["longitude"],
            severity="Critical",
            crisis_score=88,
            confirmed_by="setup_avishkar_demo",
        )
        if fire_cluster and fire_cluster.get("id"):
            attach_incident_to_cluster(
                incident_id=saved_records[2]["id"],
                cluster_id=fire_cluster["id"],
                match_confidence=96.0,
                cluster_status="confirmed",
                reviewer="setup_avishkar_demo",
                notes="Transformer warehouse fire origin",
            )
            attach_incident_to_cluster(
                incident_id=saved_records[3]["id"],
                cluster_id=fire_cluster["id"],
                match_confidence=91.0,
                cluster_status="confirmed",
                reviewer="setup_avishkar_demo",
                notes="Adjacent ember exposure report (<100m)",
            )
            clusters_created += 1

        # Seed synthetic volunteers (privacy-fuzzed coordinates)
        demo_volunteers = [
            {
                "display_name": "Aarav Kulkarni (Demo Volunteer)",
                "email": "volunteer@crisismind.org",
                "phone": "+91-90000-11101",
                "service_area": "Riverfront & Old City Core, Pune",
                "latitude": 18.52,
                "longitude": 73.85,
                "skills": ["swift_water_rescue", "first_aid", "boat_ops"],
                "certifications": "NDRF Community First Responder Level 1 (Demo)",
                "status": "verified",
                "availability": "available",
            },
            {
                "display_name": "Meera Deshmukh (Demo Volunteer)",
                "email": "meera.demo@crisismind.org",
                "phone": "+91-90000-11102",
                "service_area": "Tech Park & Canal Junction",
                "latitude": 18.55,
                "longitude": 73.80,
                "skills": ["medical_triage", "multilingual_comms"],
                "certifications": "Red Cross Triage Trainee (Demo)",
                "status": "verified",
                "availability": "available",
            },
            {
                "display_name": "Rohan Joshi (Demo Volunteer)",
                "email": "rohan.demo@crisismind.org",
                "phone": "+91-90000-11103",
                "service_area": "Foothill & Industrial East",
                "latitude": 18.49,
                "longitude": 73.90,
                "skills": ["debris_clearance", "logistics"],
                "certifications": "Civil Defense Auxiliary (Demo)",
                "status": "pending",
                "availability": "busy",
            },
        ]
        for v in demo_volunteers:
            create_volunteer(**v)
            volunteers_created += 1

    existing_scenarios = list_digital_twin_scenarios(limit=10)
    if len(existing_scenarios) == 0:
        presets = [
            {
                "name": "Moderate Monsoon Surge (Baseline)",
                "description": "Balanced monsoon rainfall benchmark for Avishkar demonstration comparison.",
                "rainfall": 55.0,
                "water_level": 2.2,
                "drainage": 72.0,
                "iterations": 1,
            },
            {
                "name": "Severe Basin Cloudburst (Stress Test)",
                "description": "High-intensity cloudburst stressing low-lying riverfront zones and road links.",
                "rainfall": 120.0,
                "water_level": 4.4,
                "drainage": 52.0,
                "iterations": 3,
            },
            {
                "name": "Upgraded Drainage Resilience Case",
                "description": "Cloudburst mitigation check assuming 90% storm-drainage clearance efficiency.",
                "rainfall": 120.0,
                "water_level": 3.5,
                "drainage": 90.0,
                "iterations": 2,
            },
        ]
        for p in presets:
            sim = evaluate_digital_twin_simulation(
                rainfall_mmh=p["rainfall"],
                water_level_m=p["water_level"],
                drainage_efficiency_pct=p["drainage"],
                diffusion_iterations=p["iterations"],
            )
            save_digital_twin_scenario(
                name=p["name"],
                description=p["description"],
                rainfall_mm_per_hour=p["rainfall"],
                water_level_meters=p["water_level"],
                drainage_efficiency_pct=p["drainage"],
                diffusion_iterations=p["iterations"],
                results_summary=sim.get("summary", {}),
            )
            scenarios_created += 1

    return {
        "incidents_created": incidents_created,
        "clusters_created": clusters_created,
        "volunteers_created": volunteers_created,
        "scenarios_created": scenarios_created,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Initialize CrisisMind 3.0 isolated Avishkar demo database.")
    parser.add_argument("--db", type=Path, default=DEFAULT_DEMO_DB, help="Target isolated SQLite path.")
    parser.add_argument("--reset", action="store_true", help="Delete and rebuild existing target demo DB.")
    parser.add_argument("--rotate", action="store_true", help="Rotate demo responder and volunteer passwords.")
    parser.add_argument("--write-cred-file", type=Path, default=None, help="Optional scratch file path to write local test credentials JSON (chmod/private use only).")
    parser.add_argument("--print-password", action="store_true", help="Print generated local credentials to stdout once.")
    args = parser.parse_args()

    target_db = _validate_target_db(args.db)
    target_db.parent.mkdir(parents=True, exist_ok=True)

    if args.reset and target_db.exists():
        target_db.unlink()

    responder_pw = os.getenv("AVISHKAR_RESPONDER_PASSWORD") or secrets.token_urlsafe(14)
    volunteer_pw = os.getenv("AVISHKAR_VOLUNTEER_PASSWORD") or secrets.token_urlsafe(14)

    os.environ["CRISIS_DB_PATH"] = str(target_db)
    os.environ["ADMIN_USERNAME"] = "responder@crisismind.org"
    os.environ["ADMIN_PASSWORD"] = responder_pw
    os.environ["VOLUNTEER_USERNAME"] = "volunteer@crisismind.org"
    os.environ["VOLUNTEER_PASSWORD"] = volunteer_pw

    if str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))

    import database
    database.DB_FILE_PATH = str(target_db)
    database.init_db()

    if args.rotate or target_db.exists():
        _upsert_demo_user("responder@crisismind.org", responder_pw, "responder", "NDRF Duty Officer (Avishkar Demo)")
        _upsert_demo_user("volunteer@crisismind.org", volunteer_pw, "volunteer", "Registered Field Volunteer (Avishkar Demo)")

    counts = _seed_demo_records()

    if args.write_cred_file:
        import json
        args.write_cred_file.parent.mkdir(parents=True, exist_ok=True)
        args.write_cred_file.write_text(
            json.dumps({
                "db_path": str(target_db),
                "responder": {"username": "responder@crisismind.org", "password": responder_pw, "role": "responder"},
                "volunteer": {"username": "volunteer@crisismind.org", "password": volunteer_pw, "role": "volunteer"},
            }, indent=2),
            encoding="utf-8",
        )

    print(f"Initialized isolated demo DB: {target_db}")
    print(f"Seeded counts: {counts}")
    if args.print_password:
        print(f"responder@crisismind.org -> {responder_pw}")
        print(f"volunteer@crisismind.org -> {volunteer_pw}")
    else:
        print("Credentials configured cleanly without printing secrets to console (pass --print-password if running locally).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
