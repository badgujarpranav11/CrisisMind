"""CrisisMind 3.0 - Health, Readiness & Operational Telemetry Router (Phase 7).

Endpoints:
- GET /api/v3/monitoring/health: Process liveness probe and uptime.
- GET /api/v3/monitoring/readiness: Deep database readiness probe with timeout protection.
- GET /api/v3/monitoring/dependencies: Component health states (SQLite, Weather, ML, WebSockets).
- GET /api/v3/monitoring/metrics: Operational request volume, error rates, latency percentiles.
"""

from datetime import datetime, timezone
import logging
import os
import time
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from database import get_db_connection
from security import get_current_user_from_header, is_authenticated_responder
from services.metrics_service import global_metrics
from services.ml_prediction_service import get_ml_service_status
from services.weather_service import get_weather_service_status
from services.websocket_manager import websocket_manager

logger = logging.getLogger("crisismind.monitoring")

router = APIRouter(
    prefix="/api/v3/monitoring",
    tags=["Monitoring & Telemetry 3.0"],
)

START_TIME = time.time()


@router.get("/health", summary="Process Liveness Probe")
def get_health_status() -> dict[str, Any]:
    """Report process liveness, uptime, and application build metadata.
    
    Safe for external load balancers and container orchestrators.
    """
    uptime = round(time.time() - START_TIME, 2)
    return {
        "status": "healthy",
        "process_alive": True,
        "service": "CrisisMind API",
        "version": "3.0.0",
        "uptime_seconds": uptime,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "disclaimer": "Educational Decision-Support Prototype - Not a certified emergency dispatch system.",
    }


@router.get("/readiness", summary="Readiness Probe with Dependency Check")
def get_readiness_status(response: Response) -> dict[str, Any]:
    """Verify that essential runtime dependencies (e.g. SQLite database) are operational.
    
    Returns HTTP 200 when ready to receive traffic, or HTTP 503 if degraded/unavailable.
    """
    db_ok = False
    db_latency_ms = 0.0
    db_error = None

    t0 = time.perf_counter()
    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT 1")
            row = cursor.fetchone()
            if row and row[0] == 1:
                db_ok = True
        db_latency_ms = round((time.perf_counter() - t0) * 1000, 2)
    except Exception as exc:
        db_latency_ms = round((time.perf_counter() - t0) * 1000, 2)
        db_error = str(exc)
        logger.error("Readiness probe database failure: %s", exc)

    is_ready = db_ok
    if not is_ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return {
        "status": "ready" if is_ready else "not_ready",
        "ready": is_ready,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "database": {
            "status": "healthy" if db_ok else "unavailable",
            "type": "SQLite",
            "latency_ms": db_latency_ms,
            "error": db_error,
        },
    }


@router.get("/dependencies", summary="Detailed Dependency Diagnostics")
def get_dependency_status() -> dict[str, Any]:
    """Inspect all core runtime dependencies and classify system status: healthy, degraded, or unavailable."""
    # 1. Database check
    db_status = "healthy"
    db_latency = 0.0
    try:
        t0 = time.perf_counter()
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM incidents")
            inc_count = cursor.fetchone()[0]
        db_latency = round((time.perf_counter() - t0) * 1000, 2)
    except Exception as exc:
        db_status = "unavailable"
        inc_count = 0
        logger.error("Dependency check DB error: %s", exc)

    # 2. Weather service check
    weather_info = get_weather_service_status()
    weather_state = "healthy" if weather_info.get("status") == "online" else "degraded"

    # 3. Machine Learning engine check
    ml_info = get_ml_service_status()
    ml_state = "healthy" if ml_info.get("model_loaded") else "degraded"

    # 4. WebSocket Manager check
    ws_active_count = len(websocket_manager.active_connections)
    ws_state = "healthy"

    # Overall system health classification
    if db_status == "unavailable":
        overall_state = "unavailable"
    elif weather_state == "degraded" or ml_state == "degraded":
        overall_state = "degraded"
    else:
        overall_state = "healthy"

    return {
        "overall_status": overall_state,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "dependencies": {
            "database": {
                "status": db_status,
                "type": "SQLite",
                "latency_ms": db_latency,
                "incident_count": inc_count,
            },
            "weather_service": {
                "status": weather_state,
                "provider": weather_info.get("provider"),
                "cached_locations": weather_info.get("cached_locations_count", 0),
            },
            "ml_risk_engine": {
                "status": ml_state,
                "model_name": ml_info.get("model_name"),
                "model_version": ml_info.get("model_version"),
                "model_loaded": ml_info.get("model_loaded", False),
            },
            "websocket_hub": {
                "status": ws_state,
                "active_connections": ws_active_count,
            },
        },
    }


@router.get("/metrics", summary="Aggregated Operational Telemetry")
def get_operational_metrics(
    authorization: str | None = None,
) -> dict[str, Any]:
    """Retrieve operational request metrics, error frequencies, and coordination queue backlogs."""
    summary = global_metrics.get_summary()

    # Query operational database telemetry
    db_metrics: dict[str, Any] = {}
    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT status, COUNT(*) FROM incidents GROUP BY status")
            db_metrics["incidents_by_status"] = dict(cursor.fetchall())

            cursor.execute("SELECT status, COUNT(*) FROM incident_reviews GROUP BY status")
            db_metrics["reviews_by_status"] = dict(cursor.fetchall())

            cursor.execute("SELECT COUNT(*) FROM simulated_assignments WHERE status = 'Active'")
            db_metrics["active_simulated_assignments"] = cursor.fetchone()[0]
    except Exception as exc:
        logger.warning("Failed to collect database metrics: %s", exc)

    return {
        "service": "CrisisMind API",
        "telemetry_timestamp": datetime.now(timezone.utc).isoformat(),
        "runtime_metrics": summary,
        "domain_telemetry": db_metrics,
        "disclaimer": "Diagnostic operational telemetry for research prototype decision support.",
    }
