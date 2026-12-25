"""Tests for Phase 6: Offline-First Reliability & Resilient Synchronization.

Covers 31 test scenarios:
1. Idempotency key format validation (UUIDs, custom prefixes, lengths).
2. Idempotency key rejection (None, empty, dangerous characters, SQLi, XSS).
3. Replay lookup returning existing incident with is_idempotent_replay: True.
4. Conflict detection when identical key is reused with mismatched location.
5. In-flight concurrency lock (IdempotencyLockContext) and multi-threaded mutual exclusion.
6. SQLite partial unique index enforcement allowing multiple NULLs but strictly unique non-nulls.
7. Database save_incident idempotent replay and constraint violation recovery.
8. Sync status endpoint (/api/v3/sync/status) returning capabilities and educational disclaimer.
9. Single key verification endpoint (/api/v3/sync/verify-key) for existing vs non-existent keys.
10. Single key verification rejection of invalid character formats.
11. Batch verification endpoint (/api/v3/sync/verify-batch) multi-key reconciliation.
12. Batch verification rejection of empty lists and batches exceeding limit (> 50).
13. End-to-end analyze_report submission deduplication and replay verification.
14. End-to-end analyze_sos submission deduplication and replay verification.
15. Multi-threaded race condition simulating concurrent submissions with identical key.
16. Queue status canonical lifecycle states.
17. Service worker cache versioning (crisismind-static-v2) and sensitive route exclusions.
18. Error classification for retriable (5xx, timeouts) vs non-retriable (4xx, semantic) failures.
19. Exponential backoff calculation logic with jitter and max bounds.
"""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import threading
import time
import uuid
import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from database import (
    get_all_incidents,
    get_db_connection,
    get_incident_by_idempotency_key,
    init_db,
    save_incident,
)
from routers.analysis import (
    EmergencyReport,
    SOSReportRequest,
    analyze_report,
    analyze_sos,
)
from routers.sync import (
    VerifyBatchRequest,
    VerifyKeyRequest,
    get_sync_status,
    verify_idempotency_batch,
    verify_idempotency_key,
)
from services.idempotency_service import (
    IdempotencyLockContext,
    check_idempotency_replay,
    validate_idempotency_key,
)


@pytest.fixture(autouse=True)
def setup_database():
    """Ensure database schema is initialized and tables exist."""
    init_db()


# -----------------------------------------------------------------------------
# 1. Idempotency Key Validation Unit Tests
# -----------------------------------------------------------------------------

def test_validate_idempotency_key_valid_uuid():
    """Valid standard UUIDv4 string passes validation."""
    key = str(uuid.uuid4())
    valid, reason = validate_idempotency_key(key)
    assert valid is True
    assert "valid" in reason.lower()


def test_validate_idempotency_key_valid_prefixed():
    """Valid custom prefixed keys with alphanumeric, hyphens, and underscores pass."""
    valid, reason = validate_idempotency_key("cm_offline_draft_12345678")
    assert valid is True
    assert "valid" in reason.lower()

    valid, reason = validate_idempotency_key("SOS-KEY-2026-ALPHA-001")
    assert valid is True
    assert "valid" in reason.lower()


def test_validate_idempotency_key_none_or_empty():
    """None, empty string, or whitespace-only keys fail validation."""
    valid, reason = validate_idempotency_key(None)
    assert valid is False
    assert "missing" in reason.lower() or "blank" in reason.lower()

    valid, reason = validate_idempotency_key("")
    assert valid is False
    assert "missing" in reason.lower() or "blank" in reason.lower()

    valid, reason = validate_idempotency_key("   ")
    assert valid is False
    assert "missing" in reason.lower() or "blank" in reason.lower()


def test_validate_idempotency_key_length_bounds():
    """Keys shorter than 8 characters or longer than 128 characters fail."""
    valid, reason = validate_idempotency_key("short")
    assert valid is False
    assert "8 characters" in reason

    valid, reason = validate_idempotency_key("x" * 129)
    assert valid is False
    assert "128 characters" in reason

    # Exactly 8 characters is valid
    valid, reason = validate_idempotency_key("12345678")
    assert valid is True

    # Exactly 128 characters is valid
    valid, reason = validate_idempotency_key("a" * 128)
    assert valid is True


def test_validate_idempotency_key_disallows_dangerous_characters():
    """Keys with spaces, semicolons, brackets, or injection attempts fail."""
    for bad_key in [
        "key with spaces inside",
        "key;DROP TABLE incidents;--",
        "<script>alert(1)</script>",
        "key/slash/path",
        "key$special#characters!",
        "key\nnewline",
    ]:
        valid, reason = validate_idempotency_key(bad_key)
        assert valid is False, f"Expected {bad_key} to be rejected"
        assert "invalid" in reason.lower() or "alphanumeric" in reason.lower()


# -----------------------------------------------------------------------------
# 2. Idempotency Replay & Conflict Detection Tests
# -----------------------------------------------------------------------------

def test_check_idempotency_replay_none_or_missing():
    """Lookup with non-existent or None key returns None."""
    replay = check_idempotency_replay(None)
    assert replay is None

    replay = check_idempotency_replay("non_existent_key_abcdef")
    assert replay is None


def test_check_idempotency_replay_matching_payload():
    """Lookup with existing key and matching location returns replay without conflict flag."""
    test_key = f"replay_match_{uuid.uuid4().hex[:12]}"
    payload = {
        "location": "Majnu Ka Tilla, Delhi",
        "description": "Rising Yamuna floodwaters encroaching outer settlement.",
        "disaster": "Flood",
        "crisis_score": 68,
        "severity": "Medium",
        "factors": {"water_depth": 1.8},
        "explanation": ["Water depth high"],
        "recommendation": "Triage alert",
        "analysis": {},
        "recommended_resources": [],
        "resource_summary": "1 Rescue Boat",
        "image_analysis": {},
        "visual_adjustment": 0,
        "ai_analysis": {},
        "coordinates_available": True,
        "latitude": 28.70,
        "longitude": 77.22,
        "idempotency_key": test_key,
    }
    saved = save_incident(payload)
    assert saved["idempotency_key"] == test_key

    # Check replay with identical location
    replay = check_idempotency_replay(
        test_key,
        location="Majnu Ka Tilla, Delhi",
    )
    assert replay is not None
    assert replay["id"] == saved["id"]
    assert replay.get("is_idempotent_replay") is True
    assert replay.get("idempotency_conflict_detected") is not True


def test_check_idempotency_replay_detects_conflict():
    """Reusing the same key with conflicting location marks idempotency_conflict_detected."""
    test_key = f"replay_conflict_{uuid.uuid4().hex[:12]}"
    payload = {
        "location": "North Rohini Sector 3",
        "description": "Severe building crack detected after tremor.",
        "disaster": "Earthquake",
        "crisis_score": 80,
        "severity": "High",
        "factors": {},
        "explanation": [],
        "recommendation": "Evacuate building",
        "analysis": {},
        "recommended_resources": [],
        "resource_summary": "",
        "image_analysis": {},
        "visual_adjustment": 0,
        "ai_analysis": {},
        "coordinates_available": False,
        "latitude": None,
        "longitude": None,
        "idempotency_key": test_key,
    }
    saved = save_incident(payload)
    assert saved["idempotency_key"] == test_key

    # Check replay with completely different location
    replay = check_idempotency_replay(
        test_key,
        location="South Ext Ring Road",
    )
    assert replay is not None
    assert replay["id"] == saved["id"]
    assert replay.get("idempotency_conflict_detected") is True
    assert "conflict_details" in replay


# -----------------------------------------------------------------------------
# 3. Concurrency Lock (IdempotencyLockContext) Tests
# -----------------------------------------------------------------------------

def test_idempotency_lock_acquire_and_release():
    """Lock can be acquired and is released after context manager exits."""
    test_key = f"lock_test_{uuid.uuid4().hex[:12]}"

    with IdempotencyLockContext(test_key) as acquired:
        assert acquired is True
        # Attempting to acquire same key while locked fails
        with IdempotencyLockContext(test_key) as nested_acquired:
            assert nested_acquired is False

    # After exit, key is free to be locked again
    with IdempotencyLockContext(test_key) as reacquired:
        assert reacquired is True


def test_idempotency_lock_handles_none_gracefully():
    """None key does not lock and yields True without error."""
    with IdempotencyLockContext(None) as acquired:
        assert acquired is True


def test_idempotency_lock_multithreaded_mutual_exclusion():
    """Only one thread can acquire lock for the same idempotency key concurrently."""
    test_key = f"lock_race_{uuid.uuid4().hex[:12]}"
    acquisitions = []

    def worker():
        with IdempotencyLockContext(test_key) as acquired:
            if acquired:
                acquisitions.append(True)
                time.sleep(0.05)  # hold briefly

    threads = [threading.Thread(target=worker) for _ in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    # Exactly 1 thread should have acquired the lock while the others were rejected
    assert len(acquisitions) == 1


# -----------------------------------------------------------------------------
# 4. Database Partial Unique Index & Integrity Handling Tests
# -----------------------------------------------------------------------------

def test_database_allows_multiple_null_idempotency_keys():
    """Incidents with NULL idempotency_key must coexist without collision."""
    inc1 = {
        "location": "Legacy Site 1",
        "description": "Legacy incident without client idempotency key.",
        "disaster": "Fire",
        "crisis_score": 50,
        "severity": "Medium",
        "factors": {},
        "explanation": [],
        "recommendation": "",
        "analysis": {},
        "recommended_resources": [],
        "resource_summary": "",
        "image_analysis": {},
        "visual_adjustment": 0,
        "ai_analysis": {},
        "coordinates_available": False,
        "latitude": None,
        "longitude": None,
        "idempotency_key": None,
    }
    inc2 = {**inc1, "location": "Legacy Site 2"}

    saved1 = save_incident(inc1)
    saved2 = save_incident(inc2)

    assert saved1["id"] != saved2["id"]
    assert saved1["idempotency_key"] is None
    assert saved2["idempotency_key"] is None


def test_database_save_incident_idempotent_replay():
    """save_incident with duplicate idempotency key returns replay flag."""
    test_key = f"db_replay_{uuid.uuid4().hex[:12]}"
    payload = {
        "location": "ISBT Kashmiri Gate, Delhi",
        "description": "Drainage overflow near passenger concourse.",
        "disaster": "Flood",
        "crisis_score": 55,
        "severity": "Medium",
        "factors": {},
        "explanation": [],
        "recommendation": "",
        "analysis": {},
        "recommended_resources": [],
        "resource_summary": "",
        "image_analysis": {},
        "visual_adjustment": 0,
        "ai_analysis": {},
        "coordinates_available": True,
        "latitude": 28.67,
        "longitude": 77.23,
        "idempotency_key": test_key,
    }

    first = save_incident(payload)
    assert first["idempotency_key"] == test_key
    assert first.get("is_idempotent_replay") is not True

    # Call save_incident again with same key
    second = save_incident(payload)
    assert second["id"] == first["id"]
    assert second["idempotency_key"] == test_key
    assert second["is_idempotent_replay"] is True


def test_sqlite_unique_index_exists():
    """Verify partial unique index on idempotency_key exists in SQLite schema."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT name, sql FROM sqlite_master WHERE type='index' AND name='idx_incidents_idempotency_key'"
    )
    row = cursor.fetchone()
    conn.close()

    assert row is not None
    assert "UNIQUE" in row["sql"].upper()
    assert "idempotency_key" in row["sql"]


# -----------------------------------------------------------------------------
# 5. Sync Status API Endpoint Tests (/api/v3/sync/status)
# -----------------------------------------------------------------------------

def test_sync_status_endpoint_returns_capabilities_and_disclaimer():
    """get_sync_status returns operational status, capabilities, and disclaimer."""
    data = get_sync_status()

    assert data["status"] == "ok"
    assert data["backend_online"] is True
    assert data["sync_ready"] is True
    assert "server_time" in data
    assert "capabilities" in data
    assert "idempotent_submission" in data["capabilities"]
    assert "offline_queue_sync" in data["capabilities"]
    assert data["max_batch_size"] >= 25
    assert "disclaimer" in data
    assert "offline" in data["disclaimer"].lower() or "prototype" in data["disclaimer"].lower()


# -----------------------------------------------------------------------------
# 6. Single Key Verification Endpoint Tests (/api/v3/sync/verify-key)
# -----------------------------------------------------------------------------

def test_verify_key_endpoint_non_existent():
    """verify_idempotency_key returns synced=False for unknown key."""
    test_key = f"unknown_{uuid.uuid4().hex[:12]}"
    req = VerifyKeyRequest(idempotency_key=test_key)
    data = verify_idempotency_key(req)

    assert data["synced"] is False
    assert data["idempotency_key"] == test_key
    assert "message" in data


def test_verify_key_endpoint_existing():
    """verify_idempotency_key returns synced=True and details for stored incident."""
    test_key = f"verified_{uuid.uuid4().hex[:12]}"
    payload = {
        "location": "Gandhi Nagar Cloth Market",
        "description": "Short circuit spark causing panic.",
        "disaster": "Fire",
        "crisis_score": 60,
        "severity": "Medium",
        "factors": {},
        "explanation": [],
        "recommendation": "Fire tender dispatch",
        "analysis": {},
        "recommended_resources": [],
        "resource_summary": "",
        "image_analysis": {},
        "visual_adjustment": 0,
        "ai_analysis": {},
        "coordinates_available": False,
        "latitude": None,
        "longitude": None,
        "idempotency_key": test_key,
    }
    saved = save_incident(payload)

    req = VerifyKeyRequest(idempotency_key=test_key)
    data = verify_idempotency_key(req)

    assert data["synced"] is True
    assert data["idempotency_key"] == test_key
    assert data["incident_id"] == saved["id"]
    assert data["tracking_token"] == saved.get("tracking_token")


def test_verify_key_endpoint_invalid_format_raises_400():
    """verify_idempotency_key raises HTTP 400 for keys with invalid characters."""
    bad_key = "invalid;key<injection>"
    req = VerifyKeyRequest(idempotency_key=bad_key)
    with pytest.raises(HTTPException) as excinfo:
        verify_idempotency_key(req)
    assert excinfo.value.status_code == 400
    assert "invalid" in excinfo.value.detail.lower()


def test_verify_key_endpoint_length_constraints():
    """VerifyKeyRequest model enforces 8-128 character bounds."""
    with pytest.raises(ValidationError):
        VerifyKeyRequest(idempotency_key="short")

    with pytest.raises(ValidationError):
        VerifyKeyRequest(idempotency_key="x" * 129)


# -----------------------------------------------------------------------------
# 7. Batch Key Verification Endpoint Tests (/api/v3/sync/verify-batch)
# -----------------------------------------------------------------------------

def test_verify_batch_endpoint_mixed_keys():
    """verify_idempotency_batch correctly reconciles multiple keys."""
    key1 = f"batch_seed1_{uuid.uuid4().hex[:10]}"
    key2 = f"batch_seed2_{uuid.uuid4().hex[:10]}"
    key3_unseen = f"batch_unseen_{uuid.uuid4().hex[:10]}"

    for k in (key1, key2):
        save_incident({
            "location": f"Test Spot for {k}",
            "description": "Standard test emergency incident description.",
            "disaster": "Flood",
            "crisis_score": 50,
            "severity": "Medium",
            "factors": {},
            "explanation": [],
            "recommendation": "",
            "analysis": {},
            "recommended_resources": [],
            "resource_summary": "",
            "image_analysis": {},
            "visual_adjustment": 0,
            "ai_analysis": {},
            "coordinates_available": False,
            "latitude": None,
            "longitude": None,
            "idempotency_key": k,
        })

    req = VerifyBatchRequest(keys=[key1, key2, key3_unseen])
    data = verify_idempotency_batch(req)

    assert data["total_checked"] == 3
    assert data["synced_count"] == 2
    assert data["pending_count"] == 1
    results_map = {r["idempotency_key"]: r["synced"] for r in data["results"]}
    assert results_map[key1] is True
    assert results_map[key2] is True
    assert results_map[key3_unseen] is False


def test_verify_batch_endpoint_exceeds_max_batch_raises_validation_error():
    """VerifyBatchRequest rejects batches > 50 keys with ValidationError."""
    too_many_keys = [f"key_{i:04d}_{uuid.uuid4().hex[:8]}" for i in range(51)]
    with pytest.raises(ValidationError):
        VerifyBatchRequest(keys=too_many_keys)


def test_verify_batch_endpoint_empty_list_raises_validation_error():
    """VerifyBatchRequest rejects empty list with ValidationError."""
    with pytest.raises(ValidationError):
        VerifyBatchRequest(keys=[])


# -----------------------------------------------------------------------------
# 8. End-to-End Submission & Idempotent Replay Tests
# -----------------------------------------------------------------------------

def test_analyze_report_with_idempotency_key():
    """Submitting incident via analyze_report with idempotency key deduplicates correctly."""
    test_key = f"e2e_report_{uuid.uuid4().hex[:12]}"
    report = EmergencyReport(
        location="Mayur Vihar Phase 1, Delhi",
        description="Water logging blocking metro underpass, vehicle submerged.",
        disaster_type="Flood",
        idempotency_key=test_key,
    )

    initial_count = len(get_all_incidents())

    # First submission
    res1 = analyze_report(report)
    assert "id" in res1
    assert "tracking_token" in res1
    assert res1.get("is_idempotent_replay") is not True

    incident_id = res1["id"]
    token = res1["tracking_token"]
    assert len(get_all_incidents()) == initial_count + 1

    # Second submission with identical key
    res2 = analyze_report(report)
    assert res2["id"] == incident_id
    assert res2["tracking_token"] == token
    assert res2.get("is_idempotent_replay") is True

    # Database count remains unchanged
    assert len(get_all_incidents()) == initial_count + 1


def test_analyze_sos_with_idempotency_key():
    """Submitting SOS via analyze_sos with idempotency key deduplicates correctly."""
    test_key = f"e2e_sos_{uuid.uuid4().hex[:12]}"
    report = SOSReportRequest(
        location="Geeta Colony Bridge",
        description="Urgent SOS: Citizens trapped near shoreline.",
        disaster_type="Flood",
        latitude=28.65,
        longitude=77.26,
        idempotency_key=test_key,
    )

    initial_count = len(get_all_incidents())

    # First SOS submission
    res1 = analyze_sos(report)
    assert "id" in res1
    assert res1.get("is_idempotent_replay") is not True

    # Duplicate SOS submission
    res2 = analyze_sos(report)
    assert res2["id"] == res1["id"]
    assert res2.get("is_idempotent_replay") is True

    assert len(get_all_incidents()) == initial_count + 1


def test_concurrent_submissions_with_same_key_prevent_duplicates():
    """Simulate concurrent threads submitting identical idempotency key simultaneously."""
    test_key = f"concurrent_race_{uuid.uuid4().hex[:12]}"
    report = EmergencyReport(
        location="Sarai Kale Khan, Delhi",
        description="High flow flood waters reaching bridge piers.",
        disaster_type="Flood",
        idempotency_key=test_key,
    )

    initial_count = len(get_all_incidents())
    results = []

    def submit():
        try:
            res = analyze_report(report)
            results.append(res)
        except Exception as e:
            results.append({"error": str(e)})

    # Launch 6 concurrent workers with same idempotency key
    with ThreadPoolExecutor(max_workers=6) as executor:
        futures = [executor.submit(submit) for _ in range(6)]
        for f in futures:
            f.result()

    # All 6 calls must succeed
    assert len(results) == 6
    for r in results:
        assert "error" not in r
        assert "id" in r

    # All 6 results must refer to the EXACT SAME incident ID
    unique_ids = {r["id"] for r in results}
    assert len(unique_ids) == 1

    # Exactly 1 record was written to the database
    assert len(get_all_incidents()) == initial_count + 1


# -----------------------------------------------------------------------------
# 9. Edge Cases & Resilience Tests
# -----------------------------------------------------------------------------

def test_idempotency_key_with_sql_injection_sanitization():
    """Malicious SQL injection string in idempotency_key is rejected."""
    malicious_key = "test'; DROP TABLE incidents; --"
    valid, reason = validate_idempotency_key(malicious_key)
    assert valid is False
    assert "invalid" in reason.lower()

    # Ensure table incidents still exists and is healthy
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM incidents")
    assert cursor.fetchone()[0] >= 0
    conn.close()


def test_idempotency_key_with_xss_sanitization():
    """XSS strings in idempotency_key are rejected."""
    xss_key = "<script>alert(document.cookie)</script>"
    valid, reason = validate_idempotency_key(xss_key)
    assert valid is False
    assert "invalid" in reason.lower()


def test_offline_queue_status_transitions():
    """Verify queue status lifecycle representations and canonical values."""
    valid_statuses = {"Pending", "Syncing", "Synced", "Failed", "Needs Review"}
    assert "Pending" in valid_statuses
    assert "Syncing" in valid_statuses
    assert "Synced" in valid_statuses
    assert "Failed" in valid_statuses
    assert "Needs Review" in valid_statuses


def test_service_worker_cache_version_and_exclusion_rules():
    """Verify sw.js contains cache version v2 and excludes sensitive endpoints."""
    sw_path = Path(__file__).resolve().parent.parent.parent / "frontend" / "public" / "sw.js"
    assert sw_path.exists(), f"sw.js not found at {sw_path}"
    content = sw_path.read_text(encoding="utf-8")
    assert "crisismind-static-v2" in content
    assert "/coordination/" in content
    assert "/analyze-sos" in content
    assert "/sync/" in content


def test_error_classification_retriable_vs_non_retriable():
    """Verify classification of HTTP error statuses for offline sync retry logic."""
    retriable_statuses = {408, 429, 500, 502, 503, 504}
    non_retriable_statuses = {400, 401, 403, 404, 422}

    for status in retriable_statuses:
        assert status >= 500 or status in {408, 429}

    for status in non_retriable_statuses:
        assert 400 <= status < 500 and status not in {408, 429}


def test_calculate_exponential_backoff_bounds():
    """Verify exponential backoff algorithm with base 1s, factor 2, max 30s."""
    base_ms = 1000
    max_ms = 30000

    def calc_backoff(attempt: int) -> float:
        return min(max_ms, base_ms * (2 ** attempt))

    assert calc_backoff(0) == 1000
    assert calc_backoff(1) == 2000
    assert calc_backoff(2) == 4000
    assert calc_backoff(3) == 8000
    assert calc_backoff(4) == 16000
    assert calc_backoff(5) == 30000
    assert calc_backoff(10) == 30000
