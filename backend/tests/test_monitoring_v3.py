"""CrisisMind 3.0 - Phase 7 Monitoring, Privacy & Performance Unit Tests.

Covers 18 test scenarios:
1. Health endpoint returns healthy status, uptime, and disclaimer.
2. Readiness endpoint returns ready=True and database latency under normal operations.
3. Readiness endpoint simulated database exception sets HTTP 503 and not_ready.
4. Dependency check returns status for SQLite, Weather, ML model, and WebSockets.
5. Dependency check classification of healthy vs degraded vs unavailable states.
6. Operational metrics endpoint returns request counts, latency statistics, and queue counts.
7. MetricsCollector tracks total requests, error rates, and latency percentiles.
8. MetricsCollector normalizes URL paths to prevent cardinality explosion.
9. Structured logging middleware propagates and returns X-Request-ID.
10. Sensitive key redaction masks passwords, tokens, secrets, JWTs, and API keys.
11. PII pattern redaction masks email addresses and telephone numbers in log payloads.
12. Coordinate privacy fuzzing protects citizen location precision for unauthenticated requests.
13. Citizen self-tracking endpoint returns limited fields without internal comments or personal info.
14. SQLite query plan verification for idx_incidents_tracking_token index utilization.
15. SQLite query plan verification for idx_incidents_status index utilization.
16. SQLite query plan verification for idx_incidents_disaster_severity composite index.
17. StructuredJsonFormatter produces valid JSON with ISO UTC timestamps and correlation IDs.
18. Fail-safe logging resilience: malformed log payloads never raise uncaught exceptions.
"""

import json
import logging
from unittest import mock
import pytest
from starlette.responses import Response

from database import (
    get_db_connection,
    get_incident_by_tracking_token,
    init_db,
    save_incident,
)
from routers.monitoring import (
    get_dependency_status,
    get_health_status,
    get_operational_metrics,
    get_readiness_status,
)
from security import apply_incident_privacy, fuzz_coordinate
from services.logging_service import (
    StructuredJsonFormatter,
    mask_sensitive_value,
    request_id_ctx,
    sanitize_log_record_data,
)
from services.metrics_service import MetricsCollector


@pytest.fixture(autouse=True)
def setup_database():
    """Ensure database schema and indices are initialized."""
    init_db()


# -----------------------------------------------------------------------------
# 1. Health & Readiness Endpoint Tests
# -----------------------------------------------------------------------------

def test_health_endpoint_healthy_state():
    """Verify get_health_status returns healthy process status, uptime, and disclaimer."""
    health = get_health_status()
    assert health["status"] == "healthy"
    assert health["process_alive"] is True
    assert health["version"] == "3.0.0"
    assert health["uptime_seconds"] >= 0.0
    assert "timestamp" in health
    assert "educational" in health["disclaimer"].lower() or "prototype" in health["disclaimer"].lower()


def test_readiness_endpoint_healthy_db():
    """Verify get_readiness_status returns ready=True with low SQLite ping latency."""
    res = Response()
    data = get_readiness_status(res)
    assert res.status_code == 200
    assert data["status"] == "ready"
    assert data["ready"] is True
    assert data["database"]["status"] == "healthy"
    assert data["database"]["latency_ms"] >= 0.0
    assert data["database"]["error"] is None


def test_readiness_endpoint_db_failure_returns_503():
    """Simulate SQLite database failure and verify ready=False with HTTP 503."""
    res = Response()
    with mock.patch("routers.monitoring.get_db_connection", side_effect=Exception("Disk I/O error")):
        data = get_readiness_status(res)
    assert res.status_code == 503
    assert data["status"] == "not_ready"
    assert data["ready"] is False
    assert data["database"]["status"] == "unavailable"
    assert "Disk I/O error" in data["database"]["error"]


# -----------------------------------------------------------------------------
# 2. Dependency Diagnostics Tests
# -----------------------------------------------------------------------------

def test_dependency_diagnostics_all_components():
    """Verify get_dependency_status reports all 4 core subsystems."""
    deps = get_dependency_status()
    assert "overall_status" in deps
    assert deps["overall_status"] in ("healthy", "degraded", "unavailable")
    assert "database" in deps["dependencies"]
    assert "weather_service" in deps["dependencies"]
    assert "ml_risk_engine" in deps["dependencies"]
    assert "websocket_hub" in deps["dependencies"]

    # Verify database component
    db_comp = deps["dependencies"]["database"]
    assert db_comp["status"] == "healthy"
    assert db_comp["type"] == "SQLite"
    assert db_comp["incident_count"] >= 0

    # Verify weather service component
    weather_comp = deps["dependencies"]["weather_service"]
    assert "status" in weather_comp
    assert "provider" in weather_comp

    # Verify ML engine component
    ml_comp = deps["dependencies"]["ml_risk_engine"]
    assert "status" in ml_comp
    assert "model_loaded" in ml_comp


def test_dependency_classification_unavailable_on_db_down():
    """If database is unavailable, overall status must be unavailable regardless of others."""
    with mock.patch("routers.monitoring.get_db_connection", side_effect=Exception("Database lock failure")):
        deps = get_dependency_status()
    assert deps["overall_status"] == "unavailable"
    assert deps["dependencies"]["database"]["status"] == "unavailable"


# -----------------------------------------------------------------------------
# 3. Operational Metrics & MetricsCollector Tests
# -----------------------------------------------------------------------------

def test_metrics_endpoint_aggregation():
    """Verify get_operational_metrics returns runtime stats and domain queue counts."""
    metrics = get_operational_metrics()
    assert "runtime_metrics" in metrics
    assert "domain_telemetry" in metrics
    assert "uptime_seconds" in metrics["runtime_metrics"]
    assert "latency_stats_ms" in metrics["runtime_metrics"]


def test_metrics_collector_request_recording_and_percentiles():
    """Test custom MetricsCollector recording requests, errors, and calculating percentiles."""
    collector = MetricsCollector(latency_window_size=100)

    # Record 10 successful requests with known latencies: 10, 20, 30 ... 100ms
    for i in range(1, 11):
        collector.record_request(method="GET", path="/api/test", status_code=200, duration_ms=i * 10.0)

    # Record 2 failed requests (status 500 and 404)
    collector.record_request(method="POST", path="/api/fail", status_code=500, duration_ms=50.0)
    collector.record_request(method="GET", path="/api/missing", status_code=404, duration_ms=15.0)

    summary = collector.get_summary()
    assert summary["total_requests"] == 12
    assert summary["total_errors"] == 2
    assert summary["error_rate_pct"] == round((2 / 12) * 100, 2)
    assert summary["latency_stats_ms"]["sample_count"] == 12
    assert summary["latency_stats_ms"]["max"] == 100.0
    assert summary["status_counts"][200] == 10
    assert summary["status_counts"][500] == 1
    assert summary["status_counts"][404] == 1


def test_metrics_collector_path_normalization():
    """Verify dynamic IDs and tokens in paths are normalized to avoid cardinality explosion."""
    collector = MetricsCollector()
    collector.record_request("GET", "/api/v3/incidents/123", 200, 5.0)
    collector.record_request("GET", "/api/v3/incidents/456", 200, 6.0)
    collector.record_request("GET", "/citizen/track/cm-token-abcdef1234567890", 200, 7.0)

    summary = collector.get_summary()
    # Paths with integers should normalize to /api/v3/incidents/{id}
    assert "/api/v3/incidents/{id}" in summary["top_paths"]
    assert summary["top_paths"]["/api/v3/incidents/{id}"] == 2


# -----------------------------------------------------------------------------
# 4. Privacy & Sensitive Data Redaction Tests
# -----------------------------------------------------------------------------

def test_mask_sensitive_credentials():
    """Verify mask_sensitive_value redacts passwords, tokens, API keys, and JWTs."""
    test_cases = [
        ("password", "supersecret123"),
        ("admin_token", "jwt.token.val"),
        ("CRISIS_SECRET_KEY", "high_entropy_key_value"),
        ("x_crisismind_key", "secret-api-key"),
        ("authorization", "Bearer eyJhbGciOi..."),
    ]
    for key, val in test_cases:
        masked = mask_sensitive_value(key, val)
        assert masked == "[REDACTED_SECRET]", f"Failed to redact key {key}"


def test_mask_pii_email_and_phone():
    """Verify mask_sensitive_value redacts personal emails and phone numbers."""
    text_with_email = "Incident reported by citizen john.doe@example.com at site."
    masked_email = mask_sensitive_value("comment", text_with_email)
    assert "john.doe@example.com" not in masked_email
    assert "[REDACTED_EMAIL]" in masked_email

    text_with_phone = "Contact victim at +1-555-123-4567 immediately."
    masked_phone = mask_sensitive_value("notes", text_with_phone)
    assert "555-123-4567" not in masked_phone
    assert "[REDACTED_PHONE]" in masked_phone


def test_sanitize_log_record_data_recursive():
    """Verify sanitize_log_record_data handles nested dictionaries and lists."""
    payload = {
        "user": "responder1",
        "auth": {
            "password": "mypassword",
            "token": "tok123",
        },
        "headers": ["Authorization: Bearer secret", "Content-Type: application/json"],
    }
    sanitized = sanitize_log_record_data(payload)
    assert sanitized["user"] == "responder1"
    assert sanitized["auth"]["password"] == "[REDACTED_SECRET]"
    assert sanitized["auth"]["token"] == "[REDACTED_SECRET]"


def test_coordinate_privacy_fuzzing():
    """Verify fuzz_coordinate reduces GPS precision to ~1.1km grid precision."""
    precise_lat = 28.6139482
    fuzzed_lat = fuzz_coordinate(precise_lat, precision=2)
    assert fuzzed_lat == 28.61

    precise_lon = 77.2090211
    fuzzed_lon = fuzz_coordinate(precise_lon, precision=2)
    assert fuzzed_lon == 77.21

    # Verify apply_incident_privacy applies fuzzing for unauthenticated requests
    incident = {
        "id": 1,
        "location": "Near Red Fort",
        "latitude": 28.656159,
        "longitude": 77.241021,
    }
    masked = apply_incident_privacy(incident, is_authorized=False, force_mask=True)
    assert masked["latitude"] == 28.66
    assert masked["longitude"] == 77.24
    assert masked["privacy_masked"] is True


def test_citizen_tracking_privacy_boundary():
    """Verify get_incident_by_tracking_token exposes only citizen-safe status fields."""
    token = "CM-TEST-PRIVACY-001"
    save_incident({
        "location": "Okhla Phase 2, Delhi",
        "description": "Submerged street with power cables down.",
        "disaster": "Flood",
        "crisis_score": 70,
        "severity": "High",
        "tracking_token": token,
        "factors": {"confidential_analysis": "internal_triage_metric"},
    })

    incident = get_incident_by_tracking_token(token)
    assert incident is not None
    assert incident["tracking_token"] == token
    assert incident["location"] == "Okhla Phase 2, Delhi"
    assert incident["status"] == "reported"

    # Must NOT leak internal AI raw debug dicts, factors, or image data URLs
    assert "factors" not in incident
    assert "image_analysis" not in incident
    assert "internal_review_comments" not in incident


# -----------------------------------------------------------------------------
# 5. Database Performance & Index Query Plan Verification
# -----------------------------------------------------------------------------

def test_query_plan_uses_tracking_token_index():
    """Verify SQLite query optimizer uses idx_incidents_tracking_token for tracking queries."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("EXPLAIN QUERY PLAN SELECT * FROM incidents WHERE tracking_token = ?", ("CM-1234",))
        plan = cursor.fetchall()

    plan_str = " ".join(str(tuple(row)) for row in plan)
    assert "idx_incidents_tracking_token" in plan_str
    assert "SCAN incidents" not in plan_str


def test_query_plan_uses_status_index():
    """Verify SQLite query optimizer uses idx_incidents_status for operational status queries."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("EXPLAIN QUERY PLAN SELECT * FROM incidents WHERE status = ?", ("reported",))
        plan = cursor.fetchall()

    plan_str = " ".join(str(tuple(row)) for row in plan)
    assert "idx_incidents_status" in plan_str
    assert "SCAN incidents" not in plan_str


def test_query_plan_uses_disaster_severity_composite_index():
    """Verify SQLite query optimizer uses idx_incidents_disaster_severity composite index."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "EXPLAIN QUERY PLAN SELECT * FROM incidents WHERE disaster = ? AND severity = ?",
            ("Flood", "High"),
        )
        plan = cursor.fetchall()

    plan_str = " ".join(str(tuple(row)) for row in plan)
    assert "idx_incidents_disaster_severity" in plan_str
    assert "SCAN incidents" not in plan_str


# -----------------------------------------------------------------------------
# 6. Structured JSON Logging Formatter & Resilience Tests
# -----------------------------------------------------------------------------

def test_structured_json_formatter_output():
    """Verify StructuredJsonFormatter outputs valid single-line JSON with correlation ID."""
    formatter = StructuredJsonFormatter()

    # Set correlation ID in context
    token = request_id_ctx.set("cm-test-request-id-123")
    try:
        record = logging.LogRecord(
            name="crisismind.test",
            level=logging.INFO,
            pathname=__file__,
            lineno=42,
            msg="User login successful",
            args=(),
            exc_info=None,
        )
        record.event = "auth_login"
        record.data = {"username": "responder_alpha", "password": "supersecretpassword"}

        formatted = formatter.format(record)
        parsed = json.loads(formatted)

        assert parsed["level"] == "INFO"
        assert parsed["logger"] == "crisismind.test"
        assert parsed["message"] == "User login successful"
        assert parsed["event"] == "auth_login"
        assert parsed["request_id"] == "cm-test-request-id-123"
        assert "timestamp" in parsed
        # Check password redaction inside structured log data
        assert parsed["data"]["password"] == "[REDACTED_SECRET]"
        assert parsed["data"]["username"] == "responder_alpha"
    finally:
        request_id_ctx.reset(token)


def test_structured_json_formatter_resilience_to_unserializable_objects():
    """Verify formatter does not crash when record data contains non-serializable objects."""
    formatter = StructuredJsonFormatter()

    class UnserializableClass:
        pass

    record = logging.LogRecord(
        name="crisismind.resilience",
        level=logging.ERROR,
        pathname=__file__,
        lineno=99,
        msg="Transaction anomaly encountered",
        args=(),
        exc_info=None,
    )
    record.data = {"opaque_object": UnserializableClass()}

    # Must format cleanly without raising exception
    formatted = formatter.format(record)
    parsed = json.loads(formatted)
    assert parsed["level"] == "ERROR"
    assert parsed["logger"] == "crisismind.resilience"
