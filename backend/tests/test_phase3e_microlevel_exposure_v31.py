"""CrisisMind 3.1 — Phase 3E Micro-Level Geographic Exposure Assessment Tests."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from backend.services.phase3b_geospatial_acquisition_v31 import compute_sha256_and_size
from backend.services.phase3e_microlevel_exposure_v31 import DEFAULT_PHASE3E_DIR, REPO_ROOT


def test_phase3e_deliverables_checksums_and_boundary_honesty() -> None:
    """Verify Phase 3E outputs, SHA-256 manifest, and honest boundary unavailability."""
    manifest_path = DEFAULT_PHASE3E_DIR / "phase3e_processing_manifest.json"
    report_path = REPO_ROOT / "CRISISMIND_3_1_PHASE_3E_MICROLEVEL_EXPOSURE_REPORT.md"
    assert manifest_path.exists()
    assert report_path.exists()
    assert (DEFAULT_PHASE3E_DIR / "README.md").exists()

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    for key, info in manifest["outputs"].items():
        p = Path(info["path"])
        assert p.exists(), f"Missing Phase 3E output {key}: {p}"
        assert compute_sha256_and_size(p)["sha256"] == info["sha256"]

    bnd_rows = list(csv.DictReader((DEFAULT_PHASE3E_DIR / "phase3e_boundary_source_register.csv").open(encoding="utf-8")))
    assert len(bnd_rows) == 3
    assert all(r["polygon_acquired"] == "False" for r in bnd_rows)
    assert "READY_WITH_LIMITATIONS" in report_path.read_text(encoding="utf-8")


def test_phase3e_coordinate_validation_and_overlay_counts() -> None:
    """Verify 5 verified gauge overlays and 17 honest skipped locations without interpolation."""
    val_rows = list(csv.DictReader((DEFAULT_PHASE3E_DIR / "phase3e_location_validation.csv").open(encoding="utf-8")))
    exp_rows = list(csv.DictReader((DEFAULT_PHASE3E_DIR / "phase3e_location_exposure_summary.csv").open(encoding="utf-8")))
    assert len(val_rows) == 22
    assert len(exp_rows) == 22

    overlaid = [r for r in exp_rows if r["overlay_status"] == "COMPUTED_LOCAL_BUFFER_OVERLAY"]
    skipped = [r for r in exp_rows if r["overlay_status"] == "SKIPPED_NO_VERIFIED_COORDINATES_OR_BOUNDARY"]
    assert len(overlaid) == 5
    assert len(skipped) == 17

    nanded = next(r for r in overlaid if r["location_id"] == "LOC_NANDED_OLD_BRIDGE")
    assert 350.0 < float(nanded["point_elevation_m"]) < 370.0
    assert 50.0 < float(nanded["buf1km_built_up_pct"]) < 60.0
    assert float(nanded["est_pop_3x3km_window"]) > 100000.0
