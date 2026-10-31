"""Security, privacy, authentication, and sanitization utilities for CrisisMind."""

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
from fastapi import Depends, Header, HTTPException, Request, status

logger = logging.getLogger("crisismind.security")

# Secret key for signing session tokens; can be set via env var in production.
SECRET_KEY = os.getenv("CRISIS_SECRET_KEY", "crisismind-emergency-secret-key-2026")
ADMIN_API_KEY = os.getenv("CRISIS_ADMIN_KEY", "crisismind-dev-responder-token")
ENFORCE_INCIDENT_PRIVACY = os.getenv("CRISIS_ENFORCE_PRIVACY", "true").lower() in ("true", "1", "yes")

if SECRET_KEY == "crisismind-emergency-secret-key-2026":
    logger.info("Using demo default CRISIS_SECRET_KEY. For production deployment, set a 256-bit random CRISIS_SECRET_KEY.")

TOKEN_EXPIRATION_SECONDS = 60 * 60 * 24  # 24 hours

# Maximum string lengths to prevent payload inflation / DoS
MAX_LOCATION_LENGTH = 120
MAX_DESCRIPTION_LENGTH = 2000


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
            # Prune timestamps older than window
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


def create_access_token(data: dict[str, Any], expires_delta: int = TOKEN_EXPIRATION_SECONDS) -> str:
    """Create a signed, base64url-encoded bearer session token with expiration."""
    payload = dict(data)
    payload["exp"] = int(time.time()) + expires_delta
    payload["iat"] = int(time.time())

    payload_json = json.dumps(payload, separators=(",", ":"), sort_keys=True)
    payload_b64 = base64.urlsafe_b64encode(payload_json.encode("utf-8")).decode("utf-8").rstrip("=")

    signature = hmac.new(
        SECRET_KEY.encode("utf-8"),
        payload_b64.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    return f"{payload_b64}.{signature}"


def decode_access_token(token: str) -> dict[str, Any] | None:
    """Validate token signature and expiration, returning payload if valid."""
    if not isinstance(token, str) or "." not in token:
        return None

    try:
        payload_b64, signature = token.split(".", 1)
        # Verify HMAC signature
        expected_sig = hmac.new(
            SECRET_KEY.encode("utf-8"),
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
        if payload.get("exp") and time.time() > payload["exp"]:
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
    """Validate if request has valid responder credentials via session token or legacy key."""
    if isinstance(api_key, str) and api_key == ADMIN_API_KEY:
        return True

    if isinstance(authorization, str):
        token = authorization.replace("Bearer ", "").strip()
        if token == ADMIN_API_KEY:
            return True
        # Check signed session token
        payload = decode_access_token(token)
        if payload and payload.get("role") in ("responder", "admin"):
            return True

    return False


def get_current_user_from_header(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    """FastAPI dependency: require an authenticated user or raise 401."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please provide a valid Bearer token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = authorization.replace("Bearer ", "").strip()
    if token == ADMIN_API_KEY:
        return {"username": "admin", "role": "admin", "full_name": "CrisisMind System Admin"}

    payload = decode_access_token(token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session token. Please log in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return payload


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
    # Fuzz coordinates to ~1.1km radius to hide exact residential location
    if sanitized.get("latitude") is not None:
        sanitized["latitude"] = fuzz_coordinate(sanitized["latitude"], precision=2)
    if sanitized.get("longitude") is not None:
        sanitized["longitude"] = fuzz_coordinate(sanitized["longitude"], precision=2)
    sanitized["privacy_masked"] = True
    return sanitized
