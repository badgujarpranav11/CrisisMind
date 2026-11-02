"""CrisisMind 2.0 - Explainable AI (XAI) API Router (Phase 6)."""

import logging
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, status
from security import require_responder_or_admin
from pydantic import BaseModel, Field

from services.explainability_service import (
    DISCLAIMER_XAI,
    explain_incident_priority,
    explain_resource_allocation,
    explain_what_if_comparison,
    explain_zone_prediction,
)

logger = logging.getLogger("crisismind.explainability_v2")

router = APIRouter(prefix="/api/v2/explainability", tags=["Explainable AI (v2)"])


class IncidentExplainRequest(BaseModel):
    description: str = Field(..., min_length=5, max_length=3000, description="Report description text to evaluate")
    location: str = Field(default="Unspecified Location", max_length=200)
    disaster_hint: str = Field(default="Auto-Detect", max_length=50)


class ZonePredictionExplainRequest(BaseModel):
    zone_id: str = Field(default="ZONE_RIV_01", max_length=30)
    rainfall_mmh: float = Field(default=75.0, ge=0.0, le=300.0)
    drainage_efficiency_pct: float = Field(default=50.0, ge=0.0, le=100.0)
    water_level_m: float = Field(default=2.4, ge=0.0, le=10.0)
    diffusion_iterations: int = Field(default=2, ge=0, le=5)


class ResourceExplainRequest(BaseModel):
    zone_id: str = Field(default="ZONE_RIV_01", max_length=30)
    rainfall_mm_per_hour: float = Field(default=85.0, ge=0.0, le=300.0)
    water_level_meters: float = Field(default=2.6, ge=0.0, le=10.0)
    drainage_efficiency_pct: float = Field(default=45.0, ge=0.0, le=100.0)
    diffusion_iterations: int = Field(default=3, ge=0, le=5)


class WhatIfExplainRequest(BaseModel):
    baseline_rainfall: float = Field(default=45.0, ge=0.0, le=300.0)
    modified_rainfall: float = Field(default=95.0, ge=0.0, le=300.0)
    baseline_drainage: float = Field(default=75.0, ge=0.0, le=100.0)
    modified_drainage: float = Field(default=35.0, ge=0.0, le=100.0)
    baseline_water_level: float = Field(default=1.2, ge=0.0, le=10.0)
    modified_water_level: float = Field(default=2.8, ge=0.0, le=10.0)


class UnifiedExplainRequest(BaseModel):
    target: Literal["incident", "prediction", "resources", "what_if"] = Field(
        default="incident",
        description="Target module to explain: incident, prediction, resources, or what_if",
    )
    incident: IncidentExplainRequest | None = None
    prediction: ZonePredictionExplainRequest | None = None
    resources: ResourceExplainRequest | None = None
    what_if: WhatIfExplainRequest | None = None


@router.get("/summary")
def get_explainability_summary() -> dict[str, Any]:
    """Return operational metadata, weights, and mathematical formulas of the Explainability Engine."""
    return {
        "status": "online",
        "module": "Explainable AI (XAI) Decision Insights Engine (Phase 6)",
        "disclaimer": DISCLAIMER_XAI,
        "scoring_models": {
            "incident_triage": {
                "max_score": 100,
                "factors": {
                    "severity": {"max_points": 30, "description": "Physical hazard destructiveness"},
                    "people_at_risk": {"max_points": 25, "description": "Reported endangered count"},
                    "urgency": {"max_points": 20, "description": "Entrapment and temporal escalation"},
                    "vulnerable_people": {"max_points": 15, "description": "Elderly, children, injured presence"},
                    "accessibility": {"max_points": 10, "description": "Road and structural access barriers"},
                },
            },
            "risk_prediction": {
                "max_score": 100,
                "components": [
                    "Precipitation Runoff Deficit (40 pts)",
                    "Topographic Elevation Penalty (25 pts)",
                    "Drainage Culvert Bottleneck (20 pts)",
                    "Population Exposure Density (15 pts)",
                    "Cellular Neighbor Spillover (Diffusion)",
                ],
            },
            "resource_optimization": {
                "priority_formula": "Priority = (0.55 * Risk) + (ExposedPop / 400) + (ElevationDeficit * 20) + (Impervious * 10)",
                "constraints": [
                    "Rescue Boats: Restricted to low-lying flooded sectors (elev <= 522m, risk >= 45)",
                    "Ambulances: Requires road corridor accessibility with multi-hub detour rerouting",
                    "Shelter Beds: Evacuees restricted strictly to dry, unflooded facilities",
                ],
            },
        },
    }


@router.post("/analyze")
def analyze_explainability(
    request: UnifiedExplainRequest,
    current_user: dict[str, Any] = Depends(require_responder_or_admin),
) -> dict[str, Any]:
    """Analyze and explain decisions for incident triage, prediction, resources, or what-if shifts."""
    try:
        if request.target == "incident":
            req = request.incident or IncidentExplainRequest(
                description="Rising flood water in residential lowlands. 8 people trapped on roof. Road access blocked."
            )
            return explain_incident_priority(
                description=req.description,
                location=req.location,
                disaster_hint=req.disaster_hint,
            )

        if request.target == "prediction":
            req = request.prediction or ZonePredictionExplainRequest()
            return explain_zone_prediction(
                zone_id=req.zone_id,
                rainfall_mmh=req.rainfall_mmh,
                drainage_efficiency_pct=req.drainage_efficiency_pct,
                water_level_m=req.water_level_m,
                diffusion_iterations=req.diffusion_iterations,
            )

        if request.target == "resources":
            req = request.resources or ResourceExplainRequest()
            return explain_resource_allocation(
                zone_id=req.zone_id,
                rainfall_mm_per_hour=req.rainfall_mm_per_hour,
                water_level_meters=req.water_level_meters,
                drainage_efficiency_pct=req.drainage_efficiency_pct,
                diffusion_iterations=req.diffusion_iterations,
            )

        if request.target == "what_if":
            req = request.what_if or WhatIfExplainRequest()
            return explain_what_if_comparison(
                baseline_rainfall=req.baseline_rainfall,
                modified_rainfall=req.modified_rainfall,
                baseline_drainage=req.baseline_drainage,
                modified_drainage=req.modified_drainage,
                baseline_water_level=req.baseline_water_level,
                modified_water_level=req.modified_water_level,
            )

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported explainability target '{request.target}'.",
        )
    except HTTPException:
        raise
    except ValueError as val_err:
        logger.warning("Explainability validation error: %s", val_err)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(val_err),
        ) from val_err
    except Exception as exc:
        logger.exception("Unexpected error in explainability engine: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate explainability insights: {exc}",
        ) from exc
