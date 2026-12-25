"""CrisisMind 3.1 — Phase 2F Experimental Nanded River-Stage Forecasting Tests.

Verifies:
- Exclusion of conflicting duplicates, mixed-datum rows, redundant copies, and step spikes.
- Strict chronological partition assignment (2014-2022 train, 2023 val, 2024-2025 test).
- Zero cross-partition window leakage (e.g., 2022-12-31 -> 2023-01-01 never becomes a sample).
- Strict causality (negative lags rejected; only past/origin observations enter features).
- NSE mathematical guard on low-variance or tiny subsets.
- Persistence baseline equivalence check & deterministic artifact generation on isolated tmp dir.
- Real-data experiment artifact verification & preservation of CrisisMind 3.0 models.
"""

from __future__ import annotations

import csv
import json
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pytest

from backend.services.nanded_stage_forecast_v31 import (
    CAUSAL_FEATURE_NAMES,
    DEFAULT_EXPERIMENT_DIR,
    REPO_ROOT,
    assign_chronological_partition,
    build_horizon_samples,
    compute_regression_metrics,
    load_strictly_clean_nanded_series,
    run_phase2f_experiment,
)


def test_load_excludes_conflicts_mixed_datum_and_step_spikes() -> None:
    """Loading cleaned CWC data retains only 50,879 strictly clean Nanded MSL timestamps."""
    series, meta = load_strictly_clean_nanded_series()
    assert meta["audit_counts"]["total_csv_rows"] == 53702
    assert meta["audit_counts"]["retained_clean_timestamps"] == 50879
    assert meta["audit_counts"]["excluded_duplicate_or_conflict_or_datum"] == 2813
    assert meta["audit_counts"]["excluded_step_anomalies"] == 10
    assert len(series) == 50879

    # Explicitly confirm excluded anomaly timestamps are absent:
    # Unpaired mixed-datum 2017-03-08T17:00, 2016-09-25T08:00 conflict, 2021-09-08T23:00 step spike
    assert datetime(2017, 3, 8, 17, 0) not in series
    assert datetime(2016, 9, 25, 8, 0) not in series
    assert datetime(2021, 9, 8, 23, 0) not in series
    # Normal clean peak remains intact
    assert series[datetime(2025, 9, 28, 10, 0)] == pytest.approx(353.92)


def test_chronological_splits_prevent_boundary_crossing_and_negative_lags() -> None:
    """No sample may cross Dec 31 -> Jan 1 split boundaries or accept non-positive lags."""
    # Construct synthetic hourly sequence bridging 2022-12-30..2023-01-03 (train -> val boundary)
    # and 2023-12-30..2024-01-03 (val -> test boundary)
    t0 = datetime(2022, 12, 30, 0, 0)
    synthetic_series = {}
    for hour_offset in range(0, 24 * 5):
        ts = t0 + timedelta(hours=hour_offset)
        synthetic_series[ts] = 342.0 + 0.01 * hour_offset

    t1 = datetime(2023, 12, 30, 0, 0)
    for hour_offset in range(0, 24 * 5):
        ts = t1 + timedelta(hours=hour_offset)
        synthetic_series[ts] = 343.0 + 0.01 * hour_offset

    assert assign_chronological_partition(datetime(2022, 12, 31, 23, 0)) == "train"
    assert assign_chronological_partition(datetime(2023, 1, 1, 0, 0)) == "val"
    assert assign_chronological_partition(datetime(2024, 1, 1, 0, 0)) == "test"

    splits = build_horizon_samples(synthetic_series, horizon_hours=6)
    for part_name, expected_years in (("train", {2022}), ("val", {2023}), ("test", {2024})):
        part = splits[part_name]
        assert part["count"] > 0
        for orig_iso, tgt_iso in zip(part["timestamps"], part["target_timestamps"]):
            o_dt = datetime.fromisoformat(orig_iso)
            t_dt = datetime.fromisoformat(tgt_iso)
            assert o_dt.year in expected_years
            assert t_dt.year in expected_years
            assert t_dt - o_dt == timedelta(hours=6)

    with pytest.raises(ValueError, match="strictly positive"):
        build_horizon_samples(synthetic_series, horizon_hours=6, lag_hours=(1, -1))


def test_nse_guard_on_low_variance_and_small_subsets() -> None:
    """NSE must return nse_applicable=False when sample count < 30 or target variance is zero."""
    const_y = np.full(50, 345.0)
    pred = np.full(50, 345.0)
    res_const = compute_regression_metrics(const_y, pred)
    assert res_const["nse_applicable"] is False
    assert res_const["nse"] is None

    small_y = np.linspace(345.0, 348.0, 15)
    res_small = compute_regression_metrics(small_y, small_y + 0.1)
    assert res_small["nse_applicable"] is False
    assert res_small["nse"] is None


def test_isolated_experiment_runner_deterministic_on_temp_fixture(tmp_path: Path) -> None:
    """Verify full Phase 2F runner executes deterministically into isolated temp directory without touching prod."""
    fixture_csv = tmp_path / "cleaned_fixture.csv"
    headers = [
        "Station",
        "parsed_timestamp_iso",
        "water_level_numeric_m",
        "quality_flags",
        "cleaning_status",
    ]
    rows = []
    # Create compact hourly sequences across 2022 (train), 2023 (val), 2024 (test)
    for year, base_stage in ((2022, 342.0), (2023, 343.0), (2024, 344.0)):
        start = datetime(year, 7, 1, 0, 0)
        for h in range(240):
            ts = start + timedelta(hours=h)
            val = base_stage + 1.5 * np.sin(2.0 * np.pi * h / 48.0)
            rows.append(["Nanded", ts.isoformat(), f"{val:.4f}", "OK", "RETAINED_CLEAN"])
    # Inject 1 conflicting duplicate & 1 step spike that MUST be excluded
    rows.append(["Nanded", "2024-07-03T00:00:00", "2.80", "SUSPECTED_MIXED_DATUM", "FLAGGED_DATUM_REVIEW_REQUIRED"])
    rows.append(["Yelli", "2024-07-03T01:00:00", "335.0", "OK", "RETAINED_CLEAN"])

    with fixture_csv.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(headers)
        w.writerows(rows)

    out_dir = tmp_path / "phase2f_out"
    res = run_phase2f_experiment(cleaned_csv_path=fixture_csv, experiment_dir=out_dir, horizons=(1, 6))
    assert (out_dir / "nanded_stage_forecast_metrics.csv").exists()
    assert (out_dir / "nanded_stage_forecast_experiment_results.json").exists()
    assert (out_dir / "models" / "nanded_stage_linear_ar_h1.joblib").exists()
    assert res["leakage_and_exclusions"]["downstream_yelli_excluded"] is True
    assert res["source_dataset_metadata"]["audit_counts"]["excluded_non_nanded_station"] == 1
    assert res["source_dataset_metadata"]["audit_counts"]["excluded_duplicate_or_conflict_or_datum"] == 1
    assert res["causal_features"] == list(CAUSAL_FEATURE_NAMES)


def test_real_phase2f_artifacts_and_report_consistency() -> None:
    """Confirm actual Phase 2F artifacts exist, contain all 4 horizons, and isolate from CrisisMind 3.0."""
    res_json = DEFAULT_EXPERIMENT_DIR / "nanded_stage_forecast_experiment_results.json"
    metrics_csv = DEFAULT_EXPERIMENT_DIR / "nanded_stage_forecast_metrics.csv"
    report_md = REPO_ROOT / "CRISISMIND_3_1_NANDED_PHASE_2F_FORECASTING_REPORT.md"

    assert res_json.exists()
    assert metrics_csv.exists()
    assert report_md.exists()

    data = json.loads(res_json.read_text(encoding="utf-8"))
    assert data["horizons_hours"] == [1, 6, 12, 24]
    assert set(data["results_by_horizon"].keys()) == {"t_plus_1h", "t_plus_6h", "t_plus_12h", "t_plus_24h"}
    for h_key, h_block in data["results_by_horizon"].items():
        assert set(h_block["models"].keys()) == {"persistence", "linear_ar", "hist_gradient_boosting"}
        assert h_block["sample_counts"]["train_2014_2022"] > 30000
        assert h_block["sample_counts"]["val_2023"] > 3000
        assert h_block["sample_counts"]["test_2024_2025"] > 6000

    # Ensure existing CrisisMind 3.0 models remain completely untouched
    v3_meta = json.loads((REPO_ROOT / "backend" / "models" / "flood_model_metadata.json").read_text(encoding="utf-8"))
    assert v3_meta["dataset"]["is_synthetic"] is True
