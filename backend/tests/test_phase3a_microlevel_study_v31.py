"""CrisisMind 3.1 — Phase 3A Micro-Level Flood Study & Geographic Evidence Tests."""

from __future__ import annotations

import csv
import json
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
PHASE3A_DIR = REPO_ROOT / "backend" / "data" / "real_world" / "phase3a"


def test_phase3a_location_register_schema_uniqueness_and_coords() -> None:
    """Validate location register schema, zero duplicates, valid coordinates, and explicit unknowns."""
    loc_path = PHASE3A_DIR / "nanded_microlevel_location_register.csv"
    src_path = PHASE3A_DIR / "nanded_phase3a_source_register.json"
    assert loc_path.exists()
    assert src_path.exists()

    source_ids = {s["source_id"] for s in json.loads(src_path.read_text(encoding="utf-8"))["sources"]}

    required_cols = {
        "location_id",
        "location_name",
        "location_type",
        "taluka",
        "latitude",
        "longitude",
        "coord_source",
        "river_or_tributary",
        "flood_mechanism",
        "historical_flood_evidence",
        "source_id",
        "source_page_or_section",
        "event_date_or_year",
        "evidence_classification",
        "boundary_availability",
        "data_confidence",
        "unresolved_questions",
    }

    with loc_path.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        assert required_cols.issubset(set(reader.fieldnames or []))
        rows = list(reader)

    assert len(rows) >= 20
    ids = [r["location_id"] for r in rows]
    names = [r["location_name"] for r in rows]
    assert len(ids) == len(set(ids)), "Duplicate location_id found"
    assert len(names) == len(set(names)), "Duplicate location_name found"

    mechanisms = set()
    for r in rows:
        assert r["source_id"] in source_ids, f"Unknown source_id: {r['source_id']}"
        assert r["evidence_classification"] in {"verified", "corroborated", "candidate", "unverified"}
        mechanisms.add(r["flood_mechanism"])
        lat, lon = r["latitude"].strip(), r["longitude"].strip()
        if lat or lon:
            assert lat and lon
            lat_f, lon_f = float(lat), float(lon)
            assert 18.0 <= lat_f <= 20.0
            assert 76.0 <= lon_f <= 78.5
            assert not r["coord_source"].startswith("UNKNOWN")
        else:
            assert r["coord_source"].startswith("UNKNOWN")

    assert any("riverine" in m for m in mechanisms)
    assert any("tributary" in m for m in mechanisms)
    assert any("urban_waterlogging" in m for m in mechanisms)


def test_phase3a_historical_evidence_and_geospatial_registers() -> None:
    """Validate historical evidence foreign keys and geospatial availability schema."""
    loc_path = PHASE3A_DIR / "nanded_microlevel_location_register.csv"
    ev_path = PHASE3A_DIR / "nanded_historical_flood_location_evidence.csv"
    geo_path = PHASE3A_DIR / "nanded_geospatial_data_availability.csv"
    src_path = PHASE3A_DIR / "nanded_phase3a_source_register.json"

    loc_ids = {r["location_id"] for r in csv.DictReader(loc_path.open(encoding="utf-8", newline=""))}
    source_ids = {s["source_id"] for s in json.loads(src_path.read_text(encoding="utf-8"))["sources"]}

    ev_rows = list(csv.DictReader(ev_path.open(encoding="utf-8", newline="")))
    assert len(ev_rows) >= 10
    for r in ev_rows:
        assert r["location_id"] in loc_ids
        assert r["source_id"] in source_ids
        assert r["source_document_and_page"].strip() != ""

    geo_rows = list(csv.DictReader(geo_path.open(encoding="utf-8", newline="")))
    assert len(geo_rows) >= 10
    categories = {r["category"] for r in geo_rows}
    for req_cat in (
        "village_and_taluka_directory",
        "municipal_ward_boundaries",
        "dem",
        "river_and_drainage_network",
        "land_use_land_cover",
        "historical_flood_extent",
        "population_and_settlements",
    ):
        assert req_cat in categories


def test_phase3a_readme_and_report_exist_with_verdict() -> None:
    """Verify Phase 3A README and main report exist with READY_WITH_LIMITATIONS verdict."""
    readme_path = PHASE3A_DIR / "README.md"
    report_path = REPO_ROOT / "CRISISMIND_3_1_PHASE_3A_NANDED_MICROLEVEL_STUDY.md"
    assert readme_path.exists()
    assert report_path.exists()

    txt = report_path.read_text(encoding="utf-8")
    assert "READY_WITH_LIMITATIONS" in txt
    assert "337" in txt
