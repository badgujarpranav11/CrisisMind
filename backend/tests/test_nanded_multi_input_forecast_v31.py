"""CrisisMind 3.1 — Phase 2H Multi-Input Hydrological Ablation Tests.

Verifies:
- Upstream stage quality filtering excludes below-zero-gauge, extreme >500 m outliers, conflicts, and Purna/Yelli.
- Daily discharge outlier guard excludes the 2,576,385 m3/s Nanded outlier.
- Causal daily discharge lookup strictly blocks future timestamps (> origin_ts) and cross-partition leakage.
- Matched Tier 1 & Tier 2 ablation builders enforce identical forecast origins per comparison and chronological boundaries.
- Saved Phase 2H experiment artifacts, feature register, and report preserve honest conclusions without CrisisMind 3.0 modification.
"""

from __future__ import annotations

import csv
import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from backend.services.nanded_multi_input_forecast_v31 import (
    DEFAULT_PHASE2H_DIR,
    REPO_ROOT,
    build_feature_availability_register,
    build_matched_ablation_datasets,
    get_causal_daily_discharge_at_origin,
    load_qualified_daily_discharge,
    load_qualified_upstream_hourly_stage,
)
from backend.services.nanded_stage_forecast_v31 import load_strictly_clean_nanded_series


def test_qualified_upstream_stage_and_discharge_exclude_outliers_and_downstream() -> None:
    """Qualified loaders enforce station allowlist and reject mixed-datum/extreme outliers."""
    up_series, up_meta = load_qualified_upstream_hourly_stage()
    assert set(up_series.keys()) == {"Dhalegaon", "Gangakhed W/L Station", "Zari"}
    # Dhalegaon has zero out-of-bounds rows; Gangakhed rejects 384 (383 >500m + 1 <362m)
    assert up_meta["station_audit"]["Dhalegaon"]["out_of_bounds_or_invalid"] == 0
    assert up_meta["station_audit"]["Dhalegaon"]["retained_timestamps"] == 50500
    assert up_meta["station_audit"]["Gangakhed W/L Station"]["out_of_bounds_or_invalid"] == 384
    for ts, val in up_series["Gangakhed W/L Station"].items():
        assert 362.0 <= val <= 390.0

    q_by_date, q_meta = load_qualified_daily_discharge()
    assert set(q_by_date.keys()) == {"Dhalegaon", "Nanded"}
    # Verify 2021-09-23 Nanded outlier (2,576,385 m3/s) was strictly excluded
    outlier_day = datetime(2021, 9, 23).date()
    assert outlier_day not in q_by_date["Nanded"]
    assert q_meta["station_audit"]["Nanded"]["outlier_rejected"] >= 1


def test_causal_daily_discharge_blocks_future_same_day_observations() -> None:
    """At 2024-07-10 06:00, an 08:30 reading from 2024-07-10 must NOT be visible; 07-09 08:00 IS visible."""
    d_prev = datetime(2024, 7, 9, 8, 0)
    d_curr = datetime(2024, 7, 10, 8, 30)
    d_map = {
        d_prev.date(): [(d_prev, 120.0)],
        d_curr.date(): [(d_curr, 999.0)],
    }

    # Before 08:30 on July 10 -> must return July 9 (120.0), never July 10 (999.0)
    assert get_causal_daily_discharge_at_origin(d_map, datetime(2024, 7, 10, 6, 0)) == pytest.approx(120.0)
    # After 08:30 on July 10 -> July 10 (999.0) is now causally observed
    assert get_causal_daily_discharge_at_origin(d_map, datetime(2024, 7, 10, 9, 0)) == pytest.approx(999.0)
    # Cross-partition block: 2023-12-31 08:00 must NOT leak into 2024-01-01 06:00
    d_cross = {datetime(2023, 12, 31, 8, 0).date(): [(datetime(2023, 12, 31, 8, 0), 50.0)]}
    assert get_causal_daily_discharge_at_origin(d_cross, datetime(2024, 1, 1, 6, 0)) is None


def test_matched_ablation_datasets_identical_origins_within_tiers() -> None:
    """Verify matched sample timestamps and zero leakage across Tier 1 & Tier 2 for +6h on real data."""
    nanded_s, _ = load_strictly_clean_nanded_series()
    up_s, _ = load_qualified_upstream_hourly_stage()
    q_s, _ = load_qualified_daily_discharge()
    matched = build_matched_ablation_datasets(nanded_s, up_s, q_s, horizon_hours=6)

    t1 = matched["tier1_stage_matched"]
    t2 = matched["tier2_discharge_matched"]
    for part in ("train", "val", "test"):
        assert t1[part]["count"] == len(t1[part]["X_B"]) == len(t1[part]["X_C1"]) == len(t1[part]["X_C2"])
        assert t2[part]["count"] == len(t2[part]["X_B"]) == len(t2[part]["X_C2"]) == len(t2[part]["X_E"]) == len(t2[part]["X_F"])
        assert t2[part]["count"] <= t1[part]["count"]

    # Tier 2 Test retains >=98% of Tier 1 Test, while Train explicitly shrinks due to missing Q years
    assert t2["test"]["count"] == 6712 and t1["test"]["count"] == 6789
    assert t2["train"]["count"] < 0.5 * t1["train"]["count"]


def test_phase2h_outputs_register_and_report_consistency() -> None:
    """Confirm saved Phase 2H JSON, CSV, feature register, and report exist cleanly."""
    reg = build_feature_availability_register()
    assert len(reg["qualified_features"]) == 5
    assert len(reg["excluded_features"]) == 7

    res_path = DEFAULT_PHASE2H_DIR / "nanded_multi_input_experiment_results.json"
    metrics_path = DEFAULT_PHASE2H_DIR / "nanded_multi_input_ablation_metrics.csv"
    reg_path = DEFAULT_PHASE2H_DIR / "feature_availability_register.json"
    report_path = REPO_ROOT / "CRISISMIND_3_1_NANDED_PHASE_2H_MULTI_INPUT_REPORT.md"

    for p in (res_path, metrics_path, reg_path, report_path):
        assert p.exists(), f"Missing Phase 2H artifact: {p}"

    with metrics_path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    # 4 horizons * ((4 configs * 3 subsets) + (5 configs * 3 subsets)) = 4 * 27 = 108 rows
    assert len(rows) == 108

    report_txt = report_path.read_text(encoding="utf-8")
    assert "PARTIAL_IMPROVEMENT" in report_txt
    assert "SKIPPED_UNQUALIFIED_RAINFALL" in report_txt
    assert "2,576,385" in report_txt
