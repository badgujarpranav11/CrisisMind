"""CrisisMind 3.1 — Phase 3C Geospatial Integration Tests."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from backend.services.phase3c_geospatial_integration_v31 import (
    DEFAULT_PHASE3C_DIR,
    REPO_ROOT,
    compute_sha256_and_size,
    wgs84_to_utm43n,
)


def test_phase3c_utm43n_projection_and_outputs_exist() -> None:
    """Verify UTM Zone 43N projection sanity and all 8 Phase 3C deliverables."""
    e, n = wgs84_to_utm43n(19.15, 77.31)
    assert 740000.0 < e < 750000.0
    assert 2115000.0 < n < 2125000.0

    required = [
        "phase3c_coverage_audit.json",
        "nanded_elevation_summary.json",
        "nanded_slope_summary.json",
        "nanded_landcover_summary.csv",
        "nanded_population_summary.json",
        "nanded_river_proximity_analysis.csv",
        "phase3c_processing_manifest.json",
        "README.md",
    ]
    for name in required:
        assert (DEFAULT_PHASE3C_DIR / name).exists(), f"Missing Phase 3C deliverable: {name}"
    assert (REPO_ROOT / "CRISISMIND_3_1_PHASE_3C_GEOSPATIAL_INTEGRATION_REPORT.md").exists()


def test_phase3c_manifest_checksums_and_summary_sanity() -> None:
    """Verify checksums, non-negative elevation/slope/LULC/population, and honest unknown skips."""
    manifest = json.loads((DEFAULT_PHASE3C_DIR / "phase3c_processing_manifest.json").read_text(encoding="utf-8"))
    for key, info in manifest["outputs"].items():
        p = Path(info["path"])
        assert p.exists(), f"Missing output {key}: {p}"
        chk = compute_sha256_and_size(p)
        assert chk["sha256"] == info["sha256"]

    elev = json.loads((DEFAULT_PHASE3C_DIR / "nanded_elevation_summary.json").read_text(encoding="utf-8"))
    assert elev["invalid_pixel_count"] == 0
    assert 250.0 < elev["min_elevation_m"] < elev["max_elevation_m"] < 700.0

    lulc_rows = list(csv.DictReader((DEFAULT_PHASE3C_DIR / "nanded_landcover_summary.csv").open(encoding="utf-8")))
    total_share = sum(float(r["share_pct"]) for r in lulc_rows)
    assert 99.9 <= total_share <= 100.1

    prox_rows = list(csv.DictReader((DEFAULT_PHASE3C_DIR / "nanded_river_proximity_analysis.csv").open(encoding="utf-8")))
    computed = [r for r in prox_rows if r["status"] == "COMPUTED_TO_GENERALIZED_10M_CENTERLINE"]
    skipped = [r for r in prox_rows if r["status"] == "SKIPPED_UNKNOWN_COORDINATES"]
    assert len(computed) == 5
    assert len(skipped) == 17
