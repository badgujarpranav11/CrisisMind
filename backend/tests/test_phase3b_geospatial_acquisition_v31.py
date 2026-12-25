"""CrisisMind 3.1 — Phase 3B Geospatial Dataset Acquisition Tests."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from backend.services.phase3b_geospatial_acquisition_v31 import (
    DEFAULT_PHASE3B_DIR,
    REPO_ROOT,
    compute_sha256_and_size,
    inspect_geotiff_metadata,
)


def test_phase3b_register_manifest_and_checksums() -> None:
    """Verify all acquired Phase 3B files exist and match their recorded SHA-256 digests."""
    reg_path = DEFAULT_PHASE3B_DIR / "phase3b_dataset_register.csv"
    man_path = DEFAULT_PHASE3B_DIR / "phase3b_acquisition_manifest.json"
    audit_path = DEFAULT_PHASE3B_DIR / "phase3b_geospatial_quality_audit.json"
    assert reg_path.exists()
    assert man_path.exists()
    assert audit_path.exists()

    rows = list(csv.DictReader(reg_path.open(encoding="utf-8", newline="")))
    assert len(rows) == 7

    for r in rows:
        lp = r["local_path"].strip()
        if lp:
            p = Path(lp)
            assert p.exists(), f"Missing acquired file: {p}"
            chk = compute_sha256_and_size(p)
            assert chk["sha256"] == r["sha256"]
            assert chk["size_bytes"] == int(r["size_bytes"])


def test_phase3b_geotiff_crs_bounds_and_coverage() -> None:
    """Verify acquired GeoTIFFs use EPSG:4326 and cover Nanded study coordinates (19.15N, 77.31E)."""
    audit = json.loads((DEFAULT_PHASE3B_DIR / "phase3b_geospatial_quality_audit.json").read_text(encoding="utf-8"))
    assert audit["reprojection_or_resampling_performed"] is False

    for ds_id in ("DEM_COPERNICUS_N19E077", "LULC_ESA_WORLDCOVER_N18E075", "POP_WORLDPOP_IND_2020_1KM"):
        rc = audit["raster_quality_checks"][ds_id]
        meta = inspect_geotiff_metadata(Path(rc["path"]))
        assert meta["crs"] == "EPSG:4326"
        b = meta["bounds_deg"]
        assert b is not None
        assert b["min_lat"] <= 19.15 <= b["max_lat"]
        assert b["min_lon"] <= 77.31 <= b["max_lon"]


def test_phase3b_reports_and_honest_gaps() -> None:
    """Verify Phase 3B summary, README, and main report document READY_WITH_LIMITATIONS."""
    assert (DEFAULT_PHASE3B_DIR / "phase3b_acquisition_summary.md").exists()
    assert (DEFAULT_PHASE3B_DIR / "README.md").exists()
    report_path = REPO_ROOT / "CRISISMIND_3_1_PHASE_3B_GEOSPATIAL_DATA_ACQUISITION_REPORT.md"
    assert report_path.exists()
    txt = report_path.read_text(encoding="utf-8")
    assert "READY_WITH_LIMITATIONS" in txt
    assert "UNAVAILABLE_OFFICIAL_POLYGONS" in txt
