"""CrisisMind 3.0 - Machine Learning Risk Prediction API Router (Phase 4).

Provides endpoints under `/api/v3/ml` for:
1. Multi-class flood risk inference with model predicted probabilities and local factor contributions.
2. Model metadata, versioning, feature schemas, and provenance reporting.
3. Model evaluation reports: Holdout metrics, Confusion Matrix, and Candidate Comparison.
4. Model health, artifact status, and telemetry.
5. Administrative retraining trigger with reproducibility seeds.
"""

from __future__ import annotations

import logging
import threading
import time
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field

from security import check_rate_limit, ml_rate_limiter, require_responder_or_admin
from services.ml_prediction_service import (
    clear_model_cache,
    get_ml_service_status,
    predict_flood_risk,
)
from services.model_evaluation_service import (
    get_model_evaluation_report,
    get_model_info,
)
from services.model_training_service import (
    CLASS_NAMES,
    DISCLAIMER_TEXT,
    FEATURE_NAMES,
    train_and_evaluate_pipeline,
)

logger = logging.getLogger("crisismind.ml_router")

router = APIRouter(prefix="/api/v3/ml", tags=["Machine Learning Prediction 3.0"])


# ==============================================================================
# Pydantic Schemas
# ==============================================================================

class MLPredictionRequest(BaseModel):
    rainfall_mm: float = Field(default=45.0, ge=0.0, le=500.0, description="24-hour rainfall in millimeters")
    temperature_c: float | None = Field(default=28.0, ge=-20.0, le=60.0, description="Ambient air temperature (°C)")
    humidity_pct: float | None = Field(default=75.0, ge=0.0, le=100.0, description="Relative humidity percentage")
    river_level_m: float | None = Field(default=2.5, ge=0.0, le=30.0, description="River stage level in meters")
    drainage_capacity_pct: float | None = Field(default=60.0, ge=0.0, le=100.0, description="Operational drainage capacity (%)")
    elevation_m: float | None = Field(default=150.0, ge=-50.0, le=5000.0, description="Terrain elevation in meters above sea level")
    slope_deg: float | None = Field(default=5.0, ge=0.0, le=90.0, description="Topographic slope in degrees")
    soil_saturation_pct: float | None = Field(default=50.0, ge=0.0, le=100.0, description="Soil saturation percentage")
    distance_to_water_m: float | None = Field(default=350.0, ge=0.0, le=50000.0, description="Distance to nearest watercourse (m)")
    historical_flood_occurred: int | None = Field(default=0, ge=0, le=1, description="Historical flood record indicator (0 or 1)")


class FeatureContribution(BaseModel):
    feature: str
    value: float
    standardized_z: float
    impact: float
    direction: str


class MLPredictionResponse(BaseModel):
    predicted_category: str
    risk_class: int
    confidence: float
    probabilities: dict[str, float]
    feature_contributions: list[dict[str, Any]]
    features_supplied: dict[str, float]
    missing_features_imputed: list[str]
    model_name: str
    model_version: str
    prediction_timestamp: str
    is_synthetic: bool
    data_provenance: str
    disclaimer: str = DISCLAIMER_TEXT


class RetrainRequest(BaseModel):
    n_samples: int = Field(default=3000, ge=500, le=10000, description="Sample size for training benchmark")
    seed: int = Field(default=42, ge=0, le=999999, description="Random seed for reproducibility")


# ==============================================================================
# Endpoints
# ==============================================================================

@router.post(
    "/predict",
    response_model=MLPredictionResponse,
    dependencies=[Depends(check_rate_limit(ml_rate_limiter))],
)
def run_ml_prediction(payload: MLPredictionRequest) -> dict[str, Any]:
    """Execute multi-class flood risk prediction using the evaluated ML pipeline.
    
    Accepts environmental and geographic features, infers risk category (Low, Medium, High),
    provides probability distributions, and details local factor deviations.
    """
    try:
        result = predict_flood_risk(payload.model_dump())
        return result
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        )
    except Exception as exc:
        logger.error("ML prediction execution failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Prediction pipeline error: {exc}",
        )


@router.get("/model-info")
def get_model_information() -> dict[str, Any]:
    """Retrieve model identity, architecture, feature schema, and validation status."""
    info = get_model_info()
    return info


@router.get("/evaluation")
def get_model_evaluation() -> dict[str, Any]:
    """Retrieve the full evaluated performance metrics, confusion matrix, and candidate comparisons."""
    report = get_model_evaluation_report()
    return report


@router.get("/status")
def get_model_service_status() -> dict[str, Any]:
    """Retrieve runtime health, pipeline loaded state, and telemetry for the ML engine."""
    return get_ml_service_status()


_RETRAIN_LOCK = threading.Lock()
_LAST_RETRAIN_TIMESTAMP: float = 0.0
RETRAIN_COOLDOWN_SECONDS: int = 30


@router.post(
    "/retrain",
    dependencies=[Depends(require_responder_or_admin)],
)
def trigger_pipeline_retraining(payload: RetrainRequest) -> dict[str, Any]:
    """Trigger retraining and re-evaluation of candidate models using a specified seed (Admin/Responder only)."""
    global _LAST_RETRAIN_TIMESTAMP
    now = time.time()

    if not _RETRAIN_LOCK.acquire(blocking=False):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Model retraining is currently in progress by another task. Please wait for completion.",
        )

    try:
        if (now - _LAST_RETRAIN_TIMESTAMP) < RETRAIN_COOLDOWN_SECONDS:
            remaining = int(RETRAIN_COOLDOWN_SECONDS - (now - _LAST_RETRAIN_TIMESTAMP))
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Retraining cooldown active. Please wait {remaining} seconds before requesting retraining.",
            )

        clear_model_cache()
        metadata = train_and_evaluate_pipeline(seed=payload.seed)
        _LAST_RETRAIN_TIMESTAMP = time.time()
        return {
            "status": "success",
            "message": f"Successfully retrained and persisted {metadata['model_name']}",
            "selected_model": metadata["model_name"],
            "test_macro_f1": metadata["selected_metrics"]["test_macro_f1"],
            "test_accuracy": metadata["selected_metrics"]["test_accuracy"],
            "test_roc_auc": metadata["selected_metrics"]["test_roc_auc"],
            "disclaimer": DISCLAIMER_TEXT,
        }
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Retraining failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Retraining pipeline failed: {exc}",
        )
    finally:
        _RETRAIN_LOCK.release()

