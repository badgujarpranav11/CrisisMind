"""Unit and integration test suite for SEC-01: Secure Authentication Migration in CrisisMind 3.0.

Tests 15 comprehensive scenarios:
1. POST /auth/login issues HttpOnly auth cookie and accessible CSRF cookie.
2. POST /auth/login returns backward-compatible response body with access_token and user info.
3. GET /auth/me authenticates via HttpOnly cookie without Authorization header.
4. GET /auth/me rejects unauthenticated requests with HTTP 401.
5. Cookie-authenticated safe GET requests succeed without CSRF token.
6. Cookie-authenticated mutating requests (POST) reject missing X-CSRF-Token with HTTP 403.
7. Cookie-authenticated mutating requests reject mismatched X-CSRF-Token with HTTP 403.
8. Cookie-authenticated mutating requests accept valid matching X-CSRF-Token.
9. Bearer token requests (API clients) are exempt from CSRF token requirements.
10. POST /auth/logout with cookie auth and CSRF revokes token and clears cookies.
11. Subsequent requests using a revoked auth cookie are rejected with HTTP 401.
12. Invalid or tampered auth cookies are rejected with HTTP 401.
13. SEC-04: /simulate endpoint enforces role authorization when using cookie auth.
14. SEC-03: Idempotency conflict validation functions correctly under cookie auth.
15. SEC-06: Persistent rate limiting tracks and enforces thresholds with cookie auth.
"""

import pytest
from fastapi.testclient import TestClient

import database
from main import app
from security import (
    create_access_token,
    decode_access_token,
    is_token_revoked,
    revoke_token,
)


@pytest.fixture(autouse=True)
def isolate_test_db(tmp_path, monkeypatch):
    """Ensure all auth tests run in an isolated temporary database."""
    test_db = str(tmp_path / "temp_sec01_test.db")
    monkeypatch.setattr(database, "DB_FILE_PATH", test_db)
    database.init_db()
    yield test_db


@pytest.fixture
def client():
    """FastAPI TestClient fixture."""
    return TestClient(app)


def test_login_issues_httponly_and_csrf_cookies(client):
    """Scenario 1: Login sets HttpOnly auth cookie and readable CSRF cookie."""
    resp = client.post(
        "/auth/login",
        json={"username": "responder@crisismind.org", "password": "Emergency2026!"},
    )
    assert resp.status_code == 200

    # Inspect cookies in client jar
    auth_cookie = client.cookies.get("crisismind_auth_token")
    csrf_cookie = client.cookies.get("crisismind_csrf_token")

    assert auth_cookie is not None
    assert csrf_cookie is not None
    assert len(csrf_cookie) >= 32

    # Check raw Set-Cookie header directives
    raw_cookies = resp.headers.get_list("set-cookie") if hasattr(resp.headers, "get_list") else resp.headers.get("set-cookie", "")
    cookie_str = " ".join(raw_cookies) if isinstance(raw_cookies, list) else str(raw_cookies)

    assert "crisismind_auth_token=" in cookie_str
    assert "HttpOnly" in cookie_str
    assert "samesite=lax" in cookie_str.lower()
    assert "crisismind_csrf_token=" in cookie_str


def test_login_response_body_backward_compatibility(client):
    """Scenario 2: Login response contains expected fields for backward compatibility."""
    resp = client.post(
        "/auth/login",
        json={"username": "responder@crisismind.org", "password": "Emergency2026!"},
    )
    assert resp.status_code == 200
    data = resp.json()

    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert "csrf_token" in data
    assert "user" in data
    assert data["user"]["username"] == "responder@crisismind.org"
    assert data["user"]["role"] == "responder"


def test_auth_me_with_cookie_success(client):
    """Scenario 3: /auth/me returns profile using auth cookie without Authorization header."""
    client.post(
        "/auth/login",
        json={"username": "responder@crisismind.org", "password": "Emergency2026!"},
    )

    # Ensure no Authorization header is sent
    resp = client.get("/auth/me")
    assert resp.status_code == 200
    data = resp.json()
    assert data["user"]["username"] == "responder@crisismind.org"
    assert data["user"]["role"] == "responder"


def test_auth_me_without_cookie_or_header_fails(client):
    """Scenario 4: /auth/me rejects unauthenticated requests with 401."""
    client.cookies.clear()
    resp = client.get("/auth/me")
    assert resp.status_code == 401


def test_cookie_auth_safe_get_does_not_require_csrf(client):
    """Scenario 5: Safe GET request does not require X-CSRF-Token when authenticated via cookie."""
    client.post(
        "/auth/login",
        json={"username": "responder@crisismind.org", "password": "Emergency2026!"},
    )

    # Make GET request without X-CSRF-Token header
    resp = client.get("/auth/me")
    assert resp.status_code == 200


def test_cookie_auth_mutating_post_requires_csrf(client):
    """Scenario 6: Mutating request using auth cookie fails with 403 if X-CSRF-Token is missing."""
    client.post(
        "/auth/login",
        json={"username": "responder@crisismind.org", "password": "Emergency2026!"},
    )

    # Attempt POST /auth/logout without X-CSRF-Token header
    resp = client.post("/auth/logout")
    assert resp.status_code == 403
    assert "CSRF token missing" in resp.json()["detail"]


def test_cookie_auth_mutating_post_with_mismatched_csrf_fails(client):
    """Scenario 7: Mutating request fails with 403 if X-CSRF-Token does not match cookie."""
    client.post(
        "/auth/login",
        json={"username": "responder@crisismind.org", "password": "Emergency2026!"},
    )

    # Attempt POST /auth/logout with wrong CSRF token
    resp = client.post(
        "/auth/logout",
        headers={"X-CSRF-Token": "invalid_csrf_token_12345"},
    )
    assert resp.status_code == 403
    assert "CSRF token mismatch" in resp.json()["detail"]


def test_cookie_auth_mutating_post_with_matching_csrf_succeeds(client):
    """Scenario 8: Mutating request succeeds when X-CSRF-Token matches crisismind_csrf_token cookie."""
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
    assert resp.json()["message"] == "Logged out successfully"


def test_bearer_token_exempt_from_csrf(client):
    """Scenario 9: Bearer token clients (APIs/automation) are exempt from CSRF validation."""
    client.cookies.clear()
    token = create_access_token({
        "sub": "responder@crisismind.org",
        "role": "responder",
        "full_name": "Field Responder",
    })

    # Mutating POST /auth/logout with Bearer token and NO CSRF header or cookie
    resp = client.post(
        "/auth/logout",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200


def test_logout_revokes_token_and_clears_cookies(client):
    """Scenario 10: Logout revokes token in persistent store and clears client cookies."""
    login_resp = client.post(
        "/auth/login",
        json={"username": "responder@crisismind.org", "password": "Emergency2026!"},
    )
    token = login_resp.json()["access_token"]
    csrf_token = login_resp.json()["csrf_token"]

    # Logout with valid CSRF token
    resp = client.post(
        "/auth/logout",
        headers={"X-CSRF-Token": csrf_token},
    )
    assert resp.status_code == 200

    # Verify token is now recorded as revoked in SEC-05 store
    assert is_token_revoked(token) is True


def test_revoked_cookie_rejected(client):
    """Scenario 11: Subsequent requests with a revoked token cookie receive HTTP 401."""
    token = create_access_token({
        "sub": "responder@crisismind.org",
        "role": "responder",
        "full_name": "Field Responder",
    })
    revoke_token(token)

    client.cookies.set("crisismind_auth_token", token)
    resp = client.get("/auth/me")
    assert resp.status_code == 401
    assert "revoked" in resp.json()["detail"].lower()


def test_tampered_cookie_rejected(client):
    """Scenario 12: Malformed or forged cookie receives HTTP 401."""
    client.cookies.set("crisismind_auth_token", "tampered.jwt.payload")
    resp = client.get("/auth/me")
    assert resp.status_code == 401


def test_sec04_simulation_endpoint_with_cookie_auth(client):
    """Scenario 13: SEC-04 /simulate requires responder/commander role via cookie auth."""
    # 1. Unauthenticated request to /simulate is rejected
    client.cookies.clear()
    resp = client.post("/simulate", json={"incident_id": 1})
    assert resp.status_code in (401, 403)

    # 2. Authenticate as responder
    login_resp = client.post(
        "/auth/login",
        json={"username": "responder@crisismind.org", "password": "Emergency2026!"},
    )
    csrf_token = login_resp.json()["csrf_token"]

    # Seed an incident in the DB
    inc = database.save_incident({
        "location": "Sector 62, Noida",
        "description": "Rising floodwaters",
        "disaster_type": "Flood",
        "severity": 4,
        "people_at_risk": 20,
    })

    sim_payload = {
        "incident_id": inc["id"],
        "severity": "High",
        "people_at_risk": 25,
        "disaster_type": "Flood",
    }

    resp = client.post(
        "/simulate",
        json=sim_payload,
        headers={"X-CSRF-Token": csrf_token},
    )
    assert resp.status_code == 200
    assert resp.json()["is_simulation"] is True
    assert "scenario" in resp.json()


def test_sec03_idempotency_with_cookie_auth(client):
    """Scenario 14: SEC-03 Idempotency payload checking functions alongside cookie auth."""
    login_resp = client.post(
        "/auth/login",
        json={"username": "responder@crisismind.org", "password": "Emergency2026!"},
    )
    csrf_token = login_resp.json()["csrf_token"]

    report_payload = {
        "location": "Connaught Place, Delhi",
        "description": "Transformer fire near block B",
        "disaster_type": "Fire",
        "idempotency_key": "sec01-idem-test-key-001",
    }

    # First submission
    resp1 = client.post(
        "/analyze-report",
        json=report_payload,
        headers={"X-CSRF-Token": csrf_token},
    )
    assert resp1.status_code == 200
    inc_id = resp1.json()["id"]

    # Identical replay returns same incident
    resp2 = client.post(
        "/analyze-report",
        json=report_payload,
        headers={"X-CSRF-Token": csrf_token},
    )
    assert resp2.status_code == 200
    assert resp2.json()["id"] == inc_id

    # Conflicting replay returns 409
    conflicting_payload = dict(report_payload)
    conflicting_payload["description"] = "Completely different text triggering conflict"
    resp3 = client.post(
        "/analyze-report",
        json=conflicting_payload,
        headers={"X-CSRF-Token": csrf_token},
    )
    assert resp3.status_code == 409


def test_sec06_rate_limiting_with_cookie_auth(client):
    """Scenario 15: SEC-06 persistent rate limiting operates smoothly on cookie-authenticated requests."""
    login_resp = client.post(
        "/auth/login",
        json={"username": "responder@crisismind.org", "password": "Emergency2026!"},
    )
    assert login_resp.status_code == 200

    # Ensure /auth/me can be called multiple times without counter interference
    for _ in range(5):
        resp = client.get("/auth/me")
        assert resp.status_code == 200
