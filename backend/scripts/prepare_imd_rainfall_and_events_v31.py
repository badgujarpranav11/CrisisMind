"""CrisisMind 3.1 — Phase 2D IMD Rainfall Blocker/Processing & Nanded Event Audit Script.

Strict Scientific Rules:
- Never download or fabricate rainfall values when Google Earth Engine (earthengine-api)
  or GEE credentials are unavailable; stop cleanly and emit a structured blocker report.
- Never synthesize, fill, or interpolate missing rainfall observations.
- Keep original gridded IMD observations (mm, 0.25° x 0.25°, 08:30 IST -> 08:30 IST)
  strictly separate from derived district-level aggregates.
- Rainfall is an input feature only — never treat rainfall alone as a flood label.
- Enforce source traceability on all event records and ensure UNVERIFIED_EVENT_CANDIDATE
  rows never assert confirmed flood impact.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple


REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RAINFALL_DIR = REPO_ROOT / "backend" / "data" / "real_world" / "rainfall"
DEFAULT_EVENTS_DIR = REPO_ROOT / "backend" / "data" / "real_world" / "events"

IMD_ASSET_ID = "IMD/RAINFALL"
IMD_CATALOG_URL = "https://developers.google.com/earth-engine/datasets/catalog/IMD_RAINFALL"
IMD_CITATION = (
    "Pai, D.S., Latha Sridhar, Rajeevan, M., Sreejith, O.P., Satbhai, N.S. and Mukhopadhyay, B., 2014: "
    "Development of a new high spatial resolution (0.25x0.25 degree) Long period (1901-2010) daily gridded "
    "rainfall data set over India and its comparison with existing data sets over the region. "
    "MAUSAM, 65(1), 1-18. DOI: 10.54302/mausam.v65i1.851"
)
IMD_ACCUMULATION_WINDOW = "08:30 IST (03:00 UTC) day D-1 to 08:30 IST (03:00 UTC) day D"
IMD_UNITS = "mm"
IMD_RESOLUTION_DEG = 0.25

# Nanded District Bounding Box (DDMP p. 13: 18°15'-19°55'N, 77°00'-78°25'E)
NANDED_BBOX_WGS84 = {
    "min_lat": 18.25,
    "max_lat": 19.9167,
    "min_lon": 77.0,
    "max_lon": 78.4167,
}
CWC_NANDED_STATION_COORDS = {"lat": 19.15, "lon": 77.31}

VALID_CONFIDENCE_CLASSIFICATIONS = {
    "VERIFIED_OFFICIAL_EVENT",
    "CORROBORATED_MULTI_SOURCE_EVENT",
    "UNVERIFIED_EVENT_CANDIDATE",
}


def compute_file_sha256_and_size(path: Path) -> Dict[str, Any]:
    """Compute SHA-256 hex digest and byte length cleanly."""
    h = hashlib.sha256()
    size = 0
    with path.open("rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
            size += len(chunk)
    return {"sha256": h.hexdigest(), "size_bytes": size}


def check_earth_engine_access(
    ee_module_checker: Optional[Any] = None,
    credentials_path: Optional[Path] = None,
    env: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Inspect whether earthengine-api and GEE authentication are available (fail-closed)."""
    env_map = env if env is not None else dict(os.environ)
    creds_file = credentials_path or (Path.home() / ".config" / "earthengine" / "credentials")

    if ee_module_checker is not None:
        ee_installed = bool(ee_module_checker())
    else:
        ee_installed = importlib.util.find_spec("ee") is not None

    ee_env_keys = sorted(
        k
        for k in env_map
        if any(tok in k.upper() for tok in ("EARTHENGINE", "GEE", "GOOGLE_APPLICATION_CREDENTIALS"))
        and env_map.get(k)
    )
    creds_file_exists = bool(creds_file.exists())

    blockers: List[str] = []
    if not ee_installed:
        blockers.append("Python package 'earthengine-api' ('ee') is not installed in backend/venv.")
    if not creds_file_exists and not ee_env_keys:
        blockers.append(
            "No Google Earth Engine credentials found (~/.config/earthengine/credentials or service-account env vars)."
        )
    if ee_installed and (creds_file_exists or ee_env_keys):
        # SDK + credential presence still does not guarantee IMD/RAINFALL project permission until ee.Initialize succeeds.
        access_verified = False
        try:
            import ee  # type: ignore

            ee.Initialize()
            info = ee.ImageCollection(IMD_ASSET_ID).limit(1).getInfo()
            access_verified = bool(info and info.get("features"))
            if not access_verified:
                blockers.append("ee.ImageCollection('IMD/RAINFALL') returned empty metadata.")
        except Exception as exc:  # pragma: no cover - requires live GEE creds
            blockers.append(f"Earth Engine initialization/permission check failed: {exc}")
    else:
        access_verified = False

    return {
        "asset_id": IMD_ASSET_ID,
        "ee_sdk_installed": ee_installed,
        "credentials_file_exists": creds_file_exists,
        "ee_env_vars_present": ee_env_keys,
        "access_verified": access_verified,
        "status": "VERIFIED_ACCESS" if access_verified else "SOURCE_VERIFIED_ACCESS_BLOCKED",
        "blockers": blockers,
    }


def enumerate_imd_grid_cells(
    min_lat: float = NANDED_BBOX_WGS84["min_lat"],
    max_lat: float = NANDED_BBOX_WGS84["max_lat"],
    min_lon: float = NANDED_BBOX_WGS84["min_lon"],
    max_lon: float = NANDED_BBOX_WGS84["max_lon"],
) -> List[Dict[str, Any]]:
    """Enumerate standard IMD 0.25-degree pixel centers intersecting the bounding box.

    IMD Pai et al. (2014) regular grid pixel centers fall on 0.25° steps (e.g. 6.5 + 0.25*i,
    66.5 + 0.25*j), with cell extent +/- 0.125° around each center.
    """
    if min_lat > max_lat or min_lon > max_lon:
        raise ValueError("Invalid bounding box coordinates.")

    start_i = math.ceil((min_lat - 0.125 - 6.5) / 0.25)
    end_i = math.floor((max_lat + 0.125 - 6.5) / 0.25)
    start_j = math.ceil((min_lon - 0.125 - 66.5) / 0.25)
    end_j = math.floor((max_lon + 0.125 - 66.5) / 0.25)

    cells: List[Dict[str, Any]] = []
    for i in range(start_i, end_i + 1):
        lat = round(6.5 + 0.25 * i, 4)
        for j in range(start_j, end_j + 1):
            lon = round(66.5 + 0.25 * j, 4)
            lat_tag = f"{lat:.2f}".replace(".", "p")
            lon_tag = f"{lon:.2f}".replace(".", "p")
            cells.append(
                {
                    "grid_cell_id": f"IMD_025DEG_{lat_tag}N_{lon_tag}E",
                    "pixel_center_lat": lat,
                    "pixel_center_lon": lon,
                    "cell_bounds": {
                        "south": round(lat - 0.125, 4),
                        "north": round(lat + 0.125, 4),
                        "west": round(lon - 0.125, 4),
                        "east": round(lon + 0.125, 4),
                    },
                    "cos_lat_weight": round(math.cos(math.radians(lat)), 8),
                }
            )
    return cells


def aggregate_district_daily_rainfall(
    grid_rows: Sequence[Dict[str, Any]],
    expected_cell_ids: Optional[Sequence[str]] = None,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Aggregate valid grid-cell daily rainfall (mm) into a separate derived district series.

    Scientific guarantees:
    - Rejects negative rainfall, non-finite numbers, wrong units, or synthetic flags.
    - Preserves missing grid-cell observations (None / '' / NaN) WITHOUT filling with zero or mean.
    - Records missingness counts per day and uses deterministic cosine-latitude area weights.
    - Produces deterministic output ordered by date_ist_ending_0830.
    """
    by_date: Dict[str, Dict[str, float]] = {}
    seen_cells: set[str] = set()
    invalid_records: List[Dict[str, Any]] = []
    missing_observations = 0

    for idx, row in enumerate(grid_rows, start=1):
        if str(row.get("is_synthetic", "false")).strip().lower() in {"true", "1", "yes"}:
            raise ValueError(f"Row {idx} is marked is_synthetic=true; rejected from real rainfall workflow.")

        units = str(row.get("units", "")).strip().lower()
        if units != "mm":
            raise ValueError(f"Row {idx} has unsupported rainfall unit '{row.get('units')}'; expected 'mm'.")

        conv = str(row.get("accumulation_window", "")).strip()
        if "08:30" not in conv:
            raise ValueError(f"Row {idx} missing documented 08:30 IST accumulation window.")

        cell_id = str(row.get("grid_cell_id", "")).strip()
        date_str = str(row.get("date_ist_ending_0830", "")).strip()
        if not cell_id or not date_str:
            raise ValueError(f"Row {idx} missing grid_cell_id or date_ist_ending_0830.")

        datetime.strptime(date_str, "%Y-%m-%d")

        lat = float(row["pixel_center_lat"])
        lon = float(row["pixel_center_lon"])
        if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
            raise ValueError(f"Row {idx} has out-of-range coordinates ({lat}, {lon}).")

        seen_cells.add(cell_id)
        by_date.setdefault(date_str, {})

        raw_val = row.get("rainfall_mm")
        if raw_val is None or str(raw_val).strip() == "":
            missing_observations += 1
            continue

        val = float(raw_val)
        if not math.isfinite(val):
            raise ValueError(f"Row {idx} has non-finite rainfall value '{raw_val}'.")
        if val < 0.0:
            raise ValueError(f"Row {idx} has negative rainfall {val} mm.")
        if val > 1500.0:
            invalid_records.append({"row": idx, "cell_id": cell_id, "date": date_str, "rainfall_mm": val})

        if cell_id in by_date[date_str]:
            raise ValueError(f"Duplicate grid-cell record for {cell_id} on {date_str}.")
        by_date[date_str][cell_id] = val

    cell_coords: Dict[str, float] = {}
    for row in grid_rows:
        cell_coords[str(row["grid_cell_id"]).strip()] = float(row["pixel_center_lat"])

    total_expected_cells = len(expected_cell_ids) if expected_cell_ids is not None else len(seen_cells)
    district_rows: List[Dict[str, Any]] = []

    for date_str in sorted(by_date.keys()):
        cell_map = by_date[date_str]
        if not cell_map:
            district_rows.append(
                {
                    "date_ist_ending_0830": date_str,
                    "accumulation_window": IMD_ACCUMULATION_WINDOW,
                    "timezone": "Asia/Kolkata",
                    "units": IMD_UNITS,
                    "aggregation_method": "cosine_latitude_area_weighted_mean",
                    "district_rainfall_mm": "",
                    "valid_grid_cells": 0,
                    "expected_grid_cells": total_expected_cells,
                    "missing_grid_cells": total_expected_cells,
                    "grid_cell_max_mm": "",
                    "is_synthetic": "false",
                    "label_policy": "INPUT_FEATURE_ONLY_NOT_FLOOD_LABEL",
                }
            )
            continue

        weighted_sum = 0.0
        weight_total = 0.0
        for cid, val in sorted(cell_map.items()):
            w = math.cos(math.radians(cell_coords[cid]))
            weighted_sum += val * w
            weight_total += w

        mean_mm = round(weighted_sum / weight_total, 4) if weight_total > 0 else 0.0
        max_mm = round(max(cell_map.values()), 4)
        missing_cells = max(0, total_expected_cells - len(cell_map))

        district_rows.append(
            {
                "date_ist_ending_0830": date_str,
                "accumulation_window": IMD_ACCUMULATION_WINDOW,
                "timezone": "Asia/Kolkata",
                "units": IMD_UNITS,
                "aggregation_method": "cosine_latitude_area_weighted_mean",
                "district_rainfall_mm": f"{mean_mm:.4f}",
                "valid_grid_cells": len(cell_map),
                "expected_grid_cells": total_expected_cells,
                "missing_grid_cells": missing_cells,
                "grid_cell_max_mm": f"{max_mm:.4f}",
                "is_synthetic": "false",
                "label_policy": "INPUT_FEATURE_ONLY_NOT_FLOOD_LABEL",
            }
        )

    audit = {
        "dates_count": len(district_rows),
        "expected_grid_cells": total_expected_cells,
        "missing_cell_observations": missing_observations,
        "extreme_warnings": invalid_records,
    }
    return district_rows, audit


def validate_event_evidence_and_register(
    evidence_csv_path: Path,
    source_register_path: Path,
) -> Dict[str, Any]:
    """Validate event evidence CSV against the source register cleanly."""
    if not evidence_csv_path.exists():
        raise FileNotFoundError(f"Missing event evidence CSV: {evidence_csv_path}")
    if not source_register_path.exists():
        raise FileNotFoundError(f"Missing event source register JSON: {source_register_path}")

    register_data = json.loads(source_register_path.read_text(encoding="utf-8"))
    sources = {item["source_id"]: item for item in register_data.get("sources", [])}
    if not sources:
        raise ValueError("Source register contains zero sources.")

    with evidence_csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    required_cols = {
        "event_id",
        "location",
        "date_or_range",
        "river_or_affected_area",
        "source_id",
        "source_org",
        "source_document_or_url",
        "document_page_or_section",
        "evidence_type",
        "confidence_classification",
        "actual_flood_impact_confirmed",
    }
    if not reader.fieldnames or not required_cols.issubset(set(reader.fieldnames)):
        missing = sorted(required_cols - set(reader.fieldnames or []))
        raise ValueError(f"Event evidence CSV missing required columns: {missing}")

    seen_ids: set[str] = set()
    classification_counts: Dict[str, int] = {}
    confirmed_count = 0
    unverified_count = 0

    for idx, row in enumerate(rows, start=1):
        ev_id = row["event_id"].strip()
        if not ev_id:
            raise ValueError(f"Row {idx} has empty event_id.")
        if ev_id in seen_ids:
            raise ValueError(f"Duplicate event_id '{ev_id}'.")
        seen_ids.add(ev_id)

        src_id = row["source_id"].strip()
        if src_id not in sources:
            raise ValueError(f"Event '{ev_id}' references unknown source_id '{src_id}'.")
        if not row["source_document_or_url"].strip() or not row["document_page_or_section"].strip():
            raise ValueError(f"Event '{ev_id}' lacks source_document_or_url or document_page_or_section.")

        cls = row["confidence_classification"].strip()
        if cls not in VALID_CONFIDENCE_CLASSIFICATIONS:
            raise ValueError(f"Event '{ev_id}' has invalid confidence_classification '{cls}'.")

        confirmed_raw = row["actual_flood_impact_confirmed"].strip().lower()
        if confirmed_raw not in {"true", "false"}:
            raise ValueError(f"Event '{ev_id}' has invalid boolean actual_flood_impact_confirmed '{confirmed_raw}'.")
        confirmed = confirmed_raw == "true"

        if cls == "UNVERIFIED_EVENT_CANDIDATE" and confirmed:
            raise ValueError(
                f"Event '{ev_id}' is UNVERIFIED_EVENT_CANDIDATE and cannot have actual_flood_impact_confirmed=true."
            )

        classification_counts[cls] = classification_counts.get(cls, 0) + 1
        if confirmed:
            confirmed_count += 1
        else:
            unverified_count += 1

    return {
        "total_events": len(rows),
        "confirmed_impact_events": confirmed_count,
        "unconfirmed_or_candidate_events": unverified_count,
        "classification_counts": classification_counts,
        "registered_sources_count": len(sources),
    }


def write_rainfall_blocker_artifacts(
    rainfall_dir: Path,
    access_status: Dict[str, Any],
) -> Dict[str, Any]:
    """Write explicit blocker metadata and Markdown report without fabricating CSV data."""
    rainfall_dir.mkdir(parents=True, exist_ok=True)
    cells = enumerate_imd_grid_cells()

    payload = {
        "phase": "2D",
        "dataset_id": IMD_ASSET_ID,
        "catalog_url": IMD_CATALOG_URL,
        "citation": IMD_CITATION,
        "license": "Strict non-commercial academic/research use only; requires IMD acknowledgement & Pai et al. (2014) citation; no-warranty disclaimer.",
        "units": IMD_UNITS,
        "spatial_resolution_deg": IMD_RESOLUTION_DEG,
        "accumulation_window": IMD_ACCUMULATION_WINDOW,
        "timezone": "Asia/Kolkata",
        "spatial_scope_target": {
            "district": "Nanded, Maharashtra",
            "bounding_box_wgs84": NANDED_BBOX_WGS84,
            "cwc_nanded_station": CWC_NANDED_STATION_COORDS,
            "bounding_box_grid_cells_count": len(cells),
            "cwc_nanded_enclosing_grid_cell": "IMD_025DEG_19p25N_77p25E",
        },
        "temporal_scope_target": "2014-01-01 to 2025-12-31 (prioritizing September 2016)",
        "extraction_status": access_status["status"],
        "data_extracted": False,
        "synthetic_fallback_used": False,
        "access_diagnostics": access_status,
        "candidate_output_files_not_created_due_to_block": [
            "imd_nanded_grid_daily_2014_2025.csv",
            "imd_nanded_district_daily_2014_2025.csv",
            "imd_rainfall_provenance.json",
        ],
        "enumerated_bbox_grid_cells": cells,
    }

    json_path = rainfall_dir / "imd_rainfall_blocker_status.json"
    json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    md_lines = [
        "# IMD Daily Gridded Rainfall (`IMD/RAINFALL`) — Access Blocker Report",
        "",
        f"**Extraction Status:** `{access_status['status']}`  ",
        "**Data Extracted:** `False` *(no empty or synthetic rainfall CSVs were created)*",
        "",
        "## 1. Dataset Specification",
        f"- **Asset Identifier:** `{IMD_ASSET_ID}`",
        f"- **Official Catalog:** `{IMD_CATALOG_URL}`",
        f"- **Spatial Resolution:** `0.25° × 0.25°` (`{len(cells)}` intersecting bounding-box cells across `18.25°N–20.00°N, 77.00°E–78.50°E`; station cell `19.25°N, 77.25°E`)",
        f"- **Units & Accumulation Convention:** `{IMD_UNITS}`, 24h daily total `{IMD_ACCUMULATION_WINDOW}`",
        f"- **Citation:** {IMD_CITATION}",
        "- **License Restriction:** Strict non-commercial academic/research terms; requires IMD acknowledgment and Pai et al. (2014) citation.",
        "",
        "## 2. Exact Environment Blockers Verified",
        f"- `ee_sdk_installed`: `{access_status['ee_sdk_installed']}`",
        f"- `credentials_file_exists`: `{access_status['credentials_file_exists']}`",
        f"- `ee_env_vars_present`: `{access_status['ee_env_vars_present']}`",
        "",
        "Blockers observed:",
    ]
    for b in access_status["blockers"]:
        md_lines.append(f"- {b}")

    md_lines.extend(
        [
            "",
            "## 3. Prerequisites to Unblock Extraction",
            "1. Install `earthengine-api` cleanly in an approved step (note: SDK installation alone does NOT grant access).",
            "2. Register a non-commercial Google Earth Engine project/account authorized for Earth Engine API.",
            "3. Authenticate locally via `earthengine authenticate` (or authorized service account) and confirm non-commercial access to `ee.ImageCollection('IMD/RAINFALL')`.",
            "4. Alternatively, download official 0.25° gridded NetCDF/GRD files manually from IMD Pune (`imdpune.gov.in`) under non-commercial terms.",
            "5. Re-run `backend/scripts/prepare_imd_rainfall_and_events_v31.py` once authorized.",
        ]
    )

    md_path = rainfall_dir / "IMD_RAINFALL_BLOCKER_REPORT.md"
    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    return {
        "blocker_json": {"path": str(json_path), **compute_file_sha256_and_size(json_path)},
        "blocker_md": {"path": str(md_path), **compute_file_sha256_and_size(md_path)},
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="CrisisMind 3.1 Phase 2D IMD & Event Verification")
    parser.add_argument("--rainfall-dir", type=Path, default=DEFAULT_RAINFALL_DIR)
    parser.add_argument("--events-dir", type=Path, default=DEFAULT_EVENTS_DIR)
    args = parser.parse_args()

    ee_status = check_earth_engine_access()
    blocker_artifacts = write_rainfall_blocker_artifacts(args.rainfall_dir, ee_status)

    evidence_csv = args.events_dir / "nanded_flood_event_evidence.csv"
    register_json = args.events_dir / "nanded_event_source_register.json"
    event_validation = None
    if evidence_csv.exists() and register_json.exists():
        event_validation = validate_event_evidence_and_register(evidence_csv, register_json)

    print(
        json.dumps(
            {
                "earth_engine_status": ee_status,
                "blocker_artifacts": blocker_artifacts,
                "event_validation": event_validation,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
