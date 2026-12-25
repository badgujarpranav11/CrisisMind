"""CrisisMind 3.1 — Phase 3F Location & Administrative Boundary Validation Tests."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from backend.services.phase3b_geospatial_acquisition_v31 import compute_sha256_and_size
from backend.services.phase3f_location_validation_v31 import DEFAULT_PHASE3F_DIR, REPO_ROOT


def test_phase3f_deliverables_and_checksums() -> None:
    """Verify Phase 3F CSVs, JSONs, manifest checksums, and report verdict."""
    manifest_path = DEFAULT_PHASE3F_DIR / "phase3f_processing_manifest.json"
    report_path = REPO_ROOT / "CRISISMIND_3_1_PHASE_3F_LOCATION_AND_BOUNDARY_VALIDATION_REPORT.md"
    assert manifest_path.exists()
    assert report_path.exists()
    assert (DEFAULT_PHASE3F_DIR / "README.md").exists()

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    for key, info in manifest["outputs"].items():
        p = Path(info["path"])
        assert p.exists(), f"Missing Phase 3F output {key}: {p}"
        assert compute_sha256_and_size(p)["sha256"] == info["sha256"]

    assert "MORE_OFFICIAL_GEOGRAPHIC_DATA_REQUIRED" in report_path.read_text(encoding="utf-8")


def test_phase3f_coordinate_status_and_ambiguous_name_handling() -> None:
    """Verify strict status codes, ambiguous Hasnaal detection, and zero guessed coordinates."""
    coord_rows = list(csv.DictReader((DEFAULT_PHASE3F_DIR / "phase3f_coordinate_validation.csv").open(encoding="utf-8")))
    assert len(coord_rows) == 22

    allowed = {
        "VERIFIED_OFFICIAL",
        "VERIFIED_SECONDARY",
        "AMBIGUOUS_NAME",
        "COORDINATE_NOT_FOUND",
        "BOUNDARY_REVIEW_REQUIRED",
    }
    for r in coord_rows:
        assert r["validation_status"] in allowed
        if r["validation_status"] in ("VERIFIED_OFFICIAL", "VERIFIED_SECONDARY"):
            assert r["latitude"].strip() != "" and r["longitude"].strip() != ""
        else:
            assert r["latitude"].strip() == "" and r["longitude"].strip() == ""

    hasnaal = next(r for r in coord_rows if r["location_id"] == "LOC_HASNAAL")
    assert hasnaal["validation_status"] == "AMBIGUOUS_NAME"

    vishnupuri = next(r for r in coord_rows if r["location_id"] == "LOC_VISHNUPURI_SCVP")
    assert vishnupuri["validation_status"] == "BOUNDARY_REVIEW_REQUIRED"

    summary = json.loads((DEFAULT_PHASE3F_DIR / "phase3f_geographic_coverage_summary.json").read_text(encoding="utf-8"))
    assert summary["spatial_overlay_eligible_locations"] == 5
    assert summary["newly_verified_lgd_admin_ids"] == 4
