"""CrisisMind 3.1 — Phase 3H Alternative Geographic Data Acquisition & Research Continuity Service.

Strict Scientific & Preservation Guarantees:
- Never modifies CrisisMind 3.0 or Phase 2A-3G artifacts.
- Never repeats Phase 3G portal probes without new technical/documentary reasons.
- Never fabricates coordinates, boundaries, or government responses, and never submits
  external requests or emails.
- Explicitly separates acquired datasets (5 CWC gauges + Phase 3B/3C rasters) from
  alternative official channels identified for future formal/RTI requests.
"""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from backend.services.phase3b_geospatial_acquisition_v31 import REPO_ROOT, compute_sha256_and_size
from backend.services.phase3g_official_acquisition_v31 import DEFAULT_PHASE3G_DIR


DEFAULT_PHASE3H_DIR = REPO_ROOT / "backend" / "data" / "real_world" / "phase3h"


def run_phase3h_continuity(
    phase3g_dir: Path = DEFAULT_PHASE3G_DIR,
    phase3h_dir: Path = DEFAULT_PHASE3H_DIR,
) -> Dict[str, Any]:
    """Generate Phase 3H alternative source register, data-request register, uncertainty register, and continuity assessment."""
    phase3h_dir.mkdir(parents=True, exist_ok=True)
    run_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    # 1. Alternative Official Distribution Channels Register (no duplicate Phase 3G probes)
    alt_sources = [
        {
            "alt_source_id": "ALT_OGD_DATA_GOV_IN",
            "target_gap": "Nanded district, taluka & village directories / coordinates",
            "official_channel": "Open Government Data (OGD) Platform India (data.gov.in)",
            "url": "https://www.data.gov.in/",
            "document_or_dataset": "LGD & Census Village/Sub-District Master Catalogs",
            "access_conditions": "Government Open Data License - India (GODL)",
            "acquired_in_phase3h": False,
            "status": "IDENTIFIED_FOR_TARGETED_CATALOG_EXPORT",
        },
        {
            "alt_source_id": "ALT_DCHB_NANDED_2011",
            "target_gap": "Mukhed & Nanded village boundaries, Census maps, village amenities",
            "official_channel": "Directorate of Census Operations, Maharashtra — District Census Handbook (DCHB) Nanded (2011)",
            "url": "https://censusindia.gov.in/",
            "document_or_dataset": "Census of India 2011 Series-28 Part XII-A & XII-B (Nanded DCHB PDFs)",
            "access_conditions": "Public Government Publication (censusindia.gov.in timed out in Phase 3G)",
            "acquired_in_phase3h": False,
            "status": "IDENTIFIED_PUBLICATION_REQUIRES_MIRROR_OR_ARCHIVE",
        },
        {
            "alt_source_id": "ALT_SEC_MAHARASHTRA_GAZETTE",
            "target_gap": "NWCMC municipal ward boundaries & delimitation maps",
            "official_channel": "State Election Commission (SEC) Maharashtra / Maharashtra Government Gazette",
            "url": "https://mahasec.maharashtra.gov.in/",
            "document_or_dataset": "NWCMC Final Ward Delimitation Gazette Notification & Schedule Maps",
            "access_conditions": "Public Gazette / Municipal Delimitation Record",
            "acquired_in_phase3h": False,
            "status": "IDENTIFIED_FOR_FORMAL_OR_GAZETTE_RETRIEVAL",
        },
        {
            "alt_source_id": "ALT_CWC_NRLD_GMIDC",
            "target_gap": "Vishnupuri Barrage (S.C.V.P. Nanded) official coordinates & continuous outflow",
            "official_channel": "CWC National Register of Large Dams (NRLD) / Godavari Marathwada Irrigation Dev. Corp. (GMIDC)",
            "url": "https://cwc.gov.in/",
            "document_or_dataset": "NRLD Dam Inventory & GMIDC Vishnupuri Daily/Hourly Gate-Release Log",
            "access_conditions": "Official Agency Inventory / Formal Requisition",
            "acquired_in_phase3h": False,
            "status": "IDENTIFIED_FOR_FORMAL_AGENCY_REQUEST",
        },
        {
            "alt_source_id": "ALT_NANDED_DDMP_PDF",
            "target_gap": "337 Flood-Prone Villages Roster & Taluka Hazard Tables",
            "official_channel": "DDMA Collectorate Nanded (DDMP 2022-23, uploaded March 2025, 98 pp.)",
            "url": "https://cdnbbsr.s3waas.gov.in/s36143cc48107351648de16d8367dc5db4/uploads/2025/03/202503061552392233.pdf",
            "document_or_dataset": "DDMP Nanded PDF (p. 15 S.C.V.P. FRL 355.00 m; pp. 21-22 flood history)",
            "access_conditions": "Public District Plan PDF (already cataloged in Phase 2D/3A; tabular roster OCR/PDF extraction pending)",
            "acquired_in_phase3h": False,
            "status": "CATALOGED_PENDING_TABULAR_EXTRACTION",
        },
    ]
    alt_csv_path = phase3h_dir / "phase3h_alternative_source_register.csv"
    with alt_csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(alt_sources[0].keys()))
        writer.writeheader()
        writer.writerows(alt_sources)

    # 2. Formal Data-Request Feasibility Register (drafts only, zero submissions)
    req_rows = [
        {
            "request_id": "REQ_01_SOI_MAHABHUMI_BOUNDARIES",
            "department_or_agency": "Maharashtra Remote Sensing Application Centre (MRSAC) / Mahabhumi / Survey of India",
            "dataset_requested": "Nanded District, Mukhed Taluka (LGD 4109), and Village Boundary Shapefiles (incl. Hasnal P.Mu. 545561, Hasnal P.D. 545553, Ravangaon 545575, Bhingoli 545554, Bhaswadi 545521)",
            "public_channel": "https://mahabhumi.gov.in/ | https://mrsac.gov.in/",
            "formal_request_appropriate": True,
            "expected_format": "Shapefile (.shp) or GeoJSON (EPSG:4326)",
            "submitted": False,
        },
        {
            "request_id": "REQ_02_NWCMC_WARD_MAPS",
            "department_or_agency": "Town Planning Department, Nanded-Waghala City Municipal Corporation (NWCMC)",
            "dataset_requested": "Official NWCMC Municipal Ward Delimitation Boundary Shapefiles/GeoJSON or Georeferenced Ward Maps covering Govardhan Ghat, Degloor Naka, Vasrani, Mujampeth, Gadipura, Siddhanathpuri, Chouphala",
            "public_channel": "https://www.nwcmc.gov.in/",
            "formal_request_appropriate": True,
            "expected_format": "GeoJSON / Shapefile / High-res Georeferenced PDF",
            "submitted": False,
        },
        {
            "request_id": "REQ_03_GMIDC_VISHNUPURI_RELEASES",
            "department_or_agency": "Godavari Marathwada Irrigation Development Corporation (GMIDC) / Maharashtra WRD / CWC",
            "dataset_requested": "Official Vishnupuri Barrage (S.C.V.P. Nanded) & Jayakwadi Dam Coordinates (NRLD ID) and 2014-2025 Hourly/Daily Gate-Outflow Discharge Series (m3/s)",
            "public_channel": "https://wrd.maharashtra.gov.in/",
            "formal_request_appropriate": True,
            "expected_format": "CSV / XLSX with IST timestamps & m3/s units",
            "submitted": False,
        },
        {
            "request_id": "REQ_04_DDMA_337_ROSTER",
            "department_or_agency": "District Disaster Management Authority (DDMA), Collectorate Nanded",
            "dataset_requested": "Official 337 Flood-Prone Villages Roster with LGD Codes & 2023-2025 Ward-Wise Relief Summaries",
            "public_channel": "https://nanded.gov.in/en/disaster-management/",
            "formal_request_appropriate": True,
            "expected_format": "CSV / XLSX / PDF",
            "submitted": False,
        },
    ]
    req_csv_path = phase3h_dir / "phase3h_data_request_register.csv"
    with req_csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(req_rows[0].keys()))
        writer.writeheader()
        writer.writerows(req_rows)

    # 3. Geographic Uncertainty Register for all 17 unresolved locations
    p3g_res = list(csv.DictReader((phase3g_dir / "phase3g_location_resolution.csv").open(encoding="utf-8")))
    p3a_loc = {
        r["location_id"]: r
        for r in csv.DictReader((REPO_ROOT / "backend" / "data" / "real_world" / "phase3a" / "nanded_microlevel_location_register.csv").open(encoding="utf-8"))
    }

    unc_rows: List[Dict[str, Any]] = []
    for r in p3g_res:
        if r["latitude"].strip() and r["longitude"].strip():
            continue
        lid = r["location_id"]
        loc_meta = p3a_loc[lid]
        if lid == "LOC_VISHNUPURI_SCVP":
            best_src = "CWC NRLD / GMIDC Maharashtra WRD"
        elif loc_meta["location_type"] in ("riverbank", "ward_locality", "ward_cluster"):
            best_src = "NWCMC Town Planning / SEC Maharashtra Ward Gazette"
        elif lid in ("LOC_HASNAAL", "LOC_RAVANGAON", "LOC_BHINGOLI", "LOC_BASWADI"):
            best_src = "MRSAC / Mahabhumi / Census 2011 DCHB (LGD 4109)"
        else:
            best_src = "DDMA Collectorate Nanded / MRSAC"

        unc_rows.append(
            {
                "location_id": lid,
                "original_name": r["location_name"],
                "flood_mechanism": loc_meta["flood_mechanism"],
                "existing_evidence": loc_meta["historical_flood_evidence"],
                "missing_evidence": r["outstanding_requirement"],
                "best_authoritative_source": best_src,
                "current_status": r["phase3g_resolution_status"],
                "included_in_current_spatial_analysis": False,
            }
        )

    unc_csv_path = phase3h_dir / "phase3h_geographic_uncertainty_register.csv"
    with unc_csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(unc_rows[0].keys()))
        writer.writeheader()
        writer.writerows(unc_rows)

    # 4. Research Continuity Assessment
    continuity = {
        "phase": "3H",
        "assessment_date_utc": run_utc,
        "verdict": "FORMAL_DATA_REQUEST_REQUIRED",
        "verified_locations_count": 5,
        "excluded_unresolved_locations_count": len(unc_rows),
        "supported_analyses_on_5_verified_gauges": [
            "Point & 1-km buffer terrain/LULC/WorldPop characterization (Phase 3E) for CWC Nanded, Yelli, Betmogra, Degloor, Rui",
            "River-stage forecasting & multi-input upstream gauge ablation at CWC Nanded (Phases 2F-2K, 1h-12h RMSE baseline)",
        ],
        "invalid_conclusions_prohibited": [
            "Cannot claim 5 CWC gauges represent complete Nanded district coverage",
            "Cannot claim ward-level urban exposure or Mukhed village flood extent without NWCMC/SoI polygons and SAR",
            "Cannot claim operational flood-warning capability",
        ],
    }
    cont_json_path = phase3h_dir / "phase3h_research_continuity_assessment.json"
    cont_json_path.write_text(json.dumps(continuity, indent=2), encoding="utf-8")

    # 5. Manifest
    manifest = {
        "phase": "3H",
        "run_date_utc": run_utc,
        "verdict": "FORMAL_DATA_REQUEST_REQUIRED",
        "outputs": {
            "alternative_source_register": {"path": str(alt_csv_path), **compute_sha256_and_size(alt_csv_path)},
            "data_request_register": {"path": str(req_csv_path), **compute_sha256_and_size(req_csv_path)},
            "geographic_uncertainty_register": {"path": str(unc_csv_path), **compute_sha256_and_size(unc_csv_path)},
            "research_continuity_assessment": {"path": str(cont_json_path), **compute_sha256_and_size(cont_json_path)},
        },
    }
    (phase3h_dir / "phase3h_processing_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    return {"continuity": continuity, "manifest": manifest}
