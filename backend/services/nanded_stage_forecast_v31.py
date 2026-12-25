"""CrisisMind 3.1 — Phase 2F Isolated Experimental River-Stage Forecasting Service.

Strict Scientific & Preservation Guarantees:
- Research-only offline module completely isolated from CrisisMind 3.0 production APIs.
- Reads ONLY clean Nanded CWC station records from Phase 2C output without modification.
- Strictly excludes FLAGGED_CONFLICTING_DUPLICATE, FLAGGED_DATUM_REVIEW_REQUIRED (61 mixed-datum
  rows), EXCLUDED_IDENTICAL_DUPLICATE_COPY, and PHYSICALLY_SUSPICIOUS_STEP spikes.
- Never uses downstream Yelli or external synthetic features.
- Enforces strict chronological partitioning (Train: 2014-2022, Val: 2023, Test: 2024-2025)
  with zero partition boundary crossings and zero future target leakage in predictors.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import joblib
import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, root_mean_squared_error
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CLEANED_CSV = REPO_ROOT / "backend" / "data" / "real_world" / "processed" / "cwc_nanded_2014_2025_cleaned.csv"
DEFAULT_EXPERIMENT_DIR = REPO_ROOT / "backend" / "data" / "real_world" / "experiments" / "phase2f"

HORIZONS_HOURS: Tuple[int, ...] = (1, 6, 12, 24)
REQUIRED_LAG_HOURS: Tuple[int, ...] = (1, 2, 3, 6, 24)

EXCLUDED_CLEANING_STATUSES = {
    "EXCLUDED_IDENTICAL_DUPLICATE_COPY",
    "FLAGGED_CONFLICTING_DUPLICATE",
    "FLAGGED_DATUM_REVIEW_REQUIRED",
}

CAUSAL_FEATURE_NAMES: Tuple[str, ...] = (
    "stage_t_m",
    "stage_lag_1h_m",
    "stage_lag_2h_m",
    "stage_lag_3h_m",
    "stage_lag_6h_m",
    "stage_lag_24h_m",
    "past_stage_std_m",
    "sin_doy",
    "cos_doy",
    "sin_hour",
    "cos_hour",
)

SPLIT_BOUNDARIES = {
    "train": "2014-01-01 to 2022-12-31",
    "val": "2023-01-01 to 2023-12-31",
    "test": "2024-01-01 to 2025-12-31",
}


def compute_sha256_and_size(path: Path) -> Dict[str, Any]:
    """Compute SHA-256 hex digest and size in bytes without altering the file."""
    h = hashlib.sha256()
    size = 0
    with path.open("rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
            size += len(chunk)
    return {"sha256": h.hexdigest(), "size_bytes": size}


def assign_chronological_partition(ts: datetime) -> str:
    """Assign timestamp deterministically to train (2014-2022), val (2023), or test (2024-2025)."""
    if 2014 <= ts.year <= 2022:
        return "train"
    if ts.year == 2023:
        return "val"
    if 2024 <= ts.year <= 2025:
        return "test"
    raise ValueError(f"Timestamp year outside expected 2014-2025 study period: {ts.isoformat()}")


def load_strictly_clean_nanded_series(
    cleaned_csv_path: Path = DEFAULT_CLEANED_CSV,
    *,
    exclude_step_anomalies: bool = True,
) -> Tuple[Dict[datetime, float], Dict[str, Any]]:
    """Load strictly clean unique CWC Nanded water-level readings (m MSL) from Phase 2C output."""
    if not cleaned_csv_path.exists():
        raise FileNotFoundError(f"Missing cleaned CWC dataset: {cleaned_csv_path}")

    series: Dict[datetime, float] = {}
    counts: Dict[str, int] = {
        "total_csv_rows": 0,
        "retained_clean_timestamps": 0,
        "excluded_non_nanded_station": 0,
        "excluded_duplicate_or_conflict_or_datum": 0,
        "excluded_step_anomalies": 0,
        "excluded_missing_or_invalid": 0,
    }

    with cleaned_csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            counts["total_csv_rows"] += 1
            if row.get("Station", "").strip() != "Nanded":
                counts["excluded_non_nanded_station"] += 1
                continue

            status = row.get("cleaning_status", "").strip()
            if status in EXCLUDED_CLEANING_STATUSES:
                counts["excluded_duplicate_or_conflict_or_datum"] += 1
                continue

            flags = row.get("quality_flags", "")
            if "SUSPECTED_MIXED_DATUM" in flags:
                counts["excluded_duplicate_or_conflict_or_datum"] += 1
                continue

            if exclude_step_anomalies and "PHYSICALLY_SUSPICIOUS_STEP" in flags:
                counts["excluded_step_anomalies"] += 1
                continue

            ts_raw = row.get("parsed_timestamp_iso", "").strip()
            val_raw = row.get("water_level_numeric_m", "").strip()
            if not ts_raw or not val_raw:
                counts["excluded_missing_or_invalid"] += 1
                continue

            ts = datetime.fromisoformat(ts_raw)
            val = float(val_raw)
            if not math.isfinite(val):
                counts["excluded_missing_or_invalid"] += 1
                continue

            if ts in series:
                raise ValueError(f"Duplicate timestamp survived exclusion audit: {ts.isoformat()}")
            series[ts] = val
            counts["retained_clean_timestamps"] += 1

    input_meta = compute_sha256_and_size(cleaned_csv_path)
    return dict(sorted(series.items())), {"input_file": str(cleaned_csv_path), **input_meta, "audit_counts": counts}


def build_horizon_samples(
    clean_series: Dict[datetime, float],
    horizon_hours: int,
    lag_hours: Sequence[int] = REQUIRED_LAG_HOURS,
) -> Dict[str, Dict[str, Any]]:
    """Construct strictly causal, partition-isolated samples for a specific horizon (t + h).

    Guarantees:
    - Origin t, target t + h, and every lag t - l belong to the exact same partition.
    - No gap filling or interpolation is performed; missing lags skip the sample cleanly.
    """
    if horizon_hours <= 0:
        raise ValueError(f"Horizon must be positive, got {horizon_hours}")

    buckets: Dict[str, Dict[str, List[Any]]] = {
        part: {"timestamps": [], "target_timestamps": [], "X": [], "y": [], "persistence": []}
        for part in ("train", "val", "test")
    }

    sorted_ts = sorted(clean_series.keys())
    for ts in sorted_ts:
        part = assign_chronological_partition(ts)
        tgt_ts = ts + timedelta(hours=horizon_hours)
        if tgt_ts not in clean_series:
            continue
        if assign_chronological_partition(tgt_ts) != part:
            continue

        lag_values: List[float] = []
        valid_lags = True
        for lag in lag_hours:
            if lag <= 0:
                raise ValueError(f"Lag must be strictly positive (causal); got {lag}")
            lag_ts = ts - timedelta(hours=lag)
            if lag_ts not in clean_series or assign_chronological_partition(lag_ts) != part:
                valid_lags = False
                break
            lag_values.append(clean_series[lag_ts])

        if not valid_lags:
            continue

        stage_t = clean_series[ts]
        short_window = [stage_t, lag_values[0], lag_values[1], lag_values[2], lag_values[3]]
        past_std = float(np.std(short_window, ddof=0))

        doy = ts.timetuple().tm_yday
        doy_angle = 2.0 * math.pi * (doy - 1) / 365.25
        hr_angle = 2.0 * math.pi * ts.hour / 24.0

        features = [
            stage_t,
            lag_values[0],  # t-1h
            lag_values[1],  # t-2h
            lag_values[2],  # t-3h
            lag_values[3],  # t-6h
            lag_values[4],  # t-24h
            past_std,
            math.sin(doy_angle),
            math.cos(doy_angle),
            math.sin(hr_angle),
            math.cos(hr_angle),
        ]

        buckets[part]["timestamps"].append(ts.isoformat())
        buckets[part]["target_timestamps"].append(tgt_ts.isoformat())
        buckets[part]["X"].append(features)
        buckets[part]["y"].append(clean_series[tgt_ts])
        buckets[part]["persistence"].append(stage_t)

    result: Dict[str, Dict[str, Any]] = {}
    for part, data in buckets.items():
        X_arr = np.asarray(data["X"], dtype=np.float64) if data["X"] else np.empty((0, len(CAUSAL_FEATURE_NAMES)))
        y_arr = np.asarray(data["y"], dtype=np.float64)
        p_arr = np.asarray(data["persistence"], dtype=np.float64)
        result[part] = {
            "timestamps": data["timestamps"],
            "target_timestamps": data["target_timestamps"],
            "X": X_arr,
            "y": y_arr,
            "persistence": p_arr,
            "count": int(len(y_arr)),
        }
    return result


def compute_regression_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    y_persistence: Optional[np.ndarray] = None,
    *,
    min_variance_for_nse: float = 1e-6,
) -> Dict[str, Any]:
    """Compute MAE, RMSE, bias, and mathematically guarded NSE & skill vs persistence."""
    n = int(len(y_true))
    if n == 0:
        return {"count": 0, "mae_m": None, "rmse_m": None, "bias_m": None, "nse": None, "nse_applicable": False}

    mae = float(mean_absolute_error(y_true, y_pred))
    rmse = float(root_mean_squared_error(y_true, y_pred))
    bias = float(np.mean(y_pred - y_true))
    ss_res = float(np.sum((y_true - y_pred) ** 2))
    ss_tot = float(np.sum((y_true - np.mean(y_true)) ** 2))
    var_y = ss_tot / n

    if n >= 30 and var_y > min_variance_for_nse and ss_tot > 0.0:
        nse: Optional[float] = round(1.0 - (ss_res / ss_tot), 6)
        nse_applicable = True
    else:
        nse = None
        nse_applicable = False

    out: Dict[str, Any] = {
        "count": n,
        "mae_m": round(mae, 6),
        "rmse_m": round(rmse, 6),
        "bias_m": round(bias, 6),
        "nse": nse,
        "nse_applicable": nse_applicable,
        "target_std_m": round(float(np.std(y_true)), 6),
    }

    if y_persistence is not None:
        pers_rmse = float(root_mean_squared_error(y_true, y_persistence))
        pers_mae = float(mean_absolute_error(y_true, y_persistence))
        rmse_skill = round((1.0 - (rmse / pers_rmse)) * 100.0, 4) if pers_rmse > 0 else 0.0
        mae_skill = round((1.0 - (mae / pers_mae)) * 100.0, 4) if pers_mae > 0 else 0.0
        out["rmse_improvement_vs_persistence_pct"] = rmse_skill
        out["mae_improvement_vs_persistence_pct"] = mae_skill
        out["outperforms_persistence_rmse"] = rmse < pers_rmse
        out["outperforms_persistence_mae"] = mae < pers_mae

    return out


def run_phase2f_experiment(
    cleaned_csv_path: Path = DEFAULT_CLEANED_CSV,
    experiment_dir: Path = DEFAULT_EXPERIMENT_DIR,
    horizons: Sequence[int] = HORIZONS_HOURS,
    random_state: int = 42,
) -> Dict[str, Any]:
    """Execute the full chronological river-stage forecasting benchmark across horizons."""
    experiment_dir.mkdir(parents=True, exist_ok=True)
    models_dir = experiment_dir / "models"
    models_dir.mkdir(parents=True, exist_ok=True)

    clean_series, load_meta = load_strictly_clean_nanded_series(cleaned_csv_path, exclude_step_anomalies=True)

    horizon_results: Dict[str, Any] = {}
    csv_summary_rows: List[Dict[str, Any]] = []
    prediction_sample_rows: List[Dict[str, Any]] = []

    for h in horizons:
        splits = build_horizon_samples(clean_series, horizon_hours=h, lag_hours=REQUIRED_LAG_HOURS)
        tr, va, te = splits["train"], splits["val"], splits["test"]
        if tr["count"] == 0 or va["count"] == 0 or te["count"] == 0:
            raise RuntimeError(f"Insufficient samples for horizon +{h}h: train={tr['count']}, val={va['count']}, test={te['count']}")

        # Model 1: Persistence (no training fit)
        # Model 2: Simple Autoregressive Linear Regression (fit strictly on 2014-2022 train)
        lin_model = Pipeline(
            steps=[
                ("scaler", StandardScaler()),
                ("regressor", LinearRegression()),
            ]
        )
        lin_model.fit(tr["X"], tr["y"])

        # Model 3: Conservative HistGradientBoostingRegressor tuned on 2023 Validation only
        hgbr_candidates = [
            {"max_depth": 3, "min_samples_leaf": 80, "learning_rate": 0.05, "l2_regularization": 1.0},
            {"max_depth": 4, "min_samples_leaf": 50, "learning_rate": 0.05, "l2_regularization": 2.0},
        ]
        best_hgbr = None
        best_val_rmse = float("inf")
        best_hgbr_params = None
        for params in hgbr_candidates:
            cand = HistGradientBoostingRegressor(
                max_iter=200,
                max_depth=params["max_depth"],
                min_samples_leaf=params["min_samples_leaf"],
                learning_rate=params["learning_rate"],
                l2_regularization=params["l2_regularization"],
                early_stopping=False,
                random_state=random_state,
            )
            cand.fit(tr["X"], tr["y"])
            val_pred = cand.predict(va["X"])
            v_rmse = float(root_mean_squared_error(va["y"], val_pred))
            if v_rmse < best_val_rmse:
                best_val_rmse = v_rmse
                best_hgbr = cand
                best_hgbr_params = params

        assert best_hgbr is not None

        # Persist trained experimental models separately in phase2f/models
        lin_path = models_dir / f"nanded_stage_linear_ar_h{h}.joblib"
        hgbr_path = models_dir / f"nanded_stage_hgbr_h{h}.joblib"
        joblib.dump(lin_model, lin_path)
        joblib.dump(best_hgbr, hgbr_path)

        model_specs = {
            "persistence": {
                "train_pred": tr["persistence"],
                "val_pred": va["persistence"],
                "test_pred": te["persistence"],
            },
            "linear_ar": {
                "train_pred": lin_model.predict(tr["X"]),
                "val_pred": lin_model.predict(va["X"]),
                "test_pred": lin_model.predict(te["X"]),
            },
            "hist_gradient_boosting": {
                "train_pred": best_hgbr.predict(tr["X"]),
                "val_pred": best_hgbr.predict(va["X"]),
                "test_pred": best_hgbr.predict(te["X"]),
                "selected_val_params": best_hgbr_params,
            },
        }

        h_metrics: Dict[str, Any] = {
            "horizon_hours": h,
            "sample_counts": {
                "train_2014_2022": tr["count"],
                "val_2023": va["count"],
                "test_2024_2025": te["count"],
            },
            "models": {},
            "high_water_test_subsets": {},
        }

        # Evaluate overall train, val, test
        for m_name, m_obj in model_specs.items():
            tr_m = compute_regression_metrics(tr["y"], m_obj["train_pred"], tr["persistence"])
            va_m = compute_regression_metrics(va["y"], m_obj["val_pred"], va["persistence"])
            te_m = compute_regression_metrics(te["y"], m_obj["test_pred"], te["persistence"])
            h_metrics["models"][m_name] = {
                "train": tr_m,
                "val": va_m,
                "test": te_m,
            }
            if "selected_val_params" in m_obj:
                h_metrics["models"][m_name]["selected_val_params"] = m_obj["selected_val_params"]

            csv_summary_rows.append(
                {
                    "horizon_hours": h,
                    "model": m_name,
                    "subset": "test_2024_2025_all",
                    "sample_count": te_m["count"],
                    "mae_m": te_m["mae_m"],
                    "rmse_m": te_m["rmse_m"],
                    "bias_m": te_m["bias_m"],
                    "nse": te_m["nse"] if te_m["nse_applicable"] else "",
                    "rmse_improvement_vs_persistence_pct": te_m["rmse_improvement_vs_persistence_pct"],
                    "mae_improvement_vs_persistence_pct": te_m["mae_improvement_vs_persistence_pct"],
                    "outperforms_persistence_rmse": te_m["outperforms_persistence_rmse"],
                    "outperforms_persistence_mae": te_m["outperforms_persistence_mae"],
                }
            )

        # Evaluate high-water periods on held-out Test (2024-2025)
        for band_name, mask in (
            ("test_y_true_ge_346m", te["y"] >= 346.0),
            ("test_y_true_ge_348m", te["y"] >= 348.0),
            ("test_y_true_ge_350m", te["y"] >= 350.0),
            ("test_origin_stage_ge_348m", te["X"][:, 0] >= 348.0),
        ):
            band_dict: Dict[str, Any] = {}
            for m_name, m_obj in model_specs.items():
                sub_m = compute_regression_metrics(
                    te["y"][mask],
                    m_obj["test_pred"][mask],
                    te["persistence"][mask],
                )
                band_dict[m_name] = sub_m
                csv_summary_rows.append(
                    {
                        "horizon_hours": h,
                        "model": m_name,
                        "subset": band_name,
                        "sample_count": sub_m["count"],
                        "mae_m": sub_m["mae_m"],
                        "rmse_m": sub_m["rmse_m"],
                        "bias_m": sub_m["bias_m"],
                        "nse": sub_m["nse"] if sub_m["nse_applicable"] else "",
                        "rmse_improvement_vs_persistence_pct": sub_m.get("rmse_improvement_vs_persistence_pct", ""),
                        "mae_improvement_vs_persistence_pct": sub_m.get("mae_improvement_vs_persistence_pct", ""),
                        "outperforms_persistence_rmse": sub_m.get("outperforms_persistence_rmse", ""),
                        "outperforms_persistence_mae": sub_m.get("outperforms_persistence_mae", ""),
                    }
                )
            h_metrics["high_water_test_subsets"][band_name] = band_dict

        # Record September 2025 peak test episode predictions (2025-09-25..2025-09-29) for traceability
        for i, ts_iso in enumerate(te["timestamps"]):
            if ts_iso.startswith(("2025-09-27T06:00", "2025-09-27T18:00", "2025-09-28T06:00", "2025-09-28T10:00")):
                prediction_sample_rows.append(
                    {
                        "horizon_hours": h,
                        "origin_timestamp_ist": ts_iso,
                        "target_timestamp_ist": te["target_timestamps"][i],
                        "origin_stage_m": round(float(te["X"][i, 0]), 4),
                        "actual_target_m": round(float(te["y"][i]), 4),
                        "pred_persistence_m": round(float(te["persistence"][i]), 4),
                        "pred_linear_ar_m": round(float(model_specs["linear_ar"]["test_pred"][i]), 4),
                        "pred_hgbr_m": round(float(model_specs["hist_gradient_boosting"]["test_pred"][i]), 4),
                    }
                )

        horizon_results[f"t_plus_{h}h"] = h_metrics

    # Write CSV evaluation table
    metrics_csv_path = experiment_dir / "nanded_stage_forecast_metrics.csv"
    with metrics_csv_path.open("w", encoding="utf-8", newline="") as f:
        fieldnames = list(csv_summary_rows[0].keys())
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(csv_summary_rows)

    # Write September 2025 episode sample table
    episode_csv_path = experiment_dir / "nanded_sep2025_episode_predictions.csv"
    if prediction_sample_rows:
        with episode_csv_path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(prediction_sample_rows[0].keys()))
            writer.writeheader()
            writer.writerows(prediction_sample_rows)

    summary_payload = {
        "experiment_id": "crisismind_3_1_phase2f_nanded_stage_forecast",
        "purpose": "Academic exploratory time-series river-stage forecasting baseline (NOT operational warning)",
        "station": "CWC Nanded (19.1500N, 77.3100E, RL_of_zeroGauge=340.5000 m)",
        "target_variable": "River Water Level Manual Hourly (m MSL)",
        "horizons_hours": list(horizons),
        "required_causal_lag_hours": list(REQUIRED_LAG_HOURS),
        "causal_features": list(CAUSAL_FEATURE_NAMES),
        "chronological_splits": SPLIT_BOUNDARIES,
        "leakage_and_exclusions": {
            "downstream_yelli_excluded": True,
            "excluded_statuses": sorted(EXCLUDED_CLEANING_STATUSES),
            "excluded_step_anomalies": True,
            "cross_partition_windows_blocked": True,
            "interpolation_used": False,
        },
        "source_dataset_metadata": load_meta,
        "results_by_horizon": horizon_results,
        "outputs": {
            "metrics_csv": {"path": str(metrics_csv_path), **compute_sha256_and_size(metrics_csv_path)},
            "sep2025_episode_csv": {"path": str(episode_csv_path), **compute_sha256_and_size(episode_csv_path)}
            if episode_csv_path.exists()
            else None,
        },
    }

    config_metrics_json_path = experiment_dir / "nanded_stage_forecast_experiment_results.json"
    config_metrics_json_path.write_text(json.dumps(summary_payload, indent=2), encoding="utf-8")
    summary_payload["outputs"]["results_json"] = {
        "path": str(config_metrics_json_path),
        **compute_sha256_and_size(config_metrics_json_path),
    }
    return summary_payload
