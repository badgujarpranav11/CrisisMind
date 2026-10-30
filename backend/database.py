"""SQLite database service for persistent incidents, simulated resources, and users."""

from datetime import datetime, timezone
import json
import os
import secrets
import sqlite3
from typing import Any

from services.resource_recommender import SIMULATED_RESOURCES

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
    conn = sqlite3.connect(DB_FILE_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Initialize database tables, seed simulated emergency resources, and seed default responders."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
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

        # Seed simulated resources if resources table is empty
        cursor.execute("SELECT COUNT(*) FROM resources")
        resource_count = cursor.fetchone()[0]
        if resource_count == 0:
            for res in SIMULATED_RESOURCES:
                cursor.execute(
                    """
                    INSERT INTO resources (id, name, type, latitude, longitude, status, capacity)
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

        conn.commit()


def calculate_demo_coordinates(index: int) -> tuple[float, float]:
    """Generate consistent demo coordinates around central benchmark point."""
    lat_offset, lon_offset = DEMO_COORDINATE_OFFSETS[index % len(DEMO_COORDINATE_OFFSETS)]
    return 28.6139 + lat_offset, 77.209 + lon_offset


def save_incident(data: dict[str, Any]) -> dict[str, Any]:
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
        tracking_token = str(data.get("tracking_token") or f"CM-{secrets.token_hex(6).upper()}").strip()

        cursor.execute(
            """
            INSERT INTO incidents (
                location, latitude, longitude, description, disaster, crisis_score,
                severity, factors, explanation, recommendation, analysis,
                recommended_resources, resource_summary, image_analysis,
                visual_adjustment, ai_analysis, coordinates_available,
                status, tracking_token, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                data["location"],
                latitude,
                longitude,
                data["description"],
                data["disaster"],
                data["crisis_score"],
                data["severity"],
                json.dumps(data["factors"]),
                json.dumps(data["explanation"]),
                data["recommendation"],
                json.dumps(data["analysis"]),
                json.dumps(data["recommended_resources"]),
                data["resource_summary"],
                json.dumps(data["image_analysis"]),
                data["visual_adjustment"],
                json.dumps(data["ai_analysis"]),
                int(coordinates_available),
                status,
                tracking_token,
                created_at,
            ),
        )
        incident_id = cursor.lastrowid
        conn.commit()

    saved = dict(data)
    saved["incident_id"] = incident_id
    saved["id"] = incident_id
    saved["latitude"] = latitude if coordinates_available else None
    saved["longitude"] = longitude if coordinates_available else None
    saved["coordinates_available"] = coordinates_available
    saved["status"] = status
    saved["tracking_token"] = tracking_token
    saved["created_at"] = created_at
    return saved


def _row_to_incident(row: sqlite3.Row) -> dict[str, Any]:
    row_keys = row.keys()
    status = row["status"] if "status" in row_keys else "reported"
    tracking_token = row["tracking_token"] if "tracking_token" in row_keys else ""
    cluster_id = row["cluster_id"] if "cluster_id" in row_keys else None
    cluster_status = row["cluster_status"] if "cluster_status" in row_keys else "unassigned"
    cluster_match_confidence = row["cluster_match_confidence"] if "cluster_match_confidence" in row_keys else 0.0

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
        "cluster_id": cluster_id,
        "cluster_status": cluster_status,
        "cluster_match_confidence": float(cluster_match_confidence),
        "created_at": row["created_at"],
    }


def get_all_incidents(severity_filter: str | None = None, status_filter: str | None = None) -> list[dict[str, Any]]:
    """Retrieve persisted incidents with optional severity or status filtering."""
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
