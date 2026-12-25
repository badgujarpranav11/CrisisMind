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

# In-memory revocation cache and persistent pruning tracking
_REVOKED_TOKENS: set[str] = set()
_REVOKED_TOKENS_LOCK = threading.Lock()
_REVOCATION_PRUNE_COUNTER = 0
_REVOCATION_PRUNE_LOCK = threading.Lock()

# Maximum string lengths to prevent payload inflation / DoS
MAX_LOCATION_LENGTH = 120
MAX_DESCRIPTION_LENGTH = 2000


def compute_token_hash(token: str) -> str:
    """Compute SHA-256 hash of cleaned token string."""
    clean_token = token.replace("Bearer ", "").strip()
    return hashlib.sha256(clean_token.encode("utf-8")).hexdigest()


def compute_jti_hash(jti: str) -> str:
    """Compute SHA-256 hash of a JWT jti claim."""
    return hashlib.sha256(f"jti:{jti}".encode("utf-8")).hexdigest()


def revoke_token(token: str) -> None:
    """Add a session token to the in-memory cache and persistent SQLite revocation store."""
    global _REVOCATION_PRUNE_COUNTER
    if not token or not isinstance(token, str):
        return
    clean_token = token.replace("Bearer ", "").strip()
    if not clean_token:
        return

    # 1. Update in-memory fast cache
    with _REVOKED_TOKENS_LOCK:
        _REVOKED_TOKENS.add(clean_token)
        if len(_REVOKED_TOKENS) > 10000:
            _REVOKED_TOKENS.clear()

    # 2. Extract expiration and jti claim from payload if valid
    expires_at = int(time.time()) + DEFAULT_TOKEN_EXPIRATION_SECONDS
    jti = None
    try:
        parts = clean_token.split(".")
        if len(parts) in (2, 3):
            payload_b64 = parts[0] if len(parts) == 2 else parts[1]
            padding = "=" * (4 - (len(payload_b64) % 4)) if len(payload_b64) % 4 else ""
            payload_json = base64.urlsafe_b64decode((payload_b64 + padding).encode("utf-8")).decode("utf-8")
            payload = json.loads(payload_json)
            if isinstance(payload, dict):
                if payload.get("exp"):
                    expires_at = int(payload["exp"])
                jti = payload.get("jti")
    except Exception:
        pass

    # 3. Persist to SQLite store
    try:
        from database import prune_expired_revoked_tokens, record_revoked_token

        token_hash = compute_token_hash(clean_token)
        record_revoked_token(token_hash, expires_at)
        if jti:
            record_revoked_token(compute_jti_hash(jti), expires_at)

        # Opportunistic periodic pruning every 50 revocations
        with _REVOCATION_PRUNE_LOCK:
            _REVOCATION_PRUNE_COUNTER += 1
            if _REVOCATION_PRUNE_COUNTER >= 50:
                _REVOCATION_PRUNE_COUNTER = 0
                prune_expired_revoked_tokens()
    except Exception as e:
        logger.error(f"Failed to record persistent token revocation: {type(e).__name__}")


def is_token_revoked(token: str, jti: str | None = None) -> bool:
    """Check whether a session token has been revoked in memory or in the SQLite store."""
    if not token or not isinstance(token, str):
        return True
    clean_token = token.replace("Bearer ", "").strip()
    if not clean_token:
        return True

    # 1. Fast in-memory cache check
    with _REVOKED_TOKENS_LOCK:
        if clean_token in _REVOKED_TOKENS:
            return True

    # 2. Check persistent database store
    try:
        from database import is_token_hash_revoked

        # Check by token hash
        if is_token_hash_revoked(compute_token_hash(clean_token)):
            with _REVOKED_TOKENS_LOCK:
                _REVOKED_TOKENS.add(clean_token)
            return True

        # Check by jti hash if provided
        if jti and is_token_hash_revoked(compute_jti_hash(jti)):
            with _REVOKED_TOKENS_LOCK:
                _REVOKED_TOKENS.add(clean_token)
            return True
    except Exception as e:
        logger.error(f"Error checking persistent revocation: {type(e).__name__}")

    return False


def verify_admin_api_key(provided_key: str | None) -> bool:
    """Verify administrator API key in constant time to prevent timing attacks."""
    if not provided_key or not isinstance(provided_key, str):
        return False
    current_admin_key = get_admin_api_key()
    if not current_admin_key:
        return False
    return hmac.compare_digest(provided_key.strip(), current_admin_key.strip())


def get_trusted_proxies() -> set[str]:
    """Return set of configured trusted reverse proxy IP addresses."""
    configured = os.getenv("CRISIS_TRUSTED_PROXIES", "").strip()
    trusted = {"127.0.0.1", "::1", "localhost"}
    if configured:
        for p in configured.split(","):
            p_clean = p.strip()
            if p_clean:
                trusted.add(p_clean)
    return trusted


def get_client_ip(request: Request) -> str:
    """Extract real client IP, validating against trusted reverse proxies to defeat spoofing."""
    peer_ip = "127.0.0.1"
    if hasattr(request, "client") and request.client and getattr(request.client, "host", None):
        peer_ip = str(request.client.host).strip()

    trusted_proxies = get_trusted_proxies()
    if peer_ip in trusted_proxies:
        headers = getattr(request, "headers", None)
        if headers and hasattr(headers, "get"):
            xff = headers.get("X-Forwarded-For") or headers.get("x-forwarded-for")
            if xff and isinstance(xff, str) and xff.strip():
                # Client IP is the leftmost entry in the X-Forwarded-For chain
                candidate = xff.split(",")[0].strip()
                if candidate:
                    return candidate

    return peer_ip


def get_rate_key(scope: str, client_id: str) -> str:
    """Compute an anonymized fixed-length storage key preventing PII storage in SQLite."""
    clean_id = str(client_id).strip()
    client_hash = hashlib.sha256(clean_id.encode("utf-8")).hexdigest()[:32]
    return f"{scope}:{client_hash}"


class RateLimiter:
    """Thread-safe and multi-process persistent sliding-window rate limiter (SEC-06)."""

    def __init__(self, max_requests: int, window_seconds: int, scope: str = "default") -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.scope = scope
        self._requests: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def is_allowed(self, client_id: str) -> tuple[bool, int]:
        """Check whether request from client_id is within limits; returns (allowed, retry_after)."""
        rate_key = get_rate_key(self.scope, client_id)
        try:
            from database import record_and_check_rate_limit
            return record_and_check_rate_limit(
                rate_key=rate_key,
                max_requests=self.max_requests,
                window_seconds=self.window_seconds,
            )
        except Exception as e:
            logger.error(f"Persistent rate limit evaluation failed, falling back to in-memory: {e}")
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
        """Reset internal rate limiting records for this limiter's scope."""
        with self._lock:
            self._requests.clear()
        try:
            from database import clear_rate_limit_events
            clear_rate_limit_events(rate_key_prefix=f"{self.scope}:")
        except Exception as e:
            logger.error(f"Error resetting persistent rate limit events: {e}")


# Pre-configured operational limiters with distinct isolated scopes
auth_rate_limiter = RateLimiter(max_requests=10, window_seconds=60, scope="auth")
report_rate_limiter = RateLimiter(max_requests=30, window_seconds=60, scope="report")
tracking_rate_limiter = RateLimiter(max_requests=60, window_seconds=60, scope="tracking")
volunteer_reg_rate_limiter = RateLimiter(max_requests=15, window_seconds=60, scope="volunteer_reg")
weather_rate_limiter = RateLimiter(max_requests=60, window_seconds=60, scope="weather")
geospatial_rate_limiter = RateLimiter(max_requests=60, window_seconds=60, scope="geospatial")
ml_rate_limiter = RateLimiter(max_requests=60, window_seconds=60, scope="ml")
coordination_rate_limiter = RateLimiter(max_requests=60, window_seconds=60, scope="coordination")
voice_rate_limiter = RateLimiter(max_requests=30, window_seconds=60, scope="voice")


def check_rate_limit(limiter: RateLimiter) -> Callable[[Request], None]:
    """FastAPI dependency factory enforcing rate limits by validated client IP."""
    def dependency(request: Request) -> None:
        if os.getenv("CRISIS_DISABLE_RATE_LIMIT", "").lower() in ("true", "1", "yes"):
            return

        client_ip = get_client_ip(request)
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
    """Create a signed, base64url-encoded bearer session token with expiration and jti."""
    payload = dict(data)
    now = int(time.time())
    payload["iat"] = now
    payload["exp"] = now + expires_delta
    if "jti" not in payload:
        payload["jti"] = secrets.token_hex(16)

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
    if not clean_token:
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

        # 1. Verify HMAC signature in constant time before DB check
        expected_sig = hmac.new(
            get_secret_key().encode("utf-8"),
            payload_b64.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

        if not hmac.compare_digest(signature, expected_sig):
            return None

        # 2. Decode payload
        padding = "=" * (4 - (len(payload_b64) % 4)) if len(payload_b64) % 4 else ""
        payload_json = base64.urlsafe_b64decode((payload_b64 + padding).encode("utf-8")).decode("utf-8")
        payload = json.loads(payload_json)

        # 3. Check expiration
        now = time.time()
        if payload.get("exp") and now > payload["exp"]:
            return None

        # 4. Check issued-at (cannot be in the future beyond 10s clock skew)
        if payload.get("iat") and payload["iat"] > now + 10:
            return None

        # 5. Check revocation status (ONLY after signature and expiry are validated)
        jti = payload.get("jti")
        if is_token_revoked(clean_token, jti=jti):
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


def is_cookie_secure() -> bool:
    """Determine whether cookies must enforce the Secure attribute."""
    override = os.getenv("CRISIS_COOKIE_SECURE", "").strip().lower()
    if override in ("true", "1", "yes"):
        return True
    if override in ("false", "0", "no"):
        return False
    return IS_PRODUCTION


def get_cors_allowed_origins() -> list[str]:
    """Parse and validate CORS allowed origins from environment variables."""
    origins_str = os.getenv("CRISIS_ALLOWED_ORIGINS", "").strip()
    is_production = os.getenv("CRISIS_ENV", "").lower() in ("production", "prod")

    if origins_str:
        origins = [o.strip() for o in origins_str.split(",") if o.strip()]
        if "*" in origins:
            if is_production:
                raise RuntimeError(
                    "CRITICAL SECURITY CONFIGURATION ERROR: "
                    "Wildcard '*' in CRISIS_ALLOWED_ORIGINS is prohibited when allow_credentials=True in production."
                )
            return ["*"]
        return origins

    if not is_production:
        return [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ]

    raise RuntimeError(
        "CRITICAL SECURITY CONFIGURATION ERROR: "
        "CRISIS_ALLOWED_ORIGINS must be explicitly configured with approved origins in production mode."
    )


def validate_websocket_origin(origin: str | None, is_cookie_auth: bool = False) -> tuple[bool, str]:
    """Validate WebSocket origin against explicit allowed-origin allowlist.

    Requirements:
    1. Reuses application's configured CORS allowed-origin allowlist.
    2. Strictly requires Origin header for cookie-authenticated WebSocket handshakes.
    3. Rejects missing, malformed, or untrusted origins before accepting connection.
    4. Exact matching only; wildcards ('*') are strictly disallowed.

    Returns (is_valid, rejection_reason).
    """
    allowed_origins = get_cors_allowed_origins()
    allowed_set = {o.rstrip("/") for o in allowed_origins if o != "*"}

    if not origin or not isinstance(origin, str) or not origin.strip():
        if is_cookie_auth:
            return False, "Origin header is required for cookie-authenticated WebSocket connections."
        return True, ""

    clean_origin = origin.strip().rstrip("/")

    # Validate origin format (must be scheme://host[:port] with no path/query)
    if not re.match(r"^https?://[a-zA-Z0-9.\-]+(:[0-9]+)?$", clean_origin):
        return False, f"Malformed or invalid Origin header format: '{clean_origin}'."

    if clean_origin in allowed_set:
        return True, ""

    return False, f"Origin '{clean_origin}' is not in the authorized WebSocket origins allowlist."


def generate_csrf_token() -> str:
    """Generate a cryptographically random, HMAC-SHA256 signed CSRF token.

    Format: <48-hex-entropy>.<64-hex-hmac-sha256>
    Prevents subdomain cookie-tossing by requiring valid server-side cryptographic signature.
    """
    entropy = secrets.token_hex(24)
    sig = hmac.new(
        get_secret_key().encode("utf-8"),
        entropy.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return f"{entropy}.{sig}"


def verify_csrf_token(token: str | None) -> bool:
    """Validate structure and HMAC-SHA256 signature of a CSRF token in constant time."""
    if not token or not isinstance(token, str) or "." not in token:
        return False
    parts = token.strip().split(".")
    if len(parts) != 2:
        return False
    entropy, sig = parts
    if not entropy or not sig or len(entropy) < 16 or len(sig) < 32:
        return False
    expected_sig = hmac.new(
        get_secret_key().encode("utf-8"),
        entropy.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(sig, expected_sig)


def validate_csrf_for_request(request: Request) -> None:
    """Validate HMAC-signed CSRF token for state-changing requests using cookie authentication."""
    if not request or request.method in ("GET", "HEAD", "OPTIONS"):
        return

    # Exempt public unauthenticated endpoints
    path = getattr(request.url, "path", "")
    if path.endswith("/auth/login") or path.endswith("/api/analyze-report") or path.endswith("/api/analyze-report-with-image"):
        return

    cookie_csrf = request.cookies.get("crisismind_csrf_token") if hasattr(request, "cookies") else None
    headers = getattr(request, "headers", {})
    header_csrf = headers.get("X-CSRF-Token") or headers.get("x-csrf-token")

    if not cookie_csrf or not header_csrf:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF token missing. State-changing requests with cookie authentication require a valid X-CSRF-Token header.",
        )

    clean_cookie = cookie_csrf.strip()
    clean_header = header_csrf.strip()

    if not verify_csrf_token(clean_cookie):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF token invalid. The session CSRF cookie has an invalid cryptographic signature or structure.",
        )
    if not verify_csrf_token(clean_header):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF token mismatch. The provided X-CSRF-Token header has an invalid cryptographic signature or structure.",
        )

    if not hmac.compare_digest(clean_cookie, clean_header):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF token mismatch. The provided X-CSRF-Token does not match the session cookie.",
        )


def is_authenticated_responder(
    authorization: Any = None,
    api_key: Any = None,
    request: Any = None,
    token: str | None = None,
) -> bool:
    """Validate if request has valid responder/admin credentials via cookie, header, token, or admin key."""
    if isinstance(api_key, str) and verify_admin_api_key(api_key):
        return True

    user = get_optional_current_user(request=request, authorization=authorization, token=token)
    if user and str(user.get("role", "")).lower() in ("responder", "admin"):
        return True

    if isinstance(authorization, str):
        raw_auth = authorization.replace("Bearer ", "").strip()
        if verify_admin_api_key(raw_auth):
            return True
        payload = decode_access_token(raw_auth)
        if payload and str(payload.get("role", "")).lower() in ("responder", "admin"):
            return True

    return False


def get_current_user_from_header(
    request: Request = None,
    authorization: str | None = Header(default=None),
    token: str | None = Query(default=None),
) -> dict[str, Any]:
    """FastAPI dependency: authenticate session via HttpOnly cookie or Bearer token."""
    token_str = ""
    auth_source = "header"

    # 1. Inspect HttpOnly session cookie
    if request and hasattr(request, "cookies"):
        cookie_val = request.cookies.get("crisismind_auth_token")
        if cookie_val and cookie_val.strip():
            token_str = cookie_val.strip()
            auth_source = "cookie"

    # 2. Inspect Bearer authorization header fallback
    if not token_str and isinstance(authorization, str) and authorization.startswith("Bearer "):
        token_str = authorization.replace("Bearer ", "").strip()
        auth_source = "header"

    # 3. Query param fallback
    elif not token_str and isinstance(token, str) and token.strip():
        token_str = token.strip()
        auth_source = "query"

    if not token_str:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please provide a valid session cookie or Bearer token.",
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

    # 4. Enforce CSRF validation if authenticated via cookie on mutating requests
    if auth_source == "cookie" and request:
        validate_csrf_for_request(request)

    return payload


def get_optional_current_user(
    request: Request = None,
    authorization: str | None = Header(default=None),
    token: str | None = Query(default=None),
) -> dict[str, Any] | None:
    """FastAPI dependency: return user dict if valid cookie or Bearer token is provided, None otherwise."""
    token_str = ""
    if request and hasattr(request, "cookies"):
        cookie_val = request.cookies.get("crisismind_auth_token")
        if cookie_val and cookie_val.strip():
            token_str = cookie_val.strip()
    if not token_str and isinstance(authorization, str) and authorization.startswith("Bearer "):
        token_str = authorization.replace("Bearer ", "").strip()
    elif not token_str and isinstance(token, str) and token.strip():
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
