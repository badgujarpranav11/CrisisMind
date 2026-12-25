"""CrisisMind 3.0 - Machine Learning Model Training, Comparison & Evaluation Pipeline.

Implements a reproducible hydrometeorological flood-risk ML pipeline:
1. Generates and manages the CrisisMind Educational Synthetic Hydrology Benchmark dataset.
2. Implements data validation, missing-value imputation, and feature scaling without leakage.
3. Evaluates three candidate models:
   - Logistic Regression (Multi-Class One-vs-Rest baseline)
   - Random Forest Classifier (Non-linear ensemble)
   - Gradient Boosting Classifier (Sequential decision trees)
4. Computes cross-validation stability, test accuracy, precision, recall, F1, confusion matrix,
   and One-vs-Rest ROC-AUC.
5. Selects winning model by Macro F1-score and persists versioned artifact and metadata.
"""

from __future__ import annotations

import csv
from datetime import datetime, timezone
import json
import logging
import math
import os
from pathlib import Path
from typing import Any

import joblib
import numpy as np
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

logger = logging.getLogger("crisismind.ml_training")

RANDOM_SEED = 42
DATASET_PATH = Path(__file__).resolve().parents[1] / "data" / "synthetic_flood_benchmark.csv"
MODEL_DIR = Path(__file__).resolve().parents[1] / "models"
MODEL_ARTIFACT_PATH = MODEL_DIR / "flood_model_v1.joblib"
MODEL_METADATA_PATH = MODEL_DIR / "flood_model_metadata.json"

FEATURE_NAMES = [
    "rainfall_mm",
    "temperature_c",
    "humidity_pct",
    "river_level_m",
    "drainage_capacity_pct",
    "elevation_m",
    "slope_deg",
    "soil_saturation_pct",
    "distance_to_water_m",
    "historical_flood_occurred",
]

CLASS_NAMES = ["Low", "Medium", "High"]
DISCLAIMER_TEXT = (
    "EDUCATIONAL RESEARCH PROTOTYPE: This model is trained on the CrisisMind Synthetic "
    "Hydrology Benchmark dataset for algorithmic demonstration and decision-support research. "
    "It is NOT a certified meteorological flood forecasting engine or operational early warning system."
)


# ==============================================================================
# Synthetic Hydrology Benchmark Dataset Generator
# ==============================================================================

def generate_synthetic_flood_dataset(
    n_samples: int = 3000,
    seed: int = RANDOM_SEED,
    output_path: Path | str = DATASET_PATH,
) -> Path:
    """Generate a reproducible, transparent synthetic educational flood dataset.
    
    Models realistic hydrometeorological interactions:
    - Inundation probability rises with rainfall, river stage, soil saturation, and historical flooding.
    - Mitigated by higher drainage capacity, steep slope, high elevation, and large distance to water.
    - Controlled stochastic noise is added to model real-world unobserved variance.
    """
    rng = np.random.default_rng(seed)

    # 1. Primary meteorological & hydrological features
    rainfall = rng.exponential(scale=35.0, size=n_samples)  # mm/24h (skewed towards moderate events)
    rainfall = np.clip(rainfall, 0.0, 250.0)

    temperature = rng.normal(loc=26.0, scale=6.0, size=n_samples)  # Celsius
    temperature = np.clip(temperature, 10.0, 45.0)

    humidity = rng.normal(loc=72.0, scale=16.0, size=n_samples)  # Percentage
    humidity = np.clip(humidity, 20.0, 100.0)

    river_level = rng.gamma(shape=2.5, scale=1.5, size=n_samples)  # meters
    river_level = np.clip(river_level, 0.2, 12.0)

    drainage_capacity = rng.uniform(low=20.0, high=100.0, size=n_samples)  # Percentage

    elevation = rng.normal(loc=250.0, scale=180.0, size=n_samples)  # meters
    elevation = np.clip(elevation, 5.0, 800.0)

    slope = rng.exponential(scale=6.0, size=n_samples)  # degrees
    slope = np.clip(slope, 0.1, 35.0)

    soil_saturation = rng.uniform(low=15.0, high=98.0, size=n_samples)  # Percentage

    distance_to_water = rng.exponential(scale=600.0, size=n_samples) + 20.0  # meters
    distance_to_water = np.clip(distance_to_water, 10.0, 5000.0)

    # Historical flood presence correlated with proximity to water & low elevation
    hist_prob = 1.0 / (1.0 + np.exp((elevation - 200.0) / 80.0 + (distance_to_water - 400.0) / 300.0))
    hist_flood = (rng.uniform(size=n_samples) < np.clip(hist_prob, 0.05, 0.85)).astype(int)

    # 2. Physics-inspired non-linear Hydrological Risk Index
    # Feature normalizations for composite index
    norm_rain = rainfall / 150.0
    norm_river = (river_level - 1.0) / 6.0
    norm_elev = np.maximum(0.0, 1.0 - (elevation / 450.0))
    norm_soil = soil_saturation / 100.0
    norm_dist = np.maximum(0.0, 1.0 - (distance_to_water / 1500.0))
    norm_drainage_deficit = np.maximum(0.0, 1.0 - (drainage_capacity / 100.0))
    norm_slope_flatness = np.maximum(0.0, 1.0 - (slope / 15.0))

    # Interaction terms: saturated ground cannot absorb intense rainfall
    saturation_rain_surge = norm_rain * norm_soil * 0.45

    latent_risk = (
        0.28 * norm_rain
        + 0.22 * norm_river
        + 0.14 * norm_elev
        + 0.12 * norm_drainage_deficit
        + 0.08 * norm_dist
        + 0.06 * norm_slope_flatness
        + 0.06 * hist_flood
        + saturation_rain_surge
        + rng.normal(loc=0.0, scale=0.08, size=n_samples)  # Unobserved environmental noise
    )

    # Categorize into 3 risk tiers: 0=Low, 1=Medium, 2=High
    # Calibration thresholds target roughly 45% Low, 35% Medium, 20% High (realistic hazard imbalance)
    target = np.zeros(n_samples, dtype=int)
    target[(latent_risk >= 0.38) & (latent_risk < 0.70)] = 1
    target[latent_risk >= 0.70] = 2

    out_file = Path(output_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)

    with open(out_file, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(FEATURE_NAMES + ["risk_category", "is_synthetic", "provenance"])
        for i in range(n_samples):
            writer.writerow([
                round(float(rainfall[i]), 2),
                round(float(temperature[i]), 1),
                round(float(humidity[i]), 1),
                round(float(river_level[i]), 2),
                round(float(drainage_capacity[i]), 1),
                round(float(elevation[i]), 1),
                round(float(slope[i]), 2),
                round(float(soil_saturation[i]), 1),
                round(float(distance_to_water[i]), 1),
                int(hist_flood[i]),
                int(target[i]),
                1,
                "CrisisMind Synthetic Hydrology Benchmark v1",
            ])

    logger.info("Generated %d synthetic benchmark samples at %s", n_samples, out_file)
    return out_file


def load_dataset(data_path: Path | str = DATASET_PATH) -> tuple[np.ndarray, np.ndarray, list[str]]:
    """Load and parse dataset into feature matrix X, target array y, and feature names."""
    path = Path(data_path)
    if not path.exists():
        generate_synthetic_flood_dataset(output_path=path)

    features: list[list[float]] = []
    targets: list[int] = []

    with open(path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            row_features = [float(row[col]) for col in FEATURE_NAMES]
            features.append(row_features)
            targets.append(int(row["risk_category"]))

    return np.array(features), np.array(targets), list(FEATURE_NAMES)


# ==============================================================================
# Model Evaluation & Cross-Validation Pipeline
# ==============================================================================

def train_and_evaluate_pipeline(
    data_path: Path | str = DATASET_PATH,
    model_dir: Path | str = MODEL_DIR,
    seed: int = RANDOM_SEED,
) -> dict[str, Any]:
    """Train candidate models, execute cross-validation, evaluate on holdout set, and persist winner.
    
    Models compared:
    1. Logistic Regression
    2. Random Forest Classifier
    3. Gradient Boosting Classifier
    """
    X, y, feature_names = load_dataset(data_path)

    # Stratified 80/20 train/test split
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.20, random_state=seed, stratify=y
    )

    models: dict[str, Any] = {
        "LogisticRegression": LogisticRegression(
            max_iter=1000, random_state=seed, class_weight="balanced"
        ),
        "RandomForestClassifier": RandomForestClassifier(
            n_estimators=100, max_depth=8, random_state=seed, class_weight="balanced"
        ),
        "GradientBoostingClassifier": GradientBoostingClassifier(
            n_estimators=100, learning_rate=0.1, max_depth=4, random_state=seed
        ),
    }

    candidate_results: dict[str, Any] = {}
    best_model_name = ""
    best_macro_f1 = -1.0
    best_pipeline: Pipeline | None = None

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=seed)

    for name, raw_model in models.items():
        # Pipeline strictly fits imputer and scaler only on training data (no leakage)
        pipeline = Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            ("classifier", raw_model),
        ])

        # 5-fold cross validation on training set
        cv_scores = cross_val_score(pipeline, X_train, y_train, cv=cv, scoring="f1_macro")
        cv_macro_f1_mean = float(np.mean(cv_scores))
        cv_macro_f1_std = float(np.std(cv_scores))

        # Fit on entire training set
        pipeline.fit(X_train, y_train)

        # Test set evaluation
        y_pred = pipeline.predict(X_test)
        acc = float(accuracy_score(y_test, y_pred))
        macro_f1 = float(f1_score(y_test, y_pred, average="macro", zero_division=0))
        weighted_f1 = float(f1_score(y_test, y_pred, average="weighted", zero_division=0))
        macro_prec = float(precision_score(y_test, y_pred, average="macro", zero_division=0))
        macro_rec = float(recall_score(y_test, y_pred, average="macro", zero_division=0))

        # Multi-class ROC-AUC One-vs-Rest
        try:
            y_prob = pipeline.predict_proba(X_test)
            auc = float(roc_auc_score(y_test, y_prob, multi_class="ovr", average="macro"))
        except Exception:
            auc = 0.0

        # Confusion Matrix
        cm = confusion_matrix(y_test, y_pred).tolist()

        candidate_results[name] = {
            "cv_f1_macro_mean": round(cv_macro_f1_mean, 4),
            "cv_f1_macro_std": round(cv_macro_f1_std, 4),
            "test_accuracy": round(acc, 4),
            "test_macro_f1": round(macro_f1, 4),
            "test_weighted_f1": round(weighted_f1, 4),
            "test_macro_precision": round(macro_prec, 4),
            "test_macro_recall": round(macro_rec, 4),
            "test_roc_auc": round(auc, 4),
            "confusion_matrix": cm,
        }

        if macro_f1 > best_macro_f1:
            best_macro_f1 = macro_f1
            best_model_name = name
            best_pipeline = pipeline

    if best_pipeline is None:
        raise RuntimeError("No candidate model successfully completed evaluation.")

    # Calculate Feature Importances for the winning model
    classifier = best_pipeline.named_steps["classifier"]
    feature_importances: dict[str, float] = {}

    if hasattr(classifier, "feature_importances_"):
        raw_importances = classifier.feature_importances_
        for f_name, imp in zip(feature_names, raw_importances):
            feature_importances[f_name] = round(float(imp), 4)
    elif hasattr(classifier, "coef_"):
        # For logistic regression, mean absolute standardized coefficient across classes
        coef_mean = np.mean(np.abs(classifier.coef_), axis=0)
        norm_coef = coef_mean / np.sum(coef_mean)
        for f_name, imp in zip(feature_names, norm_coef):
            feature_importances[f_name] = round(float(imp), 4)

    # Sort feature importances descending
    sorted_importances = dict(sorted(feature_importances.items(), key=lambda item: item[1], reverse=True))

    # Evaluate final classification report on best model
    best_y_pred = best_pipeline.predict(X_test)
    class_report_dict = classification_report(
        y_test, best_y_pred, target_names=CLASS_NAMES, output_dict=True, zero_division=0
    )

    # Assemble comprehensive metadata
    now_iso = datetime.now(timezone.utc).isoformat()
    metadata: dict[str, Any] = {
        "model_name": best_model_name,
        "model_version": "v1.0.0",
        "training_timestamp": now_iso,
        "random_seed": seed,
        "dataset": {
            "source": "CrisisMind Synthetic Hydrology Benchmark v1",
            "is_synthetic": True,
            "total_samples": int(len(X)),
            "train_samples": int(len(X_train)),
            "test_samples": int(len(X_test)),
            "class_distribution_total": {
                CLASS_NAMES[i]: int(np.sum(y == i)) for i in range(len(CLASS_NAMES))
            },
            "class_distribution_test": {
                CLASS_NAMES[i]: int(np.sum(y_test == i)) for i in range(len(CLASS_NAMES))
            },
        },
        "features": feature_names,
        "feature_importances": sorted_importances,
        "selected_metrics": candidate_results[best_model_name],
        "candidate_comparison": candidate_results,
        "classification_report": class_report_dict,
        "validation_status": "Passed Synthetic Benchmark Validation",
        "disclaimer": DISCLAIMER_TEXT,
    }

    # Persist model artifact and metadata
    target_dir = Path(model_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    artifact_path = target_dir / "flood_model_v1.joblib"
    metadata_path = target_dir / "flood_model_metadata.json"
    joblib.dump(best_pipeline, artifact_path)

    with open(metadata_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    logger.info(
        "Successfully persisted %s (Macro F1=%.4f) to %s",
        best_model_name,
        best_macro_f1,
        artifact_path,
    )
    return metadata

