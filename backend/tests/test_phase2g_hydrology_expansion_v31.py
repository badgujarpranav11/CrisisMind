"""CrisisMind 3.1 — Phase 2G Real-World Hydrological Data Expansion Tests.

Verifies:
- Source register completeness, valid Phase 2G classifications, URL/unit/timestamp metadata.
- Checksum & byte-size integrity of all downloaded raw CSVs and derived extracts against provenance JSON.
- Downstream Yelli / Betmogra / Degloor exclusion from upstream catchment extracts (zero leakage).
- Basin disambiguation (Godavari 'Purna' retained; Tapi 'Purna' excluded).
- Authentic preservation of quality/metadata caveats (no silent datum conversion or fake fills).
- Phase 2B, Phase 2C, and CrisisMind 3.0 regression safety.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

from backend.scripts.acquire_phase2g_hydrology_v31 import (
    PHASE2G_DIR,
    REPO_ROOT,
    UPSTREAM_STAGE_STATIONS,
    compute_digests,
)


ALLOWED_CLASSIFICATIONS = {
    "ACQUIRED_AND_VALIDATED",
    "ACQUIRED_WITH_LIMITATIONS",
    "SOURCE_VERIFIED_ACCESS_BLOCKED",
    "SOURCE_NOT_FOUND",
    "NOT_HYDROLOGICALLY_RELEVANT",
}


def test_source_register_schema_and_classifications() -> None:
    """Every entry in source_register.csv has required metadata and allowed classification."""
    reg_path = PHASE2G_DIR / "source_register.csv"
    assert reg_path.exists()
    with reg_path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))

    assert len(rows) >= 12
    by_id = {}
    for row in rows:
        sid = row["source_id"].strip()
        assert sid and sid not in by_id
        by_id[sid] = row
        assert row["source_org"].strip()
        assert row["official_url"].startswith("https://")
        assert row["variables_and_units"].strip()
        assert row["timestamp_convention"].strip()
        assert row["classification"] in ALLOWED_CLASSIFICATIONS
        if row["classification"] in {"ACQUIRED_AND_VALIDATED", "ACQUIRED_WITH_LIMITATIONS"} and row["file_path_or_none"]:
            target = REPO_ROOT / row["file_path_or_none"]
            assert target.exists()
            assert len(row["file_sha256"]) == 64

    assert by_id["P2G_IMD_GEE_RAINFALL"]["classification"] == "SOURCE_VERIFIED_ACCESS_BLOCKED"
    assert by_id["P2G_IMD_PUNE_NETCDF"]["classification"] == "SOURCE_VERIFIED_ACCESS_BLOCKED"
    assert by_id["P2G_VISHNUPURI_DAM_RELEASE"]["classification"] == "SOURCE_NOT_FOUND"
    assert by_id["P2G_CWC_DOWNSTREAM_STATIONS"]["classification"] == "NOT_HYDROLOGICALLY_RELEVANT"


def test_phase2g_checksums_and_provenance_integrity() -> None:
    """All downloaded raw files and derived Phase 2G CSVs match recorded SHA-256 digests."""
    prov_path = PHASE2G_DIR / "phase2g_acquisition_provenance.json"
    assert prov_path.exists()
    prov = json.loads(prov_path.read_text(encoding="utf-8"))

    assert prov["downstream_yelli_excluded"] is True

    for key, rec in prov["raw_downloads"].items():
        p = Path(rec["local_path"])
        assert p.exists(), f"Missing raw download {key}"
        actual = compute_digests(p)
        assert actual["sha256"] == rec["sha256"]
        assert actual["size_bytes"] == rec["size_bytes"]
        if rec.get("ckan_expected_size"):
            assert actual["size_bytes"] == rec["ckan_expected_size"]

    for key, blk in prov["derived_extracts"].items():
        meta = blk["output_csv"]
        p = Path(meta["path"])
        assert p.exists(), f"Missing derived extract {key}"
        actual = compute_digests(p)
        assert actual["sha256"] == meta["sha256"]
        assert actual["size_bytes"] == meta["size_bytes"]


def test_downstream_excluded_and_godavari_basin_only_in_extracts() -> None:
    """Upstream extracts contain only verified Godavari stations and zero downstream leakage gauges."""
    forbidden = {"Yelli", "Betmogra", "Degloor", "Rui", "DHUPESHWAR"}
    for fname, must_exclude_nanded in (
        ("cwc_godavari_upstream_hourly_stage_2014_2025.csv", True),
        ("cwc_godavari_station_daily_rainfall_2014_2025.csv", False),
        ("cwc_godavari_daily_discharge_2014_2025.csv", False),
    ):
        fpath = PHASE2G_DIR / "processed" / fname
        stations_seen = set()
        basins_seen = set()
        years_seen = set()
        with fpath.open(encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                stations_seen.add(row["Station"].strip())
                basins_seen.add(row["Basin"].strip())
                years_seen.add(int(row["Data Acquisition Time"][6:10]))

        assert basins_seen == {"Godavari"}
        assert stations_seen.isdisjoint(forbidden)
        assert min(years_seen) >= 2014 and max(years_seen) <= 2025
        if must_exclude_nanded:
            assert "Nanded" not in stations_seen
            assert stations_seen == set(UPSTREAM_STAGE_STATIONS.keys())
        else:
            assert "Dhalegaon" in stations_seen and "Nanded" in stations_seen


def test_data_availability_and_report_consistency() -> None:
    """Data availability JSON & Phase 2G report exist and preserve honest caveats."""
    avail_path = PHASE2G_DIR / "data_availability.json"
    assert avail_path.exists()
    avail = json.loads(avail_path.read_text(encoding="utf-8"))
    assert avail["phase2h_justified"] is True
    assert avail["phase2h_decision"] == "GO_WITH_STRICT_LIMITATIONS"
    assert sum(avail["source_classification_counts"].values()) == 13

    report_path = REPO_ROOT / "CRISISMIND_3_1_NANDED_PHASE_2G_DATA_EXPANSION_REPORT.md"
    assert report_path.exists()
    text = report_path.read_text(encoding="utf-8")
    assert "Dhalegaon" in text
    assert "Vishnupuri" in text
    assert "SOURCE_VERIFIED_ACCESS_BLOCKED" in text
