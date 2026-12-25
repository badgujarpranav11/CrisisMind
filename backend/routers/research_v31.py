"""CrisisMind 3.1 — Isolated Research Dashboard FastAPI Router (Phase 3I)."""

from __future__ import annotations

from fastapi import APIRouter

from backend.services.phase3i_dashboard_service_v31 import build_nanded_research_dashboard_payload


router = APIRouter(prefix="/api/v31/research", tags=["CrisisMind 3.1 Research"])


@router.get("/health")
def research_health() -> dict[str, str]:
    """Health check for isolated CrisisMind 3.1 research API."""
    return {
        "status": "ok",
        "track": "crisismind_3_1_research_only",
        "operational_warning_capability": "false",
    }


@router.get("/nanded-dashboard")
def get_nanded_research_dashboard() -> dict:
    """Return verified-only Nanded research dashboard payload (5 gauges + 17 unplotted)."""
    return build_nanded_research_dashboard_payload()
