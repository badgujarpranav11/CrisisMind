"""CrisisMind 3.1 — Phase 2K NASA POWER Rainfall Ablation Tests."""

from __future__ import annotations

import csv
import json
from datetime import datetime

from backend.services.nanded_phase2k_rainfall_ablation_v31 import (
    DEFAULT_PHASE2K_DIR,
    REPO_ROOT,
    get_causal_nasa_power_features,
    load_nasa_power_rainfall_by_station,
)


def test_causal_nasa_power_lst_alignment_blocks_future_and_cross_partition() -> None:
    """Verify completed LST day D is blocked on day D and across chronological split boundaries."""
    rain_by_st, _ = load_nasa_power_rainfall_by_station()

    # On 2024-09-02 12:00 IST, latest completed day is 2024-09-01 (index 0), NOT 2024-09-02
    feats_midday = get_causal_nasa_power_features(rain_by_st, datetime(2024, 9, 2, 12, 0))
    assert feats_midday is not None
    # Nanded 2024-09-01 NASA POWER = 55.38 mm, 2024-08-31 = 19.30 mm
    assert feats_midday[0] == 55.38
    assert feats_midday[1] == 19.30

    # At 2024-09-02 00:00 IST (hour == 0), 2024-09-01 LST (~00:24 IST) is NOT yet complete -> uses 2024-08-31
    feats_midnight = get_causal_nasa_power_features(rain_by_st, datetime(2024, 9, 2, 0, 0))
    assert feats_midnight is not None
    assert feats_midnight[0] == 19.30

    # On 2024-01-03 12:00 IST, 7-day antecedent window would cross into 2023 (Val) -> must return None
    assert get_causal_nasa_power_features(rain_by_st, datetime(2024, 1, 3, 12, 0)) is None


def test_phase2k_outputs_and_no_improvement_verdict() -> None:
    """Verify Phase 2K CSV, JSON, and report preserve exact matched origins and NO_IMPROVEMENT."""
    res_path = DEFAULT_PHASE2K_DIR / "nanded_phase2k_rainfall_ablation_results.json"
    csv_path = DEFAULT_PHASE2K_DIR / "nanded_phase2k_ablation_metrics.csv"
    report_path = REPO_ROOT / "CRISISMIND_3_1_NANDED_PHASE_2K_RAINFALL_ABLATION_REPORT.md"

    assert res_path.exists()
    assert csv_path.exists()
    assert report_path.exists()

    data = json.loads(res_path.read_text(encoding="utf-8"))
    for h_key in ("t_plus_1h", "t_plus_6h", "t_plus_12h", "t_plus_24h"):
        hb = data["results_by_horizon"][h_key]
        c2_rmse = hb["subsets"]["test_all"]["configs"]["B_phase2h_c2"]["rmse_m"]
        c2r_rmse = hb["subsets"]["test_all"]["configs"]["C_c2_plus_nasa_rain"]["rmse_m"]
        # C2 + NASA Rain does not beat C2 on overall RMSE at any horizon
        assert c2r_rmse >= c2_rmse
        assert hb["uncertainty"]["overall_moving_block_48h"]["rmse_c2_minus_config_b"]["excludes_zero"] is False

    with csv_path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    # 4 horizons * 4 subsets * 3 configs = 48 rows
    assert len(rows) == 48

    report_txt = report_path.read_text(encoding="utf-8")
    assert "NO_IMPROVEMENT" in report_txt
    assert "353 m" in report_txt
