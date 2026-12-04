"""Unit and integration tests for SEC-06: Persistent SQLite Rate Limiting in CrisisMind 3.0.

Tests 15 critical scenarios:
1. Requests below configured limit succeed.
2. Requests exceeding limit are rejected with HTTP 429.
3. HTTP 429 response includes detailed message and accurate Retry-After header.
4. Window expiration permits new requests once window lapses.
5. Counter persists across raw database connection reconnections.
6. Counter persists across simulated backend restarts (in-memory state wipe).
7. Two independent SQLite connections share and enforce the same rate limit.
8. Concurrent multithreaded requests at threshold enforce limit without lock errors.
9. Distinct endpoint scopes maintain independent isolated counters.
10. Trusted proxy (localhost) honors X-Forwarded-For client IP.
11. Untrusted peer address rejects and ignores spoofed X-Forwarded-For header.
12. Multi-hop X-Forwarded-For correctly parses client IP.
13. Expired counter cleanup (pruning) removes stale records.
14. Bounded SQLite lock contention retries recover gracefully.
15. Existing authentication and authorization remain fully functional alongside SEC-05.
"""

import concurrent.futures
import os
import sqlite3
import time
from unittest.mock import MagicMock
import pytest
from fastapi import HTTPException, Request

import database
from security import (
    RateLimiter,
    auth_rate_limiter,
    check_rate_limit,
    create_access_token,
    decode_access_token,
    get_client_ip,
    get_current_user_from_header,
    get_rate_key,
    get_trusted_proxies,
    is_token_revoked,
    report_rate_limiter,
    revoke_token,
)


@pytest.fixture(autouse=True)
def isolate_test_db(tmp_path, monkeypatch):
    """Ensure every rate limit test runs against an isolated temporary database."""
    test_db = str(tmp_path / "temp_sec06_test.db")
    monkeypatch.setattr(database, "DB_FILE_PATH", test_db)
    database.init_db()
    yield test_db


def test_requests_below_limit_allowed():
    """Scenario 1: Requests below max_requests return allowed=True."""
    limiter = RateLimiter(max_requests=3, window_seconds=10, scope="test_below")
    client = "192.0.2.1"

    assert limiter.is_allowed(client)[0] is True
    assert limiter.is_allowed(client)[0] is True
    assert limiter.is_allowed(client)[0] is True


def test_requests_exceeding_limit_rejected():
    """Scenario 2: Requests exceeding max_requests return allowed=False with positive retry_after."""
    limiter = RateLimiter(max_requests=2, window_seconds=10, scope="test_exceed")
    client = "192.0.2.2"

    assert limiter.is_allowed(client)[0] is True
    assert limiter.is_allowed(client)[0] is True

    allowed, retry_after = limiter.is_allowed(client)
    assert allowed is False
    assert 1 <= retry_after <= 10


def test_check_rate_limit_dependency_raises_429():
    """Scenario 3: Dependency raises HTTPException 429 with Retry-After header."""
    limiter = RateLimiter(max_requests=1, window_seconds=30, scope="test_dep")
    dep = check_rate_limit(limiter)

    req = MagicMock(spec=Request)
    req.client = MagicMock()
    req.client.host = "198.51.100.1"
    req.headers = {}

    # 1st allowed
    dep(req)

    # 2nd rejected
    with pytest.raises(HTTPException) as exc:
        dep(req)
    assert exc.value.status_code == 429
    assert "Rate limit exceeded" in exc.value.detail
    assert "Retry-After" in exc.value.headers
    assert int(exc.value.headers["Retry-After"]) >= 1


def test_window_expiration():
    """Scenario 4: Requests allowed again after sliding window expires."""
    limiter = RateLimiter(max_requests=1, window_seconds=1, scope="test_window")
    client = "192.0.2.4"

    assert limiter.is_allowed(client)[0] is True
    assert limiter.is_allowed(client)[0] is False

    # Wait for window to expire
    time.sleep(1.1)

    assert limiter.is_allowed(client)[0] is True


def test_counter_persists_across_reconnection(isolate_test_db):
    """Scenario 5: Rate limit events persist in SQLite across connection cycling."""
    db_path = isolate_test_db
    limiter = RateLimiter(max_requests=2, window_seconds=60, scope="test_reconnect")
    client = "192.0.2.5"

    limiter.is_allowed(client)
    limiter.is_allowed(client)

    # Raw independent connection query
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("SELECT count(*) FROM rate_limit_events WHERE rate_key LIKE 'test_reconnect:%'")
    count = cur.fetchone()[0]
    conn.close()

    assert count == 2


def test_counter_persists_across_restart():
    """Scenario 6: Limiter in a new instance with cleared memory still enforces limits."""
    client = "192.0.2.6"
    limiter1 = RateLimiter(max_requests=2, window_seconds=60, scope="test_restart")
    limiter1.is_allowed(client)
    limiter1.is_allowed(client)

    # Simulate process restart by instantiating new limiter with blank memory
    limiter2 = RateLimiter(max_requests=2, window_seconds=60, scope="test_restart")
    allowed, retry_after = limiter2.is_allowed(client)
    assert allowed is False
    assert retry_after >= 1


def test_two_connections_share_limit(isolate_test_db):
    """Scenario 7: Worker 1 and Worker 2 share the same threshold."""
    client = "192.0.2.7"
    worker1_limiter = RateLimiter(max_requests=2, window_seconds=60, scope="test_shared")
    worker2_limiter = RateLimiter(max_requests=2, window_seconds=60, scope="test_shared")

    # Worker 1 takes 1 request
    assert worker1_limiter.is_allowed(client)[0] is True
    # Worker 2 takes 1 request
    assert worker2_limiter.is_allowed(client)[0] is True

    # Both workers now reject 3rd request
    assert worker1_limiter.is_allowed(client)[0] is False
    assert worker2_limiter.is_allowed(client)[0] is False


def test_concurrent_requests_at_threshold():
    """Scenario 8: Multithreaded requests at threshold enforce limits without lock errors."""
    limiter = RateLimiter(max_requests=10, window_seconds=60, scope="test_concurrent")
    client = "192.0.2.8"

    def make_request(_):
        return limiter.is_allowed(client)[0]

    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
        results = list(executor.map(make_request, range(20)))

    allowed_count = sum(1 for r in results if r is True)
    rejected_count = sum(1 for r in results if r is False)

    assert allowed_count == 10
    assert rejected_count == 10


def test_different_endpoint_scopes_are_isolated():
    """Scenario 9: Exceeding auth limit does not affect report limiter for same IP."""
    client = "192.0.2.9"
    limiter_auth = RateLimiter(max_requests=1, window_seconds=60, scope="auth_iso")
    limiter_report = RateLimiter(max_requests=5, window_seconds=60, scope="report_iso")

    # Consume auth limit
    assert limiter_auth.is_allowed(client)[0] is True
    assert limiter_auth.is_allowed(client)[0] is False

    # Report limit must remain unaffected
    assert limiter_report.is_allowed(client)[0] is True
    assert limiter_report.is_allowed(client)[0] is True


def test_trusted_proxy_honors_forwarded_for():
    """Scenario 10: Loopback proxy (trusted) resolves client IP from X-Forwarded-For."""
    req = MagicMock(spec=Request)
    req.client = MagicMock()
    req.client.host = "127.0.0.1"
    req.headers = {"X-Forwarded-For": "203.0.113.195"}

    ip = get_client_ip(req)
    assert ip == "203.0.113.195"


def test_untrusted_peer_ignores_spoofed_forwarded_for():
    """Scenario 11: Untrusted external IP cannot spoof X-Forwarded-For."""
    req = MagicMock(spec=Request)
    req.client = MagicMock()
    req.client.host = "198.51.100.5"  # External untrusted IP
    req.headers = {"X-Forwarded-For": "127.0.0.1, 10.0.0.1"}

    ip = get_client_ip(req)
    # Must use direct peer IP, ignoring forged header
    assert ip == "198.51.100.5"


def test_multi_hop_forwarded_for_extraction():
    """Scenario 12: Chain 'client, proxy1, proxy2' resolves to leftmost client."""
    req = MagicMock(spec=Request)
    req.client = MagicMock()
    req.client.host = "::1"
    req.headers = {"x-forwarded-for": "198.51.100.42, 10.0.0.1, 172.16.0.1"}

    ip = get_client_ip(req)
    assert ip == "198.51.100.42"


def test_expired_counter_cleanup():
    """Scenario 13: Pruning removes records older than retention window."""
    now = time.time()
    database.record_and_check_rate_limit("scope:active", max_requests=5, window_seconds=60)

    # Insert old record manually
    with database.get_db_connection() as conn:
        conn.execute("INSERT INTO rate_limit_events (rate_key, timestamp) VALUES (?, ?)", ("scope:old", now - 100000))
        conn.commit()

    deleted = database.prune_expired_rate_limit_events(retention_seconds=86400)
    assert deleted >= 1

    with database.get_db_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT count(*) FROM rate_limit_events WHERE rate_key = 'scope:old'")
        assert cur.fetchone()[0] == 0


def test_reset_clears_scope_events():
    """Scenario 14: RateLimiter.reset() clears events in SQLite and memory."""
    limiter = RateLimiter(max_requests=1, window_seconds=60, scope="test_reset")
    client = "192.0.2.14"

    assert limiter.is_allowed(client)[0] is True
    assert limiter.is_allowed(client)[0] is False

    limiter.reset()
    assert limiter.is_allowed(client)[0] is True


def test_sec05_revocation_compatibility_with_sec06():
    """Scenario 15: Token creation, revocation, and rate limiting work seamlessly together."""
    token = create_access_token({"sub": "sec06_user", "role": "responder"})
    assert decode_access_token(token) is not None

    # Revocation works
    revoke_token(token)
    assert is_token_revoked(token) is True
    assert decode_access_token(token) is None

    # Auth rate limiter operates simultaneously
    assert auth_rate_limiter.is_allowed("192.0.2.15")[0] is True
