"""CrisisMind 3.1 — Phase 3H Alternative Data Acquisition & Continuity Tests."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from backend.services.phase3b_geospatial_acquisition_v31 import compute_sha256_and_size
from backend.services.phase3h_alternative_acquisition_v31 import DEFAULT_PHASE3H_DIR, REPO_ROOT


def test_phase3h_deliverables_checksums_and_verdict() -> None:
    """Verify Phase 3H CSVs, JSONs, SHA-256 manifest, and FORMAL_DATA_REQUEST_REQUIRED verdict."""
    manifest_path = DEFAULT_PHASE3H_DIR / "phase3h_processing_manifest.json"
    report_path = REPO_ROOT / "CRISISMIND_3_1_PHASE_3H_ALTERNATIVE_DATA_ACQUISITION_REPORT.md"
    assert manifest_path.exists()
    assert report_path.exists()
    assert (DEFAULT_PHASE3H_DIR / "README.md").exists()

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    for key, info in manifest["outputs"].items():
        p = Path(info["path"])
        assert p.exists(), f"Missing Phase 3H output {key}: {p}"
        assert compute_sha256_and_size(p)["sha256"] == info["sha256"]

    assert "FORMAL_DATA_REQUEST_REQUIRED" in report_path.read_text(encoding="utf-8")


def test_phase3h_uncertainty_and_request_registers() -> None:
    """Verify all 17 unresolved locations are excluded from spatial analysis and 0 requests were sent."""
    alt_rows = list(csv.DictReader((DEFAULT_PHASE3H_DIR / "phase3h_alternative_source_register.csv").open(encoding="utf-8")))
    req_rows = list(csv.DictReader((DEFAULT_PHASE3H_DIR / "phase3h_data_request_register.csv").open(encoding="utf-8")))
    unc_rows = list(csv.DictReader((DEFAULT_PHASE3H_DIR / "phase3h_geographic_uncertainty_register.csv").open(encoding="utf-8")))
    cont = json.loads((DEFAULT_PHASE3H_DIR / "phase3h_research_continuity_assessment.json").read_text(encoding="utf-8"))

    assert len(alt_rows) == 5
    assert all(r["acquired_in_phase3h"] == "False" for r in alt_rows)
    assert len(req_rows) == 4
    assert all(r["submitted"] == "False" for r in req_rows)
    assert len(unc_rows) == 17
    assert all(r["included_in_current_spatial_analysis"] == "False" for r in unc_rows)
    assert cont["verified_locations_count"] == 5
    assert cont["excluded_unresolved_locations_count"] == 17
