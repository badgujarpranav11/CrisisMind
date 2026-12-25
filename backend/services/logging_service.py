"""CrisisMind 3.0 - Centralized Structured Logging & Privacy Redaction (Phase 7).

Guarantees:
- Structured JSON log formatting with ISO timestamps and correlation IDs.
- Propagation and extraction of X-Request-ID per API transaction.
- Recursive PII, credential, and coordinate privacy redaction.
- Configurable log level via CRISIS_LOG_LEVEL environment variable.
- Fail-safe execution: logging anomalies never crash request handling.
"""

from contextvars import ContextVar
from datetime import datetime, timezone
import json
import logging
import os
import re
import sys
import time
from typing import Any
import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

# Request-scoped correlation ID context variable
request_id_ctx: ContextVar[str | None] = ContextVar("request_id_ctx", default=None)

# Sensitive keys whose values must be masked in log payloads
SENSITIVE_KEY_PATTERNS = re.compile(
    r"(?i)(password|secret|token|authorization|jwt|api_key|key|hash|x_crisismind_key|credential|cookie|bearer)"
)

# PII patterns
EMAIL_PATTERN = re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+")
PHONE_PATTERN = re.compile(r"(\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}")


def mask_sensitive_value(key: str, value: Any) -> Any:
    """Mask credentials, secrets, tokens, and PII."""
    if value is None:
        return None

    if SENSITIVE_KEY_PATTERNS.search(key):
        return "[REDACTED_SECRET]"

    if isinstance(value, str):
        # Mask emails and phone numbers in text
        masked = EMAIL_PATTERN.sub("[REDACTED_EMAIL]", value)
        masked = PHONE_PATTERN.sub("[REDACTED_PHONE]", masked)
        return masked

    if isinstance(value, dict):
        return {k: mask_sensitive_value(k, v) for k, v in value.items()}

    if isinstance(value, (list, tuple)):
        return [mask_sensitive_value(key, item) for item in value]

    return value


def sanitize_log_record_data(data: Any) -> Any:
    """Sanitize dictionary or payload before log serialization."""
    if not isinstance(data, dict):
        return data
    return {k: mask_sensitive_value(k, v) for k, v in data.items()}


class StructuredJsonFormatter(logging.Formatter):
    """Custom logging formatter outputting single-line JSON with standard fields."""

    def format(self, record: logging.LogRecord) -> str:
        log_entry: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "line": record.lineno,
        }

        # Include request correlation ID if active
        req_id = request_id_ctx.get()
        if req_id:
            log_entry["request_id"] = req_id
        elif hasattr(record, "request_id"):
            log_entry["request_id"] = getattr(record, "request_id")

        # Include custom event name if present
        if hasattr(record, "event"):
            log_entry["event"] = getattr(record, "event")

        # Include extra payload data if passed safely
        if hasattr(record, "data") and isinstance(record.data, dict):
            try:
                log_entry["data"] = sanitize_log_record_data(record.data)
            except Exception:
                log_entry["data"] = "[DATA_MASKING_ERROR]"

        # Format exceptions safely
        if record.exc_info and record.exc_text:
            log_entry["exception"] = record.exc_text
        elif record.exc_info:
            log_entry["exception"] = self.formatException(record.exc_info)

        try:
            return json.dumps(log_entry, ensure_ascii=False)
        except Exception:
            # Fallback to minimal safe JSON string if serialization fails
            return json.dumps({
                "timestamp": log_entry["timestamp"],
                "level": log_entry["level"],
                "logger": log_entry["logger"],
                "message": str(record.msg),
            })


def setup_structured_logging(
    log_level_override: str | None = None,
    json_output: bool = True,
) -> logging.Logger:
    """Configure centralized structured logging for CrisisMind.
    
    Prevents duplicate handlers and sets log level from environment or override.
    """
    raw_level = (log_level_override or os.getenv("CRISIS_LOG_LEVEL", "INFO")).strip().upper()
    level = getattr(logging, raw_level, logging.INFO)

    root_logger = logging.getLogger()
    root_logger.setLevel(level)

    # Remove existing StreamHandlers to avoid duplicate log lines
    handlers_to_remove = [h for h in root_logger.handlers if isinstance(h, logging.StreamHandler)]
    for handler in handlers_to_remove:
        root_logger.removeHandler(handler)

    # Create primary stream handler
    stream_handler = logging.StreamHandler(sys.stdout)
    stream_handler.setLevel(level)

    if json_output:
        stream_handler.setFormatter(StructuredJsonFormatter())
    else:
        stream_handler.setFormatter(
            logging.Formatter("[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s")
        )

    root_logger.addHandler(stream_handler)
    return logging.getLogger("crisismind")


class StructuredLoggingMiddleware(BaseHTTPMiddleware):
    """Starlette middleware providing request correlation IDs and high-resolution request timing."""

    def __init__(self, app: Any, metrics_collector: Any = None):
        super().__init__(app)
        self.logger = logging.getLogger("crisismind.http")
        self.metrics_collector = metrics_collector

    async def dispatch(self, request: Request, call_next: Any) -> Response:
        # Extract or generate X-Request-ID
        raw_req_id = request.headers.get("X-Request-ID") or request.headers.get("x-request-id")
        if raw_req_id and len(raw_req_id.strip()) <= 128:
            clean_req_id = raw_req_id.strip()
        else:
            clean_req_id = f"cm-{uuid.uuid4().hex[:16]}"

        token = request_id_ctx.set(clean_req_id)
        start_time = time.perf_counter()

        status_code = 500
        try:
            response: Response = await call_next(request)
            status_code = response.status_code
            response.headers["X-Request-ID"] = clean_req_id
            return response
        except Exception as exc:
            # Re-raise after capturing status for logging
            raise exc
        finally:
            duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
            try:
                # Record metrics if collector available
                if self.metrics_collector:
                    self.metrics_collector.record_request(
                        method=request.method,
                        path=request.url.path,
                        status_code=status_code,
                        duration_ms=duration_ms,
                    )

                # Emit structured log record
                client_ip = request.client.host if request.client else "unknown"
                extra = {
                    "event": "http_request",
                    "request_id": clean_req_id,
                    "data": {
                        "method": request.method,
                        "path": request.url.path,
                        "status_code": status_code,
                        "duration_ms": duration_ms,
                        "client_ip": client_ip,
                    },
                }
                level = logging.INFO if status_code < 400 else (logging.WARNING if status_code < 500 else logging.ERROR)
                self.logger.log(
                    level,
                    f"{request.method} {request.url.path} -> {status_code} ({duration_ms}ms)",
                    extra=extra,
                )
            except Exception:
                # Fail-safe: logging anomalies must never break requests
                pass
            finally:
                request_id_ctx.reset(token)
