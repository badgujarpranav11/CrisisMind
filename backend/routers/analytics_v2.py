import logging
logger = logging.getLogger("crisismind.analytics_v2")
"""CrisisMind 2.0 - Smart Analytics API Router.

Provides read-only analytical endpoints over stored SQLite records,
Digital Twin simulation scenarios, risk distributions, and resource allocations.
"""

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from security import require_responder_or_admin
from pydantic import BaseModel, Field

from services.analytics_service import (
    compare_saved_scenarios,
    export_analytics_csv,
    get_analytics_summary,
    get_resource_analytics,
    get_saved_scenarios_analytics,
    get_zone_risk_analytics,
)

router = APIRouter(prefix="/api/v2/analytics", tags=["Smart Analytics 2.0"])


# Pydantic Schemas for Documentation and Validation

class DatabaseCountsModel(BaseModel):
    incidents: int
    resources: int
    digital_twin_scenarios: int
    volunteers: int
    clusters: int


class RealIncidentsModel(BaseModel):
    has_records: bool
    total_incidents: int
    average_crisis_score: float | None = None
    severity_distribution: dict[str, int]
    disaster_distribution: dict[str, int]


class AnalyticsSummaryResponse(BaseModel):
    status: str
    message: str | None = None
    database_counts: DatabaseCountsModel
    real_incidents: RealIncidentsModel
    simulated_metrics: dict[str, Any] | None = None


class CompareRequestQuery(BaseModel):
    scenario_id_1: int = Field(..., ge=1, description="First saved scenario ID")
    scenario_id_2: int = Field(..., ge=1, description="Second saved scenario ID")


def _param_val(val: Any, default: Any = None) -> Any:
    """Normalize FastAPI Query object default when called directly in unit tests."""
    if hasattr(val, "default"):
        return default if val.default is Ellipsis else val.default
    return val


@router.get("/summary", summary="Get high-level KPI cards and overview telemetry")
def analytics_summary(
    scenario_id: int | None = Query(default=None, ge=1, description="Optional saved scenario ID to focus on"),
) -> dict[str, Any]:
    """Retrieve high-level KPI cards, stored record counts, and active scenario simulation metrics."""
    sid = _param_val(scenario_id)
    result = get_analytics_summary(scenario_id=sid)
    if result.get("status") == "error":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=result.get("message", "Scenario not found."),
        )
    try:
        from services.weather_service import get_weather_service_status
        result["weather_telemetry"] = get_weather_service_status()
    except Exception as w_err:
        logger.debug("Failed to attach weather telemetry to analytics summary: %s", w_err)
    return result


@router.get("/scenarios", summary="List saved Digital Twin scenarios and historical parameters")
def list_scenarios(
    limit: int = Query(default=50, ge=1, le=100, description="Max scenarios to return"),
) -> dict[str, Any]:
    """Retrieve saved Digital Twin scenarios from SQLite with aggregate averages."""
    lim = _param_val(limit, default=50)
    return get_saved_scenarios_analytics(limit=lim)


@router.get("/zones", summary="Get zone risk distribution and topographic metrics")
def zone_analytics(
    scenario_id: int | None = Query(default=None, ge=1, description="Optional saved scenario ID"),
    zone_id: str | None = Query(default=None, description="Optional zone ID filter (e.g., ZONE_RIV_01)"),
    current_user: dict[str, Any] = Depends(require_responder_or_admin),
) -> dict[str, Any]:
    """Compute zone-level disaster risk distribution, severity buckets, and elevations."""
    sid = _param_val(scenario_id)
    zid = _param_val(zone_id)
    result = get_zone_risk_analytics(scenario_id=sid, zone_id=zid)
    if result.get("status") == "error":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=result.get("message", "Zone or scenario not found."),
        )
    return result


@router.get("/resources", summary="Get resource demand, allocation, utilization, and unmet demand")
def resource_analytics(
    scenario_id: int | None = Query(default=None, ge=1, description="Optional saved scenario ID"),
    zone_id: str | None = Query(default=None, description="Optional zone ID filter"),
    current_user: dict[str, Any] = Depends(require_responder_or_admin),
) -> dict[str, Any]:
    """Compute resource demand vs. allocation, coverage rates, and inventory utilization."""
    sid = _param_val(scenario_id)
    zid = _param_val(zone_id)
    result = get_resource_analytics(scenario_id=sid, zone_id=zid)
    if result.get("status") == "error":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=result.get("message", "Scenario not found."),
        )
    try:
        from services.weather_service import get_weather_service_status
        result["weather_telemetry"] = get_weather_service_status()
    except Exception as w_err:
        logger.debug("Failed to attach weather telemetry to analytics summary: %s", w_err)
    return result


@router.get("/compare", summary="Compare two saved scenarios side-by-side")
def compare_scenarios(
    scenario_id_1: int = Query(..., ge=1, description="First scenario ID"),
    scenario_id_2: int = Query(..., ge=1, description="Second scenario ID"),
    current_user: dict[str, Any] = Depends(require_responder_or_admin),
) -> dict[str, Any]:
    """Perform comparative analysis between two saved scenarios."""
    sid1 = _param_val(scenario_id_1)
    sid2 = _param_val(scenario_id_2)
    result = compare_saved_scenarios(scenario_id_1=sid1, scenario_id_2=sid2)
    if result.get("status") == "error":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=result.get("message", "One or both scenarios not found."),
        )
    return result


@router.get("/export", summary="Export analytics data as CSV file")
def export_analytics(
    scenario_id: int | None = Query(default=None, ge=1, description="Optional scenario ID"),
    zone_id: str | None = Query(default=None, description="Optional zone ID filter"),
    current_user: dict[str, Any] = Depends(require_responder_or_admin),
) -> Response:
    """Generate and download a real CSV export of zone risks, resource allocations, or incidents."""
    sid = _param_val(scenario_id)
    zid = _param_val(zone_id)
    csv_data = export_analytics_csv(scenario_id=sid, zone_id=zid)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"crisismind_analytics_{timestamp}.csv"

    return Response(
        content=csv_data,
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-cache",
        },
    )
