"""CrisisMind 3.1 — Phase 2H Multi-Input River-Stage Forecasting & Ablation Service.

Strict Scientific & Preservation Rules:
- Offline research-only ablation workflow isolated from CrisisMind 3.0 production APIs.
- Reads ONLY Phase 2C cleaned Nanded CSV and Phase 2G verified extracts without modification.
- Enforces strict data-quality qualification before modeling (excludes Purna stage due to 3,688
  below-zero-gauge anomalies, excludes G.R.BRIDGE due to 2014-2015 missingness & decimal spikes,
  excludes Jaikwadi Dam due to zero-gauge=0 & 46390 m corruptions, excludes CWC rainfall due to
  sparse rainy-day logging with zero 0.0 mm records and non-08:30 cumulative entries, and excludes
  the 2,576,385 m3/s Nanded daily discharge outlier).
- Strictly excludes Yelli and all downstream/other-basin gauges.
- Evaluates fair matched-origin ablations across Train (2014-2022), Val (2023), Test (2024-2025)
  at t+1h, t+6h, t+12h, and t+24h, including high-water and rising-limb metrics.
"""

from __future__ import annotations

import csv
import json
import math
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import joblib
import numpy as np
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, root_mean_squared_error
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from backend.services.nanded_stage_forecast_v31 import (
    CAUSAL_FEATURE_NAMES,
    DEFAULT_CLEANED_CSV,
    HORIZONS_HOURS,
    REQUIRED_LAG_HOURS,
    SPLIT_BOUNDARIES,
    assign_chronological_partition,
    compute_regression_metrics,
    compute_sha256_and_size,
    load_strictly_clean_nanded_series,
)


REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PHASE2G_DIR = REPO_ROOT / "backend" / "data" / "real_world" / "phase2g"
DEFAULT_PHASE2H_DIR = REPO_ROOT / "backend" / "data" / "real_world" / "experiments" / "phase2h"

UPSTREAM_STAGE_CSV = DEFAULT_PHASE2G_DIR / "processed" / "cwc_godavari_upstream_hourly_stage_2014_2025.csv"
DAILY_DISCHARGE_CSV = DEFAULT_PHASE2G_DIR / "processed" / "cwc_godavari_daily_discharge_2014_2025.csv"
DAILY_RAINFALL_CSV = DEFAULT_PHASE2G_DIR / "processed" / "cwc_godavari_station_daily_rainfall_2014_2025.csv"

# Documented physical-bound filters for qualified upstream stations (no silent datum shifts)
QUALIFIED_UPSTREAM_STAGE_BOUNDS: Dict[str, Tuple[float, float]] = {
    "Dhalegaon": (383.90, 410.00),
    "Gangakhed W/L Station": (362.00, 390.00),
    "Zari": (373.00, 405.00),
}

DISCHARGE_PHYSICAL_BOUNDS_M3S = (0.0, 20000.0)


def build_feature_availability_register() -> Dict[str, Any]:
    """Document forecast-origin availability, qualification status, and exclusion rationale."""
    qualified = [
        {
            "feature_group": "nanded_stage_history",
            "station": "Nanded",
            "variables": list(CAUSAL_FEATURE_NAMES),
            "units": "m MSL",
            "availability_at_origin_t": "Immediate causal lags t, t-1h, t-2h, t-3h, t-6h, t-24h (IST)",
            "reporting_delay_note": "Assumed available at origin t (historical evaluation excludes conflicts & step spikes)",
            "qualification_status": "QUALIFIED",
        },
        {
            "feature_group": "upstream_stage_dhalegaon",
            "station": "Dhalegaon",
            "variables": ["dhalegaon_stage_t_m", "dhalegaon_stage_lag12h_m", "dhalegaon_stage_lag24h_m", "dhalegaon_delta_24h_m"],
            "units": "m MSL (RL_of_zeroGauge=383.90 m)",
            "availability_at_origin_t": "Causal lags t, t-12h, t-24h in same partition (30-42h flood travel lead upstream)",
            "reporting_delay_note": "0 below zero-gauge rows; 46 conflicts excluded; naive IST timestamps",
            "qualification_status": "QUALIFIED",
        },
        {
            "feature_group": "upstream_stage_gangakhed",
            "station": "Gangakhed W/L Station",
            "variables": ["gangakhed_stage_t_m", "gangakhed_stage_lag12h_m", "gangakhed_delta_12h_m"],
            "units": "m MSL (RL_of_zeroGauge=362.00 m)",
            "availability_at_origin_t": "Causal lags t, t-12h within [362.0, 390.0] m in same partition (10-24h travel lead)",
            "reporting_delay_note": "383 scale outliers (>500 m) & 1 below zero-gauge & 241 conflicts excluded",
            "qualification_status": "QUALIFIED_AFTER_RANGE_FILTER",
        },
        {
            "feature_group": "upstream_stage_zari",
            "station": "Zari",
            "variables": ["zari_stage_t_m", "zari_stage_lag12h_m"],
            "units": "m MSL (RL_of_zeroGauge=373.00 m, Purna tributary)",
            "availability_at_origin_t": "Causal lags t, t-12h within [373.0, 405.0] m in same partition",
            "reporting_delay_note": "19 below zero-gauge, rare >405 m outliers & 197 conflicts excluded",
            "qualification_status": "QUALIFIED_AFTER_RANGE_FILTER",
        },
        {
            "feature_group": "daily_discharge_nanded_dhalegaon",
            "station": "Dhalegaon, Nanded",
            "variables": ["dhalegaon_daily_q_m3s", "nanded_daily_q_m3s"],
            "units": "m3/sec",
            "availability_at_origin_t": "Latest 08:00/08:30 IST reading strictly <= origin t within past 24h (same partition)",
            "reporting_delay_note": "Excludes 2,576,385 m3/s Nanded outlier & values >20,000 m3/s; reduces Train to ~33.5% due to 2015/2018/2020/2021 Dhalegaon Q gaps",
            "qualification_status": "QUALIFIED_REDUCED_COVERAGE",
        },
    ]

    excluded = [
        {
            "feature_group": "cwc_station_daily_rainfall",
            "station": "All 7 Godavari CWC stations",
            "reason": "DISQUALIFIED_SPARSE_RAINY_ONLY_LOGGING",
            "evidence": "0 explicit 0.0 mm records out of 8,442 rows (absent dates conflate 0 mm dry days with gauge outages, e.g., 44-50 rows/yr in 2014-2015 vs 191 in 2024 at Nanded); 3,379 of 8,442 rows have non-08:30 IST sub-daily/cumulative times inflating 2016 Dhalegaon to 610 rows.",
        },
        {
            "feature_group": "imd_gridded_rainfall_gee_and_pune",
            "station": "IMD/RAINFALL & IMD Pune NetCDF",
            "reason": "SOURCE_VERIFIED_ACCESS_BLOCKED",
            "evidence": "GEE SDK/credentials missing and imdpune.gov.in HTTPS blocked by local SSL CA verification error.",
        },
        {
            "feature_group": "upstream_stage_purna",
            "station": "Purna (Parbhani)",
            "reason": "DISQUALIFIED_DATUM_CORRUPTION",
            "evidence": "3,688 below-zero-gauge rows down to -641.00 m vs RL_of_zeroGauge=358.00 m; unsafe without agency datum audit.",
        },
        {
            "feature_group": "upstream_stage_gr_bridge",
            "station": "G.R.BRIDGE",
            "reason": "DISQUALIFIED_2014_2015_MISSING_AND_REDUNDANT",
            "evidence": "Only 15 rows in 2014 and 0 rows in 2015, MeanSeaLevel=0, decimal outliers up to 6214.0 m; redundant with nearby Gangakhed W/L.",
        },
        {
            "feature_group": "reservoir_stage_jaikwadi_dam",
            "station": "Jaikwadi Dam",
            "reason": "DISQUALIFIED_METADATA_AND_NO_OUTFLOW",
            "evidence": "RL_of_zeroGauge=0.0, MeanSeaLevel=0, corruptions from 0.305 to 46390.566 m, and 0 outflow discharge records.",
        },
        {
            "feature_group": "vishnupuri_and_jayakwadi_dam_releases",
            "station": "Vishnupuri S.C.V.P. & Jayakwadi",
            "reason": "SOURCE_NOT_FOUND",
            "evidence": "0 continuous gate-discharge records across NWDP/CWC/SCADA; press gate counts cannot be converted to invented m3/s.",
        },
        {
            "feature_group": "downstream_and_adjacent_gauges",
            "station": "Yelli, Betmogra, Degloor, Rui",
            "reason": "TARGET_LEAKAGE_OR_WRONG_SUBBASIN",
            "evidence": "Yelli peaks +1h to +13h AFTER Nanded; Betmogra & Degloor join downstream; Rui drains Pranhita sub-basin (2019-2025 only).",
        },
    ]
    return {"qualified_features": qualified, "excluded_features": excluded}


def load_qualified_upstream_hourly_stage(
    upstream_csv_path: Path = UPSTREAM_STAGE_CSV,
) -> Tuple[Dict[str, Dict[datetime, float]], Dict[str, Any]]:
    """Load strictly clean upstream CWC hourly stage series for Dhalegaon, Gangakhed, and Zari."""
    if not upstream_csv_path.exists():
        raise FileNotFoundError(f"Missing Phase 2G upstream stage CSV: {upstream_csv_path}")

    series: Dict[str, Dict[datetime, float]] = {st: {} for st in QUALIFIED_UPSTREAM_STAGE_BOUNDS}
    conflicts: Dict[str, set[datetime]] = {st: set() for st in QUALIFIED_UPSTREAM_STAGE_BOUNDS}
    audit = {
        st: {"total_rows": 0, "out_of_bounds_or_invalid": 0, "duplicate_conflicts": 0, "retained_timestamps": 0}
        for st in QUALIFIED_UPSTREAM_STAGE_BOUNDS
    }

    with upstream_csv_path.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            st = row.get("Station", "").strip()
            if st not in QUALIFIED_UPSTREAM_STAGE_BOUNDS:
                continue
            audit[st]["total_rows"] += 1
            if row.get("Basin", "").strip() != "Godavari":
                audit[st]["out_of_bounds_or_invalid"] += 1
                continue
            try:
                ts = datetime.strptime(row["Data Acquisition Time"].strip(), "%d-%m-%Y %H:%M")
                val = float(row["River Water Level Manual Hourly (meter)"].strip())
            except (ValueError, KeyError):
                audit[st]["out_of_bounds_or_invalid"] += 1
                continue

            lo, hi = QUALIFIED_UPSTREAM_STAGE_BOUNDS[st]
            if not math.isfinite(val) or not (lo <= val <= hi):
                conflicts[st].add(ts)
                audit[st]["out_of_bounds_or_invalid"] += 1
                continue

            if ts in series[st]:
                if abs(series[st][ts] - val) > 1e-6:
                    conflicts[st].add(ts)
                    audit[st]["duplicate_conflicts"] += 1
            else:
                series[st][ts] = val

    for st in QUALIFIED_UPSTREAM_STAGE_BOUNDS:
        for ts in conflicts[st]:
            series[st].pop(ts, None)
        audit[st]["retained_timestamps"] = len(series[st])

    return series, {
        "source_csv": str(upstream_csv_path),
        **compute_sha256_and_size(upstream_csv_path),
        "station_audit": audit,
    }


def load_qualified_daily_discharge(
    discharge_csv_path: Path = DAILY_DISCHARGE_CSV,
    stations: Sequence[str] = ("Dhalegaon", "Nanded"),
) -> Tuple[Dict[str, Dict[Any, List[Tuple[datetime, float]]]], Dict[str, Any]]:
    """Load clean causal daily discharge entries within physical bounds [0, 20000] m3/sec."""
    if not discharge_csv_path.exists():
        raise FileNotFoundError(f"Missing Phase 2G daily discharge CSV: {discharge_csv_path}")

    raw_ts_map: Dict[str, Dict[datetime, float]] = {st: {} for st in stations}
    conflicts: Dict[str, set[datetime]] = {st: set() for st in stations}
    audit = {
        st: {"total_rows": 0, "outlier_rejected": 0, "duplicate_conflicts": 0, "retained_timestamps": 0}
        for st in stations
    }

    lo_q, hi_q = DISCHARGE_PHYSICAL_BOUNDS_M3S
    with discharge_csv_path.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            st = row.get("Station", "").strip()
            if st not in raw_ts_map:
                continue
            audit[st]["total_rows"] += 1
            if row.get("Basin", "").strip() != "Godavari":
                audit[st]["outlier_rejected"] += 1
                continue
            try:
                ts = datetime.strptime(row["Data Acquisition Time"].strip(), "%d-%m-%Y %H:%M")
                val = float(row["Manual Daily River Water Discharge (m3/sec)"].strip())
            except (ValueError, KeyError):
                audit[st]["outlier_rejected"] += 1
                continue

            if not math.isfinite(val) or not (lo_q <= val <= hi_q):
                conflicts[st].add(ts)
                audit[st]["outlier_rejected"] += 1
                continue

            if ts in raw_ts_map[st]:
                if abs(raw_ts_map[st][ts] - val) > 1e-6:
                    conflicts[st].add(ts)
                    audit[st]["duplicate_conflicts"] += 1
            else:
                raw_ts_map[st][ts] = val

    by_date: Dict[str, Dict[Any, List[Tuple[datetime, float]]]] = {st: {} for st in stations}
    for st in stations:
        for ts in conflicts[st]:
            raw_ts_map[st].pop(ts, None)
        audit[st]["retained_timestamps"] = len(raw_ts_map[st])
        for ts, val in sorted(raw_ts_map[st].items()):
            by_date[st].setdefault(ts.date(), []).append((ts, val))

    return by_date, {
        "source_csv": str(discharge_csv_path),
        **compute_sha256_and_size(discharge_csv_path),
        "station_audit": audit,
    }


def get_causal_daily_discharge_at_origin(
    discharge_by_date: Dict[Any, List[Tuple[datetime, float]]],
    origin_ts: datetime,
    *,
    max_staleness_hours: int = 24,
) -> Optional[float]:
    """Return latest daily discharge strictly <= origin_ts within max_staleness_hours and same split."""
    origin_part = assign_chronological_partition(origin_ts)
    best: Optional[Tuple[datetime, float]] = None
    for day_offset in (0, 1):
        d = origin_ts.date() - timedelta(days=day_offset)
        for obs_ts, obs_val in discharge_by_date.get(d, ()):
            if obs_ts > origin_ts:
                continue
            if (origin_ts - obs_ts) > timedelta(hours=max_staleness_hours):
                continue
            if assign_chronological_partition(obs_ts) != origin_part:
                continue
            if best is None or obs_ts > best[0]:
                best = (obs_ts, obs_val)
    return best[1] if best is not None else None


def build_matched_ablation_datasets(
    nanded_series: Dict[datetime, float],
    upstream_series: Dict[str, Dict[datetime, float]],
    discharge_by_date: Dict[str, Dict[Any, List[Tuple[datetime, float]]]],
    horizon_hours: int,
) -> Dict[str, Any]:
    """Construct Tier 1 (stage-matched) & Tier 2 (discharge-matched) chronological feature matrices."""
    dh = upstream_series["Dhalegaon"]
    gk = upstream_series["Gangakhed W/L Station"]
    zr = upstream_series["Zari"]
    q_dh = discharge_by_date["Dhalegaon"]
    q_na = discharge_by_date["Nanded"]

    tier1: Dict[str, Dict[str, List[Any]]] = {
        part: {
            "timestamps": [],
            "target_timestamps": [],
            "y": [],
            "persistence": [],
            "origin_stage": [],
            "origin_delta_1h": [],
            "X_B": [],
            "X_C1": [],
            "X_C2": [],
        }
        for part in ("train", "val", "test")
    }
    tier2: Dict[str, Dict[str, List[Any]]] = {
        part: {
            "timestamps": [],
            "y": [],
            "persistence": [],
            "origin_stage": [],
            "origin_delta_1h": [],
            "X_B": [],
            "X_C2": [],
            "X_E": [],
            "X_F": [],
        }
        for part in ("train", "val", "test")
    }

    for ts in sorted(nanded_series.keys()):
        part = assign_chronological_partition(ts)
        tgt_ts = ts + timedelta(hours=horizon_hours)
        if tgt_ts not in nanded_series or assign_chronological_partition(tgt_ts) != part:
            continue

        # Nanded Phase 2F lags
        n_lags = []
        ok_n = True
        for l in REQUIRED_LAG_HOURS:
            lt = ts - timedelta(hours=l)
            if lt not in nanded_series or assign_chronological_partition(lt) != part:
                ok_n = False
                break
            n_lags.append(nanded_series[lt])
        if not ok_n:
            continue

        # Upstream causal hourly lags (same partition, t - 24h, t - 12h, t)
        ok_up = True
        for st_map, req_lags in ((dh, (0, 12, 24)), (gk, (0, 12)), (zr, (0, 12))):
            for l in req_lags:
                lt = ts - timedelta(hours=l)
                if lt not in st_map or assign_chronological_partition(lt) != part:
                    ok_up = False
                    break
            if not ok_up:
                break
        if not ok_up:
            continue

        stage_t = nanded_series[ts]
        past_std = float(np.std([stage_t, n_lags[0], n_lags[1], n_lags[2], n_lags[3]], ddof=0))
        doy_angle = 2.0 * math.pi * (ts.timetuple().tm_yday - 1) / 365.25
        hr_angle = 2.0 * math.pi * ts.hour / 24.0
        feats_b = [
            stage_t,
            n_lags[0],
            n_lags[1],
            n_lags[2],
            n_lags[3],
            n_lags[4],
            past_std,
            math.sin(doy_angle),
            math.cos(doy_angle),
            math.sin(hr_angle),
            math.cos(hr_angle),
        ]

        dh_t = dh[ts]
        dh_12 = dh[ts - timedelta(hours=12)]
        dh_24 = dh[ts - timedelta(hours=24)]
        gk_t = gk[ts]
        gk_12 = gk[ts - timedelta(hours=12)]
        zr_t = zr[ts]
        zr_12 = zr[ts - timedelta(hours=12)]

        feats_dh = [dh_t, dh_12, dh_24, dh_t - dh_24]
        feats_gk_zr = [gk_t, gk_12, gk_t - gk_12, zr_t, zr_12]

        feats_c1 = feats_b + feats_dh
        feats_c2 = feats_b + feats_dh + feats_gk_zr

        y_val = nanded_series[tgt_ts]
        delta_1h = stage_t - n_lags[0]

        t1b = tier1[part]
        t1b["timestamps"].append(ts.isoformat())
        t1b["target_timestamps"].append(tgt_ts.isoformat())
        t1b["y"].append(y_val)
        t1b["persistence"].append(stage_t)
        t1b["origin_stage"].append(stage_t)
        t1b["origin_delta_1h"].append(delta_1h)
        t1b["X_B"].append(feats_b)
        t1b["X_C1"].append(feats_c1)
        t1b["X_C2"].append(feats_c2)

        # Tier 2 check: both Dhalegaon & Nanded daily Q causally available
        q_dh_val = get_causal_daily_discharge_at_origin(q_dh, ts)
        q_na_val = get_causal_daily_discharge_at_origin(q_na, ts)
        if q_dh_val is not None and q_na_val is not None:
            feats_q = [q_dh_val, q_na_val]
            t2b = tier2[part]
            t2b["timestamps"].append(ts.isoformat())
            t2b["y"].append(y_val)
            t2b["persistence"].append(stage_t)
            t2b["origin_stage"].append(stage_t)
            t2b["origin_delta_1h"].append(delta_1h)
            t2b["X_B"].append(feats_b)
            t2b["X_C2"].append(feats_c2)
            t2b["X_E"].append(feats_b + feats_q)
            t2b["X_F"].append(feats_c2 + feats_q)

    def _to_arrays(bucket: Dict[str, Dict[str, List[Any]]], x_keys: Sequence[str]) -> Dict[str, Any]:
        out = {}
        for part, d in bucket.items():
            part_d: Dict[str, Any] = {
                "timestamps": d["timestamps"],
                "y": np.asarray(d["y"], dtype=np.float64),
                "persistence": np.asarray(d["persistence"], dtype=np.float64),
                "origin_stage": np.asarray(d["origin_stage"], dtype=np.float64),
                "origin_delta_1h": np.asarray(d["origin_delta_1h"], dtype=np.float64),
                "count": int(len(d["y"])),
            }
            for k in x_keys:
                part_d[k] = np.asarray(d[k], dtype=np.float64) if d[k] else np.empty((0, 0))
            out[part] = part_d
        return out

    return {
        "tier1_stage_matched": _to_arrays(tier1, ("X_B", "X_C1", "X_C2")),
        "tier2_discharge_matched": _to_arrays(tier2, ("X_B", "X_C2", "X_E", "X_F")),
    }


def _fit_and_score_config(
    splits: Dict[str, Any],
    x_key: Optional[str],
    *,
    ridge_alpha: float = 10.0,
) -> Tuple[Optional[Pipeline], Dict[str, np.ndarray]]:
    """Fit Ridge(alpha) strictly on train when x_key is provided, else return persistence predictions."""
    if x_key is None:
        return None, {
            "train": splits["train"]["persistence"],
            "val": splits["val"]["persistence"],
            "test": splits["test"]["persistence"],
        }
    model = Pipeline([("scaler", StandardScaler()), ("regressor", Ridge(alpha=ridge_alpha))])
    model.fit(splits["train"][x_key], splits["train"]["y"])
    return model, {
        "train": model.predict(splits["train"][x_key]),
        "val": model.predict(splits["val"][x_key]),
        "test": model.predict(splits["test"][x_key]),
    }


def _evaluate_ablation_suite(
    splits: Dict[str, Any],
    configs: Sequence[Tuple[str, Optional[str]]],
    horizon_hours: int,
    tier_name: str,
    models_dir: Path,
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """Evaluate all configs in a tier on identical matched origins across overall, high-water, and rising subsets."""
    te = splits["test"]
    pers_te = te["persistence"]

    # First get Config B (stage-only) test predictions for direct comparison delta
    pred_map: Dict[str, Dict[str, np.ndarray]] = {}
    for cfg_name, x_key in configs:
        model, preds = _fit_and_score_config(splits, x_key)
        pred_map[cfg_name] = preds
        if model is not None:
            joblib.dump(model, models_dir / f"{tier_name}_{cfg_name}_h{horizon_hours}.joblib")

    b_key = next(name for name, _ in configs if name.startswith("config_b"))
    lin_te = pred_map[b_key]["test"]

    high_mask = te["y"] >= 348.0
    rising_mask = te["origin_delta_1h"] >= 0.05

    tier_results: Dict[str, Any] = {
        "sample_counts": {p: splits[p]["count"] for p in ("train", "val", "test")},
        "test_high_water_ge_348m_count": int(np.sum(high_mask)),
        "test_rising_limb_delta1h_ge_0_05m_count": int(np.sum(rising_mask)),
        "configs": {},
    }
    csv_rows: List[Dict[str, Any]] = []

    for cfg_name, _ in configs:
        preds = pred_map[cfg_name]
        cfg_block: Dict[str, Any] = {}
        for split_name in ("train", "val", "test"):
            cfg_block[split_name] = compute_regression_metrics(
                splits[split_name]["y"], preds[split_name], splits[split_name]["persistence"]
            )

        # Evaluate Test subsets & direct delta vs Phase 2F Config B
        b_rmse_all = float(root_mean_squared_error(te["y"], lin_te))
        b_mae_all = float(mean_absolute_error(te["y"], lin_te))
        cfg_rmse_all = float(cfg_block["test"]["rmse_m"])
        cfg_mae_all = float(cfg_block["test"]["mae_m"])
        cfg_block["test"]["rmse_improvement_vs_config_b_pct"] = (
            round((1.0 - (cfg_rmse_all / b_rmse_all)) * 100.0, 4) if b_rmse_all > 0 else 0.0
        )
        cfg_block["test"]["mae_improvement_vs_config_b_pct"] = (
            round((1.0 - (cfg_mae_all / b_mae_all)) * 100.0, 4) if b_mae_all > 0 else 0.0
        )

        subsets_spec = (
            ("test_all", np.ones(len(te["y"]), dtype=bool)),
            ("test_high_water_ge_348m", high_mask),
            ("test_rising_limb_delta1h_ge_0_05m", rising_mask),
        )
        for sub_name, mask in subsets_spec:
            sub_m = compute_regression_metrics(te["y"][mask], preds["test"][mask], pers_te[mask])
            b_sub_rmse = float(root_mean_squared_error(te["y"][mask], lin_te[mask])) if np.any(mask) else None
            b_sub_mae = float(mean_absolute_error(te["y"][mask], lin_te[mask])) if np.any(mask) else None
            if b_sub_rmse and sub_m["rmse_m"] is not None:
                sub_m["rmse_improvement_vs_config_b_pct"] = round((1.0 - (sub_m["rmse_m"] / b_sub_rmse)) * 100.0, 4)
                sub_m["mae_improvement_vs_config_b_pct"] = round((1.0 - (sub_m["mae_m"] / b_sub_mae)) * 100.0, 4)
            else:
                sub_m["rmse_improvement_vs_config_b_pct"] = None
                sub_m["mae_improvement_vs_config_b_pct"] = None

            cfg_block[sub_name] = sub_m
            csv_rows.append(
                {
                    "tier": tier_name,
                    "horizon_hours": horizon_hours,
                    "config": cfg_name,
                    "subset": sub_name,
                    "sample_count": sub_m["count"],
                    "mae_m": sub_m["mae_m"],
                    "rmse_m": sub_m["rmse_m"],
                    "bias_m": sub_m["bias_m"],
                    "nse": sub_m["nse"] if sub_m["nse_applicable"] else "",
                    "rmse_vs_persistence_pct": sub_m.get("rmse_improvement_vs_persistence_pct", ""),
                    "mae_vs_persistence_pct": sub_m.get("mae_improvement_vs_persistence_pct", ""),
                    "rmse_vs_config_b_pct": sub_m["rmse_improvement_vs_config_b_pct"],
                    "mae_vs_config_b_pct": sub_m["mae_improvement_vs_config_b_pct"],
                }
            )

        tier_results["configs"][cfg_name] = cfg_block

    return tier_results, csv_rows


def run_phase2h_ablation_experiment(
    cleaned_nanded_csv: Path = DEFAULT_CLEANED_CSV,
    upstream_stage_csv: Path = UPSTREAM_STAGE_CSV,
    daily_discharge_csv: Path = DAILY_DISCHARGE_CSV,
    output_dir: Path = DEFAULT_PHASE2H_DIR,
    horizons: Sequence[int] = HORIZONS_HOURS,
) -> Dict[str, Any]:
    """Execute complete Phase 2H data-quality qualification and matched-origin ablations."""
    output_dir.mkdir(parents=True, exist_ok=True)
    models_dir = output_dir / "models"
    models_dir.mkdir(parents=True, exist_ok=True)

    nanded_series, nanded_meta = load_strictly_clean_nanded_series(cleaned_nanded_csv, exclude_step_anomalies=True)
    upstream_series, upstream_meta = load_qualified_upstream_hourly_stage(upstream_stage_csv)
    discharge_by_date, discharge_meta = load_qualified_daily_discharge(daily_discharge_csv)

    feature_reg = build_feature_availability_register()
    reg_path = output_dir / "feature_availability_register.json"
    reg_path.write_text(json.dumps(feature_reg, indent=2), encoding="utf-8")

    results_by_horizon: Dict[str, Any] = {}
    all_csv_rows: List[Dict[str, Any]] = []

    tier1_configs = [
        ("config_a_persistence", None),
        ("config_b_stage_only_linear", "X_B"),
        ("config_c1_plus_dhalegaon_stage", "X_C1"),
        ("config_c2_plus_all_qualified_upstream_stage", "X_C2"),
    ]
    tier2_configs = [
        ("config_a_persistence", None),
        ("config_b_stage_only_linear", "X_B"),
        ("config_c2_plus_all_qualified_upstream_stage", "X_C2"),
        ("config_e_plus_daily_discharge", "X_E"),
        ("config_f_all_qualified_inputs", "X_F"),
    ]

    for h in horizons:
        matched = build_matched_ablation_datasets(nanded_series, upstream_series, discharge_by_date, horizon_hours=h)
        t1_res, t1_rows = _evaluate_ablation_suite(matched["tier1_stage_matched"], tier1_configs, h, "tier1_stage_matched", models_dir)
        t2_res, t2_rows = _evaluate_ablation_suite(matched["tier2_discharge_matched"], tier2_configs, h, "tier2_discharge_matched", models_dir)
        all_csv_rows.extend(t1_rows)
        all_csv_rows.extend(t2_rows)
        results_by_horizon[f"t_plus_{h}h"] = {
            "tier1_stage_matched": t1_res,
            "tier2_discharge_matched": t2_res,
        }

    metrics_csv_path = output_dir / "nanded_multi_input_ablation_metrics.csv"
    with metrics_csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(all_csv_rows[0].keys()))
        writer.writeheader()
        writer.writerows(all_csv_rows)

    payload: Dict[str, Any] = {
        "experiment_id": "crisismind_3_1_phase2h_nanded_multi_input_ablation",
        "purpose": "Academic controlled multi-input hydrological ablation (NOT operational warning)",
        "chronological_splits": SPLIT_BOUNDARIES,
        "horizons_hours": list(horizons),
        "config_d_rainfall_status": "SKIPPED_UNQUALIFIED_RAINFALL (0 zeros logged in CWC daily rain + non-08:30 sub-daily entries + blocked IMD grids)",
        "dataset_checksums": {
            "cwc_nanded_cleaned": {"sha256": nanded_meta["sha256"], "size_bytes": nanded_meta["size_bytes"]},
            "cwc_upstream_stage": {"sha256": upstream_meta["sha256"], "size_bytes": upstream_meta["size_bytes"]},
            "cwc_daily_discharge": {"sha256": discharge_meta["sha256"], "size_bytes": discharge_meta["size_bytes"]},
        },
        "station_audits": {
            "upstream_hourly_stage": upstream_meta["station_audit"],
            "daily_discharge": discharge_meta["station_audit"],
        },
        "results_by_horizon": results_by_horizon,
        "outputs": {
            "feature_availability_register_json": {"path": str(reg_path), **compute_sha256_and_size(reg_path)},
            "metrics_csv": {"path": str(metrics_csv_path), **compute_sha256_and_size(metrics_csv_path)},
        },
    }

    res_json_path = output_dir / "nanded_multi_input_experiment_results.json"
    res_json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    payload["outputs"]["results_json"] = {"path": str(res_json_path), **compute_sha256_and_size(res_json_path)}
    return payload
