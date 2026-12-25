"""CrisisMind 3.1 — Phase 3C.1 Independent Geospatial Quality Audit Tests."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from backend.services.phase3c_geospatial_integration_v31 import NANDED_CORE_BBOX
from backend.services.phase3c1_quality_audit_v31 import (
    DEFAULT_PHASE3C1_DIR,
    REPO_ROOT,
    compute_bbox_overlap_pct,
)


def test_phase3c1_coverage_helper_detects_overlap_and_disjoint_tiles() -> None:
    """Verify bbox overlap logic detects both 100% 3x3-deg WorldCover overlap and 0% disjoint tiles."""
    # Actual N18E075 3x3-degree extent
    ov_actual = compute_bbox_overlap_pct(
        {"min_lon": 75.0, "max_lon": 78.0, "min_lat": 18.0, "max_lat": 21.0},
        NANDED_CORE_BBOX,
    )
    assert ov_actual["intersects"] is True
    assert ov_actual["core_coverage_pct"] == 100.0

    # Hypothetical 1x1-degree N18E075 extent would have 0% overlap
    ov_hypo = compute_bbox_overlap_pct(
        {"min_lon": 75.0, "max_lon": 76.0, "min_lat": 18.0, "max_lat": 19.0},
        NANDED_CORE_BBOX,
    )
    assert ov_hypo["intersects"] is False
    assert ov_hypo["core_coverage_pct"] == 0.0


def test_phase3c1_audit_outputs_and_worldcover_verification() -> None:
    """Verify Phase 3C.1 audit JSON, CSVs, DEM seam check, and WorldCover Nanded point sample."""
    audit_path = DEFAULT_PHASE3C1_DIR / "phase3c1_raster_coverage_audit.json"
    val_csv = DEFAULT_PHASE3C1_DIR / "phase3c1_layer_validity_register.csv"
    lulc_csv = DEFAULT_PHASE3C1_DIR / "phase3c1_corrected_landcover_summary.csv"
    sum_json = DEFAULT_PHASE3C1_DIR / "phase3c1_corrected_spatial_summary.json"
    report_path = REPO_ROOT / "CRISISMIND_3_1_PHASE_3C1_GEOGRAPHIC_QUALITY_REPORT.md"

    for p in (audit_path, val_csv, lulc_csv, sum_json, report_path):
        assert p.exists(), f"Missing Phase 3C.1 deliverable: {p}"

    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    assert audit["dem_seam_check_19_00N"]["combined_core_coverage_pct"] == 100.0
    assert audit["dem_seam_check_19_00N"]["seam_mean_abs_diff_m"] < 2.0
    assert audit["worldcover_mismatch_investigation"]["nanded_point_sample_19_15N_77_31E"].get("50") == 100

    val_rows = list(csv.DictReader(val_csv.open(encoding="utf-8")))
    assert len(val_rows) == 4
    assert "READY_WITH_LIMITATIONS" in report_path.read_text(encoding="utf-8")
