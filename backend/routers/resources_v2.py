"""CrisisMind 2.0 - Versioned Resource Optimization API Router.

Provides endpoints for running AI-assisted multi-objective resource allocation
and comparing baseline versus optimized emergency asset dispatches.
"""

from typing import Any
from fastapi import APIRouter, Depends, HTTPException, status
from security import require_responder_or_admin
from pydantic import BaseModel, Field

from services.resource_optimizer_v2 import (
    DISPATCH_HUBS,
    optimize_emergency_resources,
)

router = APIRouter(prefix="/api/v2/resources", tags=["Resource Optimization 2.0"])


class ResourceOptimizationRequest(BaseModel):
    """Payload for executing resource optimization."""
    rainfall_mm_per_hour: float = Field(
        default=60.0,
        ge=0.0,
        le=300.0,
        description="Rainfall intensity in mm/h.",
    )
    water_level_meters: float = Field(
        default=1.8,
        ge=0.0,
        le=10.0,
        description="River water surge in meters.",
    )
    drainage_efficiency_pct: float = Field(
        default=60.0,
        ge=0.0,
        le=100.0,
        description="Drainage capacity efficiency percentage.",
    )
    diffusion_iterations: int = Field(
        default=2,
        ge=0,
        le=5,
        description="Neighbor risk propagation steps.",
    )
    custom_pool: dict[str, int] | None = Field(
        default=None,
        description="Optional custom resource quantities override.",
    )


@router.post(
    "/optimize",
    summary="Optimize simulated emergency resources",
    description="Evaluates baseline vs AI-optimized allocation of rescue teams, boats, ambulances, supplies, and shelters across the Digital Twin basin.",
)
def run_optimization(
    payload: ResourceOptimizationRequest,
    current_user: dict[str, Any] = Depends(require_responder_or_admin),
) -> dict[str, Any]:
    """Execute comparative resource allocation pipeline."""
    try:
        return optimize_emergency_resources(
            rainfall_mmh=payload.rainfall_mm_per_hour,
            water_level_m=payload.water_level_meters,
            drainage_efficiency_pct=payload.drainage_efficiency_pct,
            diffusion_iterations=payload.diffusion_iterations,
            custom_pool=payload.custom_pool,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Resource optimization error: {exc}",
        ) from exc


@router.get(
    "/optimization-summary",
    summary="Get reference resource optimization summary",
    description="Returns baseline vs optimized results under standard reference monsoon conditions along with dispatch hub metadata.",
)
def get_optimization_summary() -> dict[str, Any]:
    """Retrieve standard benchmark optimization summary."""
    try:
        result = optimize_emergency_resources(
            rainfall_mmh=60.0,
            water_level_m=1.8,
            drainage_efficiency_pct=60.0,
            diffusion_iterations=2,
        )
        return {
            "status": "success",
            "summary": result["comparison"],
            "baseline_coverage_pct": result["baseline_strategy"]["demand_coverage_pct"],
            "optimized_coverage_pct": result["optimized_strategy"]["demand_coverage_pct"],
            "resource_pool": result["resource_pool"],
            "dispatch_hubs": list(DISPATCH_HUBS.values()),
            "disclaimer": result["disclaimer"],
        }
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate optimization summary: {exc}",
        ) from exc
