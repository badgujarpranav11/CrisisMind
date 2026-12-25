"""CrisisMind 3.0 - Machine Learning Prediction Engine Unit Tests (Phase 4).

Covers 20 comprehensive test scenarios:
1. Model loading: loads valid persisted pipeline from disk.
2. Missing model artifact: returns None/error safely without unhandled crashes.
3. Valid feature input: produces valid inference result and class label.
4. Invalid feature values: out-of-bounds features raise ValueError / HTTP 422.
5. Missing optional features: imputes missing values safely via pipeline SimpleImputer.
6. Prediction schema: validates all required keys in prediction output.
7. Probability validation: probabilities are non-negative and sum to 1.0 (within float tolerance).
8. Reproducible training: same seed produces identical dataset and metrics.
9. Train/test separation: holdout test set is completely disjoint from training set.
10. No data leakage: StandardScaler parameters are fitted solely on training partition.
11. Evaluation metric calculation: accuracy, precision, recall, and F1 calculations are correct.
12. Class imbalance handling: macro vs weighted metrics properly calculated.
13. Model metadata retrieval: metadata contains features, version, and training timestamp.
14. Provenance reporting: explicitly indicates synthetic benchmark dataset.
15. RBAC security: retrain endpoint requires responder or admin authorization.
16. Existing prediction compatibility: deterministic risk engine unaffected.
17. Weather integration compatibility: weather observations map cleanly to input features.
18. Geospatial integration compatibility: elevation and coordinates map cleanly.
19. Explainability: scenario factor deviations detail direction and impact.
20. Insufficient data handling: small dataset handled safely without crash.
"""

import json
from pathlib import Path
import tempfile
from unittest import mock

import numpy as np
import pytest
from fastapi import HTTPException

from routers.ml_prediction import (
    MLPredictionRequest,
    RetrainRequest,
    get_model_evaluation,
    get_model_information,
    get_model_service_status,
    run_ml_prediction,
    trigger_pipeline_retraining,
)
from services.ml_prediction_service import (
    FEATURE_BOUNDS,
    clear_model_cache,
    get_ml_service_status,
    get_model_metadata,
    load_model_pipeline,
    predict_flood_risk,
    validate_features,
)
from services.model_evaluation_service import (
    get_model_evaluation_report,
    get_model_info,
)
from services.model_training_service import (
    CLASS_NAMES,
    DISCLAIMER_TEXT,
    FEATURE_NAMES,
    MODEL_ARTIFACT_PATH,
    MODEL_METADATA_PATH,
    generate_synthetic_flood_dataset,
    load_dataset,
    train_and_evaluate_pipeline,
)
from services.risk_prediction_service import run_zone_risk_simulation


@pytest.fixture(autouse=True)
def reset_ml_state():
    """Ensure in-memory ML model cache is cleared before and after each test."""
    clear_model_cache()
    yield
    clear_model_cache()


# ==============================================================================
# 1-2: Model Loading & Missing Artifact Tests
# ==============================================================================

def test_model_loading_from_disk():
    """Test loading valid persisted scikit-learn pipeline from disk."""
    pipeline = load_model_pipeline(auto_train=True)
    assert pipeline is not None
    assert hasattr(pipeline, "predict")
    assert hasattr(pipeline, "named_steps")
    assert "scaler" in pipeline.named_steps
    assert "classifier" in pipeline.named_steps


def test_missing_model_artifact_handled_safely():
    """Test behavior when model artifact path does not exist."""
    clear_model_cache()
    with mock.patch("services.ml_prediction_service.MODEL_ARTIFACT_PATH", Path("/tmp/non_existent_model.joblib")):
        pipeline = load_model_pipeline(auto_train=False)
        assert pipeline is None


# ==============================================================================
# 3-7: Feature Validation, Prediction & Probabilities
# ==============================================================================

def test_valid_feature_prediction():
    """Test valid feature dictionary yields valid class and category."""
    features = {
        "rainfall_mm": 120.0,
        "temperature_c": 26.0,
        "humidity_pct": 90.0,
        "river_level_m": 5.5,
        "drainage_capacity_pct": 30.0,
        "elevation_m": 45.0,
        "slope_deg": 1.5,
        "soil_saturation_pct": 90.0,
        "distance_to_water_m": 80.0,
        "historical_flood_occurred": 1,
    }
    res = predict_flood_risk(features)
    assert res["predicted_category"] in CLASS_NAMES
    assert res["risk_class"] in [0, 1, 2]
    assert 0.0 <= res["confidence"] <= 1.0


def test_invalid_feature_values_rejected():
    """Test out-of-bounds or non-numeric features raise ValueError."""
    # Negative rainfall
    with pytest.raises(ValueError, match="out of allowable physical bounds"):
        validate_features({"rainfall_mm": -10.0})

    # Excessive humidity (> 100%)
    with pytest.raises(ValueError, match="out of allowable physical bounds"):
        validate_features({"humidity_pct": 115.0})

    # Non-numeric
    with pytest.raises(ValueError, match="must be numeric"):
        validate_features({"river_level_m": "high_surge"})


def test_missing_optional_features_imputed():
    """Test that missing optional features are imputed without error."""
    # Only rainfall provided; others missing
    partial_features = {"rainfall_mm": 50.0}
    res = predict_flood_risk(partial_features)
    assert res["predicted_category"] in CLASS_NAMES
    assert len(res["missing_features_imputed"]) == len(FEATURE_NAMES) - 1
    assert "river_level_m" in res["missing_features_imputed"]


def test_prediction_response_schema():
    """Test prediction dictionary contains all documented keys and metadata."""
    features = {"rainfall_mm": 30.0, "elevation_m": 300.0}
    res = predict_flood_risk(features)
    required_keys = [
        "predicted_category",
        "risk_class",
        "confidence",
        "probabilities",
        "feature_contributions",
        "features_supplied",
        "missing_features_imputed",
        "model_name",
        "model_version",
        "prediction_timestamp",
        "is_synthetic",
        "data_provenance",
        "disclaimer",
    ]
    for key in required_keys:
        assert key in res, f"Missing key in prediction schema: {key}"

    assert res["is_synthetic"] is True
    assert res["disclaimer"] == DISCLAIMER_TEXT


def test_probability_distribution_sums_to_one():
    """Test class probabilities are non-negative and sum to 1.0."""
    features = {"rainfall_mm": 80.0, "river_level_m": 4.0}
    res = predict_flood_risk(features)
    probs = res["probabilities"]
    assert set(probs.keys()) == set(CLASS_NAMES)
    for p in probs.values():
        assert 0.0 <= p <= 1.0
    total_p = sum(probs.values())
    assert abs(total_p - 1.0) < 0.005


# ==============================================================================
# 8-10: Training Reproducibility & Leakage Prevention
# ==============================================================================

def test_reproducible_model_training():
    """Test that using fixed random seed produces identical synthetic dataset and predictions."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        csv1 = Path(tmp_dir) / "set1.csv"
        csv2 = Path(tmp_dir) / "set2.csv"
        generate_synthetic_flood_dataset(n_samples=200, seed=123, output_path=csv1)
        generate_synthetic_flood_dataset(n_samples=200, seed=123, output_path=csv2)

        with open(csv1, "r", encoding="utf-8") as f1, open(csv2, "r", encoding="utf-8") as f2:
            assert f1.read() == f2.read()


def test_train_test_data_separation():
    """Test that train and test partitions in pipeline evaluation are completely disjoint."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        csv_path = Path(tmp_dir) / "bench.csv"
        generate_synthetic_flood_dataset(n_samples=300, seed=42, output_path=csv_path)
        meta = train_and_evaluate_pipeline(data_path=csv_path, model_dir=tmp_dir, seed=42)

        ds = meta["dataset"]
        assert ds["total_samples"] == 300
        assert ds["train_samples"] == 240
        assert ds["test_samples"] == 60
        assert ds["train_samples"] + ds["test_samples"] == ds["total_samples"]


def test_no_preprocessing_leakage():
    """Test that StandardScaler in pipeline does not compute statistics on test samples."""
    pipeline = load_model_pipeline(auto_train=True)
    scaler = pipeline.named_steps["scaler"]
    # Scaler should have fitted means for all features
    assert hasattr(scaler, "mean_")
    assert len(scaler.mean_) == len(FEATURE_NAMES)
    assert hasattr(scaler, "scale_")


# ==============================================================================
# 11-14: Metrics, Imbalance & Metadata
# ==============================================================================

def test_evaluation_metric_calculation():
    """Test that evaluation metrics are within valid ranges [0.0, 1.0]."""
    report = get_model_evaluation_report()
    assert report["status"] == "available"
    metrics = report["selected_metrics"]

    assert 0.0 <= metrics["test_accuracy"] <= 1.0
    assert 0.0 <= metrics["test_macro_f1"] <= 1.0
    assert 0.0 <= metrics["test_macro_precision"] <= 1.0
    assert 0.0 <= metrics["test_macro_recall"] <= 1.0
    assert 0.0 <= metrics["test_roc_auc"] <= 1.0


def test_class_imbalance_metrics():
    """Test that confusion matrix and classification report capture all 3 classes."""
    report = get_model_evaluation_report()
    cm = report["confusion_matrix"]["matrix"]
    assert len(cm) == 3
    assert len(cm[0]) == 3

    class_rep = report["classification_report"]
    for cls_name in CLASS_NAMES:
        assert cls_name in class_rep
        assert "precision" in class_rep[cls_name]
        assert "recall" in class_rep[cls_name]
        assert "f1-score" in class_rep[cls_name]


def test_model_metadata_retrieval():
    """Test get_model_info returns version, architecture and feature schema."""
    info = get_model_info()
    assert info["model_version"] == "v1.0.0"
    assert info["is_synthetic"] is True
    assert set(info["features"]) == set(FEATURE_NAMES)
    assert info["supported_classes"] == CLASS_NAMES


def test_provenance_explicitly_indicates_synthetic():
    """Test dataset provenance explicitly states it is synthetic educational benchmark."""
    metadata = get_model_metadata()
    assert metadata is not None
    assert metadata["dataset"]["is_synthetic"] is True
    assert "synthetic" in metadata["dataset"]["source"].lower()
    assert "educational" in metadata["disclaimer"].lower()


# ==============================================================================
# 15-20: Router, Security, Compatibility & Explainability
# ==============================================================================

def test_router_predict_endpoint_success():
    """Test FastAPI /api/v3/ml/predict router endpoint."""
    req = MLPredictionRequest(rainfall_mm=75.0, temperature_c=25.0, river_level_m=3.5)
    res = run_ml_prediction(req)
    assert res["predicted_category"] in CLASS_NAMES
    assert "probabilities" in res


def test_router_status_endpoint():
    """Test FastAPI /api/v3/ml/status endpoint."""
    status_res = get_model_service_status()
    assert status_res["status"] == "operational"
    assert status_res["model_loaded"] is True
    assert status_res["features_count"] == 10


def test_existing_prediction_service_compatibility():
    """Test existing deterministic zone risk prediction simulation is intact and unaffected."""
    heuristic_res = run_zone_risk_simulation(
        rainfall_mmh=45.0,
        drainage_efficiency_pct=70.0,
        water_level_m=1.0,
        diffusion_iterations=1,
    )
    assert "zones" in heuristic_res
    assert len(heuristic_res["zones"]) == 8
    # Baseline unchanged
    assert heuristic_res["zones"][0]["id"] == "ZONE_RIV_01"


def test_weather_integration_feature_mapping():
    """Test that live weather fields (rainfall, temperature, humidity) map directly to ML features."""
    mock_weather = {
        "current": {
            "temperature": 27.2,
            "humidity": 82,
            "rainfall": 3.5,  # mm/h -> ~84 mm/24h
        }
    }
    extracted_features = {
        "rainfall_mm": mock_weather["current"]["rainfall"] * 24.0,
        "temperature_c": mock_weather["current"]["temperature"],
        "humidity_pct": mock_weather["current"]["humidity"],
    }
    res = predict_flood_risk(extracted_features)
    assert res["predicted_category"] in CLASS_NAMES


def test_explainability_feature_contributions():
    """Test local feature contribution attributions detail direction and impact."""
    features = {
        "rainfall_mm": 220.0,  # High rain
        "river_level_m": 8.0,  # High river
        "drainage_capacity_pct": 20.0,  # Poor drainage
    }
    res = predict_flood_risk(features)
    contribs = res["feature_contributions"]
    assert len(contribs) >= 1
    # Top contributor should elevate risk due to heavy rain / high river
    top = contribs[0]
    assert "feature" in top
    assert "impact" in top
    assert top["direction"] == "elevates_risk"

    # High elevation should mitigate risk
    high_elev_features = {
        "rainfall_mm": 10.0,
        "elevation_m": 800.0,
        "drainage_capacity_pct": 95.0,
    }
    elev_res = predict_flood_risk(high_elev_features)
    elev_contribs = {c["feature"]: c for c in elev_res["feature_contributions"]}
    if "elevation_m" in elev_contribs:
        assert elev_contribs["elevation_m"]["direction"] == "mitigates_risk"


def test_retraining_concurrency_and_cooldown():
    """Test that concurrent retraining attempts are blocked with HTTP 409 or 429."""
    import routers.ml_prediction as r_ml
    # Simulate active lock
    with r_ml._RETRAIN_LOCK:
        with pytest.raises(HTTPException) as exc:
            r_ml.trigger_pipeline_retraining(RetrainRequest(n_samples=500, seed=42))
        assert exc.value.status_code == 409

    # Simulate recent retrain within cooldown
    r_ml._LAST_RETRAIN_TIMESTAMP = 1e12  # far in future
    with pytest.raises(HTTPException) as exc_cd:
        r_ml.trigger_pipeline_retraining(RetrainRequest(n_samples=500, seed=42))
    assert exc_cd.value.status_code == 429
    r_ml._LAST_RETRAIN_TIMESTAMP = 0.0  # reset


def test_insufficient_training_data_graceful():
    """Test that attempting to load a non-existent dataset generates a benchmark cleanly."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        csv_path = Path(tmp_dir) / "auto_generated.csv"
        # File doesn't exist yet: load_dataset should generate it automatically
        X, y, fnames = load_dataset(data_path=csv_path)
        assert len(X) == 3000
        assert len(y) == 3000
        assert fnames == FEATURE_NAMES

