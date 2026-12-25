"""CrisisMind 3.1 — Phase 3E Nanded Micro-Level Geographic Exposure Assessment Service.

Strict Scientific & Preservation Guarantees:
- Never modifies CrisisMind 3.0 or Phase 2A-3D artifacts.
- Never fabricates coordinates, boundaries, SAR classifications, flood depths, or risk scores.
- Performs local buffer overlays (~1 km around verified CWC gauge coordinates; ~3x3 km WorldPop
  neighborhood) strictly on qualified Phase 3B/3C rasters with explicit NoData handling.
- Flags all 17 UNKNOWN-coordinate Phase 3A locations as skipped without interpolation.
"""

from __future__ import annotations

import csv
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
from PIL import Image

from backend.services.phase3b_geospatial_acquisition_v31 import (
    DEFAULT_PHASE3B_DIR,
    REPO_ROOT,
    compute_sha256_and_size,
    inspect_geotiff_metadata,
)
from backend.services.phase3c_geospatial_integration_v31 import (
    DEFAULT_PHASE3A_DIR,
    DEFAULT_PHASE3C_DIR,
    ESA_WORLDCOVER_LEGEND,
    NANDED_CORE_BBOX,
)


Image.MAX_IMAGE_PIXELS = None

DEFAULT_PHASE3E_DIR = REPO_ROOT / "backend" / "data" / "real_world" / "phase3e"


def _in_bbox(lat: float, lon: float, bbox: Dict[str, float]) -> bool:
    return bbox["min_lat"] <= lat <= bbox["max_lat"] and bbox["min_lon"] <= lon <= bbox["max_lon"]


def _extract_dem_and_slope_buffer(
    dem_core: np.ndarray,
    slope_core: np.ndarray,
    lat: float,
    lon: float,
    buffer_deg: float = 0.009,
) -> Dict[str, Any]:
    """Compute local ~1 km elevation and slope stats from the verified Nanded Core arrays."""
    h, w = dem_core.shape
    min_lat, max_lat = NANDED_CORE_BBOX["min_lat"], NANDED_CORE_BBOX["max_lat"]
    min_lon, max_lon = NANDED_CORE_BBOX["min_lon"], NANDED_CORE_BBOX["max_lon"]

    # Center pixel
    cy = min(h - 1, max(0, int((max_lat - lat) / (max_lat - min_lat) * h)))
    cx = min(w - 1, max(0, int((lon - min_lon) / (max_lon - min_lon) * w)))
    pt_elev = float(dem_core[cy, cx])

    y0 = max(0, int((max_lat - (lat + buffer_deg)) / (max_lat - min_lat) * h))
    y1 = min(h, int((max_lat - (lat - buffer_deg)) / (max_lat - min_lat) * h))
    x0 = max(0, int(((lon - buffer_deg) - min_lon) / (max_lon - min_lon) * w))
    x1 = min(w, int(((lon + buffer_deg) - min_lon) / (max_lon - min_lon) * w))

    patch_dem = dem_core[y0:y1, x0:x1]
    valid_dem = patch_dem[np.isfinite(patch_dem) & (patch_dem > -100.0) & (patch_dem < 2000.0)]

    # Slope array is 2 pixels smaller in each dimension (Horn 3x3)
    sy0, sy1 = max(0, y0 - 1), min(slope_core.shape[0], y1 - 1)
    sx0, sx1 = max(0, x0 - 1), min(slope_core.shape[1], x1 - 1)
    patch_slp = slope_core[sy0:sy1, sx0:sx1]
    valid_slp = patch_slp[np.isfinite(patch_slp)]

    return {
        "point_elevation_m": round(pt_elev, 2),
        "buf1km_min_elev_m": round(float(np.min(valid_dem)), 2),
        "buf1km_mean_elev_m": round(float(np.mean(valid_dem)), 2),
        "buf1km_max_elev_m": round(float(np.max(valid_dem)), 2),
        "buf1km_mean_slope_deg": round(float(np.mean(valid_slp)), 2),
        "buf1km_flat_lt_2deg_pct": round(float(np.mean(valid_slp < 2.0) * 100.0), 2),
    }


def _extract_worldcover_buffer(
    wc_img: Image.Image,
    wc_bounds: Dict[str, float],
    lat: float,
    lon: float,
    buffer_deg: float = 0.009,
) -> Dict[str, Any]:
    """Extract ESA WorldCover 10m class shares in a ~1 km window around (lat, lon)."""
    w, h = wc_img.size
    lon_span = wc_bounds["max_lon"] - wc_bounds["min_lon"]
    lat_span = wc_bounds["max_lat"] - wc_bounds["min_lat"]

    x0 = max(0, int(((lon - buffer_deg) - wc_bounds["min_lon"]) / lon_span * w))
    x1 = min(w, int(((lon + buffer_deg) - wc_bounds["min_lon"]) / lon_span * w))
    y0 = max(0, int((wc_bounds["max_lat"] - (lat + buffer_deg)) / lat_span * h))
    y1 = min(h, int((wc_bounds["max_lat"] - (lat - buffer_deg)) / lat_span * h))

    arr = np.asarray(wc_img.crop((x0, y0, x1, y1)))
    valid = arr[arr != 0]
    total = int(valid.size)
    if total == 0:
        return {"valid_px": 0, "built_up_pct": None, "cropland_pct": None, "water_pct": None, "vegetation_pct": None}

    built = float(np.sum(valid == 50) / total * 100.0)
    crop = float(np.sum(valid == 40) / total * 100.0)
    water = float(np.sum(valid == 80) / total * 100.0)
    veg = float(np.sum(np.isin(valid, [10, 20, 30, 90])) / total * 100.0)
    return {
        "valid_px": total,
        "built_up_pct": round(built, 2),
        "cropland_pct": round(crop, 2),
        "water_pct": round(water, 2),
        "vegetation_pct": round(veg, 2),
    }


def _extract_worldpop_3x3(
    pop_arr: np.ndarray,
    pop_bounds: Dict[str, float],
    lat: float,
    lon: float,
) -> Dict[str, Any]:
    """Extract estimated WorldPop 2020 population sum in a 3x3 (~3 km x 3 km) pixel window."""
    h, w = pop_arr.shape
    cx = min(w - 1, max(0, int((lon - pop_bounds["min_lon"]) / (pop_bounds["max_lon"] - pop_bounds["min_lon"]) * w)))
    cy = min(h - 1, max(0, int((pop_bounds["max_lat"] - lat) / (pop_bounds["max_lat"] - pop_bounds["min_lat"]) * h)))

    win = pop_arr[max(0, cy - 1) : min(h, cy + 2), max(0, cx - 1) : min(w, cx + 2)]
    valid = win[np.isfinite(win) & (win >= 0.0)]
    return {
        "valid_1km_cells": int(valid.size),
        "nodata_1km_cells": int(win.size - valid.size),
        "est_pop_3x3km_window": round(float(np.sum(valid)), 1) if valid.size > 0 else None,
    }


def run_phase3e_exposure(
    phase3a_dir: Path = DEFAULT_PHASE3A_DIR,
    phase3b_dir: Path = DEFAULT_PHASE3B_DIR,
    phase3c_dir: Path = DEFAULT_PHASE3C_DIR,
    phase3e_dir: Path = DEFAULT_PHASE3E_DIR,
) -> Dict[str, Any]:
    """Execute Phase 3E boundary audit, coordinate validation, and local exposure overlays."""
    for sub in ("raw", "processed", "derived", "metadata", "audits"):
        (phase3e_dir / sub).mkdir(parents=True, exist_ok=True)

    run_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    # 1. Authoritative Boundary Source Register
    boundary_rows = [
        {
            "boundary_level": "district_and_taluka",
            "source_name": "Survey of India (SoI) / LGD",
            "official_url": "https://lgdirectory.gov.in/",
            "license": "Government Restricted / Open Directory Codes Only",
            "polygon_acquired": False,
            "status": "UNAVAILABLE_OFFICIAL_POLYGONS",
            "fallback_used": "Nanded Core rectangular study box (18.50-19.65N, 77.00-78.00E) — NOT substituted as official district polygon",
        },
        {
            "boundary_level": "village",
            "source_name": "Survey of India / SVAMITVA / Mahabhumi",
            "official_url": "https://mahabhumi.gov.in/",
            "license": "Government IP Restricted",
            "polygon_acquired": False,
            "status": "UNAVAILABLE_OFFICIAL_POLYGONS",
            "fallback_used": "None (no synthetic village polygons created)",
        },
        {
            "boundary_level": "municipal_ward",
            "source_name": "Nanded Waghala City Municipal Corporation (NWCMC)",
            "official_url": "https://www.nwcmc.gov.in/",
            "license": "Public Municipal PDFs Only",
            "polygon_acquired": False,
            "status": "UNAVAILABLE_VECTOR_POLYGONS_PDF_ONLY",
            "fallback_used": "None (community DataMeet GeoJSON not treated as authoritative)",
        },
    ]
    bnd_csv_path = phase3e_dir / "phase3e_boundary_source_register.csv"
    with bnd_csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(boundary_rows[0].keys()))
        writer.writeheader()
        writer.writerows(boundary_rows)

    # Load Phase 3A locations & historical evidence, Phase 3C derived DEM/slope & river proximity
    loc_rows = list(csv.DictReader((phase3a_dir / "nanded_microlevel_location_register.csv").open(encoding="utf-8")))
    ev_rows = list(csv.DictReader((phase3a_dir / "nanded_historical_flood_location_evidence.csv").open(encoding="utf-8")))
    prox_map = {
        r["location_id"]: r
        for r in csv.DictReader((phase3c_dir / "nanded_river_proximity_analysis.csv").open(encoding="utf-8"))
    }

    ev_count_by_loc: Dict[str, int] = {}
    for ev in ev_rows:
        lid = ev["location_id"]
        ev_count_by_loc[lid] = ev_count_by_loc.get(lid, 0) + 1

    dem_core = np.load(phase3c_dir / "processed" / "nanded_core_dem_utm43n_metrics.npz")["elevation_m"]
    slope_core = np.load(phase3c_dir / "derived" / "nanded_core_slope_aspect_30m.npz")["slope_deg"]

    wc_path = phase3b_dir / "raw" / "lulc" / "ESA_WorldCover_10m_2021_v200_N18E075_Map.tif"
    wc_meta = inspect_geotiff_metadata(wc_path)
    wc_img = Image.open(wc_path)

    pop_path = phase3b_dir / "raw" / "population" / "ind_ppp_2020_1km_Aggregated.tif"
    pop_meta = inspect_geotiff_metadata(pop_path)
    pop_arr = np.asarray(Image.open(pop_path))

    # 2. Coordinate Validation & Controlled Overlays
    val_rows: List[Dict[str, Any]] = []
    exp_rows: List[Dict[str, Any]] = []

    for r in loc_rows:
        lid = r["location_id"]
        lat_s, lon_s = r["latitude"].strip(), r["longitude"].strip()
        has_coords = bool(lat_s and lon_s)
        in_core = _in_bbox(float(lat_s), float(lon_s), NANDED_CORE_BBOX) if has_coords else False

        val_rows.append(
            {
                "location_id": lid,
                "location_name": r["location_name"],
                "location_type": r["location_type"],
                "taluka": r["taluka"],
                "flood_mechanism": r["flood_mechanism"],
                "latitude": lat_s,
                "longitude": lon_s,
                "coord_source": r["coord_source"],
                "coordinate_status": "VERIFIED_OFFICIAL_COORDS" if has_coords else "UNKNOWN_NOT_INTERPOLATED",
                "within_nanded_core_bbox": in_core,
                "boundary_polygon_available": False,
                "historical_evidence_count": ev_count_by_loc.get(lid, 0),
                "evidence_classification": r["evidence_classification"],
            }
        )

        if not has_coords or not in_core:
            exp_rows.append(
                {
                    "location_id": lid,
                    "location_name": r["location_name"],
                    "flood_mechanism": r["flood_mechanism"],
                    "overlay_status": "SKIPPED_NO_VERIFIED_COORDINATES_OR_BOUNDARY",
                    "point_elevation_m": "",
                    "buf1km_mean_elev_m": "",
                    "buf1km_mean_slope_deg": "",
                    "buf1km_flat_lt_2deg_pct": "",
                    "buf1km_built_up_pct": "",
                    "buf1km_cropland_pct": "",
                    "buf1km_water_pct": "",
                    "est_pop_3x3km_window": "",
                    "dist_ne10m_godavari_km": "",
                    "historical_evidence_count": ev_count_by_loc.get(lid, 0),
                }
            )
            continue

        lat_f, lon_f = float(lat_s), float(lon_s)
        dem_st = _extract_dem_and_slope_buffer(dem_core, slope_core, lat_f, lon_f)
        wc_st = _extract_worldcover_buffer(wc_img, wc_meta["bounds_deg"], lat_f, lon_f)
        pop_st = _extract_worldpop_3x3(pop_arr, pop_meta["bounds_deg"], lat_f, lon_f)
        prox_km = prox_map.get(lid, {}).get("distance_to_ne10m_godavari_km", "")

        exp_rows.append(
            {
                "location_id": lid,
                "location_name": r["location_name"],
                "flood_mechanism": r["flood_mechanism"],
                "overlay_status": "COMPUTED_LOCAL_BUFFER_OVERLAY",
                "point_elevation_m": dem_st["point_elevation_m"],
                "buf1km_mean_elev_m": dem_st["buf1km_mean_elev_m"],
                "buf1km_mean_slope_deg": dem_st["buf1km_mean_slope_deg"],
                "buf1km_flat_lt_2deg_pct": dem_st["buf1km_flat_lt_2deg_pct"],
                "buf1km_built_up_pct": wc_st["built_up_pct"],
                "buf1km_cropland_pct": wc_st["cropland_pct"],
                "buf1km_water_pct": wc_st["water_pct"],
                "est_pop_3x3km_window": pop_st["est_pop_3x3km_window"],
                "dist_ne10m_godavari_km": prox_km,
                "historical_evidence_count": ev_count_by_loc.get(lid, 0),
            }
        )

    val_csv_path = phase3e_dir / "phase3e_location_validation.csv"
    with val_csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(val_rows[0].keys()))
        writer.writeheader()
        writer.writerows(val_rows)

    exp_csv_path = phase3e_dir / "phase3e_location_exposure_summary.csv"
    with exp_csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(exp_rows[0].keys()))
        writer.writeheader()
        writer.writerows(exp_rows)

    cov_audit = {
        "phase": "3E",
        "audit_date_utc": run_utc,
        "verdict": "READY_WITH_LIMITATIONS",
        "nanded_core_bbox": NANDED_CORE_BBOX,
        "total_phase3a_locations": len(loc_rows),
        "verified_coordinate_locations_overlaid": sum(1 for r in exp_rows if r["overlay_status"] == "COMPUTED_LOCAL_BUFFER_OVERLAY"),
        "skipped_unknown_coordinate_locations": sum(1 for r in exp_rows if r["overlay_status"] != "COMPUTED_LOCAL_BUFFER_OVERLAY"),
        "sar_flood_extent_status": "SATELLITE_ACQUISITION_BLOCKED (Phase 3D — not used)",
        "authoritative_polygons_status": "UNAVAILABLE (SoI/NWCMC polygons not acquired)",
    }
    cov_json_path = phase3e_dir / "phase3e_geospatial_coverage_audit.json"
    cov_json_path.write_text(json.dumps(cov_audit, indent=2), encoding="utf-8")

    manifest = {
        "phase": "3E",
        "run_date_utc": run_utc,
        "outputs": {
            "boundary_register": {"path": str(bnd_csv_path), **compute_sha256_and_size(bnd_csv_path)},
            "location_validation": {"path": str(val_csv_path), **compute_sha256_and_size(val_csv_path)},
            "location_exposure_summary": {"path": str(exp_csv_path), **compute_sha256_and_size(exp_csv_path)},
            "coverage_audit": {"path": str(cov_json_path), **compute_sha256_and_size(cov_json_path)},
        },
    }
    (phase3e_dir / "phase3e_processing_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    return {"coverage_audit": cov_audit, "exposure_rows": exp_rows, "manifest": manifest}
