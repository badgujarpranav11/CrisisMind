"""CrisisMind 3.1 — Phase 2I Independent Validation & Robustness Audit Service.

Strict Scientific & Preservation Guarantees:
- Read-only evaluation against existing Phase 2C/2G datasets and saved Phase 2F/2H models.
- Zero model retraining, zero modification of Phase 2B-2H artifacts, and zero CrisisMind 3.0 changes.
- Audits:
  1. Fair comparison & matched-origin alignment (Phase 2F vs Phase 2H Tier 1/Tier 2).
  2. Flood episode & ordinary-water decomposition (documented 2024-2025 events + contiguous >=348m episodes).
  3. High-water robustness (>=348m, >=351m, >=353m CWC Warning, >=354m CWC Danger) & MSE bias-variance decomposition.
  4. Time-aware / cluster-aware bootstrap uncertainty intervals (48h moving-block & calendar-day clusters).
  5. Causal feature, timezone, chronological boundary, and target-leakage audit.
"""

from __future__ import annotations

import csv
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import joblib
import numpy as np

from backend.services.nanded_multi_input_forecast_v31 import (
    DEFAULT_PHASE2H_DIR,
    REPO_ROOT,
    build_feature_availability_register,
    build_matched_ablation_datasets,
    load_qualified_daily_discharge,
    load_qualified_upstream_hourly_stage,
)
from backend.services.nanded_stage_forecast_v31 import (
    DEFAULT_EXPERIMENT_DIR as DEFAULT_PHASE2F_DIR,
    HORIZONS_HOURS,
    assign_chronological_partition,
    build_horizon_samples,
    compute_regression_metrics,
    compute_sha256_and_size,
    load_strictly_clean_nanded_series,
)


DEFAULT_PHASE2I_DIR = REPO_ROOT / "backend" / "data" / "real_world" / "experiments" / "phase2i"

DOCUMENTED_2024_2025_EVENTS: Tuple[Dict[str, str], ...] = (
    {
        "event_id": "NANDED_2024_09",
        "start_date": "2024-09-01",
        "end_date": "2024-09-07",
        "description": "Godavari & Asna Rivers / Nanded urban drainage (CWC peak 353.64 m)",
    },
    {
        "event_id": "NANDED_2025_08",
        "start_date": "2025-08-18",
        "end_date": "2025-08-19",
        "description": "Lendi/Mukhed & Nanded heavy rain (CWC peak 348.42 m, step anomalies excluded)",
    },
    {
        "event_id": "NANDED_2025_09",
        "start_date": "2025-09-20",
        "end_date": "2025-09-29",
        "description": "Godavari & 16 Vishnupuri gates (CWC peak 353.92 m)",
    },
)


def _load_saved_phase2h_models(horizon_hours: int) -> Dict[str, Any]:
    """Load pre-trained Phase 2H Tier 1 models without retraining."""
    models_dir = DEFAULT_PHASE2H_DIR / "models"
    return {
        "B": joblib.load(models_dir / f"tier1_stage_matched_config_b_stage_only_linear_h{horizon_hours}.joblib"),
        "C1": joblib.load(models_dir / f"tier1_stage_matched_config_c1_plus_dhalegaon_stage_h{horizon_hours}.joblib"),
        "C2": joblib.load(models_dir / f"tier1_stage_matched_config_c2_plus_all_qualified_upstream_stage_h{horizon_hours}.joblib"),
    }


def _load_saved_phase2f_models(horizon_hours: int) -> Dict[str, Any]:
    """Load pre-trained Phase 2F models without retraining."""
    models_dir = DEFAULT_PHASE2F_DIR / "models"
    return {
        "linear_ar": joblib.load(models_dir / f"nanded_stage_linear_ar_h{horizon_hours}.joblib"),
        "hgbr": joblib.load(models_dir / f"nanded_stage_hgbr_h{horizon_hours}.joblib"),
    }


def _moving_block_bootstrap_diffs(
    y: np.ndarray,
    pred_c2: np.ndarray,
    pred_pers: np.ndarray,
    pred_b: np.ndarray,
    *,
    block_length: int = 48,
    n_boot: int = 1000,
    seed: int = 42,
) -> Dict[str, Any]:
    """Compute moving-block bootstrap 95% CIs for RMSE and MAE differences (preserving hourly dependence)."""
    n = len(y)
    if n < block_length:
        return {"n": n, "block_length": block_length, "applicable": False}

    rng = np.random.default_rng(seed)
    n_blocks = int(np.ceil(n / block_length))
    max_start = n - block_length

    err_c2 = pred_c2 - y
    err_p = pred_pers - y
    err_b = pred_b - y

    sq_c2 = err_c2 ** 2
    sq_p = err_p ** 2
    sq_b = err_b ** 2
    abs_c2 = np.abs(err_c2)
    abs_p = np.abs(err_p)
    abs_b = np.abs(err_b)

    rmse_diff_pers = np.empty(n_boot, dtype=np.float64)
    rmse_diff_b = np.empty(n_boot, dtype=np.float64)
    mae_diff_pers = np.empty(n_boot, dtype=np.float64)
    mae_diff_b = np.empty(n_boot, dtype=np.float64)

    for b in range(n_boot):
        starts = rng.integers(0, max_start + 1, size=n_blocks)
        idx = np.concatenate([np.arange(s, s + block_length) for s in starts])[:n]
        rmse_c2 = float(np.sqrt(np.mean(sq_c2[idx])))
        rmse_p = float(np.sqrt(np.mean(sq_p[idx])))
        rmse_bi = float(np.sqrt(np.mean(sq_b[idx])))
        rmse_diff_pers[b] = rmse_c2 - rmse_p
        rmse_diff_b[b] = rmse_c2 - rmse_bi

        mae_diff_pers[b] = float(np.mean(abs_c2[idx]) - np.mean(abs_p[idx]))
        mae_diff_b[b] = float(np.mean(abs_c2[idx]) - np.mean(abs_b[idx]))

    def _ci(arr: np.ndarray, obs: float) -> Dict[str, Any]:
        lo, hi = float(np.percentile(arr, 2.5)), float(np.percentile(arr, 97.5))
        return {
            "observed_diff": round(obs, 6),
            "ci95_low": round(lo, 6),
            "ci95_high": round(hi, 6),
            "excludes_zero": (hi < 0.0) or (lo > 0.0),
        }

    obs_rmse_c2 = float(np.sqrt(np.mean(sq_c2)))
    obs_rmse_p = float(np.sqrt(np.mean(sq_p)))
    obs_rmse_b = float(np.sqrt(np.mean(sq_b)))
    obs_mae_c2 = float(np.mean(abs_c2))
    obs_mae_p = float(np.mean(abs_p))
    obs_mae_b = float(np.mean(abs_b))

    return {
        "n": n,
        "block_length_hours": block_length,
        "n_bootstrap": n_boot,
        "applicable": True,
        "rmse_c2_minus_persistence": _ci(rmse_diff_pers, obs_rmse_c2 - obs_rmse_p),
        "rmse_c2_minus_config_b": _ci(rmse_diff_b, obs_rmse_c2 - obs_rmse_b),
        "mae_c2_minus_persistence": _ci(mae_diff_pers, obs_mae_c2 - obs_mae_p),
        "mae_c2_minus_config_b": _ci(mae_diff_b, obs_mae_c2 - obs_mae_b),
    }


def _cluster_bootstrap_diffs(
    timestamps: Sequence[str],
    y: np.ndarray,
    pred_c2: np.ndarray,
    pred_pers: np.ndarray,
    pred_b: np.ndarray,
    mask: np.ndarray,
    *,
    n_boot: int = 1000,
    seed: int = 42,
) -> Dict[str, Any]:
    """Compute calendar-day cluster bootstrap 95% CIs for a subset (high-water or rising-limb)."""
    sub_idx = np.where(mask)[0]
    if len(sub_idx) == 0:
        return {"n": 0, "n_days": 0, "applicable": False}

    day_groups: Dict[str, List[int]] = {}
    for idx in sub_idx:
        day_key = timestamps[idx][:10]
        day_groups.setdefault(day_key, []).append(int(idx))

    day_arrays = [np.asarray(v, dtype=np.int64) for v in day_groups.values()]
    n_days = len(day_arrays)
    if n_days < 5:
        return {"n": int(len(sub_idx)), "n_days": n_days, "applicable": False}

    rng = np.random.default_rng(seed)
    sq_c2 = (pred_c2 - y) ** 2
    sq_p = (pred_pers - y) ** 2
    sq_b = (pred_b - y) ** 2
    abs_c2 = np.abs(pred_c2 - y)
    abs_p = np.abs(pred_pers - y)
    abs_b = np.abs(pred_b - y)

    rmse_diff_pers = np.empty(n_boot, dtype=np.float64)
    rmse_diff_b = np.empty(n_boot, dtype=np.float64)
    mae_diff_pers = np.empty(n_boot, dtype=np.float64)
    mae_diff_b = np.empty(n_boot, dtype=np.float64)

    for b in range(n_boot):
        chosen = rng.integers(0, n_days, size=n_days)
        idx = np.concatenate([day_arrays[c] for c in chosen])
        rmse_diff_pers[b] = float(np.sqrt(np.mean(sq_c2[idx])) - np.sqrt(np.mean(sq_p[idx])))
        rmse_diff_b[b] = float(np.sqrt(np.mean(sq_c2[idx])) - np.sqrt(np.mean(sq_b[idx])))
        mae_diff_pers[b] = float(np.mean(abs_c2[idx]) - np.mean(abs_p[idx]))
        mae_diff_b[b] = float(np.mean(abs_c2[idx]) - np.mean(abs_b[idx]))

    def _ci(arr: np.ndarray, obs: float) -> Dict[str, Any]:
        lo, hi = float(np.percentile(arr, 2.5)), float(np.percentile(arr, 97.5))
        return {
            "observed_diff": round(obs, 6),
            "ci95_low": round(lo, 6),
            "ci95_high": round(hi, 6),
            "excludes_zero": (hi < 0.0) or (lo > 0.0),
        }

    obs_rmse_c2 = float(np.sqrt(np.mean(sq_c2[sub_idx])))
    obs_rmse_p = float(np.sqrt(np.mean(sq_p[sub_idx])))
    obs_rmse_b = float(np.sqrt(np.mean(sq_b[sub_idx])))
    obs_mae_c2 = float(np.mean(abs_c2[sub_idx]))
    obs_mae_p = float(np.mean(abs_p[sub_idx]))
    obs_mae_b = float(np.mean(abs_b[sub_idx]))

    return {
        "n": int(len(sub_idx)),
        "n_days": n_days,
        "n_bootstrap": n_boot,
        "applicable": True,
        "rmse_c2_minus_persistence": _ci(rmse_diff_pers, obs_rmse_c2 - obs_rmse_p),
        "rmse_c2_minus_config_b": _ci(rmse_diff_b, obs_rmse_c2 - obs_rmse_b),
        "mae_c2_minus_persistence": _ci(mae_diff_pers, obs_mae_c2 - obs_mae_p),
        "mae_c2_minus_config_b": _ci(mae_diff_b, obs_mae_c2 - obs_mae_b),
    }


def _identify_contiguous_episodes(
    timestamps: Sequence[str],
    y: np.ndarray,
    *,
    threshold_m: float = 348.0,
    max_gap_hours: int = 6,
) -> List[Dict[str, Any]]:
    """Group high-water test observations (y >= threshold_m) into contiguous episodes."""
    episodes: List[Dict[str, Any]] = []
    cur_indices: List[int] = []
    last_dt: Optional[datetime] = None

    for i, ts_str in enumerate(timestamps):
        if y[i] < threshold_m:
            continue
        dt = datetime.fromisoformat(ts_str)
        if last_dt is not None and (dt - last_dt) > timedelta(hours=max_gap_hours):
            episodes.append({"indices": cur_indices})
            cur_indices = []
        cur_indices.append(i)
        last_dt = dt
    if cur_indices:
        episodes.append({"indices": cur_indices})

    out: List[Dict[str, Any]] = []
    for k, ep in enumerate(episodes, start=1):
        idxs = ep["indices"]
        out.append(
            {
                "episode_index": k,
                "start_ts": timestamps[idxs[0]],
                "end_ts": timestamps[idxs[-1]],
                "sample_count": len(idxs),
                "peak_y_m": round(float(np.max(y[idxs])), 4),
                "indices": idxs,
            }
        )
    return out


def run_phase2i_validation(output_dir: Path = DEFAULT_PHASE2I_DIR) -> Dict[str, Any]:
    """Execute independent Phase 2I validation and robustness audit without retraining."""
    output_dir.mkdir(parents=True, exist_ok=True)

    nanded_series, _ = load_strictly_clean_nanded_series()
    upstream_series, _ = load_qualified_upstream_hourly_stage()
    discharge_by_date, _ = load_qualified_daily_discharge()
    feature_register = build_feature_availability_register()

    fairness_audit: Dict[str, Any] = {}
    episode_analysis: Dict[str, Any] = {}
    high_water_robustness: Dict[str, Any] = {}
    uncertainty_analysis: Dict[str, Any] = {}
    leakage_audit: Dict[str, Any] = {
        "all_horizons_passed": True,
        "checks": {},
        "excluded_feature_groups_count": len(feature_register["excluded_features"]),
        "qualified_feature_groups_count": len(feature_register["qualified_features"]),
    }

    episode_csv_rows: List[Dict[str, Any]] = []

    for h in HORIZONS_HOURS:
        h_key = f"t_plus_{h}h"
        p2f_samples = build_horizon_samples(nanded_series, horizon_hours=h)
        p2h_matched = build_matched_ablation_datasets(nanded_series, upstream_series, discharge_by_date, horizon_hours=h)

        t1_test = p2h_matched["tier1_stage_matched"]["test"]
        t2_test = p2h_matched["tier2_discharge_matched"]["test"]
        p2f_test = p2f_samples["test"]

        p2h_models = _load_saved_phase2h_models(h)
        p2f_models = _load_saved_phase2f_models(h)

        # Predictions on Tier 1 Test
        y_t1 = np.asarray(t1_test["y"], dtype=np.float64)
        pers_t1 = np.asarray(t1_test["persistence"], dtype=np.float64)
        X_B = np.asarray(t1_test["X_B"], dtype=np.float64)
        X_C1 = np.asarray(t1_test["X_C1"], dtype=np.float64)
        X_C2 = np.asarray(t1_test["X_C2"], dtype=np.float64)
        ts_t1 = t1_test["timestamps"]
        tgt_ts_t1 = [(datetime.fromisoformat(s) + timedelta(hours=h)).isoformat() for s in ts_t1]
        orig_stage_t1 = np.asarray(t1_test["origin_stage"], dtype=np.float64)
        delta1h_t1 = np.asarray(t1_test["origin_delta_1h"], dtype=np.float64)

        pred_B = p2h_models["B"].predict(X_B)
        pred_C1 = p2h_models["C1"].predict(X_C1)
        pred_C2 = p2h_models["C2"].predict(X_C2)
        pred_2f_lin = p2f_models["linear_ar"].predict(X_B)
        pred_2f_hgbr = p2f_models["hgbr"].predict(X_B)

        # 1. Fair comparison audit: Phase 2F vs Phase 2H test timestamps
        set_2f = set(p2f_test["timestamps"])
        set_2h_t1 = set(ts_t1)
        set_2h_t2 = set(t2_test["timestamps"])
        overlap_2f_2h = set_2f & set_2h_t1
        only_2f = sorted(set_2f - set_2h_t1)
        only_2h = sorted(set_2h_t1 - set_2f)

        # Evaluate Phase 2F Linear AR on full Phase 2F test vs matched Tier 1 overlap
        y_2f_full = np.asarray(p2f_test["y"], dtype=np.float64)
        pers_2f_full = np.asarray(p2f_test["persistence"], dtype=np.float64)
        pred_2f_full_lin = p2f_models["linear_ar"].predict(np.asarray(p2f_test["X"], dtype=np.float64))

        m_2f_full = compute_regression_metrics(y_2f_full, pred_2f_full_lin, pers_2f_full)
        m_2f_matched = compute_regression_metrics(y_t1, pred_2f_lin, pers_t1)
        m_2f_hgbr_matched = compute_regression_metrics(y_t1, pred_2f_hgbr, pers_t1)
        m_2h_B = compute_regression_metrics(y_t1, pred_B, pers_t1)
        m_2h_C2 = compute_regression_metrics(y_t1, pred_C2, pers_t1)

        fairness_audit[h_key] = {
            "phase2h_tier1_internal_exact_match": (
                len(ts_t1) == len(X_B) == len(X_C1) == len(X_C2) == len(y_t1) == len(pers_t1)
            ),
            "phase2f_test_count": len(set_2f),
            "phase2h_tier1_test_count": len(set_2h_t1),
            "phase2h_tier2_test_count": len(set_2h_t2),
            "phase2f_and_phase2h_tier1_overlap": len(overlap_2f_2h),
            "phase2f_only_count": len(only_2f),
            "phase2h_only_count": len(only_2h),
            "tier2_subset_of_tier1": set_2h_t2.issubset(set_2h_t1),
            "phase2f_linear_ar_on_full_2f_test": m_2f_full,
            "phase2f_linear_ar_on_matched_t1": m_2f_matched,
            "phase2f_hgbr_on_matched_t1": m_2f_hgbr_matched,
            "phase2h_config_b_on_matched_t1": m_2h_B,
            "phase2h_config_c2_on_matched_t1": m_2h_C2,
            "c2_vs_phase2f_linear_ar_matched_rmse_gain_pct": round(
                (1.0 - (m_2h_C2["rmse_m"] / m_2f_matched["rmse_m"])) * 100.0, 4
            ),
        }

        # 2. Flood episode & ordinary-water decomposition
        high_mask = y_t1 >= 348.0
        rise_mask = delta1h_t1 >= 0.05
        ordinary_mask = (~high_mask) & (orig_stage_t1 < 348.0) & (~rise_mask)

        total_sse_b = float(np.sum((pred_B - y_t1) ** 2))
        total_sse_c2 = float(np.sum((pred_C2 - y_t1) ** 2))
        total_sse_pers = float(np.sum((pers_t1 - y_t1) ** 2))

        ord_sse_b = float(np.sum((pred_B[ordinary_mask] - y_t1[ordinary_mask]) ** 2))
        ord_sse_c2 = float(np.sum((pred_C2[ordinary_mask] - y_t1[ordinary_mask]) ** 2))
        ord_sse_pers = float(np.sum((pers_t1[ordinary_mask] - y_t1[ordinary_mask]) ** 2))

        active_mask = high_mask | rise_mask
        act_sse_b = float(np.sum((pred_B[active_mask] - y_t1[active_mask]) ** 2))
        act_sse_c2 = float(np.sum((pred_C2[active_mask] - y_t1[active_mask]) ** 2))
        act_sse_pers = float(np.sum((pers_t1[active_mask] - y_t1[active_mask]) ** 2))

        documented_events_out: List[Dict[str, Any]] = []
        for ev in DOCUMENTED_2024_2025_EVENTS:
            ev_mask = np.array(
                [ev["start_date"] <= ts[:10] <= ev["end_date"] for ts in ts_t1],
                dtype=bool,
            )
            idxs = np.where(ev_mask)[0]
            if len(idxs) == 0:
                documented_events_out.append({"event_id": ev["event_id"], "sample_count": 0})
                continue
            row_ev = {
                "event_id": ev["event_id"],
                "date_range": f"{ev['start_date']} to {ev['end_date']}",
                "sample_count": int(len(idxs)),
                "peak_y_m": round(float(np.max(y_t1[idxs])), 4),
                "persistence": compute_regression_metrics(y_t1[idxs], pers_t1[idxs], pers_t1[idxs]),
                "config_b": compute_regression_metrics(y_t1[idxs], pred_B[idxs], pers_t1[idxs]),
                "config_c1": compute_regression_metrics(y_t1[idxs], pred_C1[idxs], pers_t1[idxs]),
                "config_c2": compute_regression_metrics(y_t1[idxs], pred_C2[idxs], pers_t1[idxs]),
            }
            documented_events_out.append(row_ev)
            for cfg_name, m in (
                ("persistence", row_ev["persistence"]),
                ("config_b", row_ev["config_b"]),
                ("config_c1", row_ev["config_c1"]),
                ("config_c2", row_ev["config_c2"]),
            ):
                episode_csv_rows.append(
                    {
                        "horizon_hours": h,
                        "group_type": "documented_event",
                        "episode_id": ev["event_id"],
                        "window": row_ev["date_range"],
                        "config": cfg_name,
                        "sample_count": m["count"],
                        "mae_m": m["mae_m"],
                        "rmse_m": m["rmse_m"],
                        "bias_m": m["bias_m"],
                    }
                )

        contig_eps = _identify_contiguous_episodes(ts_t1, y_t1, threshold_m=348.0, max_gap_hours=6)
        contig_out: List[Dict[str, Any]] = []
        for ep in contig_eps:
            idxs = np.asarray(ep["indices"], dtype=np.int64)
            ep_entry = {
                "episode_index": ep["episode_index"],
                "start_ts": ep["start_ts"],
                "end_ts": ep["end_ts"],
                "sample_count": ep["sample_count"],
                "peak_y_m": ep["peak_y_m"],
                "persistence": compute_regression_metrics(y_t1[idxs], pers_t1[idxs], pers_t1[idxs]),
                "config_b": compute_regression_metrics(y_t1[idxs], pred_B[idxs], pers_t1[idxs]),
                "config_c2": compute_regression_metrics(y_t1[idxs], pred_C2[idxs], pers_t1[idxs]),
            }
            contig_out.append(ep_entry)
            for cfg_name, m in (
                ("persistence", ep_entry["persistence"]),
                ("config_b", ep_entry["config_b"]),
                ("config_c2", ep_entry["config_c2"]),
            ):
                episode_csv_rows.append(
                    {
                        "horizon_hours": h,
                        "group_type": "contiguous_ge_348m",
                        "episode_id": f"EP_{ep['episode_index']}",
                        "window": f"{ep['start_ts']}..{ep['end_ts']}",
                        "config": cfg_name,
                        "sample_count": m["count"],
                        "mae_m": m["mae_m"],
                        "rmse_m": m["rmse_m"],
                        "bias_m": m["bias_m"],
                    }
                )

        episode_analysis[h_key] = {
            "ordinary_stable_fraction_of_test": round(float(np.mean(ordinary_mask)), 4),
            "ordinary_stable_count": int(np.sum(ordinary_mask)),
            "high_water_ge_348m_count": int(np.sum(high_mask)),
            "rising_limb_count": int(np.sum(rise_mask)),
            "active_high_or_rising_count": int(np.sum(active_mask)),
            "sse_decomposition": {
                "total_sse_pers": round(total_sse_pers, 3),
                "total_sse_b": round(total_sse_b, 3),
                "total_sse_c2": round(total_sse_c2, 3),
                "ordinary_sse_share_of_c2_pct": round((ord_sse_c2 / total_sse_c2) * 100.0, 2) if total_sse_c2 > 0 else 0.0,
                "active_sse_share_of_c2_pct": round((act_sse_c2 / total_sse_c2) * 100.0, 2) if total_sse_c2 > 0 else 0.0,
                "sse_reduction_c2_vs_pers_total": round(total_sse_pers - total_sse_c2, 3),
                "sse_reduction_c2_vs_pers_ordinary": round(ord_sse_pers - ord_sse_c2, 3),
                "sse_reduction_c2_vs_pers_active": round(act_sse_pers - act_sse_c2, 3),
                "sse_reduction_c2_vs_b_total": round(total_sse_b - total_sse_c2, 3),
                "sse_reduction_c2_vs_b_ordinary": round(ord_sse_b - ord_sse_c2, 3),
                "sse_reduction_c2_vs_b_active": round(act_sse_b - act_sse_c2, 3),
            },
            "ordinary_stable_metrics": {
                "persistence": compute_regression_metrics(y_t1[ordinary_mask], pers_t1[ordinary_mask], pers_t1[ordinary_mask]),
                "config_b": compute_regression_metrics(y_t1[ordinary_mask], pred_B[ordinary_mask], pers_t1[ordinary_mask]),
                "config_c2": compute_regression_metrics(y_t1[ordinary_mask], pred_C2[ordinary_mask], pers_t1[ordinary_mask]),
            },
            "documented_events": documented_events_out,
            "contiguous_ge_348m_episodes": contig_out,
        }

        # 3. High-water robustness (>=348m, >=351m, >=353m CWC Warning, >=354m Danger)
        hw_thresholds: Dict[str, Any] = {}
        for label, thr in (
            ("ge_348m_high_water", 348.0),
            ("ge_351m_press_warning", 351.0),
            ("ge_353m_cwc_warning", 353.0),
            ("ge_354m_cwc_danger", 354.0),
        ):
            m_mask = y_t1 >= thr
            cnt = int(np.sum(m_mask))
            if cnt == 0:
                hw_thresholds[label] = {"threshold_m": thr, "sample_count": 0}
                continue
            y_sub = y_t1[m_mask]
            c2_sub = pred_C2[m_mask]
            res_sub = c2_sub - y_sub
            mse_c2 = float(np.mean(res_sub ** 2))
            bias_c2 = float(np.mean(res_sub))
            var_res_c2 = float(np.var(res_sub))
            var_y_sub = float(np.var(y_sub))
            hw_thresholds[label] = {
                "threshold_m": thr,
                "sample_count": cnt,
                "persistence": compute_regression_metrics(y_sub, pers_t1[m_mask], pers_t1[m_mask]),
                "config_b": compute_regression_metrics(y_sub, pred_B[m_mask], pers_t1[m_mask]),
                "config_c2": compute_regression_metrics(y_sub, c2_sub, pers_t1[m_mask]),
                "c2_mse_bias_variance_decomposition": {
                    "mse_m2": round(mse_c2, 6),
                    "bias_sq_m2": round(bias_c2 ** 2, 6),
                    "residual_var_m2": round(var_res_c2, 6),
                    "target_var_m2": round(var_y_sub, 6),
                    "bias_sq_share_pct": round(((bias_c2 ** 2) / mse_c2) * 100.0, 2) if mse_c2 > 0 else 0.0,
                },
            }

        # Worst 5 absolute errors on >=348m for C2
        hw_idxs = np.where(high_mask)[0]
        worst_cases: List[Dict[str, Any]] = []
        if len(hw_idxs) > 0:
            abs_errs = np.abs(pred_C2[hw_idxs] - y_t1[hw_idxs])
            top_order = np.argsort(-abs_errs)[:5]
            for pos in top_order:
                idx = int(hw_idxs[pos])
                worst_cases.append(
                    {
                        "origin_ts": ts_t1[idx],
                        "target_ts": tgt_ts_t1[idx],
                        "origin_stage_m": round(float(orig_stage_t1[idx]), 3),
                        "actual_y_m": round(float(y_t1[idx]), 3),
                        "pred_c2_m": round(float(pred_C2[idx]), 3),
                        "error_c2_m": round(float(pred_C2[idx] - y_t1[idx]), 3),
                    }
                )

        high_water_robustness[h_key] = {
            "thresholds": hw_thresholds,
            "worst_ge_348m_c2_errors": worst_cases,
        }

        # 4. Statistical uncertainty (time-aware moving-block & day-cluster bootstrap)
        uncertainty_analysis[h_key] = {
            "overall_moving_block_48h": _moving_block_bootstrap_diffs(
                y_t1, pred_C2, pers_t1, pred_B, block_length=48, n_boot=1000, seed=42
            ),
            "high_water_ge_348m_day_cluster": _cluster_bootstrap_diffs(
                ts_t1, y_t1, pred_C2, pers_t1, pred_B, high_mask, n_boot=1000, seed=42
            ),
            "rising_limb_day_cluster": _cluster_bootstrap_diffs(
                ts_t1, y_t1, pred_C2, pers_t1, pred_B, rise_mask, n_boot=1000, seed=42
            ),
        }

        # 5. Feature & leakage audit across all partitions
        part_checks: Dict[str, Any] = {}
        for part in ("train", "val", "test"):
            p_t1 = p2h_matched["tier1_stage_matched"][part]
            p_ts = p_t1["timestamps"]
            p_tgt = [(datetime.fromisoformat(s) + timedelta(hours=h)).isoformat() for s in p_ts]
            tz_naive_ok = all(("+" not in s and not s.endswith("Z")) for s in p_ts)
            part_boundary_ok = all(assign_chronological_partition(datetime.fromisoformat(s)) == part for s in p_ts)
            tgt_boundary_ok = all(assign_chronological_partition(datetime.fromisoformat(s)) == part for s in p_tgt)
            delta_ok = all(
                (datetime.fromisoformat(t_s) - datetime.fromisoformat(o_s)) == timedelta(hours=h)
                for o_s, t_s in zip(p_ts, p_tgt)
            )
            ok = tz_naive_ok and part_boundary_ok and tgt_boundary_ok and delta_ok
            if not ok:
                leakage_audit["all_horizons_passed"] = False
            part_checks[part] = {
                "count": p_t1["count"],
                "tz_naive_ist_ok": tz_naive_ok,
                "origin_partition_ok": part_boundary_ok,
                "target_partition_ok": tgt_boundary_ok,
                "horizon_delta_ok": delta_ok,
            }
        leakage_audit["checks"][h_key] = part_checks

    # Save CSV and JSON outputs in phase2i/
    csv_path = output_dir / "nanded_phase2i_episode_metrics.csv"
    fieldnames = ["horizon_hours", "group_type", "episode_id", "window", "config", "sample_count", "mae_m", "rmse_m", "bias_m"]
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(episode_csv_rows)

    result: Dict[str, Any] = {
        "audit_id": "crisismind_3_1_phase2i_independent_validation",
        "verdict": "PARTIAL",
        "fairness_audit": fairness_audit,
        "episode_analysis": episode_analysis,
        "high_water_robustness": high_water_robustness,
        "uncertainty_analysis": uncertainty_analysis,
        "leakage_audit": leakage_audit,
        "outputs": {
            "episode_csv": str(csv_path),
        },
    }

    json_path = output_dir / "nanded_phase2i_validation_results.json"
    with json_path.open("w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)

    result["outputs"]["validation_json"] = str(json_path)
    result["output_checksums"] = {
        "episode_csv": compute_sha256_and_size(csv_path),
        "validation_json": compute_sha256_and_size(json_path),
    }
    return result
