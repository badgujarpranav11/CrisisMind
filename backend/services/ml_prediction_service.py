"""CrisisMind 3.0 - Machine Learning Prediction Service (Phase 4).

Provides:
- Safe loading and runtime caching of trained ML pipelines
- Robust feature validation and bounds checking
- Missing-value handling via scikit-learn SimpleImputer in pipeline
- Multi-class flood risk inference (Low, Medium, High) with model predicted probabilities
- Explainable feature contributions (local deviation attribution)
- Model metadata, provenance reporting, and research disclaimers
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import logging
from pathlib import Path
import threading
from typing import Any

import joblib
import numpy as np

from services.model_training_service import (
    CLASS_NAMES,
    DATASET_PATH,
    DISCLAIMER_TEXT,
    FEATURE_NAMES,
    MODEL_ARTIFACT_PATH,
    MODEL_METADATA_PATH,
    train_and_evaluate_pipeline,
)

logger = logging.getLogger("crisismind.ml_prediction")

# Feature physical boundary limits for input validation
FEATURE_BOUNDS: dict[str, tuple[float, float]] = {
    "rainfall_mm": (0.0, 500.0),
    "temperature_c": (-20.0, 60.0),
    "humidity_pct": (0.0, 100.0),
    "river_level_m": (0.0, 30.0),
    "drainage_capacity_pct": (0.0, 100.0),
    "elevation_m": (-50.0, 5000.0),
    "slope_deg": (0.0, 90.0),
    "soil_saturation_pct": (0.0, 100.0),
    "distance_to_water_m": (0.0, 50000.0),
    "historical_flood_occurred": (0.0, 1.0),
}

_MODEL_CACHE: Any | None = None
_METADATA_CACHE: dict[str, Any] | None = None
_MODEL_LOCK = threading.Lock()


def load_model_pipeline(auto_train: bool = True) -> Any | None:
    """Load persisted scikit-learn model pipeline from disk with thread-safe caching."""
    global _MODEL_CACHE
    with _MODEL_LOCK:
        if _MODEL_CACHE is not None:
            return _MODEL_CACHE

        if MODEL_ARTIFACT_PATH.exists():
            try:
                _MODEL_CACHE = joblib.load(MODEL_ARTIFACT_PATH)
                logger.info("Loaded ML model pipeline from %s", MODEL_ARTIFACT_PATH)
                return _MODEL_CACHE
            except Exception as exc:
                logger.error("Failed to load model artifact (%s): %s", type(exc).__name__, exc)

        if auto_train:
            logger.info("Model artifact not found. Executing auto-training pipeline...")
            try:
                train_and_evaluate_pipeline()
                if MODEL_ARTIFACT_PATH.exists():
                    _MODEL_CACHE = joblib.load(MODEL_ARTIFACT_PATH)
                    return _MODEL_CACHE
            except Exception as exc:
                logger.error("Auto-training pipeline failed: %s", exc)

        return None


def get_model_metadata(refresh: bool = False) -> dict[str, Any] | None:
    """Retrieve saved model training metadata, candidate comparisons, and metrics."""
    global _METADATA_CACHE
    if _METADATA_CACHE is not None and not refresh:
        return _METADATA_CACHE

    if MODEL_METADATA_PATH.exists():
        try:
            with open(MODEL_METADATA_PATH, "r", encoding="utf-8") as f:
                _METADATA_CACHE = json.load(f)
                return _METADATA_CACHE
        except Exception as exc:
            logger.warning("Could not read model metadata file: %s", exc)

    return None


def validate_features(raw_features: dict[str, Any]) -> dict[str, float]:
    """Validate and sanitize input features against realistic physical boundaries.
    
    Missing optional features are populated with float('nan') so the pipeline imputer can handle them.
    Raises ValueError on out-of-bounds or non-numeric values for supplied keys.
    """
    cleaned: dict[str, float] = {}

    for name in FEATURE_NAMES:
        val = raw_features.get(name)
        if val is None or val == "":
            cleaned[name] = float("nan")
            continue

        try:
            num = float(val)
        except (ValueError, TypeError):
            raise ValueError(f"Feature '{name}' must be numeric, got: {val!r}")

        min_val, max_val = FEATURE_BOUNDS[name]
        if num < min_val or num > max_val:
            raise ValueError(
                f"Feature '{name}' value {num} is out of allowable physical bounds [{min_val}, {max_val}]."
            )

        cleaned[name] = num

    return cleaned


def predict_flood_risk(features: dict[str, Any]) -> dict[str, Any]:
    """Execute flood risk prediction using the evaluated ML pipeline.
    
    Returns:
    - predicted_category: 'Low', 'Medium', or 'High'
    - risk_class: 0, 1, or 2
    - confidence: Float (0.0 to 1.0)
    - probabilities: Dict mapping class names to predicted probabilities
    - feature_contributions: Top factors driving prediction
    - provenance & disclaimer metadata
    """
    pipeline = load_model_pipeline()
    if pipeline is None:
        raise RuntimeError("ML model artifact is currently unavailable. Please train model first.")

    validated = validate_features(features)
    feature_vector = np.array([[validated[f] for f in FEATURE_NAMES]], dtype=float)

    # Scikit-learn Pipeline inference
    predicted_class = int(pipeline.predict(feature_vector)[0])
    predicted_category = CLASS_NAMES[predicted_class]

    # Probability extraction
    probabilities: dict[str, float] = {}
    confidence = 0.0
    if hasattr(pipeline, "predict_proba"):
        probs = pipeline.predict_proba(feature_vector)[0]
        for idx, cls_name in enumerate(CLASS_NAMES):
            probabilities[cls_name] = round(float(probs[idx]), 4)
        confidence = probabilities.get(predicted_category, 0.0)
    else:
        # Fallback for classifiers without predict_proba support
        probabilities = {cls_name: (1.0 if idx == predicted_class else 0.0) for idx, cls_name in enumerate(CLASS_NAMES)}
        confidence = 1.0

    # Local feature contributions: compute deviation from training distribution
    # Extract scaler if present in pipeline
    top_contributions: list[dict[str, Any]] = []
    metadata = get_model_metadata() or {}
    global_importances = metadata.get("feature_importances", {})

    try:
        scaler = pipeline.named_steps.get("scaler")
        classifier = pipeline.named_steps.get("classifier")
        if scaler and hasattr(scaler, "mean_") and hasattr(scaler, "scale_"):
            imputed = pipeline.named_steps["imputer"].transform(feature_vector)[0]
            scaled = (imputed - scaler.mean_) / scaler.scale_

            high_risk_coefs = None
            if hasattr(classifier, "coef_") and len(classifier.coef_) >= 3:
                # Use class 2 (High Risk) log-odds coefficients
                high_risk_coefs = classifier.coef_[2]

            contributions = []
            for i, f_name in enumerate(FEATURE_NAMES):
                z = float(scaled[i])
                if high_risk_coefs is not None:
                    # Signed log-odds contribution toward high risk
                    impact = z * float(high_risk_coefs[i])
                else:
                    # Directional sign for tree models: mitigating features reduce risk
                    sign = -1.0 if f_name in ("elevation_m", "drainage_capacity_pct", "slope_deg", "distance_to_water_m") else 1.0
                    impact = z * sign * float(global_importances.get(f_name, 0.1))

                contributions.append({
                    "feature": f_name,
                    "value": round(float(imputed[i]), 2),
                    "standardized_z": round(z, 2),
                    "impact": round(impact, 4),
                    "direction": "elevates_risk" if impact > 0 else "mitigates_risk",
                })

            contributions.sort(key=lambda c: abs(c["impact"]), reverse=True)
            top_contributions = contributions[:5]
    except Exception as exc:
        logger.debug("Could not compute local feature contributions: %s", exc)

    # Missing features indicator
    missing_features = [f for f in FEATURE_NAMES if np.isnan(validated[f])]

    return {
        "predicted_category": predicted_category,
        "risk_class": predicted_class,
        "confidence": confidence,
        "probabilities": probabilities,
        "feature_contributions": top_contributions,
        "features_supplied": {k: v for k, v in validated.items() if not np.isnan(v)},
        "missing_features_imputed": missing_features,
        "model_name": metadata.get("model_name", "EvaluatedClassifier"),
        "model_version": metadata.get("model_version", "v1.0.0"),
        "prediction_timestamp": datetime.now(timezone.utc).isoformat(),
        "is_synthetic": True,
        "data_provenance": metadata.get("dataset", {}).get("source", "CrisisMind Synthetic Benchmark"),
        "disclaimer": DISCLAIMER_TEXT,
    }


def get_ml_service_status() -> dict[str, Any]:
    """Return runtime status, artifact availability, and telemetry for the ML Prediction service."""
    pipeline = load_model_pipeline(auto_train=False)
    metadata = get_model_metadata()

    return {
        "service": "CrisisMind ML Prediction Engine",
        "version": "3.0-Phase4",
        "status": "operational" if pipeline is not None else "model_missing",
        "model_loaded": pipeline is not None,
        "model_name": metadata.get("model_name") if metadata else None,
        "model_version": metadata.get("model_version") if metadata else None,
        "training_timestamp": metadata.get("training_timestamp") if metadata else None,
        "features_count": len(FEATURE_NAMES),
        "supported_classes": CLASS_NAMES,
        "dataset_info": metadata.get("dataset") if metadata else None,
        "selected_metrics": metadata.get("selected_metrics") if metadata else None,
        "disclaimer": DISCLAIMER_TEXT,
    }


def clear_model_cache() -> None:
    """Clear in-memory cached model and metadata (useful for test isolation)."""
    global _MODEL_CACHE, _METADATA_CACHE
    with _MODEL_LOCK:
        _MODEL_CACHE = None
        _METADATA_CACHE = None

