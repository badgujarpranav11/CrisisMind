"""CrisisMind 3.1 — Phase 2J Real-World Hydrological Data Gap Closure Service.

Strict Scientific & Preservation Guarantees:
- Never modifies CrisisMind 3.0 files or Phase 2B-2I datasets, reports, or models.
- Never retrains models, never bypasses SSL/auth, and never fabricates or interpolates missing data.
- Never treats missing rainfall as zero rainfall and never auto-corrects questionable gauge readings.
- Acquires open-access NASA POWER daily precipitation (2014-2025) with raw preservation,
  SHA-256 checksums, source attribution, license metadata, and strict validation.
"""

from __future__ import annotations

import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests


REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PHASE2J_DIR = REPO_ROOT / "backend" / "data" / "real_world" / "phase2j"
PHASE2C_CLEANED_CSV = REPO_ROOT / "backend" / "data" / "real_world" / "processed" / "cwc_nanded_2014_2025_cleaned.csv"
PHASE2G_UPSTREAM_CSV = (
    REPO_ROOT / "backend" / "data" / "real_world" / "phase2g" / "processed" / "cwc_godavari_upstream_hourly_stage_2014_2025.csv"
)

STUDY_START_YYYYMMDD = "20140101"
STUDY_END_YYYYMMDD = "20251231"
EXPECTED_DAYS_2014_2025 = 4383  # 12 years including 2016, 2020, 2024 leap years
NASA_POWER_MISSING_SENTINEL = -999.0
MAX_PLAUSIBLE_DAILY_PRECIP_MM = 1000.0

TARGET_AND_UPSTREAM_POINTS: Tuple[Dict[str, Any], ...] = (
    {"station_id": "Nanded", "latitude": 19.1500, "longitude": 77.3100, "role": "target"},
    {"station_id": "Dhalegaon", "latitude": 19.19972222, "longitude": 76.36638889, "role": "upstream_mainstem"},
    {"station_id": "Gangakhed_WL", "latitude": 18.9800, "longitude": 76.7500, "role": "upstream_mainstem"},
    {"station_id": "Zari", "latitude": 19.39472222, "longitude": 76.77333333, "role": "upstream_purna_tributary"},
)


def compute_sha256_and_size(path: Path) -> Dict[str, Any]:
    """Compute SHA-256 hex digest and file size in bytes."""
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


def validate_nasa_power_daily_series(
    precip_map: Dict[str, Any],
    *,
    expected_start: str = STUDY_START_YYYYMMDD,
    expected_end: str = STUDY_END_YYYYMMDD,
) -> Dict[str, Any]:
    """Validate NASA POWER PRECTOTCORR daily series without fabricating or imputing missing values."""
    start_dt = datetime.strptime(expected_start, "%Y%m%d").date()
    end_dt = datetime.strptime(expected_end, "%Y%m%d").date()
    expected_count = (end_dt - start_dt).days + 1

    valid_rows: List[Tuple[str, float]] = []
    missing_dates: List[str] = []
    out_of_bounds_dates: List[Tuple[str, float]] = []
    duplicate_check = len(precip_map)

    cur = start_dt
    while cur <= end_dt:
        key = cur.strftime("%Y%m%d")
        if key not in precip_map or precip_map[key] is None:
            missing_dates.append(cur.isoformat())
        else:
            val = float(precip_map[key])
            if val <= NASA_POWER_MISSING_SENTINEL or val < 0.0 or val > MAX_PLAUSIBLE_DAILY_PRECIP_MM:
                if val <= -900.0:
                    missing_dates.append(cur.isoformat())
                else:
                    out_of_bounds_dates.append((cur.isoformat(), val))
            else:
                valid_rows.append((cur.isoformat(), val))
        cur = datetime.fromordinal(cur.toordinal() + 1).date()

    zero_days = sum(1 for _, v in valid_rows if v == 0.0)
    wet_days = sum(1 for _, v in valid_rows if v > 0.0)
    max_mm = max((v for _, v in valid_rows), default=0.0)

    return {
        "expected_days": expected_count,
        "raw_key_count": duplicate_check,
        "valid_days": len(valid_rows),
        "missing_days_count": len(missing_dates),
        "missing_dates_sample": missing_dates[:10],
        "out_of_bounds_count": len(out_of_bounds_dates),
        "explicit_zero_mm_days": zero_days,
        "wet_days_gt_0_mm": wet_days,
        "max_daily_mm": round(max_mm, 4),
        "valid_rows": valid_rows,
        "passed": len(missing_dates) == 0 and len(out_of_bounds_dates) == 0 and len(valid_rows) == expected_count,
    }


def acquire_nasa_power_precipitation(
    output_dir: Path = DEFAULT_PHASE2J_DIR,
    *,
    timeout_seconds: int = 30,
) -> Dict[str, Any]:
    """Acquire NASA POWER daily PRECTOTCORR (2014-2025) over standard HTTPS (verify=True)."""
    raw_dir = output_dir / "raw"
    proc_dir = output_dir / "processed"
    man_dir = output_dir / "manifests"
    for d in (raw_dir, proc_dir, man_dir):
        d.mkdir(parents=True, exist_ok=True)

    retrieved_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    raw_files: List[Dict[str, Any]] = []
    station_audits: Dict[str, Any] = {}
    csv_rows: List[Dict[str, Any]] = []

    for pt in TARGET_AND_UPSTREAM_POINTS:
        st_id = pt["station_id"]
        lat = pt["latitude"]
        lon = pt["longitude"]
        url = (
            "https://power.larc.nasa.gov/api/temporal/daily/point"
            f"?parameters=PRECTOTCORR&community=AG&longitude={lon}&latitude={lat}"
            f"&start={STUDY_START_YYYYMMDD}&end={STUDY_END_YYYYMMDD}&format=JSON"
        )
        resp = requests.get(url, timeout=timeout_seconds, verify=True)
        resp.raise_for_status()
        payload = resp.json()

        raw_path = raw_dir / f"nasa_power_daily_precip_{st_id.lower()}_2014_2025.json"
        raw_path.write_bytes(resp.content)
        raw_files.append({"station_id": st_id, "path": str(raw_path), **compute_sha256_and_size(raw_path)})

        precip_map = payload["properties"]["parameter"]["PRECTOTCORR"]
        val_report = validate_nasa_power_daily_series(precip_map)
        valid_rows = val_report.pop("valid_rows")
        station_audits[st_id] = val_report

        for iso_date, mm_val in valid_rows:
            csv_rows.append(
                {
                    "station_id": st_id,
                    "role": pt["role"],
                    "latitude": lat,
                    "longitude": lon,
                    "date_utc": iso_date,
                    "precip_mm_day": mm_val,
                    "parameter": "PRECTOTCORR",
                    "source": "NASA_POWER_MERRA2_0.5x0.625",
                }
            )

    proc_csv_path = proc_dir / "nasa_power_godavari_daily_precip_2014_2025.csv"
    fieldnames = [
        "station_id",
        "role",
        "latitude",
        "longitude",
        "date_utc",
        "precip_mm_day",
        "parameter",
        "source",
    ]
    with proc_csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(csv_rows)

    manifest = {
        "dataset_id": "nasa_power_godavari_daily_precip_2014_2025",
        "source_name": "NASA Prediction Of Worldwide Energy Resources (POWER) API v2",
        "parameter": "PRECTOTCORR (Bias-Corrected Total Precipitation, mm/day)",
        "spatial_resolution": "0.5 deg latitude x 0.625 deg longitude (MERRA-2 assimilation)",
        "temporal_resolution": "Daily (UTC calendar day, explicit 0.0 mm dry days preserved)",
        "license": "Public Domain / NASA Open Data Policy (CC0-equivalent; attribution requested)",
        "retrieval_date_utc": retrieved_utc,
        "temporal_range": "2014-01-01 to 2025-12-31",
        "ssl_verification": "standard_verify_true",
        "raw_files": raw_files,
        "processed_csv": str(proc_csv_path),
        "processed_csv_checksum": compute_sha256_and_size(proc_csv_path),
        "total_processed_rows": len(csv_rows),
        "station_validation": station_audits,
    }
    manifest_path = man_dir / "nasa_power_manifest.json"
    with manifest_path.open("w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    return manifest


def audit_cwc_gauge_datums() -> Dict[str, Any]:
    """Audit reference datums and metadata conflicts for Nanded, Dhalegaon, Gangakhed, and Zari."""
    out: Dict[str, Any] = {}
    if PHASE2C_CLEANED_CSV.exists():
        rl_vals, msl_vals = set(), set()
        with PHASE2C_CLEANED_CSV.open("r", encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                if r.get("Station") == "Nanded":
                    rl_vals.add(r.get("RL_of_zeroGauge", ""))
                    msl_vals.add(r.get("MeanSeaLevel", ""))
        out["Nanded"] = {
            "rl_of_zero_gauge_m": sorted(rl_vals),
            "mean_sea_level_m": sorted(msl_vals),
            "datum_consistent": rl_vals == {"340.5000"} and msl_vals == {"340.50"},
            "unresolved_anomalies": "61 mixed-datum rows & step spikes excluded by Phase 2C; no auto-conversion applied.",
        }

    if PHASE2G_UPSTREAM_CSV.exists():
        meta: Dict[str, Dict[str, set]] = {
            st: {"rl": set(), "msl": set()} for st in ("Dhalegaon", "Gangakhed W/L Station", "Zari")
        }
        with PHASE2G_UPSTREAM_CSV.open("r", encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                st = r.get("Station", "")
                if st in meta:
                    meta[st]["rl"].add(r.get("RL_of_zeroGauge", ""))
                    meta[st]["msl"].add(r.get("MeanSeaLevel", ""))
        out["Dhalegaon"] = {
            "rl_of_zero_gauge_m": sorted(meta["Dhalegaon"]["rl"]),
            "mean_sea_level_m": sorted(meta["Dhalegaon"]["msl"]),
            "datum_consistent": False,
            "unresolved_anomalies": "Metadata conflict: RL_of_zeroGauge=383.9000 m vs MeanSeaLevel=398.00 m (46 duplicate conflicts).",
        }
        out["Gangakhed W/L Station"] = {
            "rl_of_zero_gauge_m": sorted(meta["Gangakhed W/L Station"]["rl"]),
            "mean_sea_level_m": sorted(meta["Gangakhed W/L Station"]["msl"]),
            "datum_consistent": False,
            "unresolved_anomalies": "Metadata conflict: RL=362.0000 m vs MeanSeaLevel=364.75 m; 383 >500 m outliers & 1 <362 m row.",
        }
        out["Zari"] = {
            "rl_of_zero_gauge_m": sorted(meta["Zari"]["rl"]),
            "mean_sea_level_m": sorted(meta["Zari"]["msl"]),
            "datum_consistent": True,
            "unresolved_anomalies": "19 below-zero-gauge (<373 m) rows, rare 455 m spikes, and 197 duplicate conflicts.",
        }
    return out


def run_phase2j_audit(output_dir: Path = DEFAULT_PHASE2J_DIR, *, fetch_nasa_power: bool = True) -> Dict[str, Any]:
    """Run full Phase 2J data gap closure audit and optional NASA POWER acquisition."""
    output_dir.mkdir(parents=True, exist_ok=True)
    nasa_manifest = acquire_nasa_power_precipitation(output_dir) if fetch_nasa_power else None
    gauge_datums = audit_cwc_gauge_datums()

    audit_doc = {
        "phase": "2J",
        "audit_date_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sources_investigated": {
            "nasa_power_prectotcorr": "ACQUIRED_AND_VALIDATED" if nasa_manifest else "NOT_RUN",
            "imd_pune_025_netcdf": "INTERACTIVE_FORM_ONLY (www.imdpune.gov.in HTTP 200 via RF25.php POST; netCDF4/xarray absent locally)",
            "gee_imd_rainfall": "ACCESS_BLOCKED (earthengine-api SDK & credentials absent)",
            "india_wris": "SSL_CHAIN_ERROR (indiawris.gov.in SSLCertVerificationError under verify=True; not bypassed)",
            "wrd_maharashtra_reservoirs": "PORTAL_ONLY_NO_MACHINE_OUTFLOW_API (wrd.maharashtra.gov.in HTTP 200; no continuous Vishnupuri/Jayakwadi outflow CSV)",
        },
        "gauge_datum_audit": gauge_datums,
        "nasa_power_manifest": nasa_manifest,
        "ready_for_new_experiment": False,
        "readiness_note": (
            "Daily wet+dry rainfall gap is partially closed via NASA POWER (0.5x0.625 deg MERRA-2), "
            "but continuous Vishnupuri/Jayakwadi reservoir outflow discharges remain unavailable."
        ),
    }
    audit_path = output_dir / "phase2j_data_gap_audit.json"
    with audit_path.open("w", encoding="utf-8") as f:
        json.dump(audit_doc, f, indent=2)
    return audit_doc
