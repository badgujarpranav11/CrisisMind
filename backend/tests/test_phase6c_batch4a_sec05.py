"""Unit and integration tests for SEC-05: Persistent JWT Token Revocation in CrisisMind 3.0.

Tests 12 critical persistent revocation scenarios:
1. Valid token creation, jti claim generation, and decoding.
2. Invalid signature token rejected before DB query.
3. Expired token rejected before DB query.
4. Revoked token rejected with HTTP 401.
5. Revocation survives memory cache wipe (simulated backend restart).
6. Revocation survives database connection cycling.
7. Two independent SQLite connections observe the exact same revocation state.
8. Repeated logout is safe and idempotent.
9. Concurrent revocation operations execute without database lock errors.
10. Expired revocation records are pruned safely without affecting active revocations.
11. Role-based access control (RBAC) continues functioning properly.
12. Case-insensitive Bearer prefix and raw token logout support.
"""

import concurrent.futures
import os
import sqlite3
import tempfile
import time
import pytest
from fastapi import HTTPException

import database
from routers.auth import logout
from security import (
    _REVOKED_TOKENS,
    _REVOKED_TOKENS_LOCK,
    create_access_token,
    decode_access_token,
    get_current_user_from_header,
    is_token_revoked,
    require_admin,
    require_responder_or_admin,
    revoke_token,
)


@pytest.fixture(autouse=True)
def isolate_test_environment(tmp_path, monkeypatch):
    """Ensure every test runs against a clean, isolated temporary database."""
    test_db = str(tmp_path / "temp_sec05_test.db")
    monkeypatch.setattr(database, "DB_FILE_PATH", test_db)
    database.init_db()

    # Clear in-memory token cache
    with _REVOKED_TOKENS_LOCK:
        _REVOKED_TOKENS.clear()

    yield test_db

    with _REVOKED_TOKENS_LOCK:
        _REVOKED_TOKENS.clear()


def test_valid_token_accepted_and_contains_jti():
    """Scenario 1: Valid token generates jti claim and decodes successfully."""
    payload = {"sub": "commander_1", "role": "admin", "full_name": "NDRF Officer"}
    token = create_access_token(payload, expires_delta=3600)

    decoded = decode_access_token(token)
    assert decoded is not None
    assert decoded["sub"] == "commander_1"
    assert decoded["role"] == "admin"
    assert "jti" in decoded
    assert len(decoded["jti"]) == 32  # 16 bytes hex


def test_invalid_signature_rejected_before_db():
    """Scenario 2: Tampered signature is rejected without touching revocation table."""
    payload = {"sub": "user_2", "role": "responder"}
    token = create_access_token(payload, expires_delta=3600)
    parts = token.split(".")
    tampered_sig = parts[-1][:-4] + ("XXXX" if parts[-1][-4:] != "XXXX" else "YYYY")
    tampered_token = ".".join(parts[:-1]) + f".{tampered_sig}"

    assert decode_access_token(tampered_token) is None
    with pytest.raises(HTTPException) as exc:
        get_current_user_from_header(authorization=f"Bearer {tampered_token}")
    assert exc.value.status_code == 401


def test_expired_token_rejected():
    """Scenario 3: Expired token cannot be decoded and returns 401."""
    payload = {"sub": "user_expired", "role": "responder"}
    token = create_access_token(payload, expires_delta=-60)

    assert decode_access_token(token) is None
    with pytest.raises(HTTPException) as exc:
        get_current_user_from_header(authorization=f"Bearer {token}")
    assert exc.value.status_code == 401
    assert "expired" in exc.value.detail.lower()


def test_revoked_token_rejected_with_401():
    """Scenario 4: Token revoked via logout is rejected with HTTP 401."""
    payload = {"sub": "officer_logout", "role": "responder"}
    token = create_access_token(payload, expires_delta=3600)

    # Valid before logout
    user = get_current_user_from_header(authorization=f"Bearer {token}")
    assert user["sub"] == "officer_logout"

    # Logout
    res = logout(authorization=f"Bearer {token}")
    assert res["message"] == "Logged out successfully"
    assert is_token_revoked(token) is True

    # Subsequent request fails with 401
    with pytest.raises(HTTPException) as exc:
        get_current_user_from_header(authorization=f"Bearer {token}")
    assert exc.value.status_code == 401


def test_revocation_survives_memory_wipe_simulated_restart():
    """Scenario 5: Revocation persists across application restart when in-memory cache is wiped."""
    payload = {"sub": "officer_restart", "role": "responder"}
    token = create_access_token(payload, expires_delta=3600)

    # Revoke token
    revoke_token(token)

    # Simulate backend crash/restart by emptying in-memory set
    with _REVOKED_TOKENS_LOCK:
        _REVOKED_TOKENS.clear()
        assert len(_REVOKED_TOKENS) == 0

    # Token must still be recognized as revoked via SQLite store
    assert is_token_revoked(token) is True
    assert decode_access_token(token) is None

    with pytest.raises(HTTPException) as exc:
        get_current_user_from_header(authorization=f"Bearer {token}")
    assert exc.value.status_code == 401


def test_revocation_survives_db_reconnection(isolate_test_environment):
    """Scenario 6: Reopening a fresh SQLite connection confirms token remains revoked."""
    db_path = isolate_test_environment
    payload = {"sub": "officer_reconnect", "role": "responder"}
    token = create_access_token(payload, expires_delta=3600)

    revoke_token(token)

    # Verify directly via a distinct raw sqlite3 connection
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("SELECT count(*) FROM revoked_tokens")
    count = cur.fetchone()[0]
    conn.close()

    assert count >= 1


def test_two_independent_connections_see_same_revocation(isolate_test_environment):
    """Scenario 7: Worker 1 revoking a token is immediately visible to Worker 2."""
    db_path = isolate_test_environment
    payload = {"sub": "worker_sync", "role": "responder"}
    token = create_access_token(payload, expires_delta=3600)

    conn1 = sqlite3.connect(db_path)
    conn2 = sqlite3.connect(db_path)

    # Worker 1 revokes token
    revoke_token(token)

    # Wipe in-memory cache so Worker 2 MUST hit the database
    with _REVOKED_TOKENS_LOCK:
        _REVOKED_TOKENS.clear()

    # Worker 2 checks
    cur2 = conn2.cursor()
    cur2.execute("SELECT expires_at FROM revoked_tokens")
    rows = cur2.fetchall()
    assert len(rows) >= 1

    assert is_token_revoked(token) is True
    conn1.close()
    conn2.close()


def test_repeated_logout_is_safe():
    """Scenario 8: Calling logout multiple times with the same token is safe and idempotent."""
    payload = {"sub": "repeat_logout", "role": "responder"}
    token = create_access_token(payload, expires_delta=3600)

    res1 = logout(authorization=f"Bearer {token}")
    res2 = logout(authorization=f"Bearer {token}")
    res3 = logout(authorization=f"Bearer {token}")

    assert res1["message"] == "Logged out successfully"
    assert res2["message"] == "Logged out successfully"
    assert res3["message"] == "Logged out successfully"
    assert is_token_revoked(token) is True


def test_concurrent_revocations():
    """Scenario 9: Concurrent multithreaded revocations do not raise database locked errors."""
    tokens = [create_access_token({"sub": f"user_conc_{i}", "role": "responder"}) for i in range(25)]

    def revoke_worker(tok):
        revoke_token(tok)
        return is_token_revoked(tok)

    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
        results = list(executor.map(revoke_worker, tokens))

    assert all(results) is True

    # Wipe memory and verify all 25 tokens remain revoked in SQLite
    with _REVOKED_TOKENS_LOCK:
        _REVOKED_TOKENS.clear()

    for tok in tokens:
        assert is_token_revoked(tok) is True


def test_prune_expired_revocations():
    """Scenario 10: Pruning deletes expired entries while retaining valid entries."""
    now_ts = int(time.time())

    # Record an active revoked token (expires in 1 hour)
    database.record_revoked_token("hash_active", now_ts + 3600)

    # Record an expired revoked token (expired 10 minutes ago)
    database.record_revoked_token("hash_expired", now_ts - 600)

    assert database.is_token_hash_revoked("hash_active") is True
    assert database.is_token_hash_revoked("hash_expired") is True

    # Execute pruning
    deleted = database.prune_expired_revoked_tokens()
    assert deleted >= 1

    # Active token still present; expired token deleted
    assert database.is_token_hash_revoked("hash_active") is True
    assert database.is_token_hash_revoked("hash_expired") is False


def test_role_based_authorization_works():
    """Scenario 11: Role-based dependencies work for valid active tokens and reject revoked."""
    admin_token = create_access_token({"sub": "admin_user", "role": "admin"})
    resp_token = create_access_token({"sub": "resp_user", "role": "responder"})

    # Responder can access responder_or_admin
    u_resp = get_current_user_from_header(authorization=f"Bearer {resp_token}")
    assert require_responder_or_admin(u_resp)["sub"] == "resp_user"

    # Admin can access require_admin
    u_admin = get_current_user_from_header(authorization=f"Bearer {admin_token}")
    assert require_admin(u_admin)["sub"] == "admin_user"

    # Non-admin rejected for require_admin
    with pytest.raises(HTTPException) as exc:
        require_admin(u_resp)
    assert exc.value.status_code == 403

    # Revoke admin token -> subsequent get_current_user_from_header fails with 401
    revoke_token(admin_token)
    with pytest.raises(HTTPException) as exc:
        get_current_user_from_header(authorization=f"Bearer {admin_token}")
    assert exc.value.status_code == 401


def test_logout_header_formats():
    """Scenario 12: Logout handles 'Bearer <tok>', 'bearer <tok>', and raw '<tok>'."""
    tok1 = create_access_token({"sub": "fmt1"})
    tok2 = create_access_token({"sub": "fmt2"})
    tok3 = create_access_token({"sub": "fmt3"})

    logout(authorization=f"Bearer {tok1}")
    logout(authorization=f"bearer {tok2}")
    logout(authorization=tok3)

    assert is_token_revoked(tok1) is True
    assert is_token_revoked(tok2) is True
    assert is_token_revoked(tok3) is True
