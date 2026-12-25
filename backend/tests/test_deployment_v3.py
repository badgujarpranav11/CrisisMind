"""CrisisMind 3.0 - Phase 8 Deployment & Pilot Readiness Unit Tests.

Covers:
1. Production configuration validation (CRISIS_SECRET_KEY, CRISIS_ADMIN_KEY).
2. CORS allowed origins parsing and production wildcard restriction.
3. Database online backup utility execution and integrity verification.
4. Database restoration dry-run verification using isolated temporary paths.
5. Overwrite protection preventing accidental destruction of live databases.
6. Environment template verification ensuring no real secrets in .env.example files.
"""

import os
from pathlib import Path
import sqlite3
import tempfile
from unittest import mock
import pytest

from main import get_cors_allowed_origins
from scripts.backup_db import backup_database, calculate_sha256
from scripts.restore_db import restore_database_to_target, verify_backup_file
from security import (
    INSECURE_DEMO_SECRET,
    INSECURE_DEV_ADMIN_KEY,
    validate_production_security,
)


# -----------------------------------------------------------------------------
# 1. Production Security & Secret Validation Tests
# -----------------------------------------------------------------------------

def test_production_security_fails_with_insecure_demo_secret():
    """validate_production_security must raise RuntimeError if demo secret is used in production."""
    with mock.patch.dict(os.environ, {"CRISIS_ENV": "production", "CRISIS_SECRET_KEY": INSECURE_DEMO_SECRET}):
        with pytest.raises(RuntimeError) as excinfo:
            validate_production_security()
        assert "CRITICAL SECURITY CONFIGURATION ERROR" in str(excinfo.value)
        assert "CRISIS_SECRET_KEY" in str(excinfo.value)


def test_production_security_fails_with_short_secret():
    """validate_production_security must raise RuntimeError if secret is under 32 chars."""
    with mock.patch.dict(os.environ, {"CRISIS_ENV": "production", "CRISIS_SECRET_KEY": "short_secret_key_123"}):
        with pytest.raises(RuntimeError) as excinfo:
            validate_production_security()
        assert "32 characters" in str(excinfo.value)


def test_production_security_succeeds_with_high_entropy_secret():
    """validate_production_security passes when 32+ char high-entropy secret is supplied."""
    valid_secret = "a" * 32
    with mock.patch.dict(os.environ, {"CRISIS_ENV": "production", "CRISIS_SECRET_KEY": valid_secret, "CRISIS_ADMIN_KEY": ""}):
        # Must not raise
        validate_production_security()


def test_cors_production_wildcard_rejected():
    """Wildcard '*' in CORS origins must be rejected in production mode."""
    with mock.patch.dict(os.environ, {"CRISIS_ENV": "production", "CRISIS_ALLOWED_ORIGINS": "*"}):
        with pytest.raises(RuntimeError) as excinfo:
            get_cors_allowed_origins()
        assert "Wildcard '*'" in str(excinfo.value)


def test_cors_parses_comma_separated_origins():
    """get_cors_allowed_origins properly parses and trims comma-separated URLs."""
    with mock.patch.dict(
        os.environ,
        {"CRISIS_ENV": "development", "CRISIS_ALLOWED_ORIGINS": "https://crisismind.org, https://command.org "},
    ):
        origins = get_cors_allowed_origins()
        assert origins == ["https://crisismind.org", "https://command.org"]


# -----------------------------------------------------------------------------
# 2. Database Backup & Verification Tests
# -----------------------------------------------------------------------------

def test_online_backup_creation_and_integrity():
    """backup_database creates valid point-in-time copy and returns valid SHA256 and integrity."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        src_db = tmp_path / "test_source.db"
        backup_dir = tmp_path / "backups"

        # Initialize mock source database with sample data
        conn = sqlite3.connect(src_db)
        cursor = conn.cursor()
        cursor.execute("CREATE TABLE incidents (id INTEGER PRIMARY KEY, location TEXT);")
        cursor.execute("INSERT INTO incidents (location) VALUES ('Connaught Place');")
        cursor.execute("INSERT INTO incidents (location) VALUES ('Yamuna Bazar');")
        conn.commit()
        conn.close()

        # Run online backup
        meta = backup_database(src_db, backup_dir)

        assert meta["success"] is True
        assert meta["integrity_check"] == "ok"
        assert meta["tables_verified"] == 1
        assert meta["record_counts"]["incidents"] == 2
        assert Path(meta["backup_path"]).exists()
        assert len(meta["sha256"]) == 64


def test_restore_verification_dry_run_does_not_alter_original():
    """verify_backup_file verifies backup integrity in isolated tempdir without touching target."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        src_db = tmp_path / "original.db"

        conn = sqlite3.connect(src_db)
        cursor = conn.cursor()
        cursor.execute("CREATE TABLE test_data (id INT, val TEXT);")
        cursor.execute("INSERT INTO test_data VALUES (1, 'demo');")
        conn.commit()
        conn.close()

        # Dry-run verify
        res = verify_backup_file(src_db)
        assert res["success"] is True
        assert res["integrity_check"] == "ok"
        assert res["tables_count"] == 1

        # Original database remains completely intact
        check_conn = sqlite3.connect(src_db)
        count = check_conn.cursor().execute("SELECT COUNT(*) FROM test_data;").fetchone()[0]
        check_conn.close()
        assert count == 1


def test_restore_database_overwrite_protection():
    """restore_database_to_target raises FileExistsError if target exists and force=False."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        backup_file = tmp_path / "backup.db"
        target_file = tmp_path / "live.db"

        # Create valid backup
        conn = sqlite3.connect(backup_file)
        conn.execute("CREATE TABLE t (x INT);")
        conn.commit()
        conn.close()

        # Create existing target
        target_file.touch()

        # Attempt restore without force -> must raise FileExistsError
        with pytest.raises(FileExistsError):
            restore_database_to_target(backup_file, target_file, force=False)

        # With force=True -> succeeds
        res = restore_database_to_target(backup_file, target_file, force=True)
        assert res["restored"] is True


# -----------------------------------------------------------------------------
# 3. Environment & Configuration Sanitization Tests
# -----------------------------------------------------------------------------

def test_backend_env_example_has_no_committed_secrets():
    """Verify backend/.env.example template does not contain hardcoded production secrets."""
    env_example_path = Path(__file__).resolve().parent.parent / ".env.example"
    assert env_example_path.exists()
    content = env_example_path.read_text(encoding="utf-8")

    # Lines with keys must be blank in the template
    for line in content.splitlines():
        line = line.strip()
        if line.startswith("CRISIS_SECRET_KEY="):
            assert line == "CRISIS_SECRET_KEY="
        if line.startswith("GEMINI_API_KEY="):
            assert line == "GEMINI_API_KEY="
        if line.startswith("CRISIS_ADMIN_KEY="):
            assert line == "CRISIS_ADMIN_KEY="


def test_frontend_env_example_has_no_committed_secrets():
    """Verify frontend/.env.example template contains no secrets."""
    env_example_path = Path(__file__).resolve().parent.parent.parent / "frontend" / ".env.example"
    assert env_example_path.exists()
    content = env_example_path.read_text(encoding="utf-8")
    assert "VITE_API_BASE_URL=" in content
    assert "VITE_WS_URL=" in content
    assert "CRISIS_SECRET_KEY" not in content  # Secret keys must never exist in frontend templates
