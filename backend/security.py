"""Security, privacy, authentication, and sanitization utilities for CrisisMind.

Hardened for CrisisMind 3.0 Production Readiness:
- Zero-trust role-based access control (RBAC).
- Secure secret management with production fail-fast enforcement.
- Constant-time API key verification eliminating backdoors.
- Token expiration, signature integrity, and in-memory revocation blocklist.
- Sliding-window rate limiting and coordinate privacy fuzzing.
"""

import base64
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import threading
import time
from typing import Any, Callable
from fastapi import Depends, Header, HTTPException, Query, Request, status

logger = logging.getLogger("crisismind.security")

# Environment detection
CRISIS_ENV = os.getenv("CRISIS_ENV", "development").lower()
IS_PRODUCTION = CRISIS_ENV in ("production", "prod")

INSECURE_DEMO_SECRET = "crisismind-emergency-secret-key-2026"
INSECURE_DEV_ADMIN_KEY = "crisismind-dev-responder-token"


def get_secret_key() -> str:
    """Retrieve secret key from environment or fail-safe in production."""
    key = os.getenv("CRISIS_SECRET_KEY", "").strip()

    is_prod = IS_PRODUCTION or os.getenv("CRISIS_ENV", "").lower() in ("production", "prod")
    if is_prod:
        if not key or key == INSECURE_DEMO_SECRET or len(key) < 32:
            raise RuntimeError(
                "CRITICAL SECURITY CONFIGURATION ERROR: "
                "In production mode, CRISIS_SECRET_KEY must be set to a high-entropy secret "
                "with at least 32 characters. Found insecure or missing key."
            )
        return key

    # Development / Test fallback
    if not key or key == INSECURE_DEMO_SECRET:
        logger.warning(
            "Using development default CRISIS_SECRET_KEY. "
            "For production deployment, set a 256-bit random CRISIS_SECRET_KEY."
        )
        return INSECURE_DEMO_SECRET
    return key


def get_admin_api_key() -> str | None:
    """Retrieve administrator API key, disallowing insecure defaults in production."""
    key = os.getenv("CRISIS_ADMIN_KEY", "").strip()

    is_prod = IS_PRODUCTION or os.getenv("CRISIS_ENV", "").lower() in ("production", "prod")
    if is_prod:
        if not key:
            return None  # Master API key disabled by default in production
        if key == INSECURE_DEV_ADMIN_KEY or len(key) < 32:
            raise RuntimeError(
                "CRITICAL SECURITY CONFIGURATION ERROR: "
                "In production mode, CRISIS_ADMIN_KEY must be at least 32 characters and cannot "
                "match development defaults. Disable it by leaving CRISIS_ADMIN_KEY unset."
            )
        return key

    # Development / Test mode fallback
    return key or INSECURE_DEV_ADMIN_KEY


SECRET_KEY = get_secret_key()
ADMIN_API_KEY = get_admin_api_key()
ENFORCE_INCIDENT_PRIVACY = os.getenv("CRISIS_ENFORCE_PRIVACY", "true").lower() in ("true", "1", "yes")

# Default token lifetime: 24 hours (configurable via ACCESS_TOKEN_EXPIRE_MINUTES)
DEFAULT_TOKEN_EXPIRATION_SECONDS = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440")) * 60

# In-memory revocation blocklist
_REVOKED_TOKENS: set[str] = set()
_REVOKED_TOKENS_LOCK = threading.Lock()

# Maximum string lengths to prevent payload inflation / DoS
MAX_LOCATION_LENGTH = 120
MAX_DESCRIPTION_LENGTH = 2000


def revoke_token(token: str) -> None:
    """Add a session token to the in-memory revocation blocklist."""
    if not token or not isinstance(token, str):
        return
    clean_token = token.replace("Bearer ", "").strip()
    with _REVOKED_TOKENS_LOCK:
        _REVOKED_TOKENS.add(clean_token)
        # Periodic pruning if blocklist exceeds 10,000 items
        if len(_REVOKED_TOKENS) > 10000:
            _REVOKED_TOKENS.clear()


def is_token_revoked(token: str) -> bool:
    """Check whether a session token has been revoked."""
    if not token or not isinstance(token, str):
        return True
    clean_token = token.replace("Bearer ", "").strip()
    with _REVOKED_TOKENS_LOCK:
        return clean_token in _REVOKED_TOKENS


def verify_admin_api_key(provided_key: str | None) -> bool:
    """Verify administrator API key in constant time to prevent timing attacks."""
    if not provided_key or not isinstance(provided_key, str):
        return False
    current_admin_key = get_admin_api_key()
    if not current_admin_key:
        return False
    return hmac.compare_digest(provided_key.strip(), current_admin_key.strip())


class RateLimiter:
    """Thread-safe sliding-window rate limiter preventing brute force and DoS attacks."""

    def __init__(self, max_requests: int, window_seconds: int) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._requests: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def is_allowed(self, client_id: str) -> tuple[bool, int]:
        """Check whether request from client_id is within limits; returns (allowed, retry_after)."""
        now = time.time()
        cutoff = now - self.window_seconds
        with self._lock:
            timestamps = self._requests.get(client_id, [])
            timestamps = [t for t in timestamps if t > cutoff]
            if len(timestamps) >= self.max_requests:
                earliest = timestamps[0]
                retry_after = max(1, int(earliest + self.window_seconds - now))
                self._requests[client_id] = timestamps
                return False, retry_after

            timestamps.append(now)
            self._requests[client_id] = timestamps
            return True, 0

    def reset(self) -> None:
        """Reset internal rate limiting records (useful for test isolation)."""
        with self._lock:
            self._requests.clear()


# Pre-configured operational limiters
auth_rate_limiter = RateLimiter(max_requests=10, window_seconds=60)
report_rate_limiter = RateLimiter(max_requests=30, window_seconds=60)
tracking_rate_limiter = RateLimiter(max_requests=60, window_seconds=60)
volunteer_reg_rate_limiter = RateLimiter(max_requests=15, window_seconds=60)
weather_rate_limiter = RateLimiter(max_requests=60, window_seconds=60)
geospatial_rate_limiter = RateLimiter(max_requests=60, window_seconds=60)
ml_rate_limiter = RateLimiter(max_requests=60, window_seconds=60)
coordination_rate_limiter = RateLimiter(max_requests=60, window_seconds=60)


def check_rate_limit(limiter: RateLimiter) -> Callable[[Request], None]:
    """FastAPI dependency factory enforcing rate limits by client IP."""
    def dependency(request: Request) -> None:
        if os.getenv("CRISIS_DISABLE_RATE_LIMIT", "").lower() in ("true", "1", "yes"):
            return

        client_ip = request.client.host if request.client else "127.0.0.1"
        allowed, retry_after = limiter.is_allowed(client_ip)
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Rate limit exceeded. Please wait {retry_after} seconds before retrying.",
                headers={"Retry-After": str(retry_after)},
            )
    return dependency


def hash_password(password: str, salt: str | None = None) -> tuple[str, str]:
    """Hash a password using PBKDF2-HMAC-SHA256 with a unique salt."""
    if not salt:
        salt = secrets.token_hex(16)
    key = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        iterations=100_000,
    )
    return key.hex(), salt


def verify_password(password: str, password_hash: str, salt: str) -> bool:
    """Verify a password against stored PBKDF2 hash and salt in constant time."""
    computed_hash, _ = hash_password(password, salt)
    return hmac.compare_digest(computed_hash, password_hash)


def create_access_token(
    data: dict[str, Any],
    expires_delta: int = DEFAULT_TOKEN_EXPIRATION_SECONDS,
) -> str:
    """Create a signed, base64url-encoded bearer session token with expiration."""
    payload = dict(data)
    now = int(time.time())
    payload["iat"] = now
    payload["exp"] = now + expires_delta

    payload_json = json.dumps(payload, separators=(",", ":"), sort_keys=True)
    payload_b64 = base64.urlsafe_b64encode(payload_json.encode("utf-8")).decode("utf-8").rstrip("=")

    signature = hmac.new(
        get_secret_key().encode("utf-8"),
        payload_b64.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    return f"{payload_b64}.{signature}"


def decode_access_token(token: str) -> dict[str, Any] | None:
    """Validate token signature, expiration, and revocation status."""
    if not isinstance(token, str) or "." not in token:
        return None

    clean_token = token.replace("Bearer ", "").strip()
    if is_token_revoked(clean_token):
        return None

    try:
        parts = clean_token.split(".")
        if len(parts) == 2:
            payload_b64, signature = parts
        elif len(parts) == 3:
            # Standard 3-part JWT format header.payload.signature
            _, payload_b64, signature = parts
        else:
            return None

        # Verify HMAC signature in constant time
        expected_sig = hmac.new(
            get_secret_key().encode("utf-8"),
            payload_b64.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

        if not hmac.compare_digest(signature, expected_sig):
            return None

        # Add base64 padding
        padding = "=" * (4 - (len(payload_b64) % 4)) if len(payload_b64) % 4 else ""
        payload_json = base64.urlsafe_b64decode((payload_b64 + padding).encode("utf-8")).decode("utf-8")
        payload = json.loads(payload_json)

        # Check expiration
        now = time.time()
        if payload.get("exp") and now > payload["exp"]:
            return None

        # Check issued-at (cannot be in the future beyond 10s clock skew)
        if payload.get("iat") and payload["iat"] > now + 10:
            return None

        return payload
    except Exception:
        return None


def sanitize_input_text(text: str) -> str:
    """Strip dangerous HTML tags and trim whitespace to mitigate injection."""
    if not isinstance(text, str):
        return ""
    cleaned = re.sub(r"<[^>]*>", "", text)
    return cleaned.strip()


def is_authenticated_responder(authorization: Any = None, api_key: Any = None) -> bool:
    """Validate if request has valid responder credentials via session token or admin key."""
    if isinstance(api_key, str) and verify_admin_api_key(api_key):
        return True

    if isinstance(authorization, str):
        token = authorization.replace("Bearer ", "").strip()
        if verify_admin_api_key(token):
            return True
        payload = decode_access_token(token)
        if payload and payload.get("role") in ("responder", "admin"):
            return True

    return False


def get_current_user_from_header(
    authorization: str | None = Header(default=None),
    token: str | None = Query(default=None),
) -> dict[str, Any]:
    """FastAPI dependency: require an authenticated user or raise HTTP 401."""
    token_str = ""
    if isinstance(authorization, str) and authorization.startswith("Bearer "):
        token_str = authorization.replace("Bearer ", "").strip()
    elif isinstance(token, str) and token.strip():
        token_str = token.strip()

    if not token_str:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please provide a valid Bearer token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if verify_admin_api_key(token_str):
        return {"username": "admin", "role": "admin", "full_name": "CrisisMind System Admin"}

    payload = decode_access_token(token_str)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid, expired, or revoked session token. Please log in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return payload


def get_optional_current_user(
    authorization: str | None = Header(default=None),
    token: str | None = Query(default=None),
) -> dict[str, Any] | None:
    """FastAPI dependency: return user dict if valid Bearer token is provided, None otherwise."""
    token_str = ""
    if isinstance(authorization, str) and authorization.startswith("Bearer "):
        token_str = authorization.replace("Bearer ", "").strip()
    elif isinstance(token, str) and token.strip():
        token_str = token.strip()

    if not token_str:
        return None
    if verify_admin_api_key(token_str):
        return {"username": "admin", "role": "admin", "full_name": "CrisisMind System Admin"}
    return decode_access_token(token_str)


def require_admin(user: dict[str, Any] = Depends(get_current_user_from_header)) -> dict[str, Any]:
    """Dependency: require user to have 'admin' role."""
    role = user.get("role", "").lower()
    if role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access restricted: System Administrator privileges required.",
        )
    return user


def require_responder_or_admin(user: dict[str, Any] = Depends(get_current_user_from_header)) -> dict[str, Any]:
    """Dependency: require user to have 'responder' or 'admin' role."""
    role = user.get("role", "").lower()
    if role not in ("responder", "admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access restricted: Authorized emergency responders and commanders only.",
        )
    return user


def require_volunteer_or_responder(user: dict[str, Any] = Depends(get_current_user_from_header)) -> dict[str, Any]:
    """Dependency: require user to have 'volunteer', 'responder', or 'admin' role."""
    role = user.get("role", "").lower()
    if role not in ("volunteer", "responder", "admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access restricted: Valid volunteer or emergency responder account required.",
        )
    return user


def require_volunteer(user: dict[str, Any] = Depends(get_current_user_from_header)) -> dict[str, Any]:
    """Dependency: require user to have 'volunteer' role (or responder/admin acting on behalf)."""
    role = user.get("role", "").lower()
    if role not in ("volunteer", "responder", "admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access restricted: Valid volunteer account required.",
        )
    return user


def fuzz_coordinate(coord: float | None, precision: int = 2) -> float | None:
    """Fuzz GPS coordinate to ~1.1km grid precision to protect victim residence privacy."""
    if coord is None:
        return None
    return round(float(coord), precision)


def apply_incident_privacy(incident: dict[str, Any], is_authorized: bool, force_mask: bool = False) -> dict[str, Any]:
    """Protect victim privacy by masking exact coordinates and personal details if not authorized."""
    if is_authorized and not force_mask:
        return incident
    if not ENFORCE_INCIDENT_PRIVACY and not force_mask:
        return incident

    sanitized = dict(incident)
    if sanitized.get("latitude") is not None:
        sanitized["latitude"] = fuzz_coordinate(sanitized["latitude"], precision=2)
    if sanitized.get("longitude") is not None:
        sanitized["longitude"] = fuzz_coordinate(sanitized["longitude"], precision=2)
    sanitized["privacy_masked"] = True
    return sanitized


def validate_production_security() -> None:
    """Validate that environment security configurations satisfy production criteria.
    
    Called during application lifespan startup.
    """
    is_prod = IS_PRODUCTION or os.getenv("CRISIS_ENV", "").lower() in ("production", "prod")
    if is_prod:
        # Check SECRET_KEY
        key = os.getenv("CRISIS_SECRET_KEY", "").strip()
        if not key or key == INSECURE_DEMO_SECRET or len(key) < 32:
            raise RuntimeError(
                "CRITICAL SECURITY CONFIGURATION ERROR: "
                "CRISIS_SECRET_KEY must be configured with a 256-bit high-entropy secret "
                "(>= 32 characters) in production mode."
            )

        # Check ADMIN_KEY
        admin_key = os.getenv("CRISIS_ADMIN_KEY", "").strip()
        if admin_key and (admin_key == INSECURE_DEV_ADMIN_KEY or len(admin_key) < 32):
            raise RuntimeError(
                "CRITICAL SECURITY CONFIGURATION ERROR: "
                "CRISIS_ADMIN_KEY cannot use development defaults in production mode."
            )
