"""CrisisMind 3.0 - Model Evaluation, Metrics & Comparison Service (Phase 4).

Provides structured access to evaluated machine learning model performance:
- Holdout test metrics: Accuracy, Macro/Weighted Precision, Recall, and F1-score
- Multi-class Confusion Matrix with class labels
- Macro One-vs-Rest ROC-AUC
- 5-Fold Stratified Cross-Validation stability (mean and standard deviation)
- Model candidate comparison (Logistic Regression vs Random Forest vs Gradient Boosting)
- Global feature importances
- Synthetic dataset provenance and research disclaimers
"""

from __future__ import annotations

import logging
from typing import Any

from services.ml_prediction_service import get_model_metadata
from services.model_training_service import CLASS_NAMES, DISCLAIMER_TEXT

logger = logging.getLogger("crisismind.ml_evaluation")


def get_model_evaluation_report() -> dict[str, Any]:
    """Retrieve the full evaluated performance metrics, candidate comparison, and confusion matrix."""
    metadata = get_model_metadata()

    if not metadata:
        return {
            "status": "unavailable",
            "message": "Model evaluation metrics are not available. Pipeline has not been trained.",
            "disclaimer": DISCLAIMER_TEXT,
        }

    conf_mat = metadata.get("selected_metrics", {}).get("confusion_matrix", [])
    formatted_cm = {
        "labels": CLASS_NAMES,
        "matrix": conf_mat,
        "description": "Rows represent ground truth classes (Low, Medium, High); Columns represent model predictions.",
    }

    return {
        "status": "available",
        "model_name": metadata.get("model_name"),
        "model_version": metadata.get("model_version"),
        "training_timestamp": metadata.get("training_timestamp"),
        "random_seed": metadata.get("random_seed"),
        "dataset": metadata.get("dataset"),
        "selected_metrics": metadata.get("selected_metrics"),
        "confusion_matrix": formatted_cm,
        "classification_report": metadata.get("classification_report"),
        "candidate_comparison": metadata.get("candidate_comparison"),
        "feature_importances": metadata.get("feature_importances"),
        "validation_status": metadata.get("validation_status"),
        "disclaimer": DISCLAIMER_TEXT,
    }


def get_model_info() -> dict[str, Any]:
    """Retrieve concise model metadata, architecture description, and feature list."""
    metadata = get_model_metadata()

    if not metadata:
        return {
            "status": "not_trained",
            "model_name": "None",
            "model_version": "v1.0.0",
            "disclaimer": DISCLAIMER_TEXT,
        }

    return {
        "model_name": metadata.get("model_name"),
        "model_version": metadata.get("model_version"),
        "training_timestamp": metadata.get("training_timestamp"),
        "dataset_source": metadata.get("dataset", {}).get("source"),
        "is_synthetic": metadata.get("dataset", {}).get("is_synthetic", True),
        "total_samples": metadata.get("dataset", {}).get("total_samples"),
        "features": metadata.get("features", []),
        "supported_classes": CLASS_NAMES,
        "test_macro_f1": metadata.get("selected_metrics", {}).get("test_macro_f1"),
        "test_accuracy": metadata.get("selected_metrics", {}).get("test_accuracy"),
        "test_roc_auc": metadata.get("selected_metrics", {}).get("test_roc_auc"),
        "validation_status": metadata.get("validation_status"),
        "disclaimer": DISCLAIMER_TEXT,
    }

