"""CrisisMind 3.1 — Phase 2G Controlled Real-World Hydrological Data Expansion Script.

Strict Preservation & Scientific Rules:
- Saves ALL new files strictly inside backend/data/real_world/phase2g/.
- NEVER modifies existing raw CWC water-level CSVs or Phase 2B-2F deliverables.
- Downloads ONLY open, official NWDP/CWC CSV resources (rainfall_manual_daily_cwc_mh_1991_2020.csv,
  rainfall_manual_daily_cwc_mh_2021_2025.csv, river_discharge_manual_daily_cwc_mh_2001_2025.csv).
- Extracts upstream Godavari mainstem & Purna tributary stations (2014-2025) from existing raw
  CWC water-level CSVs without modifying originals, strictly excluding downstream Yelli/Betmogra/Degloor.
- Never invents rainfall/discharge/dam observations, never interpolates missing values,
  and never silently overwrites anomalous zero-gauge/MSL metadata.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple


REPO_ROOT = Path(__file__).resolve().parents[2]
PHASE2B_RAW_DIR = REPO_ROOT / "backend" / "data" / "real_world" / "raw"
PHASE2G_DIR = REPO_ROOT / "backend" / "data" / "real_world" / "phase2g"
PHASE2G_RAW_DIR = PHASE2G_DIR / "raw"
PHASE2G_PROCESSED_DIR = PHASE2G_DIR / "processed"

USER_AGENT = "CrisisMindResearchAudit/3.1 (Academic Non-Commercial Prototype)"

# Verified upstream catchment stations for Nanded (19.1500N, 77.3100E, zeroGauge=340.5000 m)
# Strictly excludes downstream Yelli (19.0353N, 77.4667E), southern downstream tributaries (Betmogra, Degloor),
# and northern Pranhita tributary Rui (19.5414N, 77.5778E).
UPSTREAM_STAGE_STATIONS: Dict[str, Dict[str, Any]] = {
    "Dhalegaon": {
        "river": "Godavari",
        "subbasin": "Godavari mainstem upstream (Pathri, Parbhani)",
        "hydrological_role": "PRIMARY_UPSTREAM_MAINSTEM_GAUGE",
        "expected_district": "Parbhani",
        "approx_lead_hours_to_nanded": "30-42h",
        "metadata_status": "CLEAN_ZERO_GAUGE_AND_MSL",
    },
    "G.R.BRIDGE": {
        "river": "Godavari",
        "subbasin": "Godavari mainstem upstream (Parbhani)",
        "hydrological_role": "UPSTREAM_MAINSTEM_GAUGE",
        "expected_district": "Parbhani",
        "approx_lead_hours_to_nanded": "10-25h",
        "metadata_status": "MSL_ZERO_DECIMAL_OUTLIERS_EXIST",
    },
    "Gangakhed W/L Station": {
        "river": "Godavari",
        "subbasin": "Godavari mainstem upstream (Gangakhed, Parbhani)",
        "hydrological_role": "UPSTREAM_MAINSTEM_GAUGE",
        "expected_district": "Parbhani",
        "approx_lead_hours_to_nanded": "10-24h",
        "metadata_status": "CONTAINS_SCALE_OUTLIERS_OVER_1000",
    },
    "Zari": {
        "river": "Godavari / Purna",
        "subbasin": "Purna tributary upstream (Parbhani)",
        "hydrological_role": "UPSTREAM_TRIBUTARY_GAUGE",
        "expected_district": "Parbhani",
        "approx_lead_hours_to_nanded": "20-40h",
        "metadata_status": "CLEAN_ZERO_GAUGE_CONTAINS_FEW_LOW_READINGS",
    },
    "Purna": {
        "river": "Godavari / Purna",
        "subbasin": "Lower Purna tributary upstream of Vishnupuri confluence",
        "hydrological_role": "UPSTREAM_CONFLUENCE_TRIBUTARY_GAUGE",
        "expected_district": "Parbhani",
        "approx_lead_hours_to_nanded": "9-20h",
        "metadata_status": "CONTAINS_3688_BELOW_ZERO_GAUGE_ROWS",
    },
    "Jaikwadi Dam": {
        "river": "Godavari",
        "subbasin": "Upper Godavari Reservoir (Paithan, Aurangabad)",
        "hydrological_role": "UPSTREAM_RESERVOIR_STAGE_ONLY_NO_OUTFLOW",
        "expected_district": "Aurangabad",
        "approx_lead_hours_to_nanded": "48-96h+ (regulated)",
        "metadata_status": "ZERO_GAUGE_UNSET_AND_DECIMAL_CORRUPTIONS",
    },
}

# Include Nanded + upstream stations when filtering rainfall & discharge CSVs (never Yelli!)
HYDROLOGICAL_STATION_ALLOWLIST = set(UPSTREAM_STAGE_STATIONS.keys()) | {"Nanded"}

NWDP_PHASE2G_DOWNLOADS: List[Dict[str, str]] = [
    {
        "dataset_key": "cwc_mh_manual_daily_rainfall_1991_2020",
        "package_id": "rainfall-cwc-manual-daily",
        "resource_id": "f834e1fe-a0e0-4134-a23f-78e3e2eb73b3",
        "filename": "rainfall_manual_daily_cwc_mh_1991_2020.csv",
        "url": "https://nwdp.nwic.gov.in/dataset/3b2b3516-f115-4c98-a11c-9ee7406147f2/resource/f834e1fe-a0e0-4134-a23f-78e3e2eb73b3/download/rainfall_manual_daily_cwc_mh_1991_2020.csv",
        "split": "1991_2020",
    },
    {
        "dataset_key": "cwc_mh_manual_daily_rainfall_2021_2025",
        "package_id": "rainfall-cwc-manual-daily",
        "resource_id": "1d7a5f00-64a9-484d-a1fa-f77a8ad3f23d",
        "filename": "rainfall_manual_daily_cwc_mh_2021_2025.csv",
        "url": "https://nwdp.nwic.gov.in/dataset/3b2b3516-f115-4c98-a11c-9ee7406147f2/resource/1d7a5f00-64a9-484d-a1fa-f77a8ad3f23d/download/rainfall_manual_daily_cwc_mh_2021_2025.csv",
        "split": "2021_2025",
    },
    {
        "dataset_key": "cwc_mh_manual_daily_discharge_2001_2025",
        "package_id": "river-discharge-manual-dailly-central-water-commission-cwc",
        "resource_id": "9c659865-ab21-4ffa-a3f9-edbae14f5c86",
        "filename": "river_discharge_manual_daily_cwc_mh_2001_2025.csv",
        "url": "https://nwdp.nwic.gov.in/dataset/08fa3fd0-7861-471d-a295-27c1b239d1fa/resource/9c659865-ab21-4ffa-a3f9-edbae14f5c86/download/river_discharge_manual_daily_cwc_mh_2001_2025.csv",
        "split": "2001_2025",
    },
]


def compute_digests(path: Path) -> Dict[str, Any]:
    """Compute SHA-256, MD5, and exact byte size of a file cleanly."""
    h_sha = hashlib.sha256()
    h_md5 = hashlib.md5()
    size = 0
    with path.open("rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h_sha.update(chunk)
            h_md5.update(chunk)
            size += len(chunk)
    return {"sha256": h_sha.hexdigest(), "md5": h_md5.hexdigest(), "size_bytes": size}


def fetch_ckan_resource_meta(resource_id: str) -> Dict[str, Any]:
    """Fetch CKAN resource_show metadata cleanly."""
    url = f"https://nwdp.nwic.gov.in/api/3/action/resource_show?id={resource_id}"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8")).get("result", {})


def download_if_absent(url: str, dest_path: Path, *, overwrite: bool = False) -> Dict[str, Any]:
    """Download a verified open resource into phase2g/raw without overwriting unless forced."""
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    if dest_path.exists() and not overwrite:
        return {"downloaded_now": False, "retrieval_note": "Existing file reused", **compute_digests(dest_path)}

    tmp_path = dest_path.with_suffix(dest_path.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=120) as resp, tmp_path.open("wb") as out_f:
        while True:
            chunk = resp.read(1024 * 1024)
            if not chunk:
                break
            out_f.write(chunk)
    tmp_path.replace(dest_path)
    return {
        "downloaded_now": True,
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        **compute_digests(dest_path),
    }


def extract_cwc_catchment_subset(
    source_files: Sequence[Tuple[str, str, Path]],
    output_csv_path: Path,
    allowed_stations: set[str],
    value_column: str,
    *,
    min_year: int = 2014,
    max_year: int = 2025,
) -> Dict[str, Any]:
    """Deterministically extract 2014-2025 Godavari catchment records without inventing missing values."""
    output_csv_path.parent.mkdir(parents=True, exist_ok=True)
    station_stats: Dict[str, Dict[str, Any]] = defaultdict(
        lambda: {
            "rows": 0,
            "unique_timestamps": set(),
            "duplicates": 0,
            "conflicting_duplicates": 0,
            "blank_values": 0,
            "min_val": None,
            "max_val": None,
            "years": set(),
            "latitudes": set(),
            "longitudes": set(),
            "districts": set(),
            "rivers": set(),
            "seen_ts_vals": {},
        }
    )

    total_scanned = 0
    total_written = 0
    base_headers: Optional[List[str]] = None

    with output_csv_path.open("w", encoding="utf-8", newline="") as out_f:
        writer: Optional[csv.writer] = None
        for split_label, res_id, src_path in source_files:
            with src_path.open("r", encoding="utf-8", newline="") as in_f:
                reader = csv.reader(in_f)
                headers = next(reader)
                if base_headers is None:
                    base_headers = headers
                    writer = csv.writer(out_f)
                    writer.writerow(base_headers + ["source_split", "source_resource_id"])
                elif headers != base_headers:
                    raise ValueError(f"Schema mismatch in {src_path}: {headers} != {base_headers}")

                idx_station = base_headers.index("Station")
                idx_basin = base_headers.index("Basin")
                idx_dist = base_headers.index("District")
                idx_river = base_headers.index("River")
                idx_lat = base_headers.index("Latitude")
                idx_lon = base_headers.index("Longitude")
                idx_time = base_headers.index("Data Acquisition Time")
                idx_val = base_headers.index(value_column)

                for row in reader:
                    total_scanned += 1
                    st = row[idx_station].strip()
                    if st not in allowed_stations:
                        continue
                    # Disambiguate Purna (Godavari/Parbhani) from Tapi basin Purna stations!
                    if row[idx_basin].strip() != "Godavari":
                        continue
                    dt_str = row[idx_time].strip()
                    if len(dt_str) < 10:
                        continue
                    try:
                        yr = int(dt_str[6:10])
                    except ValueError:
                        continue
                    if not (min_year <= yr <= max_year):
                        continue

                    assert writer is not None
                    writer.writerow(row + [split_label, res_id])
                    total_written += 1

                    s = station_stats[st]
                    s["rows"] += 1
                    s["years"].add(yr)
                    s["latitudes"].add(row[idx_lat].strip())
                    s["longitudes"].add(row[idx_lon].strip())
                    s["districts"].add(row[idx_dist].strip())
                    s["rivers"].add(row[idx_river].strip())

                    raw_v = row[idx_val].strip()
                    if raw_v == "":
                        s["blank_values"] += 1
                        num_v = None
                    else:
                        try:
                            num_v = float(raw_v)
                            s["min_val"] = num_v if s["min_val"] is None else min(s["min_val"], num_v)
                            s["max_val"] = num_v if s["max_val"] is None else max(s["max_val"], num_v)
                        except ValueError:
                            num_v = None

                    if dt_str in s["seen_ts_vals"]:
                        s["duplicates"] += 1
                        if s["seen_ts_vals"][dt_str] != num_v:
                            s["conflicting_duplicates"] += 1
                    else:
                        s["seen_ts_vals"][dt_str] = num_v
                        s["unique_timestamps"].add(dt_str)

    formatted_stats = {}
    for st, s in sorted(station_stats.items()):
        formatted_stats[st] = {
            "rows": s["rows"],
            "unique_timestamps": len(s["unique_timestamps"]),
            "duplicates": s["duplicates"],
            "conflicting_duplicates": s["conflicting_duplicates"],
            "blank_values": s["blank_values"],
            "min_value": s["min_val"],
            "max_value": s["max_val"],
            "year_range": f"{min(s['years'])}-{max(s['years'])}" if s["years"] else None,
            "latitudes": sorted(s["latitudes"]),
            "longitudes": sorted(s["longitudes"]),
            "districts": sorted(s["districts"]),
            "rivers": sorted(s["rivers"]),
        }

    return {
        "output_csv": {"path": str(output_csv_path), **compute_digests(output_csv_path)},
        "total_source_rows_scanned": total_scanned,
        "total_extracted_rows": total_written,
        "station_statistics": formatted_stats,
    }


def run_phase2g_acquisition(
    *,
    skip_network_downloads: bool = False,
) -> Dict[str, Any]:
    """Download open CWC rainfall/discharge resources and extract clean 2014-2025 subsets."""
    PHASE2G_RAW_DIR.mkdir(parents=True, exist_ok=True)
    PHASE2G_PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    downloaded_records: Dict[str, Any] = {}
    for item in NWDP_PHASE2G_DOWNLOADS:
        dest = PHASE2G_RAW_DIR / item["filename"]
        if skip_network_downloads:
            if not dest.exists():
                raise FileNotFoundError(f"Offline mode requested but {dest} is missing.")
            dl_info = {"downloaded_now": False, **compute_digests(dest)}
            ckan_meta = {}
        else:
            ckan_meta = fetch_ckan_resource_meta(item["resource_id"])
            dl_info = download_if_absent(item["url"], dest, overwrite=False)

        downloaded_records[item["dataset_key"]] = {
            "package_id": item["package_id"],
            "resource_id": item["resource_id"],
            "url": item["url"],
            "local_path": str(dest),
            "ckan_expected_size": ckan_meta.get("size"),
            "ckan_md5": ckan_meta.get("md5"),
            "ckan_datastore_contains_all": ckan_meta.get("datastore_contains_all_records_of_source_file"),
            **dl_info,
        }

    # 1. Extract CWC Manual Daily Rainfall (2014-2025) for Nanded + Upstream Godavari stations
    rain_extract = extract_cwc_catchment_subset(
        source_files=[
            ("1991_2020", "f834e1fe-a0e0-4134-a23f-78e3e2eb73b3", PHASE2G_RAW_DIR / "rainfall_manual_daily_cwc_mh_1991_2020.csv"),
            ("2021_2025", "1d7a5f00-64a9-484d-a1fa-f77a8ad3f23d", PHASE2G_RAW_DIR / "rainfall_manual_daily_cwc_mh_2021_2025.csv"),
        ],
        output_csv_path=PHASE2G_PROCESSED_DIR / "cwc_godavari_station_daily_rainfall_2014_2025.csv",
        allowed_stations=HYDROLOGICAL_STATION_ALLOWLIST,
        value_column="Manual Daily Rainfall (mm)",
    )

    # 2. Extract CWC Manual Daily River Discharge (2014-2025) for Nanded + Upstream Godavari stations
    discharge_extract = extract_cwc_catchment_subset(
        source_files=[
            ("2001_2025", "9c659865-ab21-4ffa-a3f9-edbae14f5c86", PHASE2G_RAW_DIR / "river_discharge_manual_daily_cwc_mh_2001_2025.csv"),
        ],
        output_csv_path=PHASE2G_PROCESSED_DIR / "cwc_godavari_daily_discharge_2014_2025.csv",
        allowed_stations=HYDROLOGICAL_STATION_ALLOWLIST,
        value_column="Manual Daily River Water Discharge (m3/sec)",
    )

    # 3. Extract Upstream Godavari/Purna Manual Hourly River Water Level (2014-2025) from untouched Phase 2B raw CSVs
    upstream_stage_extract = extract_cwc_catchment_subset(
        source_files=[
            ("1991_2020", "2b9fc001-0bb8-4577-b923-dbabbc6f063f", PHASE2B_RAW_DIR / "rwl_manual_hr_cwc_006_1991_2020.csv"),
            ("2021_2025", "fd97393a-f830-421c-81c7-f836f1ec2f3d", PHASE2B_RAW_DIR / "rwl_manual_hr_cwc_006_2021_2025.csv"),
        ],
        output_csv_path=PHASE2G_PROCESSED_DIR / "cwc_godavari_upstream_hourly_stage_2014_2025.csv",
        allowed_stations=set(UPSTREAM_STAGE_STATIONS.keys()),
        value_column="River Water Level Manual Hourly (meter)",
    )

    provenance = {
        "phase": "2G",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "downstream_yelli_excluded": True,
        "upstream_station_metadata": UPSTREAM_STAGE_STATIONS,
        "raw_downloads": downloaded_records,
        "derived_extracts": {
            "cwc_station_daily_rainfall": rain_extract,
            "cwc_station_daily_discharge": discharge_extract,
            "cwc_upstream_hourly_stage": upstream_stage_extract,
        },
    }
    prov_path = PHASE2G_DIR / "phase2g_acquisition_provenance.json"
    prov_path.write_text(json.dumps(provenance, indent=2), encoding="utf-8")
    return provenance


if __name__ == "__main__":
    print(json.dumps(run_phase2g_acquisition(), indent=2))
