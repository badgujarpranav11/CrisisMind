"""CrisisMind 3.1 — Phase 3I Isolated Research Dashboard Data Service.

Strict Scientific & Preservation Guarantees:
- Read-only aggregation of verified Phase 2H, 2I, 2K, 3A, 3C, 3D, 3E, and 3H artifacts.
- Plots ONLY the 5 verified CWC gauge locations; keeps all 17 unresolved locations in a
  separate unplotted list with plotted_on_map=False.
- Clearly labels measured observations, derived geographic summaries, and experimental
  offline forecasts (never operational warnings or flood-risk probabilities).
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Dict, List


REPO_ROOT = Path(__file__).resolve().parents[2]
REAL_WORLD_DIR = REPO_ROOT / "backend" / "data" / "real_world"


def build_nanded_research_dashboard_payload() -> Dict[str, Any]:
    """Assemble verified-only JSON payload for the isolated CrisisMind 3.1 Nanded Research Dashboard."""
    p3a_loc = {
        r["location_id"]: r
        for r in csv.DictReader((REAL_WORLD_DIR / "phase3a" / "nanded_microlevel_location_register.csv").open(encoding="utf-8"))
    }
    p3e_exp = list(csv.DictReader((REAL_WORLD_DIR / "phase3e" / "phase3e_location_exposure_summary.csv").open(encoding="utf-8")))
    p3h_unc = list(csv.DictReader((REAL_WORLD_DIR / "phase3h" / "phase3h_geographic_uncertainty_register.csv").open(encoding="utf-8")))

    verified_gauges: List[Dict[str, Any]] = []
    for r in p3e_exp:
        if r["overlay_status"] != "COMPUTED_LOCAL_BUFFER_OVERLAY":
            continue
        lid = r["location_id"]
        meta = p3a_loc[lid]
        verified_gauges.append(
            {
                "location_id": lid,
                "location_name": r["location_name"],
                "taluka": meta["taluka"],
                "river_or_tributary": meta["river_or_tributary"],
                "flood_mechanism": r["flood_mechanism"],
                "latitude": float(meta["latitude"]),
                "longitude": float(meta["longitude"]),
                "coord_source": meta["coord_source"],
                "plotted_on_map": True,
                "local_1km_summary": {
                    "data_type": "DERIVED_GEOGRAPHIC_SUMMARY",
                    "point_elevation_m": float(r["point_elevation_m"]),
                    "buf1km_mean_elev_m": float(r["buf1km_mean_elev_m"]),
                    "buf1km_mean_slope_deg": float(r["buf1km_mean_slope_deg"]),
                    "buf1km_flat_lt_2deg_pct": float(r["buf1km_flat_lt_2deg_pct"]),
                    "buf1km_built_up_pct": float(r["buf1km_built_up_pct"]),
                    "buf1km_cropland_pct": float(r["buf1km_cropland_pct"]),
                    "buf1km_water_pct": float(r["buf1km_water_pct"]),
                    "est_pop_3x3km_window": float(r["est_pop_3x3km_window"]),
                    "population_caveat": "WorldPop 2020 gridded estimate (not official Census count)",
                    "dist_ne10m_godavari_km": float(r["dist_ne10m_godavari_km"]),
                    "distance_caveat": "Approximate distance to 1:10M generalized centerline (not flood risk)",
                },
            }
        )

    unresolved_locations: List[Dict[str, Any]] = []
    for u in p3h_unc:
        unresolved_locations.append(
            {
                "location_id": u["location_id"],
                "original_name": u["original_name"],
                "flood_mechanism": u["flood_mechanism"],
                "existing_evidence": u["existing_evidence"],
                "missing_evidence": u["missing_evidence"],
                "best_authoritative_source": u["best_authoritative_source"],
                "current_status": u["current_status"],
                "plotted_on_map": False,
                "latitude": None,
                "longitude": None,
            }
        )

    # Core geographic summaries (Phase 3C / 3C.1)
    elev = json.loads((REAL_WORLD_DIR / "phase3c" / "nanded_elevation_summary.json").read_text(encoding="utf-8"))
    slope = json.loads((REAL_WORLD_DIR / "phase3c" / "nanded_slope_summary.json").read_text(encoding="utf-8"))
    pop = json.loads((REAL_WORLD_DIR / "phase3c" / "nanded_population_summary.json").read_text(encoding="utf-8"))
    lulc = list(csv.DictReader((REAL_WORLD_DIR / "phase3c1" / "phase3c1_corrected_landcover_summary.csv").open(encoding="utf-8")))

    # Experimental forecast metrics (Phase 2H Tier 1 test_all & test_high_water_ge_348m)
    p2h_rows = list(csv.DictReader((REAL_WORLD_DIR / "experiments" / "phase2h" / "nanded_multi_input_ablation_metrics.csv").open(encoding="utf-8")))
    experimental_forecasts: List[Dict[str, Any]] = []
    for r in p2h_rows:
        if r["tier"] == "tier1_stage_matched" and r["subset"] in ("test_all", "test_high_water_ge_348m"):
            if r["config"] in ("config_a_persistence", "config_b_stage_only_linear", "config_c2_plus_all_qualified_upstream_stage"):
                experimental_forecasts.append(
                    {
                        "horizon_hours": int(r["horizon_hours"]),
                        "subset": r["subset"],
                        "config": r["config"],
                        "sample_count": int(r["sample_count"]),
                        "mae_m": round(float(r["mae_m"]), 4),
                        "rmse_m": round(float(r["rmse_m"]), 4),
                        "bias_m": round(float(r["bias_m"]), 4),
                        "nse": round(float(r["nse"]), 4),
                        "is_experimental": True,
                        "not_operational_warning": True,
                    }
                )

    return {
        "dashboard_id": "crisismind_3_1_nanded_research_dashboard",
        "scientific_disclaimers": {
            "is_experimental": True,
            "not_operational_warning": True,
            "not_flood_probability_or_household_risk": True,
            "summary_notice": (
                "Research-only offline demonstration. Measured CWC gauge data, derived Nanded Core "
                "geographic summaries, and experimental offline stage forecasts are strictly separated. "
                "Do not use for operational flood warnings."
            ),
        },
        "measured_cwc_nanded_context": {
            "data_type": "MEASURED_FEDERAL_SENSOR_OBSERVATION",
            "station": "CWC Nanded Old Bridge",
            "rl_zero_gauge_m": 340.50,
            "warning_level_m": 353.00,
            "danger_level_m": 354.00,
            "hfl_m": 357.10,
            "hfl_date": "2006-08-06",
            "clean_hourly_timestamps_2014_2025": 50879,
            "verified_test_peaks": [
                {"event_id": "NANDED_2024_09", "date": "2024-09-03", "peak_m": 353.64},
                {"event_id": "NANDED_2025_09", "date": "2025-09-28", "peak_m": 353.92},
            ],
        },
        "verified_gauges": verified_gauges,
        "unresolved_locations": unresolved_locations,
        "nanded_core_geographic_summaries": {
            "data_type": "DERIVED_GEOGRAPHIC_SUMMARY",
            "core_bbox": {"min_lat": 18.50, "max_lat": 19.65, "min_lon": 77.00, "max_lon": 78.00},
            "elevation": {
                "min_m": elev["min_elevation_m"],
                "max_m": elev["max_elevation_m"],
                "mean_m": elev["mean_elevation_m"],
                "vertical_datum": elev["vertical_datum"],
            },
            "slope": {
                "mean_deg": slope["mean_slope_deg"],
                "flat_lt_2deg_pct": slope["flat_lt_2deg_pct"],
            },
            "landcover": lulc,
            "population": {
                "estimated_total_in_core_box": pop["estimated_total_population"],
                "caveat": "Rectangular ~13,440 km2 WorldPop 2020 estimate (exceeds Nanded district ~10,528 km2; not Census).",
            },
        },
        "experimental_forecast_benchmarks": {
            "data_type": "EXPERIMENTAL_OFFLINE_BENCHMARK",
            "phase2h_verdict": "PARTIAL_IMPROVEMENT",
            "phase2i_verdict": "PARTIAL",
            "phase2k_rainfall_verdict": "NO_IMPROVEMENT",
            "metrics": experimental_forecasts,
        },
        "provenance_and_limitations": {
            "missing_reservoir_releases": "Vishnupuri S.C.V.P. and Jayakwadi continuous dam-outflow m3/s unavailable (causes -2.074 m t+24h high-water bias).",
            "rainfall_limitation": "NASA POWER daily PRECTOTCORR (0.5x0.625 deg) yielded NO_IMPROVEMENT over Config C2.",
            "satellite_sar_status": "SATELLITE_ACQUISITION_BLOCKED (CDSE OAuth2 HTTP 401; no SAR floodwater classified).",
            "boundary_status": "Official district, taluka, village, and NWCMC ward polygons unavailable (17 locations unplotted).",
        },
    }
