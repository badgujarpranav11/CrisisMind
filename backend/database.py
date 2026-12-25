"""SQLite database service for persistent incidents, simulated resources, and users."""

from datetime import datetime, timezone
import logging
import json
import os
import re
import secrets
import sqlite3
import time
from typing import Any

from services.resource_recommender import SIMULATED_RESOURCES

logger = logging.getLogger("crisismind.database")

DB_FILE_PATH = os.getenv("CRISIS_DB_PATH", os.path.join(os.path.dirname(__file__), "crisismind.db"))

DEMO_COORDINATE_OFFSETS = [
    (0.009, -0.011),
    (-0.008, 0.014),
    (0.014, 0.009),
    (-0.013, -0.006),
    (0.004, 0.018),
    (-0.016, 0.004),
]


def get_db_connection() -> sqlite3.Connection:
    """Return a database connection with dictionary row formatting enabled."""
    conn = sqlite3.connect(DB_FILE_PATH, timeout=5.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA busy_timeout = 5000;")
    return conn


def init_db() -> None:
    """Initialize database tables, seed simulated emergency resources, and seed default responders."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("PRAGMA journal_mode = WAL;")
        cursor.execute("PRAGMA synchronous = NORMAL;")
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS incidents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                location TEXT NOT NULL,
                latitude REAL NOT NULL,
                longitude REAL NOT NULL,
                description TEXT NOT NULL,
                disaster TEXT NOT NULL,
                crisis_score INTEGER NOT NULL,
                severity TEXT NOT NULL,
                factors TEXT NOT NULL,
                explanation TEXT NOT NULL,
                recommendation TEXT NOT NULL,
                analysis TEXT NOT NULL,
                recommended_resources TEXT NOT NULL,
                resource_summary TEXT NOT NULL,
                image_analysis TEXT NOT NULL,
                visual_adjustment INTEGER NOT NULL,
                ai_analysis TEXT NOT NULL DEFAULT '{}',
                coordinates_available INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'reported',
                tracking_token TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            )
        """)

        incident_columns = {column[1] for column in cursor.execute("PRAGMA table_info(incidents)")}
        if "coordinates_available" not in incident_columns:
            cursor.execute("ALTER TABLE incidents ADD COLUMN coordinates_available INTEGER NOT NULL DEFAULT 0")
        if "ai_analysis" not in incident_columns:
            cursor.execute("ALTER TABLE incidents ADD COLUMN ai_analysis TEXT NOT NULL DEFAULT '{}'")
        if "status" not in incident_columns:
            cursor.execute("ALTER TABLE incidents ADD COLUMN status TEXT NOT NULL DEFAULT 'reported'")
        if "tracking_token" not in incident_columns:
            cursor.execute("ALTER TABLE incidents ADD COLUMN tracking_token TEXT NOT NULL DEFAULT ''")
        if "cluster_id" not in incident_columns:
            cursor.execute("ALTER TABLE incidents ADD COLUMN cluster_id INTEGER DEFAULT NULL")
        if "cluster_status" not in incident_columns:
            cursor.execute("ALTER TABLE incidents ADD COLUMN cluster_status TEXT NOT NULL DEFAULT 'unassigned'")
        if "cluster_match_confidence" not in incident_columns:
            cursor.execute("ALTER TABLE incidents ADD COLUMN cluster_match_confidence REAL NOT NULL DEFAULT 0.0")
        if "idempotency_key" not in incident_columns:
            cursor.execute("ALTER TABLE incidents ADD COLUMN idempotency_key TEXT DEFAULT NULL")
        if "is_sos" not in incident_columns:
            cursor.execute("ALTER TABLE incidents ADD COLUMN is_sos INTEGER NOT NULL DEFAULT 0")
        if "report_type" not in incident_columns:
            cursor.execute("ALTER TABLE incidents ADD COLUMN report_type TEXT NOT NULL DEFAULT 'standard'")
        if "payload_hash" not in incident_columns:
            cursor.execute("ALTER TABLE incidents ADD COLUMN payload_hash TEXT DEFAULT NULL")
        cursor.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_incidents_idempotency ON incidents(idempotency_key) WHERE idempotency_key IS NOT NULL")

        # Incident Clusters table for spatiotemporal grouping
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS clusters (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                cluster_code TEXT UNIQUE NOT NULL,
                title TEXT NOT NULL,
                disaster TEXT NOT NULL,
                primary_latitude REAL,
                primary_longitude REAL,
                status TEXT NOT NULL DEFAULT 'open',
                severity TEXT NOT NULL DEFAULT 'Moderate',
                crisis_score INTEGER NOT NULL DEFAULT 0,
                report_count INTEGER NOT NULL DEFAULT 1,
                confirmed_by TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)

        # Cluster audit and human review history table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS cluster_reviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                cluster_id INTEGER NOT NULL,
                incident_id INTEGER NOT NULL,
                action TEXT NOT NULL,
                reviewer TEXT NOT NULL,
                notes TEXT,
                timestamp TEXT NOT NULL,
                FOREIGN KEY(cluster_id) REFERENCES clusters(id),
                FOREIGN KEY(incident_id) REFERENCES incidents(id)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS resources (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                type TEXT NOT NULL,
                latitude REAL NOT NULL,
                longitude REAL NOT NULL,
                status TEXT NOT NULL,
                capacity INTEGER NOT NULL
            )
        """)

        # Seed simulated resources for all canonical disasters
        for res in SIMULATED_RESOURCES:
            cursor.execute(
                """
                INSERT OR IGNORE INTO resources (id, name, type, latitude, longitude, status, capacity)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    res["id"],
                    res["name"],
                    res["type"],
                    res["latitude"],
                    res["longitude"],
                    res["status"],
                    res["capacity"],
                ),
            )

        # Users table for responder/admin authentication
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'responder',
                full_name TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)

        # Seed default responder account if no users exist
        cursor.execute("SELECT COUNT(*) FROM users")
        user_count = cursor.fetchone()[0]
        if user_count == 0:
            from security import hash_password
            is_production = (
                os.getenv("CRISIS_ENV", "").lower() == "production"
                or os.getenv("ENVIRONMENT", "").lower() == "production"
            )
            allow_demo_creds = os.getenv(
                "ALLOW_DEFAULT_CREDENTIALS",
                "false" if is_production else "true",
            ).lower() in ("true", "1", "yes")

            default_password = os.getenv("ADMIN_PASSWORD")
            if not default_password:
                if is_production or not allow_demo_creds:
                    import logging
                    logging.getLogger("crisismind.security").warning(
                        "Production environment detected: Default demo responder was NOT seeded with known credentials. "
                        "Set ADMIN_PASSWORD environment variable with high entropy to provision initial responder."
                    )
                else:
                    default_password = "Emergency2026!"

            if default_password:
                pwd_hash, salt = hash_password(default_password)
                cursor.execute(
                    """
                    INSERT INTO users (username, password_hash, salt, role, full_name, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        os.getenv("ADMIN_USERNAME", "responder@crisismind.org"),
                        pwd_hash,
                        salt,
                        "responder",
                        "NDRF Duty Officer",
                        datetime.now(timezone.utc).isoformat(),
                    ),
                )

        # Volunteers table for coordination and profiles
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS volunteers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER UNIQUE,
                display_name TEXT NOT NULL,
                email TEXT NOT NULL,
                phone TEXT,
                service_area TEXT NOT NULL,
                latitude REAL,
                longitude REAL,
                status TEXT NOT NULL DEFAULT 'pending',
                availability TEXT NOT NULL DEFAULT 'available',
                availability_updated_at TEXT NOT NULL,
                certifications TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE SET NULL
            )
        """)

        # Volunteer skills junction table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS volunteer_skills (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                volunteer_id INTEGER NOT NULL,
                skill_name TEXT NOT NULL,
                FOREIGN KEY(volunteer_id) REFERENCES volunteers(id) ON DELETE CASCADE
            )
        """)

        # Volunteer approval history audit log table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS volunteer_approval_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                volunteer_id INTEGER NOT NULL,
                action TEXT NOT NULL,
                admin_username TEXT NOT NULL,
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY(volunteer_id) REFERENCES volunteers(id) ON DELETE CASCADE
            )
        """)

        # Simulated task assignments table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS volunteer_assignments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                incident_id INTEGER NOT NULL,
                volunteer_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                disaster_type TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'proposed',
                assigned_by TEXT NOT NULL,
                is_simulation INTEGER NOT NULL DEFAULT 1,
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY(incident_id) REFERENCES incidents(id) ON DELETE CASCADE,
                FOREIGN KEY(volunteer_id) REFERENCES volunteers(id) ON DELETE CASCADE
            )
        """)

        # Assignment state transitions audit log
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS volunteer_assignment_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                assignment_id INTEGER NOT NULL,
                previous_status TEXT NOT NULL,
                new_status TEXT NOT NULL,
                updated_by TEXT NOT NULL,
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY(assignment_id) REFERENCES volunteer_assignments(id) ON DELETE CASCADE
            )
        """)

        # Seed initial demo volunteers if table is empty
        cursor.execute("SELECT COUNT(*) FROM volunteers")
        volunteer_count = cursor.fetchone()[0]
        if volunteer_count == 0:
            from security import hash_password

            # Seed demo volunteer account
            cursor.execute("SELECT id FROM users WHERE username = 'volunteer@crisismind.org'")
            existing_vol_user = cursor.fetchone()
            if existing_vol_user:
                vol_user_id = existing_vol_user[0]
            else:
                vol_pwd_hash, vol_salt = hash_password("Volunteer2026!")
                cursor.execute(
                    """
                    INSERT INTO users (username, password_hash, salt, role, full_name, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        "volunteer@crisismind.org",
                        vol_pwd_hash,
                        vol_salt,
                        "volunteer",
                        "Dr. Ananya Sharma",
                        datetime.now(timezone.utc).isoformat(),
                    ),
                )
                vol_user_id = cursor.lastrowid

            demo_volunteers_seed = [
                (
                    vol_user_id,
                    "Dr. Ananya Sharma",
                    "ananya.sharma@delhi-medics.org",
                    "+91-98112-34011",
                    "Central Delhi",
                    28.61,
                    77.21,
                    "approved",
                    "available",
                    "MBBS, BLS Certified, Disaster Medicine",
                    "Medical triage lead, carries portable emergency trauma kit",
                    ["first_aid", "logistics", "shelter_support"],
                ),
                (
                    None,
                    "Rajesh Kumar",
                    "rajesh.kumar@delhi-floodrescue.org",
                    "+91-98711-55022",
                    "Yamuna Floodplain / North Delhi",
                    28.67,
                    77.23,
                    "approved",
                    "available",
                    "Civil Defence Boat Handler, Swiftwater Rescue Lv 1",
                    "Owns motorized inflatable boat and 10 lifejackets",
                    ["boat_support", "evacuation_support", "logistics"],
                ),
                (
                    None,
                    "Priya Nair",
                    "priya.nair@hamradio-delhi.net",
                    "+91-99100-88033",
                    "South Delhi",
                    28.55,
                    77.20,
                    "approved",
                    "busy",
                    "Amateur Radio License VU2XXX, Drone Recon Pilot",
                    "Mobile UHF/VHF repeater station, aerial mapping drone",
                    ["communications", "technical_support", "logistics"],
                ),
                (
                    None,
                    "Vikram Singh",
                    "vikram.singh@heavyops.in",
                    "+91-98101-77044",
                    "East Delhi / Shahdara",
                    28.63,
                    77.28,
                    "pending",
                    "available",
                    "Heavy Machinery Operator, Chainsaw Safety Cert",
                    "Has 4x4 recovery truck and two heavy chainsaws",
                    ["debris_clearance", "logistics"],
                ),
            ]

            now_iso = datetime.now(timezone.utc).isoformat()
            for vol_data in demo_volunteers_seed:
                cursor.execute(
                    """
                    INSERT INTO volunteers (
                        user_id, display_name, email, phone, service_area, latitude, longitude,
                        status, availability, availability_updated_at, certifications, notes, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        vol_data[0],
                        vol_data[1],
                        vol_data[2],
                        vol_data[3],
                        vol_data[4],
                        vol_data[5],
                        vol_data[6],
                        vol_data[7],
                        vol_data[8],
                        now_iso,
                        vol_data[9],
                        vol_data[10],
                        now_iso,
                        now_iso,
                    ),
                )
                new_vol_id = cursor.lastrowid
                for skill in vol_data[11]:
                    cursor.execute(
                        "INSERT INTO volunteer_skills (volunteer_id, skill_name) VALUES (?, ?)",
                        (new_vol_id, skill),
                    )
                if vol_data[7] == "approved":
                    cursor.execute(
                        """
                        INSERT INTO volunteer_approval_logs (volunteer_id, action, admin_username, notes, created_at)
                        VALUES (?, 'approved', 'system_seed', 'Auto-provisioned verified emergency baseline volunteer', ?)
                        """,
                        (new_vol_id, now_iso),
                    )

        # Digital Twin saved scenarios table (Additive migration for CrisisMind 2.0)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS digital_twin_scenarios (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                description TEXT DEFAULT '',
                rainfall_mm_per_hour REAL NOT NULL,
                water_level_meters REAL NOT NULL,
                drainage_efficiency_pct REAL NOT NULL,
                diffusion_iterations INTEGER NOT NULL,
                results_summary_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL
            )
        """)

        # Phase 5: Human-Reviewed Emergency Coordination Tables
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS incident_reviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                incident_id INTEGER UNIQUE NOT NULL,
                incident_location TEXT NOT NULL,
                disaster TEXT NOT NULL,
                severity TEXT NOT NULL,
                crisis_score INTEGER NOT NULL DEFAULT 0,
                ai_recommendations TEXT NOT NULL DEFAULT '',
                ai_analysis TEXT NOT NULL DEFAULT '{}',
                reviewer_id TEXT DEFAULT NULL,
                reviewer_role TEXT DEFAULT NULL,
                status TEXT NOT NULL DEFAULT 'Pending Review',
                reviewer_comments TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (incident_id) REFERENCES incidents(id) ON DELETE CASCADE
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS review_comments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                review_id INTEGER NOT NULL,
                incident_id INTEGER NOT NULL,
                author TEXT NOT NULL,
                author_role TEXT NOT NULL DEFAULT 'responder',
                comment TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (review_id) REFERENCES incident_reviews(id) ON DELETE CASCADE,
                FOREIGN KEY (incident_id) REFERENCES incidents(id) ON DELETE CASCADE
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS simulated_assignments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                incident_id INTEGER NOT NULL,
                review_id INTEGER NOT NULL,
                resource_id TEXT DEFAULT NULL,
                volunteer_id INTEGER DEFAULT NULL,
                category TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Proposed',
                assigned_by TEXT NOT NULL,
                assigned_by_role TEXT NOT NULL DEFAULT 'responder',
                is_simulation INTEGER NOT NULL DEFAULT 1,
                notes TEXT NOT NULL DEFAULT '',
                assignment_timestamp TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (incident_id) REFERENCES incidents(id) ON DELETE CASCADE,
                FOREIGN KEY (review_id) REFERENCES incident_reviews(id) ON DELETE CASCADE
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS coordination_activity_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                incident_id INTEGER NOT NULL,
                review_id INTEGER DEFAULT NULL,
                assignment_id INTEGER DEFAULT NULL,
                actor TEXT NOT NULL,
                actor_role TEXT NOT NULL DEFAULT 'system',
                action TEXT NOT NULL,
                previous_status TEXT DEFAULT NULL,
                new_status TEXT DEFAULT NULL,
                comment TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY (incident_id) REFERENCES incidents(id) ON DELETE CASCADE
            )
        """)

        cursor.execute("CREATE INDEX IF NOT EXISTS idx_incident_reviews_status ON incident_reviews(status)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_incident_reviews_incident_id ON incident_reviews(incident_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_review_comments_review_id ON review_comments(review_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_simulated_assignments_incident ON simulated_assignments(incident_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_simulated_assignments_status ON simulated_assignments(status)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_simulated_assignments_resource ON simulated_assignments(resource_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_simulated_assignments_volunteer ON simulated_assignments(volunteer_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_coord_activity_incident ON coordination_activity_logs(incident_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_coord_activity_action ON coordination_activity_logs(action)")
        cursor.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_incidents_idempotency_key ON incidents(idempotency_key) WHERE idempotency_key IS NOT NULL")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_incidents_tracking_token ON incidents(tracking_token)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_incidents_status ON incidents(status)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_incidents_created_at ON incidents(created_at)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_incidents_disaster_severity ON incidents(disaster, severity)")

        # Revoked Tokens table for persistent cross-process token invalidation (SEC-05)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS revoked_tokens (
                token_hash TEXT PRIMARY KEY,
                expires_at INTEGER NOT NULL,
                revoked_at TEXT NOT NULL DEFAULT (datetime('now'))
            )
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_revoked_tokens_expires_at ON revoked_tokens(expires_at)")
        cursor.execute(
            "DELETE FROM revoked_tokens WHERE expires_at < ?",
            (int(datetime.now(timezone.utc).timestamp()),),
        )

        # Rate limit events table for persistent cross-process rate limiting (SEC-06)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS rate_limit_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                rate_key TEXT NOT NULL,
                timestamp REAL NOT NULL
            )
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_rate_limit_key_ts ON rate_limit_events(rate_key, timestamp)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_rate_limit_ts ON rate_limit_events(timestamp)")
        cursor.execute(
            "DELETE FROM rate_limit_events WHERE timestamp < ?",
            (time.time() - 86400,),
        )

        # Backfill existing incidents into incident_reviews if not present
        cursor.execute("""
            SELECT id, location, disaster, severity, crisis_score, recommendation, ai_analysis, created_at
            FROM incidents
            WHERE id NOT IN (SELECT incident_id FROM incident_reviews)
        """)
        unreviewed = cursor.fetchall()
        for inc in unreviewed:
            now_iso = datetime.now(timezone.utc).isoformat()
            inc_time = inc["created_at"] or now_iso
            ai_recs = inc["recommendation"] or "Dispatch emergency responders."
            cursor.execute("""
                INSERT INTO incident_reviews (
                    incident_id, incident_location, disaster, severity, crisis_score,
                    ai_recommendations, ai_analysis, status, reviewer_comments,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'Pending Review', '', ?, ?)
            """, (
                inc["id"], inc["location"], inc["disaster"], inc["severity"], inc["crisis_score"],
                ai_recs, inc["ai_analysis"] or "{}", inc_time, inc_time
            ))
            review_row_id = cursor.lastrowid
            cursor.execute("""
                INSERT INTO coordination_activity_logs (
                    incident_id, review_id, actor, actor_role, action, previous_status, new_status, comment, created_at
                ) VALUES (?, ?, 'system_sync', 'system', 'INITIAL_IMPORT', NULL, 'Pending Review', 'Auto-imported from baseline incident', ?)
            """, (inc["id"], review_row_id, inc_time))

        conn.commit()


def calculate_demo_coordinates(index: int) -> tuple[float, float]:
    """Generate consistent demo coordinates around central benchmark point."""
    lat_offset, lon_offset = DEMO_COORDINATE_OFFSETS[index % len(DEMO_COORDINATE_OFFSETS)]
    return 28.6139 + lat_offset, 77.209 + lon_offset


def save_incident(data: dict[str, Any]) -> dict[str, Any]:
    """Persist an emergency report incident into SQLite and return the record."""
    idempotency_key = str(data.get("idempotency_key")).strip() if data.get("idempotency_key") else None
    if idempotency_key:
        existing = get_incident_by_idempotency_key(idempotency_key)
        if existing:
            replay = dict(existing)
            replay["is_idempotent_replay"] = True
            return replay
    """Persist an emergency report incident into SQLite and return the record."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM incidents")
        incident_count = cursor.fetchone()[0]

        provided_latitude = data.get("latitude")
        provided_longitude = data.get("longitude")
        coordinates_available = bool(data.get("coordinates_available"))
        if coordinates_available and provided_latitude is not None and provided_longitude is not None:
            latitude, longitude = float(provided_latitude), float(provided_longitude)
        else:
            latitude, longitude = calculate_demo_coordinates(incident_count)

        created_at = datetime.now(timezone.utc).isoformat()
        status = str(data.get("status") or "reported").strip()
        tracking_token = str(data.get("tracking_token") or f"CM-{secrets.token_hex(8).upper()}").strip()
        idempotency_key = str(data.get("idempotency_key")).strip() if data.get("idempotency_key") else None
        is_sos = 1 if data.get("is_sos") else 0
        report_type = str(data.get("report_type") or ("sos" if is_sos else "standard")).strip()

        try:
            cursor.execute(
                """
                INSERT INTO incidents (
                    location, latitude, longitude, description, disaster, crisis_score,
                    severity, factors, explanation, recommendation, analysis,
                    recommended_resources, resource_summary, image_analysis,
                    visual_adjustment, ai_analysis, coordinates_available,
                    status, tracking_token, idempotency_key, is_sos, report_type, payload_hash, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    data["location"],
                    latitude,
                    longitude,
                    data.get("description", "Emergency incident"),
                    data.get("disaster", "Flood"),
                    data.get("crisis_score", 50),
                    data.get("severity", "Moderate"),
                    json.dumps(data.get("factors", {})),
                    json.dumps(data.get("explanation", [])),
                    data.get("recommendation", "Dispatch emergency responders."),
                    json.dumps(data.get("analysis", {})),
                    json.dumps(data.get("recommended_resources", [])),
                    data.get("resource_summary", "Simulated resource recommendation"),
                    json.dumps(data.get("image_analysis", {})),
                    data.get("visual_adjustment", 0),
                    json.dumps(data.get("ai_analysis", {})),
                    int(coordinates_available),
                    status,
                    tracking_token,
                    idempotency_key,
                    is_sos,
                    report_type,
                    data.get("payload_hash"),
                    created_at,
                ),
            )
            incident_id = cursor.lastrowid
        except sqlite3.IntegrityError:
            conn.rollback()
            if idempotency_key:
                existing = get_incident_by_idempotency_key(idempotency_key)
                if existing:
                    if data.get("payload_hash"):
                        from services.idempotency_service import validate_idempotent_request_or_raise
                        validate_idempotent_request_or_raise(existing, data["payload_hash"], idempotency_key)
                    replay = dict(existing)
                    replay["is_idempotent_replay"] = True
                    return replay
            raise

        # Phase 5: Automatically register incident into human coordination review queue
        cursor.execute(
            """
            INSERT OR IGNORE INTO incident_reviews (
                incident_id, incident_location, disaster, severity, crisis_score,
                ai_recommendations, ai_analysis, status, reviewer_comments,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'Pending Review', '', ?, ?)
            """,
            (
                incident_id,
                data["location"],
                data.get("disaster", "Flood"),
                data.get("severity", "Moderate"),
                data.get("crisis_score", 50),
                data.get("recommendation", "Dispatch emergency responders."),
                json.dumps(data.get("ai_analysis", {})),
                created_at,
                created_at,
            ),
        )
        review_id = cursor.lastrowid
        cursor.execute(
            """
            INSERT INTO coordination_activity_logs (
                incident_id, review_id, actor, actor_role, action, previous_status, new_status, comment, created_at
            ) VALUES (?, ?, 'system', 'system', 'REPORT_SUBMITTED', NULL, 'Pending Review', 'Incident reported and queued for human review', ?)
            """,
            (incident_id, review_id, created_at),
        )
        conn.commit()

    saved = dict(data)
    saved["incident_id"] = incident_id
    saved["id"] = incident_id
    saved["latitude"] = latitude if coordinates_available else None
    saved["longitude"] = longitude if coordinates_available else None
    saved["coordinates_available"] = coordinates_available
    saved["status"] = status
    saved["tracking_token"] = tracking_token
    saved["idempotency_key"] = idempotency_key
    saved["is_sos"] = bool(is_sos)
    saved["report_type"] = report_type
    saved["created_at"] = created_at
    return saved


def get_incident_by_idempotency_key(idempotency_key: str | None) -> dict[str, Any] | None:
    """Retrieve an existing emergency incident by client idempotency key to prevent duplicate retries."""
    if not idempotency_key or not str(idempotency_key).strip():
        return None
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM incidents WHERE idempotency_key = ?", (str(idempotency_key).strip(),))
        row = cursor.fetchone()
    if not row:
        return None
    return _row_to_incident(row)


def _row_to_incident(row: sqlite3.Row) -> dict[str, Any]:
    row_keys = row.keys()
    status = row["status"] if "status" in row_keys else "reported"
    tracking_token = row["tracking_token"] if "tracking_token" in row_keys else ""
    cluster_id = row["cluster_id"] if "cluster_id" in row_keys else None
    cluster_status = row["cluster_status"] if "cluster_status" in row_keys else "unassigned"
    cluster_match_confidence = row["cluster_match_confidence"] if "cluster_match_confidence" in row_keys else 0.0
    idempotency_key = row["idempotency_key"] if "idempotency_key" in row_keys else None
    is_sos = bool(row["is_sos"]) if "is_sos" in row_keys else False
    report_type = row["report_type"] if "report_type" in row_keys else ("sos" if is_sos else "standard")
    payload_hash = row["payload_hash"] if "payload_hash" in row_keys else None

    return {
        "id": row["id"],
        "incident_id": row["id"],
        "location": row["location"],
        "latitude": row["latitude"] if row["coordinates_available"] else None,
        "longitude": row["longitude"] if row["coordinates_available"] else None,
        "coordinates_available": bool(row["coordinates_available"]),
        "description": row["description"],
        "disaster": row["disaster"],
        "crisis_score": row["crisis_score"],
        "severity": row["severity"],
        "factors": json.loads(row["factors"]),
        "explanation": json.loads(row["explanation"]),
        "recommendation": row["recommendation"],
        "analysis": json.loads(row["analysis"]),
        "recommended_resources": json.loads(row["recommended_resources"]),
        "resource_summary": row["resource_summary"],
        "image_analysis": json.loads(row["image_analysis"]),
        "visual_adjustment": row["visual_adjustment"],
        "ai_analysis": json.loads(row["ai_analysis"]),
        "status": status,
        "tracking_token": tracking_token,
        "idempotency_key": idempotency_key,
        "is_sos": is_sos,
        "report_type": report_type,
        "payload_hash": payload_hash,
        "cluster_id": cluster_id,
        "cluster_status": cluster_status,
        "cluster_match_confidence": float(cluster_match_confidence),
        "created_at": row["created_at"],
    }


def get_all_incidents(
    severity_filter: str | None = None,
    status_filter: str | None = None,
    is_sos_filter: bool | None = None,
) -> list[dict[str, Any]]:
    """Retrieve persisted incidents with optional severity, status, or SOS filtering."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        query = "SELECT * FROM incidents WHERE 1=1"
        params: list[Any] = []

        if severity_filter and severity_filter.lower() != "all":
            query += " AND LOWER(severity) = LOWER(?)"
            params.append(severity_filter)

        if status_filter and status_filter.lower() != "all":
            query += " AND LOWER(status) = LOWER(?)"
            params.append(status_filter)

        if is_sos_filter is not None and isinstance(is_sos_filter, bool):
            query += " AND is_sos = ?"
            params.append(1 if is_sos_filter else 0)

        query += " ORDER BY id DESC"
        cursor.execute(query, params)
        rows = cursor.fetchall()

    return [_row_to_incident(row) for row in rows]


def get_all_resources() -> list[dict[str, Any]]:
    """Retrieve all stored simulated resources."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM resources ORDER BY id ASC")
        rows = cursor.fetchall()

    return [
        {
            "id": row["id"],
            "resource_id": row["id"],
            "resource_name": row["name"],
            "name": row["name"],
            "type": row["type"],
            "resource_type": row["type"],
            "latitude": row["latitude"],
            "longitude": row["longitude"],
            "status": row["status"],
            "capacity": row["capacity"],
        }
        for row in rows
    ]


def get_incident_by_id(incident_id: int) -> dict[str, Any] | None:
    """Retrieve a single stored incident by ID."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM incidents WHERE id = ?", (incident_id,))
        row = cursor.fetchone()

    if row is None:
        return None
    return _row_to_incident(row)


def get_incident_by_tracking_token(tracking_token: str) -> dict[str, Any] | None:
    """Retrieve incident status for citizen self-tracking without exposing other citizens' data."""
    if not tracking_token or not tracking_token.strip():
        return None

    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM incidents WHERE tracking_token = ?", (tracking_token.strip(),))
        row = cursor.fetchone()

    if row is None:
        return None

    full = _row_to_incident(row)
    # Return citizen-focused tracking view
    return {
        "tracking_token": full["tracking_token"],
        "incident_id": full["id"],
        "location": full["location"],
        "disaster": full["disaster"],
        "severity": full["severity"],
        "status": full["status"],
        "crisis_score": full["crisis_score"],
        "recommendation": full["recommendation"],
        "recommended_resources": full["recommended_resources"],
        "created_at": full["created_at"],
    }


def update_incident_status(incident_id: int, new_status: str) -> dict[str, Any] | None:
    """Update incident operational status (e.g. reported, responding, resolved)."""
    valid_statuses = {"reported", "responding", "resolved", "verified", "false_alarm"}
    normalized = new_status.strip().lower()
    if normalized not in valid_statuses:
        raise ValueError(f"Invalid status '{new_status}'. Must be one of: {', '.join(sorted(valid_statuses))}")

    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE incidents SET status = ? WHERE id = ?", (normalized, incident_id))
        if cursor.rowcount == 0:
            return None
        conn.commit()

    return get_incident_by_id(incident_id)


def get_user_by_username(username: str) -> dict[str, Any] | None:
    """Retrieve user credentials record by username."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE LOWER(username) = LOWER(?)", (username.strip(),))
        row = cursor.fetchone()

    if row is None:
        return None

    return {
        "id": row["id"],
        "username": row["username"],
        "password_hash": row["password_hash"],
        "salt": row["salt"],
        "role": row["role"],
        "full_name": row["full_name"],
        "created_at": row["created_at"],
    }


def create_user(username: str, password: str, role: str = "responder", full_name: str = "Emergency Responder") -> dict[str, Any]:
    """Create a new user account with hashed password and salt."""
    from security import hash_password

    clean_user = username.strip().lower()
    pwd_hash, salt = hash_password(password)
    created_at = datetime.now(timezone.utc).isoformat()

    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO users (username, password_hash, salt, role, full_name, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (clean_user, pwd_hash, salt, role, full_name.strip(), created_at),
        )
        user_id = cursor.lastrowid
        conn.commit()

    return {
        "id": user_id,
        "username": clean_user,
        "role": role,
        "full_name": full_name.strip(),
        "created_at": created_at,
    }


# ---------------------------------------------------------------------------
# Spatiotemporal Clustering & Duplicate Detection Database Operations
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Persistent Token Revocation Database Operations (SEC-05)
# ---------------------------------------------------------------------------

def record_revoked_token(token_hash: str, expires_at: int, max_retries: int = 3) -> bool:
    """Record a token fingerprint in the persistent SQLite revocation store."""
    if not token_hash or not isinstance(token_hash, str):
        return False
    now_iso = datetime.now(timezone.utc).isoformat()
    for attempt in range(max_retries):
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    """
                    INSERT INTO revoked_tokens (token_hash, expires_at, revoked_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(token_hash) DO UPDATE SET
                        expires_at = excluded.expires_at,
                        revoked_at = excluded.revoked_at
                    """,
                    (token_hash, int(expires_at), now_iso),
                )
                conn.commit()
                return True
        except sqlite3.OperationalError as e:
            if "locked" in str(e).lower() and attempt < max_retries - 1:
                time.sleep(0.01 * (attempt + 1))
                continue
            logger.error(f"Error persisting revoked token: {e}")
            return False
        except Exception as e:
            logger.error(f"Error persisting revoked token: {e}")
            return False
    return False


def is_token_hash_revoked(token_hash: str) -> bool:
    """Check if a token fingerprint exists in the persistent revocation store."""
    if not token_hash or not isinstance(token_hash, str):
        return False
    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT 1 FROM revoked_tokens WHERE token_hash = ? LIMIT 1",
                (token_hash,),
            )
            return cursor.fetchone() is not None
    except Exception as e:
        logger.error(f"Error querying revoked token store: {e}")
        return False


def prune_expired_revoked_tokens() -> int:
    """Remove expired token records from the revocation store."""
    try:
        now_ts = int(datetime.now(timezone.utc).timestamp())
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "DELETE FROM revoked_tokens WHERE expires_at < ?",
                (now_ts,),
            )
            deleted = cursor.rowcount
            conn.commit()
            return deleted
    except Exception as e:
        logger.error(f"Error pruning expired revoked tokens: {e}")
        return 0


# ---------------------------------------------------------------------------
# Persistent Rate Limiting Database Operations (SEC-06)
# ---------------------------------------------------------------------------

def record_and_check_rate_limit(
    rate_key: str,
    max_requests: int,
    window_seconds: int,
    max_retries: int = 3,
) -> tuple[bool, int]:
    """Atomic sliding-window rate limit evaluation in SQLite.

    Returns:
        (allowed: bool, retry_after: int)
    """
    now = time.time()
    cutoff = now - window_seconds

    for attempt in range(max_retries):
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()

                # Clean old entries for this key to prevent unbounded row growth
                cursor.execute(
                    "DELETE FROM rate_limit_events WHERE rate_key = ? AND timestamp <= ?",
                    (rate_key, cutoff),
                )

                # Fetch recent request timestamps within sliding window
                cursor.execute(
                    "SELECT timestamp FROM rate_limit_events WHERE rate_key = ? AND timestamp > ? ORDER BY timestamp ASC",
                    (rate_key, cutoff),
                )
                rows = cursor.fetchall()
                timestamps = [r[0] for r in rows]

                if len(timestamps) >= max_requests:
                    earliest = timestamps[0]
                    retry_after = max(1, int(earliest + window_seconds - now))
                    conn.commit()
                    return False, retry_after

                # Within limit: record current event
                cursor.execute(
                    "INSERT INTO rate_limit_events (rate_key, timestamp) VALUES (?, ?)",
                    (rate_key, now),
                )
                conn.commit()
                return True, 0

        except sqlite3.OperationalError as e:
            if "locked" in str(e).lower() and attempt < max_retries - 1:
                time.sleep(0.01 * (attempt + 1))
                continue
            logger.error(f"Error checking rate limit in database: {e}")
            return False, 1 if "locked" in str(e).lower() else (True, 0)
        except Exception as e:
            logger.error(f"Unexpected error in rate limiter: {e}")
            return True, 0

    return True, 0


def clear_rate_limit_events(rate_key_prefix: str | None = None) -> int:
    """Clear rate limit events, optionally filtering by prefix (for testing)."""
    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            if rate_key_prefix:
                cursor.execute(
                    "DELETE FROM rate_limit_events WHERE rate_key LIKE ?",
                    (f"{rate_key_prefix}%",),
                )
            else:
                cursor.execute("DELETE FROM rate_limit_events")
            deleted = cursor.rowcount
            conn.commit()
            return deleted
    except Exception as e:
        logger.error(f"Error clearing rate limit events: {e}")
        return 0


def prune_expired_rate_limit_events(retention_seconds: int = 86400) -> int:
    """Clean all expired rate limit events across the table."""
    try:
        cutoff = time.time() - retention_seconds
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "DELETE FROM rate_limit_events WHERE timestamp < ?",
                (cutoff,),
            )
            deleted = cursor.rowcount
            conn.commit()
            return deleted
    except Exception as e:
        logger.error(f"Error pruning rate limit events: {e}")
        return 0


SEVERITY_WEIGHTS = {"Critical": 4, "High": 3, "Moderate": 2, "Low": 1}


def get_higher_severity(s1: str, s2: str) -> str:
    """Return the more severe of two priority tiers."""
    norm1 = str(s1 or "Moderate").title()
    norm2 = str(s2 or "Moderate").title()
    return norm1 if SEVERITY_WEIGHTS.get(norm1, 2) >= SEVERITY_WEIGHTS.get(norm2, 2) else norm2


def create_cluster(
    title: str,
    disaster: str,
    primary_latitude: float | None = None,
    primary_longitude: float | None = None,
    severity: str = "Moderate",
    crisis_score: int = 50,
    confirmed_by: str | None = None,
) -> dict[str, Any]:
    """Create a new incident cluster record."""
    cluster_code = f"CL-{secrets.token_hex(4).upper()}"
    now = datetime.now(timezone.utc).isoformat()
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO clusters (
                cluster_code, title, disaster, primary_latitude, primary_longitude,
                status, severity, crisis_score, report_count, confirmed_by, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, 'open', ?, ?, 1, ?, ?, ?)
            """,
            (
                cluster_code,
                title,
                disaster,
                primary_latitude,
                primary_longitude,
                severity,
                crisis_score,
                confirmed_by,
                now,
                now,
            ),
        )
        cluster_id = cursor.lastrowid
        conn.commit()

    cluster = get_cluster_by_id(cluster_id)
    return cluster or {}


def get_incidents_by_cluster_id(cluster_id: int) -> list[dict[str, Any]]:
    """Retrieve all emergency reports associated with an incident cluster."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM incidents WHERE cluster_id = ? ORDER BY created_at DESC", (cluster_id,))
        rows = cursor.fetchall()
    return [_row_to_incident(r) for r in rows]


def get_cluster_review_history(cluster_id: int) -> list[dict[str, Any]]:
    """Retrieve the audit log of responder match reviews for a cluster."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM cluster_reviews WHERE cluster_id = ? ORDER BY timestamp DESC",
            (cluster_id,),
        )
        rows = cursor.fetchall()
    return [
        {
            "id": r["id"],
            "cluster_id": r["cluster_id"],
            "incident_id": r["incident_id"],
            "action": r["action"],
            "reviewer": r["reviewer"],
            "notes": r["notes"],
            "timestamp": r["timestamp"],
        }
        for r in rows
    ]


def get_cluster_by_id(cluster_id: int) -> dict[str, Any] | None:
    """Retrieve single cluster with members and review history."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM clusters WHERE id = ?", (cluster_id,))
        row = cursor.fetchone()

    if not row:
        return None

    incidents = get_incidents_by_cluster_id(cluster_id)
    reviews = get_cluster_review_history(cluster_id)

    return {
        "id": row["id"],
        "cluster_code": row["cluster_code"],
        "title": row["title"],
        "disaster": row["disaster"],
        "primary_latitude": row["primary_latitude"],
        "primary_longitude": row["primary_longitude"],
        "status": row["status"],
        "severity": row["severity"],
        "crisis_score": row["crisis_score"],
        "report_count": row["report_count"],
        "confirmed_by": row["confirmed_by"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "incidents": incidents,
        "reviews": reviews,
    }


def get_all_clusters(status_filter: str | None = None) -> list[dict[str, Any]]:
    """List all clusters with member count and priority ordering."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        query = "SELECT * FROM clusters WHERE 1=1"
        params: list[Any] = []
        if status_filter and status_filter.lower() != "all":
            query += " AND status = ?"
            params.append(status_filter.lower())
        query += " ORDER BY crisis_score DESC, updated_at DESC"
        cursor.execute(query, params)
        rows = cursor.fetchall()

    clusters = []
    for row in rows:
        cluster_id = row["id"]
        incidents = get_incidents_by_cluster_id(cluster_id)
        clusters.append({
            "id": row["id"],
            "cluster_code": row["cluster_code"],
            "title": row["title"],
            "disaster": row["disaster"],
            "primary_latitude": row["primary_latitude"],
            "primary_longitude": row["primary_longitude"],
            "status": row["status"],
            "severity": row["severity"],
            "crisis_score": row["crisis_score"],
            "report_count": row["report_count"],
            "confirmed_by": row["confirmed_by"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "incidents": incidents,
        })
    return clusters


def attach_incident_to_cluster(
    incident_id: int,
    cluster_id: int,
    match_confidence: float = 0.0,
    cluster_status: str = "suggested",
    reviewer: str = "system",
    notes: str | None = None,
) -> dict[str, Any] | None:
    """Link an incident report to a cluster and update cluster metrics."""
    now = datetime.now(timezone.utc).isoformat()
    incident = get_incident_by_id(incident_id)
    if not incident:
        return None

    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            UPDATE incidents
            SET cluster_id = ?, cluster_status = ?, cluster_match_confidence = ?
            WHERE id = ?
            """,
            (cluster_id, cluster_status, match_confidence, incident_id),
        )

        cursor.execute(
            """
            INSERT INTO cluster_reviews (cluster_id, incident_id, action, reviewer, notes, timestamp)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (cluster_id, incident_id, cluster_status, reviewer, notes or "", now),
        )

        # Recalculate member count and maximum score from active reports
        cursor.execute(
            """
            SELECT COUNT(*), MAX(crisis_score)
            FROM incidents
            WHERE cluster_id = ? AND cluster_status != 'rejected'
            """,
            (cluster_id,),
        )
        count_row = cursor.fetchone()
        new_count = count_row[0] if count_row else 1
        max_score = count_row[1] if count_row and count_row[1] is not None else incident["crisis_score"]

        # Recalculate highest severity
        cursor.execute(
            "SELECT severity FROM incidents WHERE cluster_id = ? AND cluster_status != 'rejected'",
            (cluster_id,),
        )
        all_sevs = [r[0] for r in cursor.fetchall()]
        top_sev = incident.get("severity", "Moderate")
        for s in all_sevs:
            top_sev = get_higher_severity(top_sev, s)

        cursor.execute(
            """
            UPDATE clusters
            SET report_count = ?, crisis_score = ?, severity = ?, updated_at = ?
            WHERE id = ?
            """,
            (new_count, max_score, top_sev, now, cluster_id),
        )
        conn.commit()

    return get_cluster_by_id(cluster_id)


def confirm_cluster_member(
    cluster_id: int,
    incident_id: int,
    reviewer: str = "responder",
    notes: str | None = None,
) -> dict[str, Any] | None:
    """Confirm a suspected duplicate report belongs to this cluster."""
    now = datetime.now(timezone.utc).isoformat()
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE incidents SET cluster_status = 'confirmed' WHERE id = ? AND cluster_id = ?",
            (incident_id, cluster_id),
        )
        cursor.execute(
            """
            INSERT INTO cluster_reviews (cluster_id, incident_id, action, reviewer, notes, timestamp)
            VALUES (?, ?, 'confirmed', ?, ?, ?)
            """,
            (cluster_id, incident_id, reviewer, notes or "Confirmed by responder review", now),
        )
        cursor.execute(
            "UPDATE clusters SET confirmed_by = ?, updated_at = ? WHERE id = ?",
            (reviewer, now, cluster_id),
        )
        conn.commit()

    return get_cluster_by_id(cluster_id)


def unlink_cluster_member(
    cluster_id: int,
    incident_id: int,
    reviewer: str = "responder",
    notes: str | None = None,
) -> dict[str, Any] | None:
    """Unlink an incorrect duplicate report back into an individual incident."""
    now = datetime.now(timezone.utc).isoformat()
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE incidents SET cluster_id = NULL, cluster_status = 'rejected', cluster_match_confidence = 0.0 WHERE id = ?",
            (incident_id,),
        )
        cursor.execute(
            """
            INSERT INTO cluster_reviews (cluster_id, incident_id, action, reviewer, notes, timestamp)
            VALUES (?, ?, 'unlinked', ?, ?, ?)
            """,
            (cluster_id, incident_id, reviewer, notes or "Unlinked by responder review", now),
        )

        cursor.execute(
            "SELECT COUNT(*), MAX(crisis_score) FROM incidents WHERE cluster_id = ? AND cluster_status != 'rejected'",
            (cluster_id,),
        )
        count_row = cursor.fetchone()
        new_count = count_row[0] if count_row else 0
        max_score = count_row[1] if count_row and count_row[1] is not None else 0

        cursor.execute(
            "UPDATE clusters SET report_count = ?, crisis_score = ?, updated_at = ? WHERE id = ?",
            (new_count, max_score, now, cluster_id),
        )
        conn.commit()

    return get_cluster_by_id(cluster_id)


def auto_cluster_incident(incident: dict[str, Any]) -> dict[str, Any]:
    """Evaluate duplicate candidate against existing clusters or create a new cluster."""
    from services.clustering_service import evaluate_duplicate_candidate

    incident_id = incident.get("id") or incident.get("incident_id")
    all_clusters = get_all_clusters(status_filter="open")

    best_match_cluster = None
    best_confidence = 0.0
    best_evaluation = None

    for cluster in all_clusters:
        member_incidents = cluster.get("incidents", [])
        for member in member_incidents:
            if member["id"] == incident_id:
                continue
            eval_res = evaluate_duplicate_candidate(incident, member)
            if eval_res["is_duplicate_candidate"] and eval_res["match_confidence"] > best_confidence:
                best_confidence = eval_res["match_confidence"]
                best_match_cluster = cluster
                best_evaluation = eval_res

    if best_match_cluster and best_confidence >= 40.0:
        notes = f"Auto-matched with {int(best_confidence)}% confidence: {'; '.join(best_evaluation['reasons'][:2])}"
        updated_cluster = attach_incident_to_cluster(
            incident_id=incident_id,
            cluster_id=best_match_cluster["id"],
            match_confidence=best_confidence,
            cluster_status="suggested",
            reviewer="system",
            notes=notes,
        )
        return {
            "cluster": updated_cluster,
            "action": "attached_suggested",
            "evaluation": best_evaluation,
        }

    # No candidate match found; create a new cluster centered on this incident
    new_cluster = create_cluster(
        title=f"{incident.get('disaster', 'Emergency')} at {incident.get('location', 'Incident Location')}",
        disaster=incident.get("disaster", "Flood"),
        primary_latitude=incident.get("latitude"),
        primary_longitude=incident.get("longitude"),
        severity=incident.get("severity", "Moderate"),
        crisis_score=incident.get("crisis_score", 50),
        confirmed_by="system",
    )
    attach_incident_to_cluster(
        incident_id=incident_id,
        cluster_id=new_cluster["id"],
        match_confidence=100.0,
        cluster_status="confirmed",
        reviewer="system",
        notes="Primary incident establishing cluster",
    )
    return {
        "cluster": get_cluster_by_id(new_cluster["id"]),
        "action": "created_new_cluster",
        "evaluation": None,
    }


# ---------------------------------------------------------------------------
# Volunteer and Field Responder Coordination Database Operations
# ---------------------------------------------------------------------------

VALID_VOLUNTEER_STATUSES = {"pending", "approved", "rejected", "suspended"}
VALID_VOLUNTEER_AVAILABILITY = {"available", "busy", "offline"}
VALID_ASSIGNMENT_STATUSES = {"proposed", "accepted", "declined", "in_progress", "completed", "cancelled"}


def _mask_contact(email: str, phone: str | None) -> tuple[str, str]:
    """Redact personal email and phone numbers for privacy protection."""
    if not email:
        masked_email = ""
    elif "@" in email:
        parts = email.split("@", 1)
        name, domain = parts[0], parts[1]
        masked_email = f"{name[:2]}***@{domain}" if len(name) >= 2 else f"*@{domain}"
    else:
        masked_email = "***"

    if not phone:
        masked_phone = ""
    else:
        clean_digits = re.sub(r"\D", "", phone)
        masked_phone = f"+XX-XXXXX-XX{clean_digits[-2:]}" if len(clean_digits) >= 2 else "XXX-XXXX"

    return masked_email, masked_phone


def _row_to_volunteer(
    row: sqlite3.Row,
    skills: list[str] | None = None,
    mask_contact: bool = False,
    active_assignments_count: int = 0,
) -> dict[str, Any]:
    """Convert a database row into a standardized volunteer record."""
    email = row["email"]
    phone = row["phone"] or ""
    if mask_contact:
        email, phone = _mask_contact(email, phone)

    return {
        "id": row["id"],
        "user_id": row["user_id"],
        "display_name": row["display_name"],
        "email": email,
        "phone": phone,
        "service_area": row["service_area"],
        "latitude": row["latitude"],
        "longitude": row["longitude"],
        "status": row["status"],
        "availability": row["availability"],
        "availability_updated_at": row["availability_updated_at"],
        "certifications": row["certifications"] or "",
        "notes": row["notes"] or "",
        "skills": sorted(list(set(skills))) if skills is not None else [],
        "active_assignments_count": active_assignments_count,
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def _row_to_assignment(row: sqlite3.Row) -> dict[str, Any]:
    """Convert a database row into a simulated task assignment record."""
    item = {
        "id": row["id"],
        "incident_id": row["incident_id"],
        "volunteer_id": row["volunteer_id"],
        "title": row["title"],
        "description": row["description"],
        "disaster_type": row["disaster_type"],
        "status": row["status"],
        "assigned_by": row["assigned_by"],
        "is_simulation": bool(row["is_simulation"]),
        "notes": row["notes"] or "",
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "simulation_disclaimer": "DEMO / SIMULATION ONLY: This is a prototype emergency exercise simulation. No real dispatch or field deployment occurs.",
    }
    # Include joined fields if present in cursor
    keys = row.keys()
    if "incident_location" in keys:
        item["incident_location"] = row["incident_location"]
    if "incident_severity" in keys:
        item["incident_severity"] = row["incident_severity"]
    if "incident_disaster" in keys:
        item["incident_disaster"] = row["incident_disaster"]
    if "volunteer_name" in keys:
        item["volunteer_name"] = row["volunteer_name"]
    if "volunteer_service_area" in keys:
        item["volunteer_service_area"] = row["volunteer_service_area"]
    return item


def create_volunteer(
    display_name: str,
    email: str,
    service_area: str,
    phone: str | None = None,
    latitude: float | None = None,
    longitude: float | None = None,
    skills: list[str] | None = None,
    certifications: str = "",
    notes: str = "",
    user_id: int | None = None,
    status: str = "pending",
    availability: str = "available",
) -> dict[str, Any]:
    """Register a new volunteer profile with approximate service area coordinates."""
    norm_status = status.strip().lower()
    if norm_status not in VALID_VOLUNTEER_STATUSES:
        norm_status = "pending"

    norm_avail = availability.strip().lower()
    if norm_avail not in VALID_VOLUNTEER_AVAILABILITY:
        norm_avail = "available"

    # Fuzz coordinates to ~1.1km grid precision to protect residential privacy
    fuzzed_lat = round(float(latitude), 2) if latitude is not None else None
    fuzzed_lon = round(float(longitude), 2) if longitude is not None else None

    clean_skills = [s.strip().lower() for s in (skills or []) if s.strip()]
    now = datetime.now(timezone.utc).isoformat()

    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO volunteers (
                user_id, display_name, email, phone, service_area, latitude, longitude,
                status, availability, availability_updated_at, certifications, notes, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                display_name.strip(),
                email.strip().lower(),
                phone.strip() if phone else None,
                service_area.strip(),
                fuzzed_lat,
                fuzzed_lon,
                norm_status,
                norm_avail,
                now,
                certifications.strip(),
                notes.strip(),
                now,
                now,
            ),
        )
        volunteer_id = cursor.lastrowid

        for skill in set(clean_skills):
            cursor.execute(
                "INSERT INTO volunteer_skills (volunteer_id, skill_name) VALUES (?, ?)",
                (volunteer_id, skill),
            )

        if norm_status != "pending":
            cursor.execute(
                """
                INSERT INTO volunteer_approval_logs (volunteer_id, action, admin_username, notes, created_at)
                VALUES (?, ?, 'system', 'Initial provisioning status', ?)
                """,
                (volunteer_id, norm_status, now),
            )

        conn.commit()

    volunteer = get_volunteer_by_id(volunteer_id)
    return volunteer or {}


def get_volunteer_by_id(volunteer_id: int, mask_contact: bool = False) -> dict[str, Any] | None:
    """Retrieve full volunteer record and associated skills by ID."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM volunteers WHERE id = ?", (volunteer_id,))
        row = cursor.fetchone()
        if not row:
            return None

        cursor.execute("SELECT skill_name FROM volunteer_skills WHERE volunteer_id = ?", (volunteer_id,))
        skills = [r[0] for r in cursor.fetchall()]

        cursor.execute(
            """
            SELECT COUNT(*) FROM volunteer_assignments
            WHERE volunteer_id = ? AND status IN ('proposed', 'accepted', 'in_progress')
            """,
            (volunteer_id,),
        )
        active_count = cursor.fetchone()[0]

    return _row_to_volunteer(row, skills, mask_contact=mask_contact, active_assignments_count=active_count)


def get_volunteer_by_user_id(user_id: int, mask_contact: bool = False) -> dict[str, Any] | None:
    """Retrieve volunteer record associated with an authenticated user account."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM volunteers WHERE user_id = ?", (user_id,))
        row = cursor.fetchone()
        if not row:
            return None

        vol_id = row["id"]
        cursor.execute("SELECT skill_name FROM volunteer_skills WHERE volunteer_id = ?", (vol_id,))
        skills = [r[0] for r in cursor.fetchall()]

        cursor.execute(
            """
            SELECT COUNT(*) FROM volunteer_assignments
            WHERE volunteer_id = ? AND status IN ('proposed', 'accepted', 'in_progress')
            """,
            (vol_id,),
        )
        active_count = cursor.fetchone()[0]

    return _row_to_volunteer(row, skills, mask_contact=mask_contact, active_assignments_count=active_count)


def get_volunteer_by_email(email: str) -> dict[str, Any] | None:
    """Retrieve volunteer record by email."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM volunteers WHERE LOWER(email) = LOWER(?)", (email.strip(),))
        row = cursor.fetchone()

    if not row:
        return None
    return get_volunteer_by_id(row["id"])


def list_volunteers(
    status_filter: str | None = None,
    availability_filter: str | None = None,
    skill_filter: str | None = None,
    service_area: str | None = None,
    mask_contact: bool = False,
) -> list[dict[str, Any]]:
    """List volunteers matching optional status, availability, or skill filters."""
    query = "SELECT v.* FROM volunteers v"
    params: list[Any] = []
    clauses: list[str] = []

    if status_filter:
        clauses.append("LOWER(v.status) = LOWER(?)")
        params.append(status_filter.strip())

    if availability_filter:
        clauses.append("LOWER(v.availability) = LOWER(?)")
        params.append(availability_filter.strip())

    if service_area:
        clauses.append("LOWER(v.service_area) LIKE LOWER(?)")
        params.append(f"%{service_area.strip()}%")

    if skill_filter:
        query += " JOIN volunteer_skills vs ON v.id = vs.volunteer_id"
        clauses.append("LOWER(vs.skill_name) = LOWER(?)")
        params.append(skill_filter.strip())

    if clauses:
        query += " WHERE " + " AND ".join(clauses)

    query += " ORDER BY v.created_at DESC"

    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query, params)
        rows = cursor.fetchall()
        if not rows:
            return []

        volunteer_ids = [r["id"] for r in rows]
        # Query skills for all volunteers in batch
        placeholders = ",".join("?" for _ in volunteer_ids)
        cursor.execute(
            f"SELECT volunteer_id, skill_name FROM volunteer_skills WHERE volunteer_id IN ({placeholders})",
            volunteer_ids,
        )
        skill_map: dict[int, list[str]] = {}
        for vol_id, sk in cursor.fetchall():
            skill_map.setdefault(vol_id, []).append(sk)

        # Query active assignment counts in batch
        cursor.execute(
            f"""
            SELECT volunteer_id, COUNT(*) FROM volunteer_assignments
            WHERE volunteer_id IN ({placeholders}) AND status IN ('proposed', 'accepted', 'in_progress')
            GROUP BY volunteer_id
            """,
            volunteer_ids,
        )
        active_counts = dict(cursor.fetchall())

    results: list[dict[str, Any]] = []
    for row in rows:
        vid = row["id"]
        results.append(
            _row_to_volunteer(
                row,
                skills=skill_map.get(vid, []),
                mask_contact=mask_contact,
                active_assignments_count=active_counts.get(vid, 0),
            )
        )
    return results


def update_volunteer_status(
    volunteer_id: int,
    new_status: str,
    admin_username: str,
    notes: str = "",
) -> dict[str, Any] | None:
    """Update volunteer review status with audit logging (responder authorization required)."""
    normalized = new_status.strip().lower()
    if normalized not in VALID_VOLUNTEER_STATUSES:
        raise ValueError(f"Invalid status '{new_status}'. Must be one of: {', '.join(sorted(VALID_VOLUNTEER_STATUSES))}")

    now = datetime.now(timezone.utc).isoformat()
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE volunteers SET status = ?, updated_at = ? WHERE id = ?",
            (normalized, now, volunteer_id),
        )
        if cursor.rowcount == 0:
            return None

        cursor.execute(
            """
            INSERT INTO volunteer_approval_logs (volunteer_id, action, admin_username, notes, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (volunteer_id, normalized, admin_username, notes.strip(), now),
        )
        conn.commit()

    return get_volunteer_by_id(volunteer_id)


def update_volunteer_availability(volunteer_id: int, new_availability: str) -> dict[str, Any] | None:
    """Update volunteer availability state ('available', 'busy', 'offline')."""
    normalized = new_availability.strip().lower()
    if normalized not in VALID_VOLUNTEER_AVAILABILITY:
        raise ValueError(f"Invalid availability '{new_availability}'. Must be one of: {', '.join(sorted(VALID_VOLUNTEER_AVAILABILITY))}")

    now = datetime.now(timezone.utc).isoformat()
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE volunteers SET availability = ?, availability_updated_at = ?, updated_at = ? WHERE id = ?",
            (normalized, now, now, volunteer_id),
        )
        if cursor.rowcount == 0:
            return None
        conn.commit()

    return get_volunteer_by_id(volunteer_id)


def create_volunteer_assignment(
    incident_id: int,
    volunteer_id: int,
    title: str,
    description: str,
    disaster_type: str,
    assigned_by: str,
    notes: str = "",
) -> dict[str, Any]:
    """Create a simulated task assignment linking an approved volunteer to an incident."""
    volunteer = get_volunteer_by_id(volunteer_id)
    if not volunteer:
        raise ValueError(f"Volunteer with ID {volunteer_id} does not exist.")
    if volunteer["status"] != "approved":
        raise ValueError(f"Cannot assign tasks to volunteer with status '{volunteer['status']}'. Only 'approved' volunteers can receive assignments.")

    now = datetime.now(timezone.utc).isoformat()
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO volunteer_assignments (
                incident_id, volunteer_id, title, description, disaster_type,
                status, assigned_by, is_simulation, notes, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, 'proposed', ?, 1, ?, ?, ?)
            """,
            (
                incident_id,
                volunteer_id,
                title.strip(),
                description.strip(),
                disaster_type.strip(),
                assigned_by.strip(),
                notes.strip(),
                now,
                now,
            ),
        )
        assignment_id = cursor.lastrowid

        cursor.execute(
            """
            INSERT INTO volunteer_assignment_logs (assignment_id, previous_status, new_status, updated_by, notes, created_at)
            VALUES (?, 'none', 'proposed', ?, ?, ?)
            """,
            (assignment_id, assigned_by.strip(), "Assignment proposed by commander", now),
        )
        conn.commit()

    assignment = get_assignment_by_id(assignment_id)
    return assignment or {}


def get_assignment_by_id(assignment_id: int) -> dict[str, Any] | None:
    """Retrieve simulated task assignment with joined incident and volunteer metadata."""
    query = """
        SELECT
            a.*,
            i.location as incident_location,
            i.severity as incident_severity,
            i.disaster as incident_disaster,
            v.display_name as volunteer_name,
            v.service_area as volunteer_service_area
        FROM volunteer_assignments a
        LEFT JOIN incidents i ON a.incident_id = i.id
        LEFT JOIN volunteers v ON a.volunteer_id = v.id
        WHERE a.id = ?
    """
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query, (assignment_id,))
        row = cursor.fetchone()

    if not row:
        return None
    return _row_to_assignment(row)


def update_assignment_status(
    assignment_id: int,
    new_status: str,
    updated_by: str,
    notes: str = "",
) -> dict[str, Any] | None:
    """Update task assignment lifecycle state with validation and audit logging."""
    normalized = new_status.strip().lower()
    if normalized not in VALID_ASSIGNMENT_STATUSES:
        raise ValueError(f"Invalid status '{new_status}'. Must be one of: {', '.join(sorted(VALID_ASSIGNMENT_STATUSES))}")

    now = datetime.now(timezone.utc).isoformat()
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT status, volunteer_id FROM volunteer_assignments WHERE id = ?", (assignment_id,))
        row = cursor.fetchone()
        if not row:
            return None

        previous_status = row["status"]
        volunteer_id = row["volunteer_id"]

        cursor.execute(
            "UPDATE volunteer_assignments SET status = ?, notes = ?, updated_at = ? WHERE id = ?",
            (normalized, notes.strip(), now, assignment_id),
        )
        cursor.execute(
            """
            INSERT INTO volunteer_assignment_logs (assignment_id, previous_status, new_status, updated_by, notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (assignment_id, previous_status, normalized, updated_by.strip(), notes.strip(), now),
        )

        # Update volunteer availability automatically during active work if applicable
        if normalized in ("accepted", "in_progress"):
            cursor.execute(
                "UPDATE volunteers SET availability = 'busy', availability_updated_at = ?, updated_at = ? WHERE id = ?",
                (now, now, volunteer_id),
            )
        elif normalized in ("completed", "declined", "cancelled"):
            # Check if volunteer has any other active tasks
            cursor.execute(
                """
                SELECT COUNT(*) FROM volunteer_assignments
                WHERE volunteer_id = ? AND status IN ('accepted', 'in_progress') AND id != ?
                """,
                (volunteer_id, assignment_id),
            )
            other_active = cursor.fetchone()[0]
            if other_active == 0:
                cursor.execute(
                    "UPDATE volunteers SET availability = 'available', availability_updated_at = ?, updated_at = ? WHERE id = ?",
                    (now, now, volunteer_id),
                )

        conn.commit()

    return get_assignment_by_id(assignment_id)


def get_volunteer_assignments(
    volunteer_id: int | None = None,
    incident_id: int | None = None,
    status_filter: str | None = None,
) -> list[dict[str, Any]]:
    """List task assignments with optional filters."""
    query = """
        SELECT
            a.*,
            i.location as incident_location,
            i.severity as incident_severity,
            i.disaster as incident_disaster,
            v.display_name as volunteer_name,
            v.service_area as volunteer_service_area
        FROM volunteer_assignments a
        LEFT JOIN incidents i ON a.incident_id = i.id
        LEFT JOIN volunteers v ON a.volunteer_id = v.id
    """
    clauses: list[str] = []
    params: list[Any] = []

    if volunteer_id is not None:
        clauses.append("a.volunteer_id = ?")
        params.append(volunteer_id)

    if incident_id is not None:
        clauses.append("a.incident_id = ?")
        params.append(incident_id)

    if status_filter:
        clauses.append("LOWER(a.status) = LOWER(?)")
        params.append(status_filter.strip())

    if clauses:
        query += " WHERE " + " AND ".join(clauses)

    query += " ORDER BY a.created_at DESC"

    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query, params)
        rows = cursor.fetchall()

    return [_row_to_assignment(r) for r in rows]


def get_volunteer_approval_logs(volunteer_id: int) -> list[dict[str, Any]]:
    """Retrieve complete status audit history for a volunteer."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM volunteer_approval_logs WHERE volunteer_id = ? ORDER BY id DESC",
            (volunteer_id,),
        )
        rows = cursor.fetchall()

    return [
        {
            "id": r["id"],
            "volunteer_id": r["volunteer_id"],
            "action": r["action"],
            "admin_username": r["admin_username"],
            "notes": r["notes"] or "",
            "created_at": r["created_at"],
        }
        for r in rows
    ]


def get_assignment_logs(assignment_id: int) -> list[dict[str, Any]]:
    """Retrieve complete status transition audit history for an assignment."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM volunteer_assignment_logs WHERE assignment_id = ? ORDER BY id DESC",
            (assignment_id,),
        )
        rows = cursor.fetchall()

    return [
        {
            "id": r["id"],
            "assignment_id": r["assignment_id"],
            "previous_status": r["previous_status"],
            "new_status": r["new_status"],
            "updated_by": r["updated_by"],
            "notes": r["notes"] or "",
            "created_at": r["created_at"],
        }
        for r in rows
    ]


def get_volunteer_stats() -> dict[str, int]:
    """Calculate aggregate volunteer roster and assignment counters."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT status, availability, COUNT(*) FROM volunteers GROUP BY status, availability")
        rows = cursor.fetchall()

        total = 0
        pending = 0
        approved = 0
        rejected = 0
        suspended = 0
        available = 0
        busy = 0
        offline = 0

        for st, av, count in rows:
            total += count
            if st == "pending":
                pending += count
            elif st == "approved":
                approved += count
                if av == "available":
                    available += count
                elif av == "busy":
                    busy += count
                elif av == "offline":
                    offline += count
            elif st == "rejected":
                rejected += count
            elif st == "suspended":
                suspended += count

        cursor.execute("SELECT COUNT(*) FROM volunteer_assignments")
        total_assignments = cursor.fetchone()[0]

        cursor.execute(
            "SELECT COUNT(*) FROM volunteer_assignments WHERE status IN ('proposed', 'accepted', 'in_progress')"
        )
        active_assignments = cursor.fetchone()[0]

    return {
        "total": total,
        "pending": pending,
        "approved": approved,
        "rejected": rejected,
        "suspended": suspended,
        "available": available,
        "busy": busy,
        "offline": offline,
        "total_assignments": total_assignments,
        "active_assignments": active_assignments,
    }


def get_volunteer_service_areas() -> list[dict[str, Any]]:
    """Return distinct approximate service area hubs with counts for map visualization."""
    query = """
        SELECT
            service_area,
            latitude,
            longitude,
            COUNT(*) as total_volunteers,
            SUM(CASE WHEN availability = 'available' AND status = 'approved' THEN 1 ELSE 0 END) as available_count
        FROM volunteers
        WHERE status = 'approved' AND latitude IS NOT NULL AND longitude IS NOT NULL
        GROUP BY service_area, latitude, longitude
    """
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query)
        rows = cursor.fetchall()

    return [
        {
            "service_area": r["service_area"],
            "latitude": r["latitude"],
            "longitude": r["longitude"],
            "total_volunteers": r["total_volunteers"],
            "available_count": r["available_count"],
            "is_approximate": True,
            "privacy_notice": "Centroid coordinates fuzzed to protect volunteer residence privacy.",
        }
        for r in rows
    ]



def save_digital_twin_scenario(
    name: str,
    rainfall_mm_per_hour: float,
    water_level_meters: float,
    drainage_efficiency_pct: float,
    diffusion_iterations: int,
    results_summary: dict[str, Any],
    description: str = "",
) -> dict[str, Any]:
    """Persist a simulated Digital Twin scenario into SQLite."""
    now_iso = datetime.now(timezone.utc).isoformat()
    summary_json = json.dumps(results_summary)
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO digital_twin_scenarios (
                name, description, rainfall_mm_per_hour, water_level_meters,
                drainage_efficiency_pct, diffusion_iterations, results_summary_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                name.strip() or "Unnamed Scenario",
                description.strip(),
                float(rainfall_mm_per_hour),
                float(water_level_meters),
                float(drainage_efficiency_pct),
                int(diffusion_iterations),
                summary_json,
                now_iso,
            ),
        )
        scenario_id = cursor.lastrowid
        conn.commit()

    return {
        "id": scenario_id,
        "name": name,
        "description": description,
        "rainfall_mm_per_hour": rainfall_mm_per_hour,
        "water_level_meters": water_level_meters,
        "drainage_efficiency_pct": drainage_efficiency_pct,
        "diffusion_iterations": diffusion_iterations,
        "results_summary": results_summary,
        "created_at": now_iso,
    }


def list_digital_twin_scenarios(limit: int = 50) -> list[dict[str, Any]]:
    """List saved Digital Twin scenarios in reverse chronological order."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, name, description, rainfall_mm_per_hour, water_level_meters,
                   drainage_efficiency_pct, diffusion_iterations, results_summary_json, created_at
            FROM digital_twin_scenarios
            ORDER BY id DESC
            LIMIT ?
            """,
            (max(1, min(100, limit)),),
        )
        rows = cursor.fetchall()

    scenarios = []
    for r in rows:
        try:
            summary = json.loads(r["results_summary_json"])
        except Exception:
            summary = {}
        scenarios.append({
            "id": r["id"],
            "name": r["name"],
            "description": r["description"],
            "rainfall_mm_per_hour": r["rainfall_mm_per_hour"],
            "water_level_meters": r["water_level_meters"],
            "drainage_efficiency_pct": r["drainage_efficiency_pct"],
            "diffusion_iterations": r["diffusion_iterations"],
            "results_summary": summary,
            "created_at": r["created_at"],
        })
    return scenarios


def get_digital_twin_scenario_by_id(scenario_id: int) -> dict[str, Any] | None:
    """Retrieve a single saved scenario by ID."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, name, description, rainfall_mm_per_hour, water_level_meters,
                   drainage_efficiency_pct, diffusion_iterations, results_summary_json, created_at
            FROM digital_twin_scenarios
            WHERE id = ?
            """,
            (scenario_id,),
        )
        row = cursor.fetchone()

    if not row:
        return None

    try:
        summary = json.loads(row["results_summary_json"])
    except Exception:
        summary = {}

    return {
        "id": row["id"],
        "name": row["name"],
        "description": row["description"],
        "rainfall_mm_per_hour": row["rainfall_mm_per_hour"],
        "water_level_meters": row["water_level_meters"],
        "drainage_efficiency_pct": row["drainage_efficiency_pct"],
        "diffusion_iterations": row["diffusion_iterations"],
        "results_summary": summary,
        "created_at": row["created_at"],
    }


# ==============================================================================
# PHASE 5: HUMAN-REVIEWED EMERGENCY COORDINATION DATABASE OPERATIONS
# ==============================================================================

VALID_REVIEW_STATUSES = {
    "Pending Review",
    "Under Review",
    "Approved",
    "Rejected",
    "Needs More Information",
}

VALID_SIMULATED_ASSIGNMENT_STATUSES = {
    "Proposed",
    "Approved",
    "Assigned",
    "In Progress",
    "Completed",
    "Cancelled",
}


def _row_to_review(row: sqlite3.Row) -> dict[str, Any]:
    try:
        ai_analysis = json.loads(row["ai_analysis"]) if row["ai_analysis"] else {}
    except Exception:
        ai_analysis = {}

    return {
        "id": row["id"],
        "review_id": row["id"],
        "incident_id": row["incident_id"],
        "incident_location": row["incident_location"],
        "disaster": row["disaster"],
        "severity": row["severity"],
        "crisis_score": row["crisis_score"],
        "ai_recommendations": row["ai_recommendations"],
        "ai_analysis": ai_analysis,
        "reviewer_id": row["reviewer_id"],
        "reviewer_role": row["reviewer_role"],
        "status": row["status"],
        "reviewer_comments": row["reviewer_comments"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def get_incident_reviews(
    status: str | None = None,
    disaster: str | None = None,
    severity: str | None = None,
    page: int = 1,
    limit: int = 50,
) -> dict[str, Any]:
    """Retrieve filtered, paginated incident reviews."""
    page = max(1, page)
    limit = max(1, min(100, limit))
    offset = (page - 1) * limit

    with get_db_connection() as conn:
        cursor = conn.cursor()
        query = "SELECT * FROM incident_reviews WHERE 1=1"
        count_query = "SELECT COUNT(*) FROM incident_reviews WHERE 1=1"
        params: list[Any] = []

        if status and status.lower() != "all":
            query += " AND LOWER(status) = LOWER(?)"
            count_query += " AND LOWER(status) = LOWER(?)"
            params.append(status.strip())

        if disaster and disaster.lower() != "all":
            query += " AND LOWER(disaster) = LOWER(?)"
            count_query += " AND LOWER(disaster) = LOWER(?)"
            params.append(disaster.strip())

        if severity and severity.lower() != "all":
            query += " AND LOWER(severity) = LOWER(?)"
            count_query += " AND LOWER(severity) = LOWER(?)"
            params.append(severity.strip())

        cursor.execute(count_query, params)
        total_count = cursor.fetchone()[0]

        query += " ORDER BY id DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])
        cursor.execute(query, params)
        rows = cursor.fetchall()

    return {
        "items": [_row_to_review(r) for r in rows],
        "total": total_count,
        "page": page,
        "limit": limit,
        "pages": (total_count + limit - 1) // limit if total_count > 0 else 1,
    }


def get_incident_review_by_id(review_id: int) -> dict[str, Any] | None:
    """Retrieve an incident review record by its unique ID."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM incident_reviews WHERE id = ?", (review_id,))
        row = cursor.fetchone()
    if not row:
        return None
    return _row_to_review(row)


def get_incident_review_by_incident_id(incident_id: int) -> dict[str, Any] | None:
    """Retrieve an incident review record linked to a specific incident ID."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM incident_reviews WHERE incident_id = ?", (incident_id,))
        row = cursor.fetchone()
    if not row:
        return None
    return _row_to_review(row)


def update_incident_review_status(
    review_id: int,
    new_status: str,
    reviewer_id: str,
    reviewer_role: str = "responder",
    comments: str = "",
) -> dict[str, Any] | None:
    """Update review status, reviewer info, and timestamp in incident_reviews table."""
    now_iso = datetime.now(timezone.utc).isoformat()
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            UPDATE incident_reviews
            SET status = ?, reviewer_id = ?, reviewer_role = ?, reviewer_comments = ?, updated_at = ?
            WHERE id = ?
            """,
            (new_status, reviewer_id, reviewer_role, comments, now_iso, review_id),
        )
        if cursor.rowcount == 0:
            return None
        conn.commit()

    return get_incident_review_by_id(review_id)


def add_review_comment(
    review_id: int,
    incident_id: int,
    author: str,
    author_role: str,
    comment: str,
) -> dict[str, Any]:
    """Append a human review comment to review_comments table."""
    now_iso = datetime.now(timezone.utc).isoformat()
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO review_comments (review_id, incident_id, author, author_role, comment, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (review_id, incident_id, author, author_role, comment, now_iso),
        )
        comment_id = cursor.lastrowid
        conn.commit()

    return {
        "id": comment_id,
        "review_id": review_id,
        "incident_id": incident_id,
        "author": author,
        "author_role": author_role,
        "comment": comment,
        "created_at": now_iso,
    }


def get_review_comments(review_id: int) -> list[dict[str, Any]]:
    """Retrieve chronological discussion/comment thread for an incident review."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM review_comments WHERE review_id = ? ORDER BY id ASC",
            (review_id,),
        )
        rows = cursor.fetchall()

    return [
        {
            "id": r["id"],
            "review_id": r["review_id"],
            "incident_id": r["incident_id"],
            "author": r["author"],
            "author_role": r["author_role"],
            "comment": r["comment"],
            "created_at": r["created_at"],
        }
        for r in rows
    ]


def _row_to_simulated_assignment(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "assignment_id": row["id"],
        "incident_id": row["incident_id"],
        "review_id": row["review_id"],
        "resource_id": row["resource_id"],
        "volunteer_id": row["volunteer_id"],
        "category": row["category"],
        "status": row["status"],
        "assigned_by": row["assigned_by"],
        "assigned_by_role": row["assigned_by_role"],
        "is_simulation": bool(row["is_simulation"]),
        "notes": row["notes"],
        "assignment_timestamp": row["assignment_timestamp"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def create_simulated_assignment(
    incident_id: int,
    review_id: int,
    resource_id: str | None,
    volunteer_id: int | None,
    category: str,
    status: str = "Proposed",
    assigned_by: str = "responder",
    assigned_by_role: str = "responder",
    notes: str = "",
) -> dict[str, Any]:
    """Persist a simulated resource or volunteer assignment."""
    now_iso = datetime.now(timezone.utc).isoformat()
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO simulated_assignments (
                incident_id, review_id, resource_id, volunteer_id, category,
                status, assigned_by, assigned_by_role, is_simulation, notes,
                assignment_timestamp, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?, ?)
            """,
            (
                incident_id,
                review_id,
                resource_id,
                volunteer_id,
                category,
                status,
                assigned_by,
                assigned_by_role,
                notes,
                now_iso,
                now_iso,
                now_iso,
            ),
        )
        assignment_id = cursor.lastrowid
        conn.commit()

    return get_simulated_assignment_by_id(assignment_id)  # type: ignore[return-value]


def get_simulated_assignment_by_id(assignment_id: int) -> dict[str, Any] | None:
    """Retrieve simulated assignment by its primary ID."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM simulated_assignments WHERE id = ?", (assignment_id,))
        row = cursor.fetchone()
    if not row:
        return None
    return _row_to_simulated_assignment(row)


def get_simulated_assignments(
    incident_id: int | None = None,
    status: str | None = None,
) -> list[dict[str, Any]]:
    """Retrieve simulated assignments with optional incident and status filters."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        query = "SELECT * FROM simulated_assignments WHERE 1=1"
        params: list[Any] = []

        if incident_id is not None:
            query += " AND incident_id = ?"
            params.append(incident_id)

        if status and status.lower() != "all":
            query += " AND LOWER(status) = LOWER(?)"
            params.append(status.strip())

        query += " ORDER BY id DESC"
        cursor.execute(query, params)
        rows = cursor.fetchall()

    return [_row_to_simulated_assignment(r) for r in rows]


def update_simulated_assignment_status(
    assignment_id: int,
    new_status: str,
    notes: str = "",
) -> dict[str, Any] | None:
    """Update simulated assignment operational status and notes."""
    now_iso = datetime.now(timezone.utc).isoformat()
    with get_db_connection() as conn:
        cursor = conn.cursor()
        if notes:
            cursor.execute(
                """
                UPDATE simulated_assignments
                SET status = ?, notes = ?, updated_at = ?
                WHERE id = ?
                """,
                (new_status, notes, now_iso, assignment_id),
            )
        else:
            cursor.execute(
                """
                UPDATE simulated_assignments
                SET status = ?, updated_at = ?
                WHERE id = ?
                """,
                (new_status, now_iso, assignment_id),
            )
        if cursor.rowcount == 0:
            return None
        conn.commit()

    return get_simulated_assignment_by_id(assignment_id)


def log_coordination_activity(
    incident_id: int,
    review_id: int | None,
    assignment_id: int | None,
    actor: str,
    actor_role: str,
    action: str,
    previous_status: str | None = None,
    new_status: str | None = None,
    comment: str = "",
) -> dict[str, Any]:
    """Append-only audit logging for coordination actions and state transitions."""
    now_iso = datetime.now(timezone.utc).isoformat()
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO coordination_activity_logs (
                incident_id, review_id, assignment_id, actor, actor_role,
                action, previous_status, new_status, comment, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                incident_id,
                review_id,
                assignment_id,
                actor,
                actor_role,
                action,
                previous_status,
                new_status,
                comment,
                now_iso,
            ),
        )
        log_id = cursor.lastrowid
        conn.commit()

    return {
        "id": log_id,
        "incident_id": incident_id,
        "review_id": review_id,
        "assignment_id": assignment_id,
        "actor": actor,
        "actor_role": actor_role,
        "action": action,
        "previous_status": previous_status,
        "new_status": new_status,
        "comment": comment,
        "created_at": now_iso,
    }


def get_coordination_activity_logs(
    incident_id: int | None = None,
    limit: int = 50,
    page: int = 1,
) -> dict[str, Any]:
    """Retrieve immutable chronological audit records for coordination activities."""
    page = max(1, page)
    limit = max(1, min(100, limit))
    offset = (page - 1) * limit

    with get_db_connection() as conn:
        cursor = conn.cursor()
        query = "SELECT * FROM coordination_activity_logs WHERE 1=1"
        count_query = "SELECT COUNT(*) FROM coordination_activity_logs WHERE 1=1"
        params: list[Any] = []

        if incident_id is not None:
            query += " AND incident_id = ?"
            count_query += " AND incident_id = ?"
            params.append(incident_id)

        cursor.execute(count_query, params)
        total_count = cursor.fetchone()[0]

        query += " ORDER BY id DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])
        cursor.execute(query, params)
        rows = cursor.fetchall()

    return {
        "items": [
            {
                "id": r["id"],
                "incident_id": r["incident_id"],
                "review_id": r["review_id"],
                "assignment_id": r["assignment_id"],
                "actor": r["actor"],
                "actor_role": r["actor_role"],
                "action": r["action"],
                "previous_status": r["previous_status"],
                "new_status": r["new_status"],
                "comment": r["comment"],
                "created_at": r["created_at"],
            }
            for r in rows
        ],
        "total": total_count,
        "page": page,
        "limit": limit,
        "pages": (total_count + limit - 1) // limit if total_count > 0 else 1,
    }


def get_coordination_summary_telemetry() -> dict[str, Any]:
    """Retrieve operational telemetry and aggregate statistics for the coordination center."""
    with get_db_connection() as conn:
        cursor = conn.cursor()

        cursor.execute("SELECT status, COUNT(*) FROM incident_reviews GROUP BY status")
        review_counts_raw = dict(cursor.fetchall())

        cursor.execute("SELECT status, COUNT(*) FROM simulated_assignments GROUP BY status")
        assignment_counts_raw = dict(cursor.fetchall())

        cursor.execute("SELECT LOWER(status), COUNT(*) FROM resources GROUP BY LOWER(status)")
        resource_counts_raw = dict(cursor.fetchall())

        cursor.execute("SELECT COUNT(*) FROM volunteers WHERE status = 'approved'")
        approved_volunteers = cursor.fetchone()[0]

    return {
        "reviews": {
            "pending_review": review_counts_raw.get("Pending Review", 0),
            "under_review": review_counts_raw.get("Under Review", 0),
            "approved": review_counts_raw.get("Approved", 0),
            "rejected": review_counts_raw.get("Rejected", 0),
            "needs_more_info": review_counts_raw.get("Needs More Information", 0),
            "total": sum(review_counts_raw.values()),
        },
        "assignments": {
            "proposed": assignment_counts_raw.get("Proposed", 0),
            "approved": assignment_counts_raw.get("Approved", 0),
            "assigned": assignment_counts_raw.get("Assigned", 0),
            "in_progress": assignment_counts_raw.get("In Progress", 0),
            "completed": assignment_counts_raw.get("Completed", 0),
            "cancelled": assignment_counts_raw.get("Cancelled", 0),
            "total": sum(assignment_counts_raw.values()),
            "active_simulated": (
                assignment_counts_raw.get("Proposed", 0)
                + assignment_counts_raw.get("Approved", 0)
                + assignment_counts_raw.get("Assigned", 0)
                + assignment_counts_raw.get("In Progress", 0)
            ),
        },
        "resources": {
            "available": resource_counts_raw.get("available", 0),
            "deployed": resource_counts_raw.get("deployed", 0),
            "maintenance": resource_counts_raw.get("maintenance", 0),
            "total": sum(resource_counts_raw.values()),
        },
        "volunteers": {
            "approved": approved_volunteers,
        },
        "disclaimer": (
            "NOTICE: Emergency Coordination Center operations and assignments are strictly SIMULATED "
            "for educational decision-support modeling. No real-world emergency personnel or apparatus are dispatched."
        ),
    }
