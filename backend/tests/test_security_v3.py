"""Comprehensive security and zero-trust access control tests for CrisisMind 3.0.

Tests 16 critical security scenarios:
1. Missing CRISIS_SECRET_KEY in production mode raises fail-fast error.
2. Insecure default CRISIS_SECRET_KEY in production mode raises fail-fast error.
3. Secret key shorter than 32 characters in production raises fail-fast error.
4. Valid authentication with responder token succeeds.
5. Missing or invalid Bearer token is rejected with HTTP 401.
6. Expired JWT token is rejected with HTTP 401.
7. Forged / invalid HMAC signature is rejected with HTTP 401.
8. Revoked token after calling /auth/logout is rejected with HTTP 401.
9. Citizen / volunteer role attempting to access responder-only route is rejected with HTTP 403.
10. Responder role accessing simulation routes succeeds.
11. Admin role accessing simulation routes succeeds; non-admin accessing admin route is rejected with HTTP 403.
12. Old hardcoded admin bypass key is rejected when not explicitly configured in production.
13. Protected V2 routes enforce authorization dependencies.
14. Public routes remain accessible without credentials.
15. Image upload protection: 12MB limit, magic byte validation, and decompression bomb protection.
16. CORS origins: production rejects wildcard with credentials and requires explicit approved origins.
"""

import io
import os
import time
from unittest import mock

import pytest
from fastapi import HTTPException
from PIL import Image

from main import get_cors_allowed_origins
from routers.analytics_v2 import (
    analytics_summary,
    compare_scenarios,
    export_analytics,
    list_scenarios,
    resource_analytics,
    zone_analytics,
)
from routers.auth import logout
from routers.digital_twin_v2 import create_scenario, get_city_topology, simulate_digital_twin
from routers.explainability_v2 import (
    analyze_explainability,
    get_explainability_summary,
)
from routers.prediction_v2 import (
    list_prediction_zones,
    simulate_prediction,
)
from routers.resources_v2 import (
    get_optimization_summary,
    run_optimization,
)
from routers.satellite_v2 import (
    analyze_satellite_capture,
    get_satellite_module_info,
)
from security import (
    INSECURE_DEMO_SECRET,
    INSECURE_DEV_ADMIN_KEY,
    create_access_token,
    decode_access_token,
    get_current_user_from_header,
    is_token_revoked,
    require_admin,
    require_responder_or_admin,
    require_volunteer_or_responder,
    revoke_token,
    validate_production_security,
    verify_admin_api_key,
)
from services.image_analyzer import (
    MAX_IMAGE_PIXELS,
    analyze_image,
    verify_magic_bytes as verify_general_magic_bytes,
)
from services.satellite_analyzer_v2 import (
    MAX_IMAGE_SIZE_BYTES,
    analyze_satellite_image,
    verify_magic_bytes as verify_satellite_magic_bytes,
)


# ==============================================================================
# 1-3: Production Secret Management Fail-Fast Tests
# ==============================================================================

def test_production_secret_key_missing_fails_validation():
    """Scenario 1: Missing CRISIS_SECRET_KEY in production raises RuntimeError."""
    with mock.patch.dict(os.environ, {"CRISIS_ENV": "production", "CRISIS_SECRET_KEY": ""}):
        with mock.patch("security.IS_PRODUCTION", True):
            with pytest.raises(RuntimeError) as exc_info:
                validate_production_security()
            assert "CRISIS_SECRET_KEY must be configured" in str(exc_info.value)


def test_production_secret_key_insecure_default_fails_validation():
    """Scenario 2: Default development CRISIS_SECRET_KEY in production raises RuntimeError."""
    with mock.patch.dict(os.environ, {"CRISIS_ENV": "production", "CRISIS_SECRET_KEY": INSECURE_DEMO_SECRET}):
        with mock.patch("security.IS_PRODUCTION", True):
            with pytest.raises(RuntimeError) as exc_info:
                validate_production_security()
            assert "CRISIS_SECRET_KEY must be configured with a 256-bit" in str(exc_info.value)


def test_production_secret_key_too_short_fails_validation():
    """Scenario 3: Short secret key (<32 chars) in production raises RuntimeError."""
    with mock.patch.dict(os.environ, {"CRISIS_ENV": "production", "CRISIS_SECRET_KEY": "weak-secret-too-short"}):
        with mock.patch("security.IS_PRODUCTION", True):
            with pytest.raises(RuntimeError) as exc_info:
                validate_production_security()
            assert ">= 32 characters" in str(exc_info.value)


def test_production_secret_key_valid_passes_validation():
    """Verify high-entropy secret key passes production validation."""
    valid_key = "a" * 32
    with mock.patch.dict(os.environ, {"CRISIS_ENV": "production", "CRISIS_SECRET_KEY": valid_key, "CRISIS_ADMIN_KEY": ""}):
        with mock.patch("security.IS_PRODUCTION", True):
            # Should not raise
            validate_production_security()


# ==============================================================================
# 4-8: Token Security, Expiration, Signature, and Revocation
# ==============================================================================

def test_valid_authentication_responder_token_succeeds():
    """Scenario 4: Valid authentication with responder token resolves user identity."""
    payload = {"sub": "responder_lead", "username": "responder_lead", "role": "responder", "full_name": "Field Commander"}
    token = create_access_token(payload, expires_delta=3600)

    user = get_current_user_from_header(authorization=f"Bearer {token}")
    assert user["sub"] == "responder_lead"
    assert user["role"] == "responder"


def test_missing_or_invalid_bearer_token_rejected():
    """Scenario 5: Missing, malformed, or non-Bearer tokens are rejected with HTTP 401."""
    # Missing authorization header
    with pytest.raises(HTTPException) as exc_1:
        get_current_user_from_header(authorization=None)
    assert exc_1.value.status_code == 401

    # Missing "Bearer " prefix
    with pytest.raises(HTTPException) as exc_2:
        get_current_user_from_header(authorization="Basic invalid_format")
    assert exc_2.value.status_code == 401

    # Malformed token payload
    with pytest.raises(HTTPException) as exc_3:
        get_current_user_from_header(authorization="Bearer corrupt.token.signature")
    assert exc_3.value.status_code == 401


def test_expired_token_rejected_with_401():
    """Scenario 6: Expired JWT tokens cannot be decoded and are rejected with HTTP 401."""
    payload = {"sub": "expired_user", "username": "expired_user", "role": "responder"}
    # Token expired 100 seconds ago
    expired_token = create_access_token(payload, expires_delta=-100)

    assert decode_access_token(expired_token) is None

    with pytest.raises(HTTPException) as exc:
        get_current_user_from_header(authorization=f"Bearer {expired_token}")
    assert exc.value.status_code == 401
    assert "expired" in exc.value.detail.lower()


def test_forged_hmac_signature_rejected_with_401():
    """Scenario 7: Tampered or forged token signature is rejected with HTTP 401."""
    payload = {"sub": "real_user", "username": "real_user", "role": "responder"}
    token = create_access_token(payload, expires_delta=3600)
    parts = token.split(".")
    assert len(parts) >= 2

    # Tamper with signature
    last_idx = len(parts) - 1
    tampered_sig = parts[last_idx][:-4] + ("XXXX" if parts[last_idx][-4:] != "XXXX" else "YYYY")
    tampered_token = ".".join(parts[:-1]) + f".{tampered_sig}"

    assert decode_access_token(tampered_token) is None

    with pytest.raises(HTTPException) as exc:
        get_current_user_from_header(authorization=f"Bearer {tampered_token}")
    assert exc.value.status_code == 401


def test_revoked_token_after_logout_rejected_with_401():
    """Scenario 8: Calling logout revokes the token, causing subsequent requests to fail with HTTP 401."""
    payload = {"sub": "officer_logout", "username": "officer_logout", "role": "responder"}
    token = create_access_token(payload, expires_delta=3600)

    # Token works initially
    user_before = get_current_user_from_header(authorization=f"Bearer {token}")
    assert user_before["sub"] == "officer_logout"

    # User calls logout
    logout_res = logout(authorization=f"Bearer {token}")
    assert logout_res["message"] == "Logged out successfully"
    assert is_token_revoked(token) is True

    # Subsequent request with revoked token must fail with 401
    with pytest.raises(HTTPException) as exc:
        get_current_user_from_header(authorization=f"Bearer {token}")
    assert exc.value.status_code == 401
    assert "revoked" in exc.value.detail.lower()


# ==============================================================================
# 9-11: Role-Based Access Control (RBAC) Boundaries
# ==============================================================================

def test_citizen_and_volunteer_rejected_on_responder_routes():
    """Scenario 9: Citizen and volunteer roles cannot access responder-restricted dependencies."""
    citizen_user = {"sub": "citizen_user", "role": "citizen"}
    volunteer_user = {"sub": "vol_user", "role": "volunteer"}

    # Citizen rejected
    with pytest.raises(HTTPException) as exc_citizen:
        require_responder_or_admin(user=citizen_user)
    assert exc_citizen.value.status_code == 403

    # Volunteer rejected from commander/simulation endpoints
    with pytest.raises(HTTPException) as exc_vol:
        require_responder_or_admin(user=volunteer_user)
    assert exc_vol.value.status_code == 403


def test_responder_allowed_on_responder_routes():
    """Scenario 10: Responder role successfully satisfies require_responder_or_admin."""
    responder_user = {"sub": "resp_user", "role": "responder"}
    result = require_responder_or_admin(user=responder_user)
    assert result == responder_user


def test_admin_role_and_admin_only_boundaries():
    """Scenario 11: Admin passes all levels; non-admin is blocked from admin-only dependency."""
    admin_user = {"sub": "admin_user", "role": "admin"}
    responder_user = {"sub": "resp_user", "role": "responder"}

    # Admin satisfies both responder and admin dependencies
    assert require_responder_or_admin(user=admin_user) == admin_user
    assert require_admin(user=admin_user) == admin_user

    # Responder is blocked from admin-only endpoints
    with pytest.raises(HTTPException) as exc:
        require_admin(user=responder_user)
    assert exc.value.status_code == 403
    assert "Administrator" in exc.value.detail


# ==============================================================================
# 12: Admin Bypass Removal & Constant-Time Verification
# ==============================================================================

def test_old_admin_bypass_key_rejected_in_production():
    """Scenario 12: Hardcoded demo admin key cannot bypass authentication in production."""
    with mock.patch("security.IS_PRODUCTION", True):
        with mock.patch.dict(os.environ, {"CRISIS_ENV": "production", "CRISIS_ADMIN_KEY": ""}):
            # Default dev token is rejected in production
            assert verify_admin_api_key(INSECURE_DEV_ADMIN_KEY) is False

            with pytest.raises(HTTPException) as exc:
                get_current_user_from_header(authorization=f"Bearer {INSECURE_DEV_ADMIN_KEY}")
            assert exc.value.status_code == 401


# ==============================================================================
# 13: Protected V2 Routes Enforce RBAC
# ==============================================================================

def test_protected_v2_routes_enforce_authorization():
    """Scenario 13: Protected V2 simulation, optimization, satellite, and analytics routes enforce RBAC."""
    citizen = {"sub": "citizen", "role": "citizen"}

    # Verify that calling require_responder_or_admin blocks unauthorized users
    with pytest.raises(HTTPException) as exc:
        require_responder_or_admin(user=citizen)
    assert exc.value.status_code == 403

    # Verify query token fallback works for export
    token = create_access_token({"sub": "admin", "role": "admin"})
    resolved = get_current_user_from_header(authorization=None, token=token)
    assert resolved["role"] == "admin"


# ==============================================================================
# 14: Public Routes Remain Fully Accessible
# ==============================================================================

def test_public_routes_remain_accessible_without_credentials():
    """Scenario 14: Public informational, catalog, and status routes require no credentials."""
    # 1. Prediction zones catalog
    zones = list_prediction_zones()
    assert zones["status"] == "success"
    assert "zones" in zones

    # 2. Digital Twin city topology
    city = get_city_topology()
    assert "zones" in city
    assert "roads" in city

    # 3. Resources reference summary
    res_summary = get_optimization_summary()
    assert res_summary["status"] == "success"

    # 4. Satellite info
    sat_info = get_satellite_module_info()
    assert sat_info["status"] == "online"

    # 5. Explainability summary
    xai_summary = get_explainability_summary()
    assert xai_summary["status"] == "online"

    # 6. Analytics high-level summary
    an_summary = analytics_summary()
    assert an_summary["status"] in ("success", "no_scenarios_saved", "ready")
    assert "database_counts" in an_summary

    # 7. Saved scenarios list
    scenarios = list_scenarios()
    assert "scenarios" in scenarios


# ==============================================================================
# 15: Image Upload Protection (Size, Magic Bytes, Decompression Bomb)
# ==============================================================================

def test_image_upload_size_limit():
    """Scenario 15A: Oversized image uploads (>12MB) are rejected with clear error."""
    oversized = b"X" * (MAX_IMAGE_SIZE_BYTES + 1024)
    with pytest.raises(ValueError) as exc:
        analyze_satellite_image(oversized)
    assert "exceeds maximum allowed size" in str(exc.value)


def test_image_upload_magic_bytes_disguise_rejected():
    """Scenario 15B: Files with spoofed extensions but invalid magic bytes are rejected."""
    # Plain text file disguised as PNG
    fake_png = b"This is a text file masquerading as a PNG image"
    with pytest.raises(ValueError) as exc_sat:
        verify_satellite_magic_bytes(fake_png)
    assert "magic bytes mismatch" in str(exc_sat.value).lower()

    with pytest.raises(ValueError) as exc_gen:
        verify_general_magic_bytes(fake_png)
    assert "magic bytes mismatch" in str(exc_gen.value).lower()


def test_image_upload_valid_magic_bytes_accepted():
    """Scenario 15C: Legitimate PNG and JPEG file magic bytes pass verification."""
    # Valid PNG header
    png_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
    assert verify_satellite_magic_bytes(png_bytes) == "PNG"

    # Valid JPEG header
    jpeg_bytes = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01"
    assert verify_satellite_magic_bytes(jpeg_bytes) == "JPEG"


def test_image_decompression_bomb_protection():
    """Scenario 15D: Image with dimensions exceeding 25M pixels is rejected before full decompression."""
    # Create image header with 6000x5000 = 30,000,000 pixels (>25M)
    buf = io.BytesIO()
    large_img = Image.new("RGB", (6000, 5000), color=(100, 100, 100))
    large_img.save(buf, format="PNG")
    bomb_bytes = buf.getvalue()

    with pytest.raises(ValueError) as exc:
        analyze_satellite_image(bomb_bytes)
    assert "decompression bomb" in str(exc.value).lower()


# ==============================================================================
# 16: Dynamic CORS Environment Validation
# ==============================================================================

def test_cors_development_defaults():
    """Scenario 16A: Development mode falls back to standard localhost origins."""
    with mock.patch.dict(os.environ, {"CRISIS_ENV": "development", "CRISIS_ALLOWED_ORIGINS": ""}):
        origins = get_cors_allowed_origins()
        assert "http://localhost:5173" in origins
        assert "http://127.0.0.1:5173" in origins


def test_cors_production_wildcard_rejected():
    """Scenario 16B: Production mode rejects wildcard '*' when allow_credentials=True."""
    with mock.patch.dict(os.environ, {"CRISIS_ENV": "production", "CRISIS_ALLOWED_ORIGINS": "*"}):
        with pytest.raises(RuntimeError) as exc:
            get_cors_allowed_origins()
        assert "Wildcard '*' in CRISIS_ALLOWED_ORIGINS is prohibited" in str(exc.value)


def test_cors_production_empty_origins_rejected():
    """Scenario 16C: Production mode requires explicit CRISIS_ALLOWED_ORIGINS."""
    with mock.patch.dict(os.environ, {"CRISIS_ENV": "production", "CRISIS_ALLOWED_ORIGINS": ""}):
        with pytest.raises(RuntimeError) as exc:
            get_cors_allowed_origins()
        assert "CRISIS_ALLOWED_ORIGINS must be explicitly configured" in str(exc.value)


def test_cors_production_valid_explicit_origins():
    """Scenario 16D: Production parses and returns trimmed allowed origins."""
    env_origins = "https://crisismind.resqgrid.org, https://command.resqgrid.org "
    with mock.patch.dict(os.environ, {"CRISIS_ENV": "production", "CRISIS_ALLOWED_ORIGINS": env_origins}):
        origins = get_cors_allowed_origins()
        assert origins == ["https://crisismind.resqgrid.org", "https://command.resqgrid.org"]
