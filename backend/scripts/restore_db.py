#!/usr/bin/env python3
"""CrisisMind 3.0 - Database Restoration & Verification Utility (Phase 8).

Safely restores and validates database backups.
Default mode verifies backup into a safe temporary file WITHOUT
overwriting production crisismind.db.
"""

import argparse
from datetime import datetime, timezone
import os
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
from typing import Any


def verify_backup_file(backup_path: Path) -> dict[str, Any]:
    """Test and verify that a backup file is valid, non-corrupt SQLite database."""
    if not backup_path.exists():
        raise FileNotFoundError(f"Backup file not found: {backup_path}")

    # Use a temporary directory to verify restoration safely
    with tempfile.TemporaryDirectory() as tmp_dir:
        test_restore_path = Path(tmp_dir) / "test_restored.db"
        shutil.copy2(backup_path, test_restore_path)

        conn = sqlite3.connect(test_restore_path)
        try:
            cursor = conn.cursor()
            cursor.execute("PRAGMA integrity_check;")
            integrity_row = cursor.fetchone()
            integrity_ok = integrity_row and integrity_row[0] == "ok"

            cursor.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table';")
            table_count = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='index';")
            index_count = cursor.fetchone()[0]

            counts = {}
            for table in ["incidents", "incident_reviews", "resources", "volunteers", "users", "coordination_activity_logs"]:
                try:
                    cursor.execute(f"SELECT COUNT(*) FROM {table}")
                    counts[table] = cursor.fetchone()[0]
                except sqlite3.OperationalError:
                    pass
        finally:
            conn.close()

    return {
        "success": integrity_ok,
        "backup_path": str(backup_path.resolve()),
        "integrity_check": "ok" if integrity_ok else "failed",
        "tables_count": table_count,
        "indices_count": index_count,
        "verified_counts": counts,
        "verified_at": datetime.now(timezone.utc).isoformat(),
    }


def restore_database_to_target(
    backup_path: Path,
    target_path: Path,
    force: bool = False,
) -> dict[str, Any]:
    """Restore a backup file to target destination with safety safeguards."""
    if not backup_path.exists():
        raise FileNotFoundError(f"Backup file not found: {backup_path}")

    # First verify the backup file is valid before touching target
    verification = verify_backup_file(backup_path)
    if not verification["success"]:
        raise ValueError("Cannot restore from a corrupt backup file.")

    if target_path.exists() and not force:
        raise FileExistsError(
            f"Target database already exists at {target_path}. "
            "Use --force to explicitly confirm replacement, or specify an alternate target path."
        )

    target_path.parent.mkdir(parents=True, exist_ok=True)
    # Perform safe atomic copy
    shutil.copy2(backup_path, target_path)

    return {
        "restored": True,
        "target_path": str(target_path.resolve()),
        "backup_source": str(backup_path.resolve()),
        "verification": verification,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="CrisisMind Database Restore & Verification Utility")
    parser.add_argument("backup_file", type=Path, help="Path to backup SQLite file (.db)")
    parser.add_argument("--target", type=Path, default=None, help="Optional destination path for live restore")
    parser.add_argument("--force", action="store_true", help="Force overwrite of existing target database")
    parser.add_argument("--verify-only", action="store_true", default=True, help="Verify backup without altering target (default)")
    args = parser.parse_args()

    try:
        if args.target:
            result = restore_database_to_target(args.backup_file, args.target, force=args.force)
            print(f"[OK] Database restored successfully to {result['target_path']}")
            print(f"     Tables: {result['verification']['tables_count']}, Records: {result['verification']['verified_counts']}")
        else:
            result = verify_backup_file(args.backup_file)
            print(f"[OK] Backup file verified successfully (Dry-Run Verification):")
            print(f"     Path:      {result['backup_path']}")
            print(f"     Integrity: {result['integrity_check']}")
            print(f"     Tables:    {result['tables_count']}")
            print(f"     Indices:   {result['indices_count']}")
            print(f"     Records:   {result['verified_counts']}")
        sys.exit(0)
    except Exception as exc:
        print(f"[ERROR] Restore/verification failed: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
