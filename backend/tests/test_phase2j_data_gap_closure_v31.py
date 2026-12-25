"""CrisisMind 3.1 — Phase 2J Real-World Hydrological Data Gap Closure Tests."""

from __future__ import annotations

import csv
import json

from backend.services.phase2j_data_gap_audit_v31 import (
    DEFAULT_PHASE2J_DIR,
    EXPECTED_DAYS_2014_2025,
    REPO_ROOT,
    audit_cwc_gauge_datums,
    validate_nasa_power_daily_series,
)


def test_nasa_power_validation_rejects_missing_sentinel_without_zero_imputation() -> None:
    """Ensure -999 missing sentinels are counted as missing and never treated as 0.0 mm."""
    sample = {"20240101": 0.0, "20240102": -999.0, "20240103": 12.5}
    res = validate_nasa_power_daily_series(sample, expected_start="20240101", expected_end="20240103")
    assert res["expected_days"] == 3
    assert res["valid_days"] == 2
    assert res["missing_days_count"] == 1
    assert res["missing_dates_sample"] == ["2024-01-02"]
    assert res["explicit_zero_mm_days"] == 1
    assert res["passed"] is False


def test_acquired_nasa_power_dataset_and_manifest_integrity() -> None:
    """Verify acquired NASA POWER 2014-2025 CSV, manifest, and explicit zero-mm dry-day counts."""
    manifest_path = DEFAULT_PHASE2J_DIR / "manifests" / "nasa_power_manifest.json"
    csv_path = DEFAULT_PHASE2J_DIR / "processed" / "nasa_power_godavari_daily_precip_2014_2025.csv"
    assert manifest_path.exists()
    assert csv_path.exists()

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["ssl_verification"] == "standard_verify_true"
    assert manifest["total_processed_rows"] == EXPECTED_DAYS_2014_2025 * 4
    for st in ("Nanded", "Dhalegaon", "Gangakhed_WL", "Zari"):
        st_val = manifest["station_validation"][st]
        assert st_val["passed"] is True
        assert st_val["missing_days_count"] == 0
        assert st_val["explicit_zero_mm_days"] > 2000

    with csv_path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == EXPECTED_DAYS_2014_2025 * 4


def test_gauge_datum_audit_preserves_metadata_conflicts() -> None:
    """Verify Dhalegaon and Gangakhed datum conflicts are flagged without auto-correction."""
    datums = audit_cwc_gauge_datums()
    assert datums["Nanded"]["datum_consistent"] is True
    assert datums["Dhalegaon"]["datum_consistent"] is False
    assert datums["Gangakhed W/L Station"]["datum_consistent"] is False
    assert datums["Zari"]["datum_consistent"] is True


def test_phase2j_report_and_audit_json_exist() -> None:
    """Verify Phase 2J audit JSON and report exist with honest reservoir blocker."""
    audit_path = DEFAULT_PHASE2J_DIR / "phase2j_data_gap_audit.json"
    report_path = REPO_ROOT / "CRISISMIND_3_1_NANDED_PHASE_2J_DATA_GAP_CLOSURE_REPORT.md"
    assert audit_path.exists()
    assert report_path.exists()

    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    assert audit["ready_for_new_experiment"] is False
    report_txt = report_path.read_text(encoding="utf-8")
    assert "NASA POWER" in report_txt
    assert "Vishnupuri" in report_txt
