"""CrisisMind Backend API - Modular Application Entrypoint."""

import asyncio
from contextlib import asynccontextmanager
import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from database import init_db
from routers import analysis, auth, clusters, incidents, resources, simulation, volunteers, websockets, prediction_v2, digital_twin_v2, resources_v2, satellite_v2, explainability_v2, analytics_v2, weather, geospatial, ml_prediction, coordination, sync, monitoring
from services.logging_service import StructuredLoggingMiddleware, setup_structured_logging
from services.metrics_service import global_metrics
from security import validate_production_security
from services.websocket_manager import websocket_manager

# Re-export key models and functions for legacy compatibility
from routers.analysis import EmergencyReport, build_analysis_response
from routers.simulation import SimulationRequest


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


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Ensure database tables, production security configuration, and websocket loop are initialized."""
    setup_structured_logging()
    validate_production_security()
    init_db()
    # Register running asyncio loop for thread-safe cross-worker event broadcasting
    try:
        websocket_manager.set_loop(asyncio.get_running_loop())
    except RuntimeError:
        pass
    yield


app = FastAPI(
    title="CrisisMind API",
    description="AI-Assisted Emergency Intelligence and Decision-Support Platform",
    version="1.0.0",
    lifespan=lifespan,
)

# Correlation ID and structured telemetry logging middleware
app.add_middleware(StructuredLoggingMiddleware, metrics_collector=global_metrics)

# CORS configuration supporting dynamic environment origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_cors_allowed_origins(),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

# Register modular API routers
app.include_router(auth.router)
app.include_router(analysis.router)
app.include_router(incidents.router)
app.include_router(resources.router)
app.include_router(simulation.router)
app.include_router(clusters.router)
app.include_router(volunteers.router)
app.include_router(websockets.router)
app.include_router(prediction_v2.router)
app.include_router(digital_twin_v2.router)
app.include_router(resources_v2.router)
app.include_router(satellite_v2.router)
app.include_router(explainability_v2.router)
app.include_router(analytics_v2.router)
app.include_router(weather.router)
app.include_router(geospatial.router)
app.include_router(ml_prediction.router)
app.include_router(coordination.router)
app.include_router(sync.router)
app.include_router(monitoring.router)


@app.get("/")
def home():
    """Service health check endpoint."""
    return {"message": "CrisisMind backend is running!"}


@app.get("/health")
def health_check():
    """Liveness and connectivity probe for offline detection and low-bandwidth clients."""
    import time
    return {
        "status": "ok",
        "service": "CrisisMind API",
        "version": "1.0.0",
        "timestamp": int(time.time()),
    }
