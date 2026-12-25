"""CrisisMind 3.1 — Phase 2I Independent Validation & Robustness Audit Tests."""

from __future__ import annotations

import csv
import json

from backend.services.nanded_phase2i_validation_v31 import (
    DEFAULT_PHASE2I_DIR,
    REPO_ROOT,
)


def test_phase2i_fair_comparison_and_matched_origins() -> None:
    """Verify Phase 2H Tier 1 internal alignment and exact Phase 2F overlap without retraining."""
    res_path = DEFAULT_PHASE2I_DIR / "nanded_phase2i_validation_results.json"
    assert res_path.exists(), f"Missing Phase 2I validation JSON: {res_path}"
    data = json.loads(res_path.read_text(encoding="utf-8"))

    assert data["verdict"] == "PARTIAL"
    for h_key in ("t_plus_1h", "t_plus_6h", "t_plus_12h", "t_plus_24h"):
        fa = data["fairness_audit"][h_key]
        assert fa["phase2h_tier1_internal_exact_match"] is True
        assert fa["tier2_subset_of_tier1"] is True
        assert fa["phase2h_only_count"] == 0
        assert fa["phase2f_only_count"] == 22
        assert fa["phase2f_and_phase2h_tier1_overlap"] == fa["phase2h_tier1_test_count"]


def test_phase2i_episode_and_threshold_robustness() -> None:
    """Verify episode decomposition, >=354m zero-sample guard, and t+24h bias dominance."""
    res_path = DEFAULT_PHASE2I_DIR / "nanded_phase2i_validation_results.json"
    data = json.loads(res_path.read_text(encoding="utf-8"))

    h24_ep = data["episode_analysis"]["t_plus_24h"]
    assert 0.80 <= h24_ep["ordinary_stable_fraction_of_test"] <= 0.90
    assert len(h24_ep["contiguous_ge_348m_episodes"]) == 5

    hw24 = data["high_water_robustness"]["t_plus_24h"]["thresholds"]
    assert hw24["ge_348m_high_water"]["sample_count"] == 367
    assert hw24["ge_348m_high_water"]["config_c2"]["nse"] < 0.0
    assert hw24["ge_348m_high_water"]["c2_mse_bias_variance_decomposition"]["bias_sq_share_pct"] > 50.0
    assert hw24["ge_353m_cwc_warning"]["sample_count"] == 51
    assert hw24["ge_354m_cwc_danger"]["sample_count"] == 0


def test_phase2i_bootstrap_uncertainty_and_leakage_audit() -> None:
    """Verify dependence-aware bootstrap intervals bracket observed diffs and leakage audit passes."""
    res_path = DEFAULT_PHASE2I_DIR / "nanded_phase2i_validation_results.json"
    data = json.loads(res_path.read_text(encoding="utf-8"))

    assert data["leakage_audit"]["all_horizons_passed"] is True
    assert data["leakage_audit"]["excluded_feature_groups_count"] == 7
    assert data["leakage_audit"]["qualified_feature_groups_count"] == 5

    for h_key in ("t_plus_1h", "t_plus_6h", "t_plus_12h", "t_plus_24h"):
        ob = data["uncertainty_analysis"][h_key]["overall_moving_block_48h"]
        assert ob["applicable"] is True
        ci = ob["rmse_c2_minus_persistence"]
        assert ci["ci95_low"] <= ci["observed_diff"] <= ci["ci95_high"]
        assert ci["excludes_zero"] is True


def test_phase2i_outputs_and_report_integrity() -> None:
    """Verify Phase 2I CSV, JSON, and validation report exist and preserve honest conclusions."""
    csv_path = DEFAULT_PHASE2I_DIR / "nanded_phase2i_episode_metrics.csv"
    report_path = REPO_ROOT / "CRISISMIND_3_1_NANDED_PHASE_2I_VALIDATION_REPORT.md"

    assert csv_path.exists()
    assert report_path.exists()

    with csv_path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 104

    report_txt = report_path.read_text(encoding="utf-8")
    assert "PARTIAL" in report_txt
    assert "354 m" in report_txt
    assert "bias" in report_txt.lower()
