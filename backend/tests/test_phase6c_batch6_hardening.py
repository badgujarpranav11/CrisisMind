"""Unit and integration test suite for SEC-01 Hardening (Batch 6) in CrisisMind 3.0.

Tests two critical remediations:
Part 1: Finding A — WebSocket Origin Validation & Cross-Site WebSocket Hijacking (CSWSH) Defense
1. validate_websocket_origin accepts configured allowed development origins.
2. validate_websocket_origin rejects untrusted origins.
3. validate_websocket_origin rejects missing origin for cookie-authenticated connections.
4. validate_websocket_origin permits missing origin for non-cookie CLI / automation clients.
5. validate_websocket_origin rejects malformed origin formats (paths, javascript schemes).
6. validate_websocket_origin rejects substring and prefix/suffix trick origins.
7. validate_websocket_origin strictly disallows wildcard '*' origins.
8. WebSocket endpoint accepts connection with cookie auth and valid allowed origin.
9. WebSocket endpoint closes with 1008 when cookie auth provides untrusted origin.
10. WebSocket endpoint closes with 1008 when cookie auth has missing origin.
11. WebSocket endpoint closes with 1008 when cookie auth has malformed origin.
12. WebSocket endpoint closes with 1008 when token is revoked even if origin is valid.

Part 2: Finding B — Cryptographically Authenticated (HMAC-SHA256 Signed) CSRF Defense
13. generate_csrf_token produces validly formatted and signed token.
14. verify_csrf_token accepts authentic signed token.
15. verify_csrf_token rejects unsigned legacy token (no weaker fallback).
16. verify_csrf_token rejects token with modified entropy (tampered).
17. verify_csrf_token rejects token with forged signature.
18. POST /auth/login rotates and issues unique HMAC-signed CSRF token.
19. Cookie-authenticated mutating request accepts matching validly signed CSRF token.
20. Cookie-authenticated mutating request rejects untrusted subdomain tossed/unsigned CSRF token.
21. Cookie-authenticated mutating request rejects missing X-CSRF-Token header.
22. Cookie-authenticated mutating request rejects mismatched CSRF tokens.
23. Safe GET requests with cookie auth succeed without CSRF token.
24. Bearer-token requests (non-browser clients) are exempt from CSRF validation.
25. Full regression: SEC-04 simulation and SEC-05 logout function with signed CSRF tokens.
"""

import hashlib
import hmac
import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

import database
from main import app
from security import (
    create_access_token,
    generate_csrf_token,
    get_cors_allowed_origins,
    get_secret_key,
    is_token_revoked,
    revoke_token,
    validate_websocket_origin,
    verify_csrf_token,
)


@pytest.fixture(autouse=True)
def isolate_test_db(tmp_path, monkeypatch):
    """Ensure all tests run in an isolated temporary database."""
    test_db = str(tmp_path / "temp_batch6_hardening_test.db")
    monkeypatch.setattr(database, "DB_FILE_PATH", test_db)
    database.init_db()
    yield test_db


@pytest.fixture
def client():
    """FastAPI TestClient fixture."""
    return TestClient(app)


# ============================================================================
# PART 1: Finding A — WebSocket Origin Validation & CSWSH Defense
# ============================================================================

def test_validate_websocket_origin_allowed():
    """Scenario 1: Configured allowed development origins are accepted."""
    allowed = get_cors_allowed_origins()
    for origin in allowed:
        if origin != "*":
            is_valid, reason = validate_websocket_origin(origin, is_cookie_auth=True)
            assert is_valid is True, f"Expected {origin} to be valid, got: {reason}"


def test_validate_websocket_origin_untrusted():
    """Scenario 2: Untrusted third-party origins are rejected."""
    untrusted = [
        "https://evil.com",
        "https://attacker.org",
        "http://localhost:8080",
        "http://untrusted.crisismind.org",
    ]
    for origin in untrusted:
        is_valid, reason = validate_websocket_origin(origin, is_cookie_auth=True)
        assert is_valid is False
        assert "not in the authorized WebSocket origins allowlist" in reason


def test_validate_websocket_origin_missing_cookie_auth():
    """Scenario 3: Missing Origin header is strictly rejected for cookie authentication."""
    for empty in [None, "", "   "]:
        is_valid, reason = validate_websocket_origin(empty, is_cookie_auth=True)
        assert is_valid is False
        assert "Origin header is required" in reason


def test_validate_websocket_origin_missing_non_cookie():
    """Scenario 4: Missing Origin is permitted for non-cookie CLI / backend automation clients."""
    is_valid, reason = validate_websocket_origin(None, is_cookie_auth=False)
    assert is_valid is True
    assert reason == ""


def test_validate_websocket_origin_malformed():
    """Scenario 5: Malformed origins (paths, schemes, fragments) are rejected."""
    malformed = [
        "javascript:alert(1)",
        "http://localhost:5173/path",
        "http://localhost:5173?query=1",
        "not-even-a-url",
        "ftp://localhost:5173",
    ]
    for origin in malformed:
        is_valid, reason = validate_websocket_origin(origin, is_cookie_auth=True)
        assert is_valid is False
        assert "Malformed or invalid Origin header format" in reason


def test_validate_websocket_origin_no_substring_matching():
    """Scenario 6: Substring and prefix/suffix trick origins are rejected."""
    tricks = [
        "http://localhost:5173.attacker.com",
        "http://attacker-localhost:5173",
        "http://127.0.0.1:5173.evil.com",
        "http://localhost:51730",
    ]
    for origin in tricks:
        is_valid, reason = validate_websocket_origin(origin, is_cookie_auth=True)
        assert is_valid is False


def test_validate_websocket_origin_no_wildcards(monkeypatch):
    """Scenario 7: Wildcards in configuration are strictly ignored for WebSockets."""
    monkeypatch.setenv("CRISIS_ALLOWED_ORIGINS", "http://trusted.com,*")
    is_valid, reason = validate_websocket_origin("*", is_cookie_auth=True)
    assert is_valid is False


def test_websocket_connection_cookie_auth_valid_origin(client):
    """Scenario 8: Cookie-authenticated WebSocket with valid Origin connects successfully."""
    # Authenticate responder
    client.post(
        "/auth/login",
        json={"username": "responder@crisismind.org", "password": "Emergency2026!"},
    )

    with client.websocket_connect(
        "/ws/incidents",
        headers={"Origin": "http://localhost:5173"},
    ) as ws:
        handshake = ws.receive_json()
        assert handshake["type"] == "CONNECTION_ESTABLISHED"
        assert handshake["data"]["authenticated"] is True
        assert handshake["data"]["role"] == "responder"


def test_websocket_connection_cookie_auth_untrusted_origin(client):
    """Scenario 9: Cookie-authenticated WebSocket with untrusted Origin is closed with 1008."""
    client.post(
        "/auth/login",
        json={"username": "responder@crisismind.org", "password": "Emergency2026!"},
    )

    with pytest.raises(WebSocketDisconnect) as exc_info:
        with client.websocket_connect(
            "/ws/incidents",
            headers={"Origin": "https://attacker.com"},
        ):
            pass
    assert exc_info.value.code == 1008


def test_websocket_connection_cookie_auth_missing_origin(client):
    """Scenario 10: Cookie-authenticated WebSocket with missing Origin is closed with 1008."""
    client.post(
        "/auth/login",
        json={"username": "responder@crisismind.org", "password": "Emergency2026!"},
    )

    with pytest.raises(WebSocketDisconnect) as exc_info:
        # Connect without Origin header
        with client.websocket_connect("/ws/incidents"):
            pass
    assert exc_info.value.code == 1008


def test_websocket_connection_cookie_auth_malformed_origin(client):
    """Scenario 11: Cookie-authenticated WebSocket with malformed Origin is closed with 1008."""
    client.post(
        "/auth/login",
        json={"username": "responder@crisismind.org", "password": "Emergency2026!"},
    )

    with pytest.raises(WebSocketDisconnect) as exc_info:
        with client.websocket_connect(
            "/ws/incidents",
            headers={"Origin": "javascript:alert(1)"},
        ):
            pass
    assert exc_info.value.code == 1008


def test_websocket_connection_revoked_token_rejected(client):
    """Scenario 12: Revoked session cookie is rejected with 1008 even with valid Origin."""
    token = create_access_token({
        "sub": "responder@crisismind.org",
        "role": "responder",
        "full_name": "Field Responder",
    })
    revoke_token(token)

    client.cookies.set("crisismind_auth_token", token)
    with pytest.raises(WebSocketDisconnect) as exc_info:
        with client.websocket_connect(
            "/ws/incidents",
            headers={"Origin": "http://localhost:5173"},
        ):
            pass
    assert exc_info.value.code == 1008


# ============================================================================
# PART 2: Finding B — Cryptographically Authenticated (HMAC) CSRF Defense
# ============================================================================

def test_generate_csrf_token_structure_and_signature():
    """Scenario 13: generate_csrf_token produces valid entropy and HMAC-SHA256 signature."""
    token = generate_csrf_token()
    assert "." in token
    parts = token.split(".")
    assert len(parts) == 2
    entropy, sig = parts
    assert len(entropy) == 48  # 24 bytes in hex
    assert len(sig) == 64      # 32 bytes SHA256 in hex

    # Verify signature matches expected HMAC
    expected_sig = hmac.new(
        get_secret_key().encode("utf-8"),
        entropy.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    assert hmac.compare_digest(sig, expected_sig)


def test_verify_csrf_token_valid():
    """Scenario 14: verify_csrf_token returns True for genuine tokens."""
    token = generate_csrf_token()
    assert verify_csrf_token(token) is True


def test_verify_csrf_token_rejects_unsigned_legacy():
    """Scenario 15: verify_csrf_token rejects unsigned legacy random strings (no weak fallback)."""
    assert verify_csrf_token("a" * 48) is False
    assert verify_csrf_token("legacy_raw_random_hex_without_dot") is False
    assert verify_csrf_token("") is False
    assert verify_csrf_token(None) is False


def test_verify_csrf_token_rejects_tampered_entropy():
    """Scenario 16: Modifying entropy invalidates the HMAC signature."""
    token = generate_csrf_token()
    entropy, sig = token.split(".")
    tampered_entropy = ("0" if entropy[0] != "0" else "1") + entropy[1:]
    tampered_token = f"{tampered_entropy}.{sig}"
    assert verify_csrf_token(tampered_token) is False


def test_verify_csrf_token_rejects_forged_signature():
    """Scenario 17: Forged signature causes verification failure."""
    token = generate_csrf_token()
    entropy, _ = token.split(".")
    fake_sig = "a" * 64
    forged_token = f"{entropy}.{fake_sig}"
    assert verify_csrf_token(forged_token) is False


def test_login_rotates_and_issues_signed_csrf_token(client):
    """Scenario 18: POST /auth/login issues unique, HMAC-signed CSRF tokens on each login."""
    resp1 = client.post(
        "/auth/login",
        json={"username": "responder@crisismind.org", "password": "Emergency2026!"},
    )
    assert resp1.status_code == 200
    token1 = resp1.json()["csrf_token"]
    assert verify_csrf_token(token1) is True

    resp2 = client.post(
        "/auth/login",
        json={"username": "responder@crisismind.org", "password": "Emergency2026!"},
    )
    assert resp2.status_code == 200
    token2 = resp2.json()["csrf_token"]
    assert verify_csrf_token(token2) is True

    # Tokens must be distinct (rotated)
    assert token1 != token2


def test_cookie_auth_mutating_request_with_valid_signed_csrf(client):
    """Scenario 19: Valid signed CSRF token allows state-changing request."""
    login_resp = client.post(
        "/auth/login",
        json={"username": "responder@crisismind.org", "password": "Emergency2026!"},
    )
    csrf_token = login_resp.json()["csrf_token"]

    resp = client.post(
        "/auth/logout",
        headers={"X-CSRF-Token": csrf_token},
    )
    assert resp.status_code == 200


def test_cookie_auth_mutating_request_rejects_subdomain_cookie_tossing(client):
    """Scenario 20: Attacker tossing unsigned cookie from untrusted subdomain is rejected."""
    login_resp = client.post(
        "/auth/login",
        json={"username": "responder@crisismind.org", "password": "Emergency2026!"},
    )
    assert login_resp.status_code == 200

    # Attacker on compromised subdomain tosses an unsigned cookie and sends matching header
    tossed_val = "attacker_injected_cookie_val_1234567890"
    client.cookies.set("crisismind_csrf_token", tossed_val)

    resp = client.post(
        "/auth/logout",
        headers={"X-CSRF-Token": tossed_val},
    )
    assert resp.status_code == 403
    assert "invalid cryptographic signature" in resp.json()["detail"].lower()


def test_cookie_auth_mutating_request_missing_csrf_header(client):
    """Scenario 21: Missing X-CSRF-Token header returns HTTP 403."""
    client.post(
        "/auth/login",
        json={"username": "responder@crisismind.org", "password": "Emergency2026!"},
    )
    resp = client.post("/auth/logout")
    assert resp.status_code == 403
    assert "CSRF token missing" in resp.json()["detail"]


def test_cookie_auth_mutating_request_mismatched_tokens(client):
    """Scenario 22: Mismatched validly signed tokens return HTTP 403."""
    client.post(
        "/auth/login",
        json={"username": "responder@crisismind.org", "password": "Emergency2026!"},
    )
    different_valid_csrf = generate_csrf_token()

    resp = client.post(
        "/auth/logout",
        headers={"X-CSRF-Token": different_valid_csrf},
    )
    assert resp.status_code == 403
    assert "CSRF token mismatch" in resp.json()["detail"]


def test_safe_get_requests_exempt_from_csrf(client):
    """Scenario 23: Safe GET requests succeed with cookie auth and no CSRF header."""
    client.post(
        "/auth/login",
        json={"username": "responder@crisismind.org", "password": "Emergency2026!"},
    )
    resp = client.get("/auth/me")
    assert resp.status_code == 200
    assert resp.json()["user"]["username"] == "responder@crisismind.org"


def test_bearer_token_exempt_from_csrf(client):
    """Scenario 24: Non-browser Bearer token requests succeed without CSRF headers."""
    client.cookies.clear()
    token = create_access_token({
        "sub": "responder@crisismind.org",
        "role": "responder",
        "full_name": "Field Responder",
    })

    resp = client.post(
        "/auth/logout",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200


def test_regression_sec04_simulation_with_signed_csrf(client):
    """Scenario 25: SEC-04 simulation endpoint functions with signed CSRF tokens."""
    login_resp = client.post(
        "/auth/login",
        json={"username": "responder@crisismind.org", "password": "Emergency2026!"},
    )
    csrf_token = login_resp.json()["csrf_token"]

    inc = database.save_incident({
        "location": "Vasant Kunj, Delhi",
        "description": "Urban flash flooding near mall",
        "disaster_type": "Flood",
        "severity": 4,
        "people_at_risk": 15,
    })

    sim_payload = {
        "incident_id": inc["id"],
        "severity": "High",
        "people_at_risk": 20,
        "disaster_type": "Flood",
    }

    resp = client.post(
        "/simulate",
        json=sim_payload,
        headers={"X-CSRF-Token": csrf_token},
    )
    assert resp.status_code == 200
    assert resp.json()["is_simulation"] is True
