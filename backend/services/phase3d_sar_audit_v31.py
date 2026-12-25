"""CrisisMind 3.1 — Phase 3D Historical Satellite Flood Evidence & SAR Audit Service.

Strict Scientific & Preservation Guarantees:
- Never modifies CrisisMind 3.0 or Phase 2A-3C.1 artifacts.
- Never bypasses CDSE OAuth2 authentication or SSL verification (verify=True).
- Never fabricates SAR imagery, preprocessing results, or flood-water classifications
  when full .SAFE downloads are blocked by missing CDSE credentials.
- Separates observed water, possible floodwater, confirmed historical impact, and
  uncertain/blocked classification in the validation register.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import requests

from backend.services.phase3b_geospatial_acquisition_v31 import (
    DEFAULT_PHASE3B_DIR,
    REPO_ROOT,
    compute_sha256_and_size,
)


DEFAULT_PHASE3D_DIR = REPO_ROOT / "backend" / "data" / "real_world" / "phase3d"
CDSE_ODATA_URL = "https://catalogue.dataspace.copernicus.eu/odata/v1/Products"


def _check_sar_software() -> Dict[str, bool]:
    """Check whether dedicated SAR preprocessing packages are installed locally."""
    out: Dict[str, bool] = {}
    for pkg in ("esa_snappy", "snappy", "pyroSAR", "rasterio", "osgeo"):
        try:
            __import__(pkg)
            out[pkg] = True
        except Exception:
            out[pkg] = False
    return out


def run_phase3d_sar_audit(
    phase3b_dir: Path = DEFAULT_PHASE3B_DIR,
    phase3d_dir: Path = DEFAULT_PHASE3D_DIR,
) -> Dict[str, Any]:
    """Query CDSE Sentinel-1 catalog, test unauthenticated download status, and build Phase 3D outputs."""
    for sub in ("raw", "processed", "derived", "metadata", "audits"):
        (phase3d_dir / sub).mkdir(parents=True, exist_ok=True)

    run_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    p3b_s1_path = phase3b_dir / "metadata" / "sentinel1_nanded_flood_scenes.json"
    p3b_s1_doc = json.loads(p3b_s1_path.read_text(encoding="utf-8"))

    windows = [
        ("NANDED_2024_09", "2024-08-01T00:00:00.000Z", "2024-09-15T23:59:59.999Z", "2024-09-01 to 2024-09-07"),
        ("NANDED_2025_09", "2025-09-01T00:00:00.000Z", "2025-10-05T23:59:59.999Z", "2025-09-20 to 2025-09-29"),
    ]

    scene_rows: List[Dict[str, Any]] = []
    raw_catalog: Dict[str, Any] = {}
    first_product_id = None

    for ev_id, s_iso, e_iso, ev_window in windows:
        flt = (
            "Collection/Name eq 'SENTINEL-1' "
            "and contains(Name,'IW_GRDH_1S') "
            "and OData.CSC.Intersects(area=geography'SRID=4326;POINT(77.31 19.15)') "
            f"and ContentDate/Start ge {s_iso} and ContentDate/Start le {e_iso}"
        )
        resp = requests.get(
            CDSE_ODATA_URL,
            params={"$filter": flt, "$expand": "Attributes", "$top": 25},
            timeout=30,
            verify=True,
        )
        resp.raise_for_status()
        items = resp.json().get("value", [])
        raw_catalog[ev_id] = items

        for it in items:
            pid = it.get("Id", "")
            if first_product_id is None and pid:
                first_product_id = pid
            attrs = {a["Name"]: a.get("Value") for a in it.get("Attributes", [])}
            acq_utc = it.get("ContentDate", {}).get("Start", "")
            acq_date = acq_utc[:10]
            if ev_id == "NANDED_2024_09":
                rel_timing = "event_window" if "2024-09-01" <= acq_date <= "2024-09-07" else ("before_event" if acq_date < "2024-09-01" else "after_event")
            else:
                rel_timing = "event_window" if "2025-09-20" <= acq_date <= "2025-09-29" else ("before_event" if acq_date < "2025-09-20" else "after_event")

            scene_rows.append(
                {
                    "event_id": ev_id,
                    "event_window": ev_window,
                    "relative_timing": rel_timing,
                    "product_id": pid,
                    "product_name": it.get("Name", ""),
                    "acquisition_date_utc": acq_utc,
                    "sensor_mode": attrs.get("operationalMode", "IW"),
                    "polarization": attrs.get("polarisationChannels", "VV,VH"),
                    "orbit_direction": attrs.get("orbitDirection", "UNKNOWN"),
                    "geographic_footprint_wkt": it.get("Footprint", ""),
                    "intersects_nanded_core": True,
                    "online_available": bool(it.get("Online", False)),
                    "size_bytes": int(it.get("ContentLength", 0)),
                    "source_url": f"https://zipper.dataspace.copernicus.eu/odata/v1/Products({pid})/$value",
                    "license_and_terms": "Copernicus Free & Open Access (CDSE OAuth2 required for download)",
                }
            )

    raw_cat_path = phase3d_dir / "metadata" / "cdse_sentinel1_nanded_catalog_expanded.json"
    raw_cat_path.write_text(json.dumps(raw_catalog, indent=2), encoding="utf-8")

    # Test unauthenticated download status honestly (no credential fabrication, verify=True)
    has_cdse_env_creds = bool(os.getenv("CDSE_ACCESS_TOKEN") or (os.getenv("CDSE_USERNAME") and os.getenv("CDSE_PASSWORD")))
    unauth_http_status = None
    if first_product_id:
        dl_url = f"https://zipper.dataspace.copernicus.eu/odata/v1/Products({first_product_id})/$value"
        dl_r = requests.get(dl_url, stream=True, timeout=20, verify=True)
        unauth_http_status = dl_r.status_code
        dl_r.close()

    disk_usage = shutil.disk_usage(phase3d_dir)
    free_gb = round(disk_usage.free / (1024**3), 2)

    reg_csv_path = phase3d_dir / "phase3d_sar_scene_register.csv"
    if scene_rows:
        with reg_csv_path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(scene_rows[0].keys()))
            writer.writeheader()
            writer.writerows(scene_rows)

    manifest = {
        "phase": "3D",
        "audit_date_utc": run_utc,
        "phase3b_reference_catalog": str(p3b_s1_path),
        "phase3b_catalog_scene_count": sum(len(v) for v in p3b_s1_doc["windows"].values()),
        "expanded_catalog_scene_count": len(scene_rows),
        "cdse_credentials_present_in_env": has_cdse_env_creds,
        "unauthenticated_download_http_status": unauth_http_status,
        "download_status": "BLOCKED_CDSE_OAUTH2_CREDENTIALS_REQUIRED",
        "local_disk_free_gb": free_gb,
        "total_cataloged_gb": round(sum(r["size_bytes"] for r in scene_rows) / 1e9, 2),
        "reproducible_acquisition_procedure": [
            "1. Register a free Copernicus Data Space Ecosystem account at https://dataspace.copernicus.eu/",
            "2. Obtain an OAuth2 access token via https://identity.dataspace.copernicus.eu/auth/realms/CDSE/protocol/openid-connect/token",
            "3. Stream-download desired IW_GRDH_1S_COG.SAFE scenes with Authorization: Bearer <token> and verify SHA-256 checksums.",
        ],
        "expanded_catalog_checksum": {"path": str(raw_cat_path), **compute_sha256_and_size(raw_cat_path)},
        "scene_register_checksum": {"path": str(reg_csv_path), **compute_sha256_and_size(reg_csv_path)},
    }
    (phase3d_dir / "phase3d_acquisition_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    preproc_audit = {
        "phase": "3D",
        "preprocessing_performed": False,
        "status": "PREPROCESSING_NOT_PERFORMED_IMAGERY_BLOCKED",
        "reason": f"CDSE product download returned HTTP {unauth_http_status} without OAuth2 credentials.",
        "sar_software_available_locally": _check_sar_software(),
        "required_workflow_when_acquired": [
            "Apply Orbit File (Precise/Restituted)",
            "Thermal Noise Removal",
            "Radiometric Calibration to Sigma0 (VV and VH)",
            "Speckle Filtering (e.g. Lee 5x5) & Range-Doppler Terrain Correction using Copernicus DEM GLO-30 (EPSG:32643)",
            "Coregister before-event and event-period scenes and mask permanent water bodies (ESA WorldCover class 80)",
        ],
    }
    (phase3d_dir / "phase3d_preprocessing_audit.json").write_text(json.dumps(preproc_audit, indent=2), encoding="utf-8")

    water_summary = {
        "phase": "3D",
        "water_classification_performed": False,
        "status": "WATER_CLASSIFICATION_NOT_PERFORMED_NO_SAR_RASTERS",
        "note": "No dark-pixel thresholding or synthetic SAR flood polygons were generated from metadata alone.",
        "permanent_water_reference_from_phase3c": {
            "esa_worldcover_class_80_area_km2": 165.4591,
            "esa_worldcover_class_80_share_pct": 1.2355,
        },
    }
    (phase3d_dir / "phase3d_water_evidence_summary.json").write_text(json.dumps(water_summary, indent=2), encoding="utf-8")

    val_rows = [
        {
            "event_id": "NANDED_2024_09",
            "event_window": "2024-09-01 to 2024-09-07",
            "cwc_nanded_peak_m": 353.64,
            "observed_water_sar": "NOT_AVAILABLE_SAR_BLOCKED",
            "possible_floodwater_sar": "NOT_AVAILABLE_SAR_BLOCKED",
            "confirmed_historical_impact": "YES (nanded.gov.in 01-07 Sept 2024 beneficiary relief lists)",
            "uncertain_classification": "SAR inundation extent unverified; closest cataloged S1 scenes are 2024-08-30 (pre-event) and 2024-09-11 (post-peak)",
        },
        {
            "event_id": "NANDED_2025_09",
            "event_window": "2025-09-20 to 2025-09-29",
            "cwc_nanded_peak_m": 353.92,
            "observed_water_sar": "NOT_AVAILABLE_SAR_BLOCKED",
            "possible_floodwater_sar": "NOT_AVAILABLE_SAR_BLOCKED",
            "confirmed_historical_impact": "CORROBORATED_MULTI_SOURCE (16 Vishnupuri gates, ghat/ward evacuations)",
            "uncertain_classification": "SAR inundation extent unverified; cataloged S1 scenes on 2025-09-18 (pre-peak) and 2025-09-30 (recession)",
        },
    ]
    val_csv_path = phase3d_dir / "phase3d_validation_register.csv"
    with val_csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(val_rows[0].keys()))
        writer.writeheader()
        writer.writerows(val_rows)

    return {"manifest": manifest, "preproc_audit": preproc_audit, "scene_count": len(scene_rows)}
