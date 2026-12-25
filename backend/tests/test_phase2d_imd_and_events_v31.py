"""CrisisMind 3.1 — Phase 2D IMD Rainfall & Nanded Flood-Event Evidence Tests.

All unit-level rainfall fixtures in this file are strictly labeled TEST DATA ONLY
in memory / temporary directories and never written to production or real_world paths.
"""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path

import pytest

from backend.scripts.prepare_imd_rainfall_and_events_v31 import (
    IMD_ACCUMULATION_WINDOW,
    REPO_ROOT,
    aggregate_district_daily_rainfall,
    check_earth_engine_access,
    enumerate_imd_grid_cells,
    validate_event_evidence_and_register,
    write_rainfall_blocker_artifacts,
)


def _make_test_grid_row(
    cell_id: str,
    lat: float,
    lon: float,
    date_str: str,
    rainfall_mm: str | float | None,
    *,
    units: str = "mm",
    is_synthetic: str = "false",
    accumulation_window: str = IMD_ACCUMULATION_WINDOW,
) -> dict:
    """TEST DATA ONLY — constructs an in-memory IMD pixel row for unit tests."""
    return {
        "grid_cell_id": cell_id,
        "pixel_center_lat": lat,
        "pixel_center_lon": lon,
        "date_ist_ending_0830": date_str,
        "rainfall_mm": rainfall_mm,
        "units": units,
        "accumulation_window": accumulation_window,
        "is_synthetic": is_synthetic,
        "fixture_tag": "TEST_DATA_ONLY",
    }


def test_earth_engine_blocker_is_fail_closed_and_creates_no_fake_csvs(tmp_path: Path) -> None:
    """Missing SDK or credentials produces SOURCE_VERIFIED_ACCESS_BLOCKED and no empty CSV datasets."""
    missing_creds = tmp_path / "no_creds" / "credentials"
    status = check_earth_engine_access(
        ee_module_checker=lambda: False,
        credentials_path=missing_creds,
        env={},
    )
    assert status["status"] == "SOURCE_VERIFIED_ACCESS_BLOCKED"
    assert status["access_verified"] is False
    assert status["ee_sdk_installed"] is False
    assert status["credentials_file_exists"] is False
    assert len(status["blockers"]) == 2

    rainfall_dir = tmp_path / "rainfall"
    artifacts = write_rainfall_blocker_artifacts(rainfall_dir, status)
    assert Path(artifacts["blocker_json"]["path"]).exists()
    assert Path(artifacts["blocker_md"]["path"]).exists()
    # Must NOT create empty or fabricated rainfall CSVs
    assert not (rainfall_dir / "imd_nanded_grid_daily_2014_2025.csv").exists()
    assert not (rainfall_dir / "imd_nanded_district_daily_2014_2025.csv").exists()
    assert not (rainfall_dir / "imd_rainfall_provenance.json").exists()

    blocker_payload = json.loads(Path(artifacts["blocker_json"]["path"]).read_text(encoding="utf-8"))
    assert blocker_payload["data_extracted"] is False
    assert blocker_payload["synthetic_fallback_used"] is False
    assert blocker_payload["spatial_scope_target"]["bounding_box_grid_cells_count"] == 56


def test_imd_grid_cell_ids_traceable_for_nanded() -> None:
    """Nanded 0.25-degree bounding box enumerates 56 traceable pixel IDs incl. CWC Nanded cell."""
    cells = enumerate_imd_grid_cells()
    assert len(cells) == 56
    ids = {c["grid_cell_id"]: c for c in cells}
    assert "IMD_025DEG_19p25N_77p25E" in ids
    station_cell = ids["IMD_025DEG_19p25N_77p25E"]
    assert station_cell["pixel_center_lat"] == 19.25
    assert station_cell["pixel_center_lon"] == 77.25
    # Verify CWC Nanded station (19.15, 77.31) falls strictly inside this pixel's +/-0.125° bounds
    b = station_cell["cell_bounds"]
    assert b["south"] <= 19.15 <= b["north"]
    assert b["west"] <= 77.31 <= b["east"]


def test_synthetic_negative_wrong_unit_and_missing_window_rejected() -> None:
    """Synthetic rainfall, negative values, non-mm units, and missing accumulation window are rejected."""
    with pytest.raises(ValueError, match="is_synthetic=true"):
        aggregate_district_daily_rainfall(
            [_make_test_grid_row("IMD_025DEG_19p25N_77p25E", 19.25, 77.25, "2016-09-25", 12.0, is_synthetic="true")]
        )

    with pytest.raises(ValueError, match="negative rainfall"):
        aggregate_district_daily_rainfall(
            [_make_test_grid_row("IMD_025DEG_19p25N_77p25E", 19.25, 77.25, "2016-09-25", -0.5)]
        )

    with pytest.raises(ValueError, match="unsupported rainfall unit"):
        aggregate_district_daily_rainfall(
            [_make_test_grid_row("IMD_025DEG_19p25N_77p25E", 19.25, 77.25, "2016-09-25", 10.0, units="inches")]
        )

    with pytest.raises(ValueError, match="08:30 IST"):
        aggregate_district_daily_rainfall(
            [
                _make_test_grid_row(
                    "IMD_025DEG_19p25N_77p25E",
                    19.25,
                    77.25,
                    "2016-09-25",
                    10.0,
                    accumulation_window="00:00 UTC to 00:00 UTC",
                )
            ]
        )


def test_reproducible_district_aggregation_preserves_missingness() -> None:
    """Cosine-lat area-weighted district aggregation is deterministic and never fills missing days."""
    rows = [
        _make_test_grid_row("IMD_025DEG_19p00N_77p25E", 19.00, 77.25, "2016-09-25", 40.0),
        _make_test_grid_row("IMD_025DEG_19p25N_77p25E", 19.25, 77.25, "2016-09-25", 80.0),
        # Day 2 has one missing grid cell and one valid cell — missing cell must NOT be filled with 0
        _make_test_grid_row("IMD_025DEG_19p00N_77p25E", 19.00, 77.25, "2016-09-26", None),
        _make_test_grid_row("IMD_025DEG_19p25N_77p25E", 19.25, 77.25, "2016-09-26", 50.0),
        # Day 3 has all missing — district value must remain blank ""
        _make_test_grid_row("IMD_025DEG_19p00N_77p25E", 19.00, 77.25, "2016-09-27", ""),
        _make_test_grid_row("IMD_025DEG_19p25N_77p25E", 19.25, 77.25, "2016-09-27", ""),
    ]
    expected_cells = ["IMD_025DEG_19p00N_77p25E", "IMD_025DEG_19p25N_77p25E"]

    res1, audit1 = aggregate_district_daily_rainfall(rows, expected_cell_ids=expected_cells)
    res2, audit2 = aggregate_district_daily_rainfall(list(reversed(rows)), expected_cell_ids=expected_cells)
    assert res1 == res2
    assert audit1 == audit2

    w1 = math.cos(math.radians(19.00))
    w2 = math.cos(math.radians(19.25))
    expected_d1 = round((40.0 * w1 + 80.0 * w2) / (w1 + w2), 4)
    assert float(res1[0]["district_rainfall_mm"]) == pytest.approx(expected_d1, abs=1e-4)
    assert res1[0]["units"] == "mm"
    assert res1[0]["timezone"] == "Asia/Kolkata"
    assert "08:30 IST" in res1[0]["accumulation_window"]
    assert res1[0]["label_policy"] == "INPUT_FEATURE_ONLY_NOT_FLOOD_LABEL"

    # Day 2 averages only valid cell (50.0) and reports missing_grid_cells=1
    assert float(res1[1]["district_rainfall_mm"]) == pytest.approx(50.0, abs=1e-4)
    assert res1[1]["valid_grid_cells"] == 1
    assert res1[1]["missing_grid_cells"] == 1

    # Day 3 leaves missing day empty rather than inventing 0.0 mm
    assert res1[2]["district_rainfall_mm"] == ""
    assert res1[2]["valid_grid_cells"] == 0
    assert res1[2]["missing_grid_cells"] == 2


def test_real_event_evidence_and_source_register_integrity() -> None:
    """Verify actual Phase 2D Nanded event CSV & JSON register pass strict traceability checks."""
    events_dir = REPO_ROOT / "backend" / "data" / "real_world" / "events"
    evidence_csv = events_dir / "nanded_flood_event_evidence.csv"
    register_json = events_dir / "nanded_event_source_register.json"

    summary = validate_event_evidence_and_register(evidence_csv, register_json)
    assert summary["total_events"] == 12
    assert summary["registered_sources_count"] == 10
    assert summary["classification_counts"]["UNVERIFIED_EVENT_CANDIDATE"] == 5

    # Explicitly confirm September 2016 candidate is NOT falsely marked confirmed
    with evidence_csv.open(encoding="utf-8", newline="") as f:
        rows = {row["event_id"]: row for row in csv.DictReader(f)}
    sep16 = rows["NANDED_2016_09_CANDIDATE"]
    assert sep16["confidence_classification"] == "UNVERIFIED_EVENT_CANDIDATE"
    assert sep16["actual_flood_impact_confirmed"] == "false"
    assert sep16["cwc_nanded_peak_m"] == "349.90"


def test_event_validator_blocks_unverified_event_marked_confirmed(tmp_path: Path) -> None:
    """Validator rejects UNVERIFIED_EVENT_CANDIDATE if actual_flood_impact_confirmed=true or unknown source_id."""
    reg_path = tmp_path / "register.json"
    reg_path.write_text(json.dumps({"sources": [{"source_id": "SRC_TEST"}]}), encoding="utf-8")

    bad_csv = tmp_path / "events.csv"
    bad_csv.write_text(
        "event_id,location,date_or_range,river_or_affected_area,source_id,source_org,"
        "source_document_or_url,document_page_or_section,evidence_type,confidence_classification,"
        "actual_flood_impact_confirmed\n"
        "EV_1,Nanded,2016-09,Godavari,SRC_TEST,Org,https://example.invalid,p. 1,test,"
        "UNVERIFIED_EVENT_CANDIDATE,true\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="cannot have actual_flood_impact_confirmed=true"):
        validate_event_evidence_and_register(bad_csv, reg_path)

    bad_src_csv = tmp_path / "events_bad_src.csv"
    bad_src_csv.write_text(
        "event_id,location,date_or_range,river_or_affected_area,source_id,source_org,"
        "source_document_or_url,document_page_or_section,evidence_type,confidence_classification,"
        "actual_flood_impact_confirmed\n"
        "EV_2,Nanded,2016-09,Godavari,SRC_MISSING,Org,https://example.invalid,p. 1,test,"
        "UNVERIFIED_EVENT_CANDIDATE,false\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="unknown source_id"):
        validate_event_evidence_and_register(bad_src_csv, reg_path)


def test_actual_repo_rainfall_blocker_files_match_environment() -> None:
    """Committed Phase 2D blocker artifacts accurately report access block and absence of fabricated CSVs."""
    rainfall_dir = REPO_ROOT / "backend" / "data" / "real_world" / "rainfall"
    assert (rainfall_dir / "IMD_RAINFALL_BLOCKER_REPORT.md").exists()
    status_path = rainfall_dir / "imd_rainfall_blocker_status.json"
    assert status_path.exists()
    data = json.loads(status_path.read_text(encoding="utf-8"))
    assert data["extraction_status"] == "SOURCE_VERIFIED_ACCESS_BLOCKED"
    assert data["data_extracted"] is False
    assert data["synthetic_fallback_used"] is False
    assert not (rainfall_dir / "imd_nanded_grid_daily_2014_2025.csv").exists()
    assert not (rainfall_dir / "imd_nanded_district_daily_2014_2025.csv").exists()
