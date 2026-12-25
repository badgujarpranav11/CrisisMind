"""CrisisMind 3.1 — Phase 2K NASA POWER Rainfall Ablation Service.

Strict Scientific & Preservation Guarantees:
- Offline research-only ablation completely isolated from CrisisMind 3.0 production APIs.
- Never modifies or retrains Phase 2F or Phase 2H models; loads pre-trained Phase 2H C2
  models directly for baseline B evaluation on identical matched test timestamps.
- Uses ONLY verified NASA POWER PRECTOTCORR (2014-2025, 0 missing days, explicit 0.0 mm
  dry-day records preserved) with strict causal LST-to-IST alignment:
  completed daily rainfall for date D is only visible at origin_ts when D <= origin_date - 1
  (or D <= origin_date - 2 when origin_ts.hour == 0 to guard the ~24-min LST-vs-IST offset),
  and all antecedent rainfall dates stay strictly inside the same chronological partition.
"""

from __future__ import annotations

import csv
import json
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import joblib
import numpy as np
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from backend.services.nanded_multi_input_forecast_v31 import (
    DEFAULT_PHASE2H_DIR,
    REPO_ROOT,
    build_matched_ablation_datasets,
    load_qualified_daily_discharge,
    load_qualified_upstream_hourly_stage,
)
from backend.services.nanded_phase2i_validation_v31 import (
    DOCUMENTED_2024_2025_EVENTS,
    _cluster_bootstrap_diffs,
    _moving_block_bootstrap_diffs,
)
from backend.services.nanded_stage_forecast_v31 import (
    HORIZONS_HOURS,
    assign_chronological_partition,
    compute_regression_metrics,
    compute_sha256_and_size,
    load_strictly_clean_nanded_series,
)


DEFAULT_PHASE2J_DIR = REPO_ROOT / "backend" / "data" / "real_world" / "phase2j"
DEFAULT_PHASE2K_DIR = REPO_ROOT / "backend" / "data" / "real_world" / "experiments" / "phase2k"
NASA_POWER_CSV = DEFAULT_PHASE2J_DIR / "processed" / "nasa_power_godavari_daily_precip_2014_2025.csv"
NASA_POWER_MANIFEST = DEFAULT_PHASE2J_DIR / "manifests" / "nasa_power_manifest.json"

STATION_ORDER: Tuple[str, ...] = ("Nanded", "Dhalegaon", "Gangakhed_WL", "Zari")


def load_nasa_power_rainfall_by_station(
    csv_path: Path = NASA_POWER_CSV,
) -> Tuple[Dict[str, Dict[date, float]], Dict[str, Any]]:
    """Load validated NASA POWER daily precipitation (mm/day) keyed by station_id and date."""
    if not csv_path.exists():
        raise FileNotFoundError(f"Missing Phase 2J NASA POWER CSV: {csv_path}")

    by_station: Dict[str, Dict[date, float]] = {st: {} for st in STATION_ORDER}
    row_count = 0
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            row_count += 1
            st = row["station_id"].strip()
            if st not in by_station:
                continue
            d = date.fromisoformat(row["date_utc"].strip())
            val = float(row["precip_mm_day"])
            if val < 0.0:
                raise ValueError(f"Invalid negative/missing precip value {val} at {st} {d}")
            by_station[st][d] = val

    return by_station, {
        "source_csv": str(csv_path),
        **compute_sha256_and_size(csv_path),
        "total_rows": row_count,
        "station_day_counts": {st: len(m) for st, m in by_station.items()},
    }


def get_causal_nasa_power_features(
    rain_by_station: Dict[str, Dict[date, float]],
    origin_ts: datetime,
) -> Optional[List[float]]:
    """Return strictly causal NASA POWER rainfall features at origin_ts, or None if boundary-crossed.

    NASA POWER AG daily data uses Local Solar Time (LST, ~UTC+05:05 to +05:09 in Nanded/Parbhani).
    A daily total for date D ends at 23:59 LST (~00:24 IST on D+1). To guarantee zero future
    leakage across the LST/IST boundary:
    - If origin_ts.hour >= 1: latest completed day is origin_ts.date() - 1 day.
    - If origin_ts.hour == 0: latest completed day is origin_ts.date() - 2 days.
    All 7 antecedent days [latest_d - 6, ..., latest_d] must exist and belong to the same
    chronological partition (train/val/test) as origin_ts.
    """
    part = assign_chronological_partition(origin_ts)
    lag_days = 1 if origin_ts.hour >= 1 else 2
    latest_d = origin_ts.date() - timedelta(days=lag_days)

    req_dates = [latest_d - timedelta(days=k) for k in range(7)]
    for d in req_dates:
        if d.year < 2014 or d.year > 2025:
            return None
        if assign_chronological_partition(datetime(d.year, d.month, d.day, 12, 0)) != part:
            return None

    feats: List[float] = []
    for st in STATION_ORDER:
        st_map = rain_by_station[st]
        vals = [st_map.get(d) for d in req_dates]
        if any(v is None for v in vals):
            return None
        f_vals = [float(v) for v in vals if v is not None]
        feats.extend(
            [
                f_vals[0],            # latest completed day (D_latest)
                f_vals[1],            # previous completed day (D_latest - 1)
                sum(f_vals[:3]),      # 3-day antecedent sum
                sum(f_vals[:7]),      # 7-day antecedent sum
            ]
        )
    return feats


def run_phase2k_rainfall_ablation(output_dir: Path = DEFAULT_PHASE2K_DIR) -> Dict[str, Any]:
    """Run controlled Phase 2K ablation: Persistence vs pre-trained Phase 2H C2 vs C2 + NASA POWER."""
    output_dir.mkdir(parents=True, exist_ok=True)
    models_dir = output_dir / "models"
    models_dir.mkdir(parents=True, exist_ok=True)

    nanded_series, _ = load_strictly_clean_nanded_series()
    upstream_series, _ = load_qualified_upstream_hourly_stage()
    discharge_by_date, _ = load_qualified_daily_discharge()
    rain_by_station, rain_meta = load_nasa_power_rainfall_by_station()

    results_by_horizon: Dict[str, Any] = {}
    csv_rows: List[Dict[str, Any]] = []

    for h in HORIZONS_HOURS:
        h_key = f"t_plus_{h}h"
        matched = build_matched_ablation_datasets(nanded_series, upstream_series, discharge_by_date, horizon_hours=h)
        t1 = matched["tier1_stage_matched"]

        # Load pre-trained Phase 2H C2 model without retraining
        c2_model_path = (
            DEFAULT_PHASE2H_DIR
            / "models"
            / f"tier1_stage_matched_config_c2_plus_all_qualified_upstream_stage_h{h}.joblib"
        )
        c2_model = joblib.load(c2_model_path)

        # Build identical matched splits where causal NASA POWER features are available
        aligned: Dict[str, Dict[str, Any]] = {}
        for part in ("train", "val", "test"):
            p_data = t1[part]
            keep_idx: List[int] = []
            rain_feats: List[List[float]] = []
            for idx, ts_str in enumerate(p_data["timestamps"]):
                rf = get_causal_nasa_power_features(rain_by_station, datetime.fromisoformat(ts_str))
                if rf is not None:
                    keep_idx.append(idx)
                    rain_feats.append(rf)

            idx_arr = np.asarray(keep_idx, dtype=np.int64)
            X_c2 = p_data["X_C2"][idx_arr]
            X_rain = np.asarray(rain_feats, dtype=np.float64)
            aligned[part] = {
                "timestamps": [p_data["timestamps"][i] for i in keep_idx],
                "y": p_data["y"][idx_arr],
                "persistence": p_data["persistence"][idx_arr],
                "origin_stage": p_data["origin_stage"][idx_arr],
                "origin_delta_1h": p_data["origin_delta_1h"][idx_arr],
                "X_C2": X_c2,
                "X_C2_Rain": np.hstack([X_c2, X_rain]),
                "count": int(len(keep_idx)),
            }

        # Train C2 + NASA POWER Ridge(alpha=10.0) strictly on Train (matching Phase 2H protocol)
        c2_rain_model = Pipeline([("scaler", StandardScaler()), ("regressor", Ridge(alpha=10.0))])
        c2_rain_model.fit(aligned["train"]["X_C2_Rain"], aligned["train"]["y"])
        joblib.dump(c2_rain_model, models_dir / f"phase2k_c2_plus_nasa_rain_h{h}.joblib")

        te = aligned["test"]
        y_te = te["y"]
        pers_te = te["persistence"]
        pred_c2_te = c2_model.predict(te["X_C2"])
        pred_c2r_te = c2_rain_model.predict(te["X_C2_Rain"])

        high_mask = y_te >= 348.0
        warn_mask = y_te >= 353.0
        rise_mask = te["origin_delta_1h"] >= 0.05

        subsets = [
            ("test_all", np.ones(len(y_te), dtype=bool)),
            ("test_high_water_ge_348m", high_mask),
            ("test_cwc_warning_ge_353m", warn_mask),
            ("test_rising_limb_delta1h_ge_0_05m", rise_mask),
        ]

        configs = [
            ("A_persistence", pers_te),
            ("B_phase2h_c2", pred_c2_te),
            ("C_c2_plus_nasa_rain", pred_c2r_te),
        ]

        subset_metrics: Dict[str, Any] = {}
        for sub_name, mask in subsets:
            sub_y = y_te[mask]
            sub_p = pers_te[mask]
            sub_c2 = pred_c2_te[mask]
            sub_block: Dict[str, Any] = {"sample_count": int(np.sum(mask)), "configs": {}}
            for cfg_name, pred_arr in configs:
                m = compute_regression_metrics(sub_y, pred_arr[mask], sub_p)
                if len(sub_y) > 0:
                    c2_m = compute_regression_metrics(sub_y, sub_c2, sub_p)
                    m["rmse_vs_c2_pct"] = round((1.0 - (m["rmse_m"] / c2_m["rmse_m"])) * 100.0, 4)
                    m["mae_vs_c2_pct"] = round((1.0 - (m["mae_m"] / c2_m["mae_m"])) * 100.0, 4)
                sub_block["configs"][cfg_name] = m
                csv_rows.append(
                    {
                        "horizon_hours": h,
                        "subset": sub_name,
                        "config": cfg_name,
                        "sample_count": m["count"],
                        "mae_m": m["mae_m"],
                        "rmse_m": m["rmse_m"],
                        "bias_m": m["bias_m"],
                        "nse": m["nse"],
                        "rmse_vs_persistence_pct": m.get("rmse_improvement_vs_persistence_pct"),
                        "rmse_vs_c2_pct": m.get("rmse_vs_c2_pct"),
                    }
                )
            subset_metrics[sub_name] = sub_block

        # Documented 2024-2025 episode breakdown
        ep_metrics: List[Dict[str, Any]] = []
        for ev in DOCUMENTED_2024_2025_EVENTS:
            ev_mask = np.array([ev["start_date"] <= ts[:10] <= ev["end_date"] for ts in te["timestamps"]], dtype=bool)
            if int(np.sum(ev_mask)) == 0:
                continue
            ep_metrics.append(
                {
                    "event_id": ev["event_id"],
                    "sample_count": int(np.sum(ev_mask)),
                    "A_persistence": compute_regression_metrics(y_te[ev_mask], pers_te[ev_mask], pers_te[ev_mask]),
                    "B_phase2h_c2": compute_regression_metrics(y_te[ev_mask], pred_c2_te[ev_mask], pers_te[ev_mask]),
                    "C_c2_plus_nasa_rain": compute_regression_metrics(y_te[ev_mask], pred_c2r_te[ev_mask], pers_te[ev_mask]),
                }
            )

        # Dependence-aware bootstrap: compare C (C2+Rain) vs B (C2) and vs A (Persistence)
        uncertainty = {
            "overall_moving_block_48h": _moving_block_bootstrap_diffs(
                y_te, pred_c2r_te, pers_te, pred_c2_te, block_length=48, n_boot=1000, seed=42
            ),
            "high_water_ge_348m_day_cluster": _cluster_bootstrap_diffs(
                te["timestamps"], y_te, pred_c2r_te, pers_te, pred_c2_te, high_mask, n_boot=1000, seed=42
            ),
            "rising_limb_day_cluster": _cluster_bootstrap_diffs(
                te["timestamps"], y_te, pred_c2r_te, pers_te, pred_c2_te, rise_mask, n_boot=1000, seed=42
            ),
        }

        results_by_horizon[h_key] = {
            "sample_counts": {p: aligned[p]["count"] for p in ("train", "val", "test")},
            "tier1_unfiltered_test_count": t1["test"]["count"],
            "subsets": subset_metrics,
            "documented_events": ep_metrics,
            "uncertainty": uncertainty,
        }

    csv_path = output_dir / "nanded_phase2k_ablation_metrics.csv"
    fieldnames = [
        "horizon_hours",
        "subset",
        "config",
        "sample_count",
        "mae_m",
        "rmse_m",
        "bias_m",
        "nse",
        "rmse_vs_persistence_pct",
        "rmse_vs_c2_pct",
    ]
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(csv_rows)

    out_doc = {
        "experiment_id": "crisismind_3_1_phase2k_nasa_power_rainfall_ablation",
        "nasa_power_metadata": rain_meta,
        "causal_alignment_rule": (
            "LST daily total for date D only visible when D <= origin_date - 1 (hour >= 1) "
            "or D <= origin_date - 2 (hour == 0), with all 7 antecedent days in same partition."
        ),
        "results_by_horizon": results_by_horizon,
        "outputs": {"metrics_csv": str(csv_path)},
    }
    json_path = output_dir / "nanded_phase2k_rainfall_ablation_results.json"
    with json_path.open("w", encoding="utf-8") as f:
        json.dump(out_doc, f, indent=2)

    out_doc["output_checksums"] = {
        "metrics_csv": compute_sha256_and_size(csv_path),
        "results_json": compute_sha256_and_size(json_path),
    }
    return out_doc
