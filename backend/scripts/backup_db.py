#!/usr/bin/env python3
"""CrisisMind 3.0 - Online SQLite Database Backup Script (Phase 8).

Uses SQLite's native online backup API (sqlite3.Connection.backup)
to create consistent, point-in-time snapshots of the database
without locking writers or crashing active HTTP services.
"""

import argparse
from datetime import datetime, timezone
import hashlib
import os
from pathlib import Path
import sqlite3
import sys
from typing import Any


def calculate_sha256(filepath: Path) -> str:
    """Compute SHA-256 hash of a file for integrity verification."""
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def backup_database(
    source_path: Path,
    dest_dir: Path,
    pages_per_step: int = 100,
) -> dict[str, Any]:
    """Execute an atomic online backup of the SQLite database.
    
    Returns verification metadata dictionary.
    """
    if not source_path.exists():
        raise FileNotFoundError(f"Source database not found: {source_path}")

    dest_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    backup_filename = f"crisismind_backup_{timestamp}.db"
    backup_path = dest_dir / backup_filename

    # Step 1: Open source in read-only / WAL mode and destination in read-write mode
    src_conn = sqlite3.connect(f"file:{source_path.resolve()}?mode=ro", uri=True)
    dest_conn = sqlite3.connect(backup_path)

    try:
        # Step 2: Use native SQLite online backup API
        with dest_conn:
            src_conn.backup(dest_conn, pages=pages_per_step)
    finally:
        src_conn.close()
        dest_conn.close()

    # Step 3: Verify the backup copy
    verify_conn = sqlite3.connect(backup_path)
    try:
        cursor = verify_conn.cursor()
        cursor.execute("PRAGMA integrity_check;")
        integrity_row = cursor.fetchone()
        integrity_ok = integrity_row and integrity_row[0] == "ok"

        cursor.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table';")
        table_count = cursor.fetchone()[0]

        counts = {}
        for table in ["incidents", "incident_reviews", "resources", "volunteers", "users"]:
            try:
                cursor.execute(f"SELECT COUNT(*) FROM {table}")
                counts[table] = cursor.fetchone()[0]
            except sqlite3.OperationalError:
                pass
    finally:
        verify_conn.close()

    file_size_bytes = backup_path.stat().st_size
    sha256 = calculate_sha256(backup_path)

    return {
        "success": integrity_ok,
        "backup_path": str(backup_path.resolve()),
        "backup_filename": backup_filename,
        "file_size_bytes": file_size_bytes,
        "sha256": sha256,
        "integrity_check": "ok" if integrity_ok else "failed",
        "tables_verified": table_count,
        "record_counts": counts,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="CrisisMind SQLite Online Backup Utility")
    default_src = Path(os.getenv("CRISIS_DB_PATH", Path(__file__).resolve().parent.parent / "crisismind.db"))
    default_dest = Path(__file__).resolve().parent.parent / "backups"

    parser.add_argument("--source", type=Path, default=default_src, help="Path to source SQLite database")
    parser.add_argument("--dest-dir", type=Path, default=default_dest, help="Directory to store backup files")
    parser.add_argument("--quiet", action="store_true", help="Minimal console output")
    args = parser.parse_args()

    try:
        result = backup_database(args.source, args.dest_dir)
        if not args.quiet:
            print(f"[OK] Database backup created successfully:")
            print(f"     Path:      {result['backup_path']}")
            print(f"     Size:      {result['file_size_bytes']:,} bytes")
            print(f"     SHA256:    {result['sha256']}")
            print(f"     Integrity: {result['integrity_check']}")
            print(f"     Tables:    {result['tables_verified']}")
            print(f"     Records:   {result['record_counts']}")
        sys.exit(0 if result["success"] else 1)
    except Exception as exc:
        print(f"[ERROR] Backup failed: {exc}", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
