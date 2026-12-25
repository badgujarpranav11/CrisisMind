"""CrisisMind 3.1 (Phase 2C) — Tests for Controlled Nanded CWC Cleaning Workflow.

Verifies deterministic cleaning behavior on isolated temporary CSV fixtures as well as
read-only integrity, traceability, and checksum preservation for Phase 2B/2C Nanded files.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

from scripts.clean_nanded_flood_data_v31 import (
    clean_nanded_flood_data,
    compute_sha256_and_size,
)

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
RAW_1991_2020 = REPO_ROOT / "backend" / "data" / "real_world" / "raw" / "rwl_manual_hr_cwc_006_1991_2020.csv"
RAW_2021_2025 = REPO_ROOT / "backend" / "data" / "real_world" / "raw" / "rwl_manual_hr_cwc_006_2021_2025.csv"
PROC_INPUT = REPO_ROOT / "backend" / "data" / "real_world" / "processed" / "cwc_nanded_manual_hourly_2014_2025.csv"
CLEANED_CSV = REPO_ROOT / "backend" / "data" / "real_world" / "processed" / "cwc_nanded_2014_2025_cleaned.csv"
DUP_AUDIT_CSV = REPO_ROOT / "backend" / "data" / "real_world" / "processed" / "cwc_nanded_duplicate_audit.csv"
FLAGS_CSV = REPO_ROOT / "backend" / "data" / "real_world" / "processed" / "cwc_nanded_quality_flags.csv"
SUMMARY_JSON = REPO_ROOT / "backend" / "data" / "real_world" / "processed" / "cwc_nanded_cleaning_summary.json"

CWC_HEADERS = [
    "SlNo",
    "Station",
    "Agency",
    "State LGD Code",
    "State",
    "District LGD Code",
    "District",
    "Tehsil",
    "Block",
    "Village",
    "River",
    "Basin",
    "Tributary",
    "Subtributary",
    "SubSubtributary",
    "Local River",
    "Latitude",
    "Longitude",
    "Is_DischargeDataAvailable",
    "RL_of_zeroGauge",
    "MeanSeaLevel",
    "Data Acquisition Time",
    "River Water Level Manual Hourly (meter)",
    "source_split",
    "source_resource_id",
]


def _make_row(slno: str, ts: str, wl: str) -> list[str]:
    return [
        slno, "Nanded", "CWC", "27", "Maharashtra", "485", "Nanded", "NANDED", "-", "-",
        "Godavari", "Godavari", "-", "-", "-", "Godavari", "19.15000000", "77.31000000",
        "Yes", "340.5000", "340.50", ts, wl, "1991_2020", "test-fixture-only",
    ]


def _write_fixture_csv(path: Path, rows: list[list[str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(CWC_HEADERS)
        writer.writerows(rows)


def test_real_raw_and_processed_inputs_unchanged_and_traceable() -> None:
    """Actual Phase 2B raw/processed inputs remain unaltered and Phase 2C outputs match 1:1 traceability."""
    assert RAW_1991_2020.exists()
    assert RAW_2021_2025.exists()
    assert PROC_INPUT.exists()
    assert CLEANED_CSV.exists()
    assert DUP_AUDIT_CSV.exists()
    assert FLAGS_CSV.exists()
    assert SUMMARY_JSON.exists()

    # Exact Phase 2B input checksums preserved
    assert compute_sha256_and_size(RAW_1991_2020)["sha256"] == "c69d4af06bccad68d6a56a245dae181fa5592d3d3e749c6cd4b7a90c6a582ac5"
    assert compute_sha256_and_size(RAW_2021_2025)["sha256"] == "bdb8ea311619afc850aa1a14c5db55aadef6ea31797ac82138a5f409a07806dc"
    assert compute_sha256_and_size(PROC_INPUT)["sha256"] == "f6a09f82af0528ed1ad69b320e3759873138f491e286884154d006425a74ed55"

    summary = json.loads(SUMMARY_JSON.read_text(encoding="utf-8"))
    assert summary["counts"]["input_rows"] == 53702
    assert summary["counts"]["cleaned_output_rows"] == 53702
    assert summary["counts"]["duplicate_timestamp_groups"] == 2489
    assert summary["counts"]["identical_duplicate_groups"] == 2166
    assert summary["counts"]["conflicting_duplicate_groups"] == 323
    assert summary["counts"]["datum_review_required_rows"] == 61


def test_duplicate_classification_never_averages_conflicts(tmp_path: Path) -> None:
    """Identical and conflicting duplicates are separated cleanly; conflicts keep all raw measurements unaveraged."""
    in_csv = tmp_path / "input_dups.csv"
    rows = [
        _make_row("1", "01-07-2016 08:00", "343.10"),
        _make_row("2", "01-07-2016 08:00", "343.1"),   # Numerically identical
        _make_row("3", "25-09-2016 08:00", "343.32"),
        _make_row("4", "25-09-2016 08:00", "348.80"),  # Conflicting (mean would be 346.06 - must never appear)
    ]
    _write_fixture_csv(in_csv, rows)
    before_bytes = in_csv.read_bytes()

    summary = clean_nanded_flood_data(in_csv, tmp_path / "out")
    assert in_csv.read_bytes() == before_bytes
    assert summary["counts"]["input_rows"] == 4
    assert summary["counts"]["cleaned_output_rows"] == 4
    assert summary["counts"]["identical_duplicate_groups"] == 1
    assert summary["counts"]["conflicting_duplicate_groups"] == 1

    with (tmp_path / "out" / "cwc_nanded_2014_2025_cleaned.csv").open(encoding="utf-8") as f:
        out_rows = list(csv.DictReader(f))
    assert [r["source_row_index"] for r in out_rows] == ["1", "2", "3", "4"]
    assert out_rows[0]["duplicate_classification"] == "IDENTICAL_DUPLICATE_PRIMARY"
    assert out_rows[1]["duplicate_classification"] == "IDENTICAL_DUPLICATE_REDUNDANT"
    assert out_rows[2]["duplicate_classification"] == "CONFLICTING_DUPLICATE"
    assert out_rows[3]["duplicate_classification"] == "CONFLICTING_DUPLICATE"
    assert out_rows[2]["River Water Level Manual Hourly (meter)"] == "343.32"
    assert out_rows[3]["River Water Level Manual Hourly (meter)"] == "348.80"

    with (tmp_path / "out" / "cwc_nanded_duplicate_audit.csv").open(encoding="utf-8") as f:
        audit_rows = list(csv.DictReader(f))
    assert len(audit_rows) == 2
    assert audit_rows[1]["duplicate_classification"] == "CONFLICTING_DUPLICATE"
    assert "343.32 | 348.80" == audit_rows[1]["measurement_values"]
    assert "346.06" not in audit_rows[1]["measurement_values"]


def test_mixed_datum_flagged_without_auto_conversion(tmp_path: Path) -> None:
    """Low values (< RL_of_zeroGauge) remain flagged DATUM_REVIEW_REQUIRED with empty converted_water_level_m."""
    in_csv = tmp_path / "input_datum.csv"
    rows = [
        _make_row("1", "01-03-2017 08:00", "2.84"),
        _make_row("2", "01-03-2017 08:00", "343.34"),
        _make_row("3", "01-03-2017 13:00", "343.34"),
    ]
    _write_fixture_csv(in_csv, rows)
    clean_nanded_flood_data(in_csv, tmp_path / "out")

    with (tmp_path / "out" / "cwc_nanded_2014_2025_cleaned.csv").open(encoding="utf-8") as f:
        out_rows = list(csv.DictReader(f))

    assert out_rows[0]["datum_review_status"] == "DATUM_REVIEW_REQUIRED"
    assert "SUSPECTED_MIXED_DATUM" in out_rows[0]["quality_flags"]
    assert out_rows[0]["River Water Level Manual Hourly (meter)"] == "2.84"
    assert out_rows[0]["converted_water_level_m"] == ""


def test_missing_invalid_timestamps_negatives_and_seasonal_cadence(tmp_path: Path) -> None:
    """Missing values, invalid timestamps, non-numeric/negative levels, and seasonal intervals work accurately."""
    in_csv = tmp_path / "input_quality.csv"
    rows = [
        _make_row("1", "01-01-2020 08:00", "342.10"),
        _make_row("2", "01-01-2020 13:00", "342.12"),  # Expected non-monsoon 5h step (NO irregular flag)
        _make_row("3", "01-01-2020 18:00", ""),        # Missing measurement - not fabricated
        _make_row("4", "02-01-2020 08:00", "abc"),     # Expected 14h step + non-numeric value
        _make_row("5", "not-a-timestamp", "342.15"),   # Invalid timestamp preserved safely
        _make_row("6", "", "342.16"),                  # Missing timestamp preserved safely
        _make_row("7", "05-01-2020 08:00", "-1.25"),   # Negative measurement + long gap (> 48h non-monsoon)
    ]
    _write_fixture_csv(in_csv, rows)
    summary = clean_nanded_flood_data(in_csv, tmp_path / "out")

    assert summary["counts"]["input_rows"] == 7
    assert summary["counts"]["cleaned_output_rows"] == 7

    with (tmp_path / "out" / "cwc_nanded_2014_2025_cleaned.csv").open(encoding="utf-8") as f:
        out_rows = list(csv.DictReader(f))

    # Non-monsoon 5h step must be expected, not flagged irregular
    assert out_rows[1]["sampling_regime"] == "EXPECTED_NON_MONSOON_TRI_DAILY"
    assert out_rows[1]["quality_flags"] == "OK"

    # Missing value left empty without interpolation
    assert "MISSING_WATER_LEVEL" in out_rows[2]["quality_flags"]
    assert out_rows[2]["water_level_numeric_m"] == ""

    # Non-numeric value flagged cleanly while 14h non-monsoon transition isn't treated as irregular
    assert "NON_NUMERIC_MEASUREMENT" in out_rows[3]["quality_flags"]
    assert "IRREGULAR_SAMPLING_INTERVAL" not in out_rows[3]["quality_flags"]

    # Invalid & missing timestamps retained with flags and original strings intact
    assert "INVALID_TIMESTAMP" in out_rows[4]["quality_flags"]
    assert out_rows[4]["original_timestamp_str"] == "not-a-timestamp"
    assert "MISSING_TIMESTAMP" in out_rows[5]["quality_flags"]

    # Negative measurement + non-monsoon >48h long gap
    assert "NEGATIVE_MEASUREMENT" in out_rows[6]["quality_flags"]
    assert "LONG_OBSERVATION_GAP" in out_rows[6]["quality_flags"]


def test_deterministic_repeated_runs_produce_identical_outputs(tmp_path: Path) -> None:
    """Two consecutive cleaning runs on the same input produce byte-for-byte identical outputs."""
    in_csv = tmp_path / "input_det.csv"
    rows = [
        _make_row("1", "01-08-2021 00:00", "345.10"),
        _make_row("2", "01-08-2021 01:00", "345.20"),
        _make_row("3", "01-08-2021 01:00", "345.20"),
        _make_row("4", "05-08-2021 00:00", "346.00"),
    ]
    _write_fixture_csv(in_csv, rows)

    dir1 = tmp_path / "run1"
    dir2 = tmp_path / "run2"
    sum1 = clean_nanded_flood_data(in_csv, dir1)
    sum2 = clean_nanded_flood_data(in_csv, dir2)

    # All three CSV deliverables must be byte-for-byte identical across different output directories.
    for key in ("cleaned_csv", "duplicate_audit_csv", "quality_flags_csv"):
        assert sum1["outputs"][key]["sha256"] == sum2["outputs"][key]["sha256"]
        assert Path(sum1["outputs"][key]["path"]).read_bytes() == Path(sum2["outputs"][key]["path"]).read_bytes()

    # Re-running into the same directory must also produce byte-for-byte identical summary JSON and all outputs.
    sum1_repeat = clean_nanded_flood_data(in_csv, dir1)
    for key in ("cleaned_csv", "duplicate_audit_csv", "quality_flags_csv", "cleaning_summary_json"):
        assert sum1["outputs"][key]["sha256"] == sum1_repeat["outputs"][key]["sha256"]
        assert Path(sum1["outputs"][key]["path"]).read_bytes() == Path(sum1_repeat["outputs"][key]["path"]).read_bytes()
