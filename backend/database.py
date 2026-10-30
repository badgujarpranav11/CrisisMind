"""SQLite database service for persistent incidents and simulated resources."""

from datetime import datetime, timezone
import json
import os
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
    """Initialize database tables and seed simulated emergency resources."""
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
                created_at TEXT NOT NULL
            )
        """)

        incident_columns = {column[1] for column in cursor.execute("PRAGMA table_info(incidents)")}
        if "coordinates_available" not in incident_columns:
            cursor.execute("ALTER TABLE incidents ADD COLUMN coordinates_available INTEGER NOT NULL DEFAULT 0")
        if "ai_analysis" not in incident_columns:
            cursor.execute("ALTER TABLE incidents ADD COLUMN ai_analysis TEXT NOT NULL DEFAULT '{}'")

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
            # Keep the legacy database schema populated while withholding unmappable
            # coordinates from the API response and live map.
            latitude, longitude = calculate_demo_coordinates(incident_count)
        created_at = datetime.now(timezone.utc).isoformat()

        cursor.execute(
            """
            INSERT INTO incidents (
                location, latitude, longitude, description, disaster, crisis_score,
                severity, factors, explanation, recommendation, analysis,
                recommended_resources, resource_summary, image_analysis,
                visual_adjustment, ai_analysis, coordinates_available, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
    saved["created_at"] = created_at
    return saved


def get_all_incidents() -> list[dict[str, Any]]:
    """Retrieve all persisted incidents ordered by creation time descending."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM incidents ORDER BY id DESC")
        rows = cursor.fetchall()

    incidents = []
    for row in rows:
        incidents.append({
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
            "created_at": row["created_at"],
        })
    return incidents


def get_all_resources() -> list[dict[str, Any]]:
    """Retrieve all stored simulated resources."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM resources ORDER BY id ASC")
        rows = cursor.fetchall()

    resources = []
    for row in rows:
        resources.append({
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
        })
    return resources


def get_incident_by_id(incident_id: int) -> dict[str, Any] | None:
    """Retrieve a single stored incident by ID."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM incidents WHERE id = ?", (incident_id,))
        row = cursor.fetchone()

    if row is None:
        return None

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
        "created_at": row["created_at"],
    }
