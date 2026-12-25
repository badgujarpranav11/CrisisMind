"""CrisisMind 3.1 — Phase 3G Official Geographic Data Acquisition Tests."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from backend.services.phase3b_geospatial_acquisition_v31 import compute_sha256_and_size
from backend.services.phase3g_official_acquisition_v31 import DEFAULT_PHASE3G_DIR, REPO_ROOT


def test_phase3g_manifest_checksums_and_source_probes() -> None:
    """Verify Phase 3G deliverables, SHA-256 checksums, and 8 official source probes."""
    manifest_path = DEFAULT_PHASE3G_DIR / "phase3g_acquisition_manifest.json"
    report_path = REPO_ROOT / "CRISISMIND_3_1_PHASE_3G_OFFICIAL_GEOGRAPHIC_DATA_REPORT.md"
    assert manifest_path.exists()
    assert report_path.exists()
    assert (DEFAULT_PHASE3G_DIR / "README.md").exists()

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    for key, info in manifest["outputs"].items():
        p = Path(info["path"])
        assert p.exists(), f"Missing Phase 3G output {key}: {p}"
        assert compute_sha256_and_size(p)["sha256"] == info["sha256"]

    src_rows = list(csv.DictReader((DEFAULT_PHASE3G_DIR / "phase3g_official_source_register.csv").open(encoding="utf-8")))
    assert len(src_rows) == 8
    assert "MORE_OFFICIAL_GEOGRAPHIC_DATA_REQUIRED" in report_path.read_text(encoding="utf-8")


def test_phase3g_coordinate_validation_and_boundary_honesty() -> None:
    """Verify exact counts: 0 new coords, 5 total verified, 17 unresolved, 0 fabricated boundaries."""
    cval = json.loads((DEFAULT_PHASE3G_DIR / "phase3g_coordinate_validation.json").read_text(encoding="utf-8"))
    assert cval["new_verified_coordinates_count"] == 0
    assert cval["total_verified_coordinates_count"] == 5
    assert cval["official_admin_ids_resolved_count"] == 4
    assert cval["official_boundary_files_acquired_count"] == 0
    assert cval["approximate_digitized_boundaries_count"] == 0
    assert cval["locations_still_unresolved_count"] == 17

    for vc in cval["verified_coordinates"]:
        assert vc["crs"] == "EPSG:4326"
        assert vc["in_nanded_range"] is True

    bnd_rows = list(csv.DictReader((DEFAULT_PHASE3G_DIR / "phase3g_boundary_inventory.csv").open(encoding="utf-8")))
    assert len(bnd_rows) == 4
    assert all(b["official_file_acquired"] == "False" for b in bnd_rows)
