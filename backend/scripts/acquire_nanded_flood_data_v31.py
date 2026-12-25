"""CrisisMind 3.1 (Phase 2B) — Reproducible Nanded Real-World Flood Data Acquisition Script.

Downloads official Central Water Commission (CWC) Godavari manual hourly CSV resources
from the National Water Data Portal (NWDP / NWIC), verifies CKAN metadata and checksums,
extracts exact Nanded station observations (default: 2014-2025) without modifying raw source
files or silently dropping duplicate/anomalous records, and audits Google Earth Engine
`IMD/RAINFALL` access status without fabricating missing meteorological data.

Usage examples:
  python backend/scripts/acquire_nanded_flood_data_v31.py --station Nanded --start-year 2014 --end-year 2025
  python backend/scripts/acquire_nanded_flood_data_v31.py --use-existing-raw --station Nanded
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import sys
from typing import Any

import httpx

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
REAL_WORLD_DIR = REPO_ROOT / "backend" / "data" / "real_world"
RAW_DIR = REAL_WORLD_DIR / "raw"
PROCESSED_DIR = REAL_WORLD_DIR / "processed"
MANIFESTS_DIR = REAL_WORLD_DIR / "manifests"

# Official CWC/NWDP Resources verified in Phase 2A
CWC_RESOURCES: dict[str, dict[str, Any]] = {
    "1991_2020": {
        "resource_id": "2b9fc001-0bb8-4577-b923-dbabbc6f063f",
        "package_id": "river-water-level-manual-hourly-cwc-subernarekha",
        "title": "River Water Level Manual Hourly CWC Godavari (1991-2020)",
        "filename": "rwl_manual_hr_cwc_006_1991_2020.csv",
        "download_url": (
            "https://nwdp.nwic.gov.in/dataset/d951a09c-6cf8-470e-be77-e80116f13d34/"
            "resource/2b9fc001-0bb8-4577-b923-dbabbc6f063f/download/"
            "rwl_manual_hr_cwc_006_1991_2020.csv"
        ),
        "resource_show_url": (
            "https://nwdp.nwic.gov.in/api/3/action/resource_show"
            "?id=2b9fc001-0bb8-4577-b923-dbabbc6f063f"
        ),
        "datastore_search_url": "https://nwdp.nwic.gov.in/api/3/action/datastore_search",
        "portal_license": "Other (Open) — Public access via NWIC/NWDP",
    },
    "2021_2025": {
        "resource_id": "fd97393a-f830-421c-81c7-f836f1ec2f3d",
        "package_id": "river-water-level-manual-hourly-cwc-subernarekha",
        "title": "River Water Level CWC Godavari (2021 - 2025) Manual Hourly Maharashtra",
        "filename": "rwl_manual_hr_cwc_006_2021_2025.csv",
        "download_url": (
            "https://nwdp.nwic.gov.in/dataset/d951a09c-6cf8-470e-be77-e80116f13d34/"
            "resource/fd97393a-f830-421c-81c7-f836f1ec2f3d/download/"
            "rwl_manual_hr_cwc_006_2021_2025.csv"
        ),
        "resource_show_url": (
            "https://nwdp.nwic.gov.in/api/3/action/resource_show"
            "?id=fd97393a-f830-421c-81c7-f836f1ec2f3d"
        ),
        "datastore_search_url": "https://nwdp.nwic.gov.in/api/3/action/datastore_search",
        "portal_license": "Other (Open) — Public access via NWIC/NWDP",
    },
}

# Official IMD Gridded Rainfall metadata (Google Earth Engine catalog)
IMD_CATALOG_INFO = {
    "catalog_url": "https://developers.google.com/earth-engine/datasets/catalog/IMD_RAINFALL",
    "ee_collection": "IMD/RAINFALL",
    "band": "rainfall",
    "unit": "mm",
    "spatial_resolution_deg": 0.25,
    "nominal_pixel_m": 27830,
    "grid_origin_center_lat": 6.5,
    "grid_origin_center_lon": 66.5,
    "daily_accumulation_window": "08:30 IST (03:00 UTC) on day D-1 to 08:30 IST (03:00 UTC) on day D",
    "catalog_availability_utc": "1900-12-31T03:00:00Z to 2025-12-30T03:00:00Z",
    "nanded_ddmp_bbox": {
        "lat_min": 18.25,   # 18 deg 15 min N (DDMP Sec 2.1, p. 13)
        "lat_max": 19.9167, # 19 deg 55 min N
        "lon_min": 77.0,    # 77 deg 00 min E
        "lon_max": 78.4167, # 78 deg 25 min E
    },
    "cwc_nanded_station_coords": {"lat": 19.15, "lon": 77.31},
    "license": "Non-commercial academic/research only (India Meteorological Department, CRS Pune; cite Pai et al., 2014)",
}

# Official CWC flood thresholds for Nanded (Godavari) verified from CWC/Phase 2A
CWC_NANDED_THRESHOLDS_M = {
    "zero_gauge_rl_m": 340.50,
    "warning_level_m": 353.00,
    "danger_level_m": 354.00,
}

TIMEOUT = httpx.Timeout(120.0, connect=20.0)
HEADERS = {"User-Agent": "CrisisMind-Academic-Research/3.1 (Nanded Flood Data Audit)"}


def ensure_directories() -> None:
    """Create required real-world data directories if missing."""
    for folder in (RAW_DIR, PROCESSED_DIR, MANIFESTS_DIR):
        folder.mkdir(parents=True, exist_ok=True)


def compute_file_hashes(file_path: Path, chunk_size: int = 1048576) -> dict[str, Any]:
    """Compute SHA-256 and MD5 checksums read-only without modifying the file."""
    sha256 = hashlib.sha256()
    md5 = hashlib.md5()
    total_bytes = 0
    with file_path.open("rb") as handle:
        while True:
            chunk = handle.read(chunk_size)
            if not chunk:
                break
            sha256.update(chunk)
            md5.update(chunk)
            total_bytes += len(chunk)
    return {
        "bytes": total_bytes,
        "sha256": sha256.hexdigest(),
        "md5": md5.hexdigest(),
    }


def compute_imd_intersecting_grid_cells() -> dict[str, Any]:
    """Compute standard 0.25-degree IMD grid cell centers intersecting Nanded DDMP bounds."""
    bbox = IMD_CATALOG_INFO["nanded_ddmp_bbox"]
    half_step = 0.125

    lats: list[float] = []
    lat = 6.5
    while lat <= 38.5:
        if (lat + half_step) >= bbox["lat_min"] and (lat - half_step) <= bbox["lat_max"]:
            lats.append(round(lat, 2))
        lat += 0.25

    lons: list[float] = []
    lon = 66.5
    while lon <= 100.0:
        if (lon + half_step) >= bbox["lon_min"] and (lon - half_step) <= bbox["lon_max"]:
            lons.append(round(lon, 2))
        lon += 0.25

    st = IMD_CATALOG_INFO["cwc_nanded_station_coords"]
    nearest_lat = round(round((st["lat"] - 6.5) / 0.25) * 0.25 + 6.5, 2)
    nearest_lon = round(round((st["lon"] - 66.5) / 0.25) * 0.25 + 66.5, 2)

    return {
        "grid_lat_centers": lats,
        "grid_lon_centers": lons,
        "bbox_grid_cell_count": len(lats) * len(lons),
        "cwc_nanded_enclosing_cell_center": {"lat": nearest_lat, "lon": nearest_lon},
        "note": (
            "Bounding-box intersection includes square cells around Nanded's irregular administrative "
            "polygon (18.25N-19.9167N, 77.00E-78.4167E). Spatial masking to the exact district boundary "
            "polygon requires Earth Engine or district shapefile overlay."
        ),
    }


def inspect_imd_access() -> dict[str, Any]:
    """Check whether Earth Engine Python SDK and credentials exist; report failures cleanly."""
    has_ee = importlib.util.find_spec("ee") is not None
    has_nc = importlib.util.find_spec("netCDF4") is not None or importlib.util.find_spec("xarray") is not None
    cred_path = Path.home() / ".config" / "earthengine" / "credentials"
    has_creds = False
    cred_error = None
    try:
        has_creds = cred_path.exists()
    except PermissionError as exc:
        cred_error = f"PermissionError checking {cred_path}: {exc}"

    env_keys = [k for k in os.environ if "EARTHENGINE" in k.upper() or "GOOGLE_APPLICATION_CREDENTIALS" in k.upper()]
    grid_geometry = compute_imd_intersecting_grid_cells()

    blockers: list[str] = []
    if not has_ee:
        blockers.append("Python package 'earthengine-api' (`ee`) is not installed in backend virtual environment.")
    if not has_creds and not env_keys:
        blockers.append(
            "No Earth Engine user credentials (`~/.config/earthengine/credentials`) or service-account "
            "environment variables (`EARTHENGINE_*` / `GOOGLE_APPLICATION_CREDENTIALS`) found."
        )
    if cred_error:
        blockers.append(cred_error)

    status = "VERIFIED_ACCESS_AVAILABLE" if (has_ee and (has_creds or env_keys)) else "SOURCE_VERIFIED_ACCESS_BLOCKED"

    return {
        "status": status,
        "checked_utc": datetime.now(timezone.utc).isoformat(),
        "catalog": IMD_CATALOG_INFO,
        "grid_geometry": grid_geometry,
        "environment_checks": {
            "earthengine_sdk_installed": has_ee,
            "netcdf_or_xarray_installed": has_nc,
            "credentials_file_present": has_creds,
            "relevant_env_vars": env_keys,
        },
        "blockers": blockers,
        "data_extracted": False,
        "policy_note": "Real rainfall values were NOT fabricated because authenticated Earth Engine extraction is blocked in this environment.",
    }


def fetch_ckan_metadata(client: httpx.Client, cfg: dict[str, Any]) -> dict[str, Any]:
    """Retrieve official CKAN resource_show and DataStore count for comparison against raw CSV."""
    meta: dict[str, Any] = {}
    r_show = client.get(cfg["resource_show_url"])
    r_show.raise_for_status()
    res = r_show.json().get("result", {})
    meta["resource_show"] = {
        "id": res.get("id"),
        "name": res.get("name"),
        "format": res.get("format"),
        "size": res.get("size"),
        "hash_md5": res.get("hash"),
        "created": res.get("created"),
        "last_modified": res.get("last_modified"),
        "metadata_modified": res.get("metadata_modified"),
        "datastore_active": res.get("datastore_active"),
        "datastore_contains_all_records_of_source_file": res.get("datastore_contains_all_records_of_source_file"),
    }

    r_ds = client.get(cfg["datastore_search_url"], params={"resource_id": cfg["resource_id"], "limit": 0})
    if r_ds.status_code == 200:
        meta["datastore_total_rows"] = r_ds.json().get("result", {}).get("total")
    else:
        meta["datastore_total_rows"] = None
        meta["datastore_error_status"] = r_ds.status_code
    return meta


def acquire_raw_csv(
    client: httpx.Client,
    cfg: dict[str, Any],
    dest_path: Path,
    *,
    use_existing_raw: bool = False,
    overwrite_raw: bool = False,
    confirm_overwrite: str = "",
) -> dict[str, Any]:
    """Download official CWC CSV into raw/ without overwriting existing raw files unless confirmed."""
    if dest_path.exists():
        if use_existing_raw and not overwrite_raw:
            hashes = compute_file_hashes(dest_path)
            return {
                "path": str(dest_path),
                "action": "reused_existing_raw_without_overwrite",
                "retrieved_utc": datetime.fromtimestamp(dest_path.stat().st_mtime, tz=timezone.utc).isoformat(),
                **hashes,
            }
        if not overwrite_raw:
            raise FileExistsError(
                f"Existing raw file found at {dest_path}. Pass --use-existing-raw to inspect it in place, "
                "or --overwrite-raw --confirm-overwrite YES to replace it."
            )
        if confirm_overwrite != "YES":
            raise PermissionError(
                f"Refusing to overwrite {dest_path} without explicit --confirm-overwrite YES confirmation."
            )

    tmp_path = dest_path.with_suffix(".csv.part")
    retrieved_utc = datetime.now(timezone.utc).isoformat()
    with client.stream("GET", cfg["download_url"]) as resp:
        resp.raise_for_status()
        with tmp_path.open("wb") as out_f:
            for chunk in resp.iter_bytes(chunk_size=1048576):
                out_f.write(chunk)

    tmp_path.replace(dest_path)
    hashes = compute_file_hashes(dest_path)
    return {
        "path": str(dest_path),
        "action": "downloaded_fresh",
        "retrieved_utc": retrieved_utc,
        **hashes,
    }


def _parse_cwc_timestamp(ts_str: str) -> datetime | None:
    clean = ts_str.strip()
    if not clean:
        return None
    for fmt in ("%d-%m-%Y %H:%M", "%d-%m-%Y %H:%M:%S", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(clean, fmt)
        except ValueError:
            continue
    return None


def analyze_and_extract_cwc_station(
    source_specs: list[tuple[str, dict[str, Any], Path]],
    *,
    station: str,
    start_year: int,
    end_year: int,
    extracted_csv_path: Path,
    sep2016_csv_path: Path,
) -> dict[str, Any]:
    """Stream raw CSVs read-only, count source rows, extract target station rows, and audit quality."""
    expected_headers: list[str] | None = None
    extracted_rows: list[list[str]] = []
    sep2016_rows: list[list[str]] = []

    source_row_counts: dict[str, dict[str, Any]] = {}
    station_metadata_variants: set[tuple[str, ...]] = set()
    yearly_counts: Counter[str] = Counter()
    source_yearly_counts: dict[str, Counter[str]] = defaultdict(Counter)
    hours_by_month_2016: dict[str, Counter[int]] = defaultdict(Counter)
    hours_overall: Counter[int] = Counter()

    raw_timestamps: list[tuple[str, str, str]] = []  # (ts_str, wl_raw, source_key)
    missing_wl_rows = 0
    non_numeric_wl_rows = 0
    below_zero_gauge_rows = 0
    negative_wl_rows = 0

    # Track other District='Nanded' stations during September 2016 for DDMP datum cross-check
    other_nanded_sep2016: dict[str, dict[str, Any]] = {}

    for src_key, cfg, raw_path in source_specs:
        total_rows = 0
        station_total_in_file = 0
        station_in_window = 0

        with raw_path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.reader(handle)
            headers = [h.strip() for h in next(reader)]
            if expected_headers is None:
                expected_headers = headers
            elif headers != expected_headers:
                raise ValueError(f"Header mismatch between raw files: {src_key} has {headers}, expected {expected_headers}")

            idx_station = headers.index("Station")
            idx_district = headers.index("District")
            idx_state = headers.index("State")
            idx_tehsil = headers.index("Tehsil")
            idx_river = headers.index("River")
            idx_basin = headers.index("Basin")
            idx_lat = headers.index("Latitude")
            idx_lon = headers.index("Longitude")
            idx_disch = headers.index("Is_DischargeDataAvailable")
            idx_rl = headers.index("RL_of_zeroGauge")
            idx_msl = headers.index("MeanSeaLevel")
            idx_time = headers.index("Data Acquisition Time")
            idx_wl = headers.index("River Water Level Manual Hourly (meter)")

            for row in reader:
                total_rows += 1
                row_station = row[idx_station].strip()
                row_district = row[idx_district].strip()
                ts_raw = row[idx_time].strip()

                if row_district.lower() == "nanded" and row_station != station and "-09-2016 " in ts_raw:
                    try:
                        wl_f = float(row[idx_wl].strip())
                    except ValueError:
                        wl_f = float("nan")
                    entry = other_nanded_sep2016.setdefault(
                        row_station,
                        {
                            "lat": row[idx_lat].strip(),
                            "lon": row[idx_lon].strip(),
                            "rl_zero_gauge": row[idx_rl].strip(),
                            "mean_sea_level": row[idx_msl].strip(),
                            "sep_2016_rows": 0,
                            "sep_2016_max_m": None,
                            "sep_2016_max_time": None,
                        },
                    )
                    entry["sep_2016_rows"] += 1
                    if math.isfinite(wl_f) and (entry["sep_2016_max_m"] is None or wl_f > entry["sep_2016_max_m"]):
                        entry["sep_2016_max_m"] = wl_f
                        entry["sep_2016_max_time"] = ts_raw

                if row_station != station:
                    continue

                station_total_in_file += 1
                dt = _parse_cwc_timestamp(ts_raw)
                if dt is None or not (start_year <= dt.year <= end_year):
                    continue

                station_in_window += 1
                extracted_rows.append([*row, src_key, cfg["resource_id"]])
                if dt.year == 2016 and dt.month == 9:
                    sep2016_rows.append([*row, src_key, cfg["resource_id"]])

                station_metadata_variants.add(
                    (
                        row[idx_station].strip(),
                        row[idx_state].strip(),
                        row[idx_district].strip(),
                        row[idx_tehsil].strip(),
                        row[idx_river].strip(),
                        row[idx_basin].strip(),
                        row[idx_lat].strip(),
                        row[idx_lon].strip(),
                        row[idx_disch].strip(),
                        row[idx_rl].strip(),
                        row[idx_msl].strip(),
                    )
                )

                yr_key = str(dt.year)
                yearly_counts[yr_key] += 1
                source_yearly_counts[src_key][yr_key] += 1
                hours_overall[dt.hour] += 1
                if dt.year == 2016:
                    hours_by_month_2016[f"{dt.month:02d}"][dt.hour] += 1

                wl_str = row[idx_wl].strip()
                raw_timestamps.append((ts_raw, wl_str, src_key))
                if wl_str.lower() in {"", "na", "n/a", "null", "none", "nan", "-"}:
                    missing_wl_rows += 1
                else:
                    try:
                        wl_val = float(wl_str)
                        if not math.isfinite(wl_val):
                            non_numeric_wl_rows += 1
                        else:
                            if wl_val < 0:
                                negative_wl_rows += 1
                            if wl_val < CWC_NANDED_THRESHOLDS_M["zero_gauge_rl_m"]:
                                below_zero_gauge_rows += 1
                    except ValueError:
                        non_numeric_wl_rows += 1

        source_row_counts[src_key] = {
            "raw_file": raw_path.name,
            "total_csv_data_rows": total_rows,
            "station_rows_any_year": station_total_in_file,
            "station_rows_in_study_window": station_in_window,
        }

    assert expected_headers is not None
    derived_headers = [*expected_headers, "source_split", "source_resource_id"]

    # Write derived Nanded 2014-2025 extract WITHOUT altering raw values or dropping duplicates
    with extracted_csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(derived_headers)
        writer.writerows(extracted_rows)

    with sep2016_csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(derived_headers)
        writer.writerows(sep2016_rows)

    # Duplicate, date/hour continuity, jump, and September 2016 deep audit
    ts_map: dict[str, list[tuple[str, str]]] = defaultdict(list)
    parsed_series: list[tuple[datetime, str, float | None, str]] = []
    dates_by_year: dict[str, set[str]] = defaultdict(set)

    for ts_raw, wl_str, src_key in raw_timestamps:
        ts_map[ts_raw].append((wl_str, src_key))
        dt = _parse_cwc_timestamp(ts_raw)
        if dt is not None:
            dates_by_year[str(dt.year)].add(dt.strftime("%Y-%m-%d"))
            try:
                wl_f = float(wl_str)
                if not math.isfinite(wl_f):
                    wl_f = None
            except ValueError:
                wl_f = None
            parsed_series.append((dt, ts_raw, wl_f, src_key))

    duplicates_detail = []
    total_extra_duplicate_rows = 0
    for ts_key, occurrences in sorted(ts_map.items()):
        if len(occurrences) > 1:
            total_extra_duplicate_rows += len(occurrences) - 1
            distinct_vals = sorted({val for val, _ in occurrences})
            duplicates_detail.append(
                {
                    "timestamp": ts_key,
                    "occurrences": len(occurrences),
                    "recorded_values": [val for val, _ in occurrences],
                    "values_identical": len(distinct_vals) == 1,
                    "sources": [src for _, src in occurrences],
                }
            )

    parsed_series.sort(key=lambda item: item[0])
    valid_points = [(dt, ts_raw, wl_f) for dt, ts_raw, wl_f, _ in parsed_series if wl_f is not None]
    min_pt = min(valid_points, key=lambda x: x[2]) if valid_points else None
    max_pt = max(valid_points, key=lambda x: x[2]) if valid_points else None

    # Detect unusually rapid hour-to-hour jumps (>= 2.0 m within <= 2h) as QA diagnostic
    rapid_jumps = []
    for prev, curr in zip(valid_points, valid_points[1:]):
        dt_hours = (curr[0] - prev[0]).total_seconds() / 3600.0
        if 0 < dt_hours <= 2.0 and abs(curr[2] - prev[2]) >= 2.0:
            rapid_jumps.append(
                {
                    "from_time": prev[1],
                    "from_m": prev[2],
                    "to_time": curr[1],
                    "to_m": curr[2],
                    "delta_m": round(curr[2] - prev[2], 3),
                    "hours_apart": dt_hours,
                }
            )

    threshold_exceedances = {
        "ge_warning_353_00m_rows": sum(1 for _, _, v in valid_points if v >= CWC_NANDED_THRESHOLDS_M["warning_level_m"]),
        "ge_danger_354_00m_rows": sum(1 for _, _, v in valid_points if v >= CWC_NANDED_THRESHOLDS_M["danger_level_m"]),
        "warning_events_dates": sorted({dt.strftime("%Y-%m-%d") for dt, _, v in valid_points if v >= CWC_NANDED_THRESHOLDS_M["warning_level_m"]}),
        "danger_events_dates": sorted({dt.strftime("%Y-%m-%d") for dt, _, v in valid_points if v >= CWC_NANDED_THRESHOLDS_M["danger_level_m"]}),
    }

    # September 2016 dedicated audit
    sep16_points = [(dt, ts_raw, wl_f) for dt, ts_raw, wl_f in valid_points if dt.year == 2016 and dt.month == 9]
    sep16_day_counts = Counter(dt.day for dt, _, _ in sep16_points)
    sep16_missing_days = [d for d in range(1, 31) if sep16_day_counts[d] == 0]
    sep16_gaps = []
    for prev, curr in zip(sep16_points, sep16_points[1:]):
        diff_h = (curr[0] - prev[0]).total_seconds() / 3600.0
        if diff_h > 1.0:
            sep16_gaps.append({"from": prev[1], "to": curr[1], "gap_hours": diff_h})

    sep16_daily_summary = {}
    for d in range(1, 31):
        day_vals = [v for dt, _, v in sep16_points if dt.day == d]
        if day_vals:
            sep16_daily_summary[f"2016-09-{d:02d}"] = {
                "obs_count": len(day_vals),
                "min_m": min(day_vals),
                "max_m": max(day_vals),
            }

    sep16_dups = [item for item in duplicates_detail if "-09-2016 " in item["timestamp"]]
    sep16_peak = max(sep16_points, key=lambda x: x[2]) if sep16_points else None
    sep16_min = min(sep16_points, key=lambda x: x[2]) if sep16_points else None

    expected_days_by_year = {
        str(yr): (366 if (yr % 4 == 0 and (yr % 100 != 0 or yr % 400 == 0)) else 365)
        for yr in range(start_year, end_year + 1)
    }
    coverage_by_year = {}
    for yr in range(start_year, end_year + 1):
        ys = str(yr)
        seen_d = len(dates_by_year[ys])
        exp_d = expected_days_by_year[ys]
        coverage_by_year[ys] = {
            "row_count": yearly_counts[ys],
            "unique_days_observed": seen_d,
            "calendar_days": exp_d,
            "missing_calendar_days": exp_d - seen_d,
            "sources": dict(source_yearly_counts),
        }
    # Cleaner per-year source breakdown
    for ys in coverage_by_year:
        coverage_by_year[ys]["sources"] = {
            sk: cnts[ys] for sk, cnts in source_yearly_counts.items() if cnts[ys] > 0
        }

    return {
        "station_target": station,
        "study_window": f"{start_year}-{end_year}",
        "source_row_comparison": source_row_counts,
        "extracted_files": {
            "full_extract": {"path": str(extracted_csv_path), **compute_file_hashes(extracted_csv_path), "rows": len(extracted_rows)},
            "sep_2016_extract": {"path": str(sep2016_csv_path), **compute_file_hashes(sep2016_csv_path), "rows": len(sep2016_rows)},
        },
        "station_metadata_variants": [
            dict(
                zip(
                    [
                        "Station", "State", "District", "Tehsil", "River", "Basin",
                        "Latitude", "Longitude", "Is_DischargeDataAvailable", "RL_of_zeroGauge", "MeanSeaLevel"
                    ],
                    variant,
                )
            )
            for variant in sorted(station_metadata_variants)
        ],
        "overall_quality": {
            "total_extracted_rows": len(extracted_rows),
            "unique_timestamps": len(ts_map),
            "extra_duplicate_rows": total_extra_duplicate_rows,
            "duplicate_timestamp_count": len(duplicates_detail),
            "duplicates_sample_first_30": duplicates_detail[:30],
            "missing_water_level_rows": missing_wl_rows,
            "non_numeric_water_level_rows": non_numeric_wl_rows,
            "negative_water_level_rows": negative_wl_rows,
            "below_zero_gauge_rows": below_zero_gauge_rows,
            "rapid_jumps_ge_2m_in_2h": rapid_jumps[:20],
            "rapid_jumps_count": len(rapid_jumps),
            "earliest_timestamp": parsed_series[0][1] if parsed_series else None,
            "latest_timestamp": parsed_series[-1][1] if parsed_series else None,
            "overall_min_m": {"time": min_pt[1], "value_m": min_pt[2]} if min_pt else None,
            "overall_max_m": {"time": max_pt[1], "value_m": max_pt[2]} if max_pt else None,
            "hour_of_day_histogram": {f"{h:02d}": hours_overall[h] for h in range(24)},
            "threshold_exceedances": threshold_exceedances,
        },
        "yearly_coverage": coverage_by_year,
        "september_2016_investigation": {
            "row_count": len(sep2016_rows),
            "valid_numeric_count": len(sep16_points),
            "duplicate_timestamps": sep16_dups,
            "missing_calendar_days": sep16_missing_days,
            "gaps_gt_1h": sep16_gaps,
            "min_recorded_m": {"time": sep16_min[1], "value_m": sep16_min[2]} if sep16_min else None,
            "peak_recorded_m": {"time": sep16_peak[1], "value_m": sep16_peak[2]} if sep16_peak else None,
            "peak_vs_thresholds_m": (
                {
                    "above_zero_gauge_340_50m": round(sep16_peak[2] - CWC_NANDED_THRESHOLDS_M["zero_gauge_rl_m"], 3),
                    "below_warning_353_00m": round(CWC_NANDED_THRESHOLDS_M["warning_level_m"] - sep16_peak[2], 3),
                    "below_danger_354_00m": round(CWC_NANDED_THRESHOLDS_M["danger_level_m"] - sep16_peak[2], 3),
                    "below_ddmp_2016_figure_352_10m": round(352.10 - sep16_peak[2], 3),
                }
                if sep16_peak
                else None
            ),
            "daily_summary": sep16_daily_summary,
            "other_nanded_district_stations_sep_2016": other_nanded_sep2016,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="CrisisMind 3.1 Phase 2B Nanded Flood Data Acquisition")
    parser.add_argument("--station", default="Nanded", help="Exact CWC Station name to extract (default: Nanded)")
    parser.add_argument("--start-year", type=int, default=2014, help="Start year inclusive (default: 2014)")
    parser.add_argument("--end-year", type=int, default=2025, help="End year inclusive (default: 2025)")
    parser.add_argument(
        "--use-existing-raw",
        action="store_true",
        help="Reuse already downloaded raw CSVs in backend/data/real_world/raw/ without re-downloading",
    )
    parser.add_argument(
        "--overwrite-raw",
        action="store_true",
        help="Allow overwriting existing raw CSVs (must also pass --confirm-overwrite YES)",
    )
    parser.add_argument(
        "--confirm-overwrite",
        default="",
        help="Explicit 'YES' confirmation required alongside --overwrite-raw",
    )
    args = parser.parse_args()

    ensure_directories()
    run_timestamp_utc = datetime.now(timezone.utc).isoformat()

    # 1. Check IMD Earth Engine availability honestly
    imd_audit = inspect_imd_access()
    print(f"[IMD/RAINFALL] Status: {imd_audit['status']}")
    for blocker in imd_audit["blockers"]:
        print(f"  BLOCKER: {blocker}")

    # 2. Check CKAN metadata and acquire official CWC raw CSVs
    ckan_metadata: dict[str, Any] = {}
    raw_acquisitions: dict[str, Any] = {}
    source_specs: list[tuple[str, dict[str, Any], Path]] = []

    try:
        with httpx.Client(headers=HEADERS, timeout=TIMEOUT, follow_redirects=True) as client:
            for src_key, cfg in CWC_RESOURCES.items():
                print(f"[CWC:{src_key}] Verifying CKAN metadata for resource {cfg['resource_id']}...")
                try:
                    ckan_metadata[src_key] = fetch_ckan_metadata(client, cfg)
                except Exception as exc:
                    print(f"  ERROR: Failed to fetch CKAN metadata for {src_key}: {exc}", file=sys.stderr)
                    ckan_metadata[src_key] = {"error": str(exc)}

                dest_raw = RAW_DIR / cfg["filename"]
                print(f"[CWC:{src_key}] Checking/acquiring raw CSV -> {dest_raw.name}...")
                raw_info = acquire_raw_csv(
                    client,
                    cfg,
                    dest_raw,
                    use_existing_raw=args.use_existing_raw,
                    overwrite_raw=args.overwrite_raw,
                    confirm_overwrite=args.confirm_overwrite,
                )
                raw_acquisitions[src_key] = raw_info
                source_specs.append((src_key, cfg, dest_raw))
    except Exception as exc:
        print(f"FATAL CWC ACQUISITION FAILURE: {exc}", file=sys.stderr)
        return 1

    # 3. Extract target station observations & perform full data quality audit
    extracted_csv_path = PROCESSED_DIR / f"cwc_{args.station.lower()}_manual_hourly_{args.start_year}_{args.end_year}.csv"
    sep2016_csv_path = PROCESSED_DIR / f"cwc_{args.station.lower()}_sep_2016_extract.csv"

    print(f"[EXTRACT] Streaming raw CSVs read-only for Station={args.station!r} ({args.start_year}-{args.end_year})...")
    quality_audit = analyze_and_extract_cwc_station(
        source_specs,
        station=args.station,
        start_year=args.start_year,
        end_year=args.end_year,
        extracted_csv_path=extracted_csv_path,
        sep2016_csv_path=sep2016_csv_path,
    )

    # Compare DataStore row totals vs full raw CSV row counts
    datastore_vs_raw = {}
    for src_key in CWC_RESOURCES:
        ds_tot = ckan_metadata.get(src_key, {}).get("datastore_total_rows")
        csv_tot = quality_audit["source_row_comparison"][src_key]["total_csv_data_rows"]
        meta_size = ckan_metadata.get(src_key, {}).get("resource_show", {}).get("size")
        actual_size = raw_acquisitions[src_key]["bytes"]
        meta_md5 = ckan_metadata.get(src_key, {}).get("resource_show", {}).get("hash_md5")
        actual_md5 = raw_acquisitions[src_key]["md5"]
        datastore_vs_raw[src_key] = {
            "ckan_metadata_bytes": meta_size,
            "downloaded_raw_bytes": actual_size,
            "size_matches": meta_size == actual_size,
            "ckan_metadata_md5": meta_md5,
            "downloaded_raw_md5": actual_md5,
            "md5_matches": (meta_md5 or "").lower() == actual_md5.lower() if meta_md5 else None,
            "datastore_total_rows": ds_tot,
            "raw_csv_total_rows": csv_tot,
            "datastore_equals_csv": ds_tot == csv_tot,
            "row_difference_csv_minus_ds": (csv_tot - ds_tot) if isinstance(ds_tot, int) else None,
            "datastore_contains_all_flag": (
                ckan_metadata.get(src_key, {})
                .get("resource_show", {})
                .get("datastore_contains_all_records_of_source_file")
            ),
        }

    full_audit = {
        "generated_utc": run_timestamp_utc,
        "script": "backend/scripts/acquire_nanded_flood_data_v31.py",
        "cwc_ckan_metadata": ckan_metadata,
        "raw_files": raw_acquisitions,
        "datastore_vs_raw_verification": datastore_vs_raw,
        "cwc_quality_and_extraction": quality_audit,
        "imd_rainfall_audit": imd_audit,
    }

    audit_json_path = PROCESSED_DIR / f"cwc_{args.station.lower()}_{args.start_year}_{args.end_year}_audit.json"
    audit_json_path.write_text(json.dumps(full_audit, indent=2), encoding="utf-8")

    # Save reproducible provenance manifest sidecar (hydrological observation extract, NO fabricated flood labels)
    provenance_manifest = {
        "dataset_id": f"cwc-{args.station.lower()}-manual-hourly-{args.start_year}-{args.end_year}",
        "artifact_role": "derived_station_hydrological_extract",
        "contains_flood_event_labels": False,
        "is_synthetic": False,
        "test_only": False,
        "retrieval_timestamp_utc": run_timestamp_utc,
        "source_resources": [
            {
                "split": k,
                "resource_id": CWC_RESOURCES[k]["resource_id"],
                "title": CWC_RESOURCES[k]["title"],
                "download_url": CWC_RESOURCES[k]["download_url"],
                "license": CWC_RESOURCES[k]["portal_license"],
                "raw_filename": CWC_RESOURCES[k]["filename"],
                "raw_sha256": raw_acquisitions[k]["sha256"],
                "raw_md5": raw_acquisitions[k]["md5"],
                "raw_bytes": raw_acquisitions[k]["bytes"],
            }
            for k in CWC_RESOURCES
        ],
        "derived_extract": {
            "filename": extracted_csv_path.name,
            "sha256": quality_audit["extracted_files"]["full_extract"]["sha256"],
            "rows": quality_audit["extracted_files"]["full_extract"]["rows"],
            "station": args.station,
            "temporal_range": f"{args.start_year}-01-01 to {args.end_year}-12-31",
            "water_level_unit": "m (MSL via RL_of_zeroGauge=340.5000)",
            "transformations_applied": [
                "Filtered exact Station == 'Nanded' and 2014 <= year <= 2025 without altering timestamps or values.",
                "Appended provenance columns 'source_split' and 'source_resource_id'.",
                "Preserved duplicate timestamps and original anomalies without deletion or imputation.",
            ],
        },
        "imd_rainfall_status": imd_audit["status"],
    }
    prov_manifest_path = MANIFESTS_DIR / f"cwc_{args.station.lower()}_{args.start_year}_{args.end_year}.provenance.json"
    prov_manifest_path.write_text(json.dumps(provenance_manifest, indent=2), encoding="utf-8")

    print(f"[DONE] Extracted rows: {quality_audit['extracted_files']['full_extract']['rows']}")
    print(f"[DONE] Audit JSON: {audit_json_path}")
    print(f"[DONE] Provenance Manifest: {prov_manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
