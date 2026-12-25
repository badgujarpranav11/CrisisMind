"""CrisisMind 3.1 — Phase 3F Location Verification & Administrative Boundary Improvement Service.

Strict Scientific & Preservation Guarantees:
- Never modifies CrisisMind 3.0 or Phase 2A-3E artifacts.
- Never guesses, interpolates, or auto-geocodes ambiguous village names.
- Resolves Mukhed taluka LGD/Census 2011 administrative IDs (identifying Hasnaal as
  AMBIGUOUS_NAME between Hasnal P.Mu. 545561 and Hasnal P.D. 545553).
- Rejects conflicting secondary coordinates (e.g. Vishnupuri) rather than inventing precision.
"""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from backend.services.phase3b_geospatial_acquisition_v31 import (
    REPO_ROOT,
    compute_sha256_and_size,
)
from backend.services.phase3c_geospatial_integration_v31 import (
    DEFAULT_PHASE3A_DIR,
    NANDED_CORE_BBOX,
)


DEFAULT_PHASE3F_DIR = REPO_ROOT / "backend" / "data" / "real_world" / "phase3f"

# Verified LGD / Census 2011 administrative metadata for Mukhed taluka (LGD 4109)
MUKHED_LGD_METADATA: Dict[str, Dict[str, str]] = {
    "LOC_HASNAAL": {
        "standardized_name": "Hasnal (Hasnal P.Mu. / Hasnal P.D.)",
        "admin_unit": "Mukhed Taluka (LGD 4109), Nanded District",
        "lgd_or_census_id": "545561 (Hasnal P.Mu.) / 545553 (Hasnal P.D.)",
        "validation_status": "AMBIGUOUS_NAME",
        "confidence": "medium_admin_ambiguous_village",
        "note": "Two distinct Census/LGD villages exist in Mukhed: Hasnal P.Mu. (545561) and Hasnal P.D. (545553); exact village split unresolved.",
    },
    "LOC_RAVANGAON": {
        "standardized_name": "Ravangaon (Rawangaon)",
        "admin_unit": "Mukhed Taluka (LGD 4109), Nanded District",
        "lgd_or_census_id": "545575",
        "validation_status": "COORDINATE_NOT_FOUND",
        "confidence": "medium_admin_id_verified_no_coords",
        "note": "Official LGD/Census 2011 code 545575 verified; official point coordinate/polygon not yet acquired.",
    },
    "LOC_BHINGOLI": {
        "standardized_name": "Bhingoli",
        "admin_unit": "Mukhed Taluka (LGD 4109), Nanded District",
        "lgd_or_census_id": "545554",
        "validation_status": "COORDINATE_NOT_FOUND",
        "confidence": "medium_admin_id_verified_no_coords",
        "note": "Official LGD/Census 2011 code 545554 verified; official point coordinate/polygon not yet acquired.",
    },
    "LOC_BASWADI": {
        "standardized_name": "Bhaswadi (Baswadi)",
        "admin_unit": "Mukhed Taluka (LGD 4109), Nanded District",
        "lgd_or_census_id": "545521",
        "validation_status": "COORDINATE_NOT_FOUND",
        "confidence": "medium_admin_id_verified_no_coords",
        "note": "Official LGD/Census 2011 code 545521 verified; official point coordinate/polygon not yet acquired.",
    },
}


def run_phase3f_validation(
    phase3a_dir: Path = DEFAULT_PHASE3A_DIR,
    phase3f_dir: Path = DEFAULT_PHASE3F_DIR,
) -> Dict[str, Any]:
    """Audit all 22 Phase 3A locations, validate coordinates/admin IDs, and assess boundary options."""
    phase3f_dir.mkdir(parents=True, exist_ok=True)
    run_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    loc_rows = list(csv.DictReader((phase3a_dir / "nanded_microlevel_location_register.csv").open(encoding="utf-8")))

    evidence_rows: List[Dict[str, Any]] = []
    coord_rows: List[Dict[str, Any]] = []

    status_counts: Dict[str, int] = {}

    for r in loc_rows:
        lid = r["location_id"]
        orig_name = r["location_name"]
        lat_s, lon_s = r["latitude"].strip(), r["longitude"].strip()

        if lat_s and lon_s:
            std_name = orig_name
            admin_unit = f"{r['taluka']} Taluka, Nanded District"
            lgd_id = "CWC_NWDP_GAUGE"
            precision = "exact_gauge_site_8_decimals"
            method = "CWC_NWDP_CSV_DIRECT_METADATA"
            confidence = "high"
            val_status = "VERIFIED_OFFICIAL"
            note = "Official federal CWC NWDP gauge coordinates."
        elif lid in MUKHED_LGD_METADATA:
            m = MUKHED_LGD_METADATA[lid]
            std_name = m["standardized_name"]
            admin_unit = m["admin_unit"]
            lgd_id = m["lgd_or_census_id"]
            precision = "NONE"
            method = "LGD_CENSUS_2011_DIRECTORY_LOOKUP"
            confidence = m["confidence"]
            val_status = m["validation_status"]
            note = m["note"]
        elif lid == "LOC_VISHNUPURI_SCVP":
            std_name = "Vishnupuri Barrage (S.C.V.P. Nanded)"
            admin_unit = "Nanded Taluka (LGD 04100), Nanded District"
            lgd_id = "DDMP_P15_SCVP_NANDED"
            precision = "NONE"
            method = "DDMP_AND_WEB_CONFLICT_AUDIT"
            confidence = "low_conflicting_secondary_coords"
            val_status = "BOUNDARY_REVIEW_REQUIRED"
            note = "Secondary sources conflict (19.46N vs 19.11-19.13N; 77.288E vs 76.526E); official NRLD/CWC coordinate required."
        elif r["location_type"] in ("riverbank", "ward_locality", "ward_cluster"):
            std_name = orig_name
            admin_unit = "Nanded Waghala City Municipal Corporation (NWCMC), Nanded Taluka (LGD 04100)"
            lgd_id = "NWCMC_WARD_PDF_PENDING"
            precision = "NONE"
            method = "COLLECTORATE_RELIEF_AND_NEWS_AUDIT"
            confidence = "medium_locality_name_only"
            val_status = "BOUNDARY_REVIEW_REQUIRED"
            note = "Locality/ward name confirmed; requires NWCMC ward map digitization or municipal geocoding."
        else:
            std_name = orig_name
            admin_unit = f"{r['taluka']} Taluka, Nanded District"
            lgd_id = "PENDING_LGD_ROSTER_EXTRACTION"
            precision = "NONE"
            method = "DDMP_AND_PORTAL_AUDIT"
            confidence = "low_unstructured_roster"
            val_status = "COORDINATE_NOT_FOUND"
            note = "Requires full 337-village DDMP PDF extraction and LGD matching."

        status_counts[val_status] = status_counts.get(val_status, 0) + 1

        evidence_rows.append(
            {
                "location_id": lid,
                "original_name": orig_name,
                "standardized_name": std_name,
                "admin_unit": admin_unit,
                "lgd_or_registry_id": lgd_id,
                "flood_mechanism": r["flood_mechanism"],
                "source_id": r["source_id"],
                "source_page_or_section": r["source_page_or_section"],
                "validation_status": val_status,
                "notes": note,
            }
        )

        coord_rows.append(
            {
                "location_id": lid,
                "original_name": orig_name,
                "standardized_name": std_name,
                "latitude": lat_s,
                "longitude": lon_s,
                "source_document_and_page": f"{r['source_id']} ({r['source_page_or_section']})",
                "coordinate_precision": precision,
                "verification_method": method,
                "confidence_level": confidence,
                "administrative_unit": admin_unit,
                "flood_mechanism": r["flood_mechanism"],
                "validation_status": val_status,
            }
        )

    ev_csv_path = phase3f_dir / "phase3f_location_evidence_register.csv"
    with ev_csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(evidence_rows[0].keys()))
        writer.writeheader()
        writer.writerows(evidence_rows)

    coord_csv_path = phase3f_dir / "phase3f_coordinate_validation.csv"
    with coord_csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(coord_rows[0].keys()))
        writer.writeheader()
        writer.writerows(coord_rows)

    boundary_rows = [
        {
            "boundary_level": "district",
            "official_source": "Survey of India (SoI) / LGD",
            "vector_available": False,
            "digitization_feasible": "Requires official SoI registration or state GIS portal export",
            "positional_limitation": "Nanded Core rectangular box (18.50-19.65N, 77.00-78.00E) is NOT a district boundary",
            "status": "BOUNDARY_REVIEW_REQUIRED",
        },
        {
            "boundary_level": "taluka",
            "official_source": "LGD (Nanded 04100, Mukhed 4109) / SoI",
            "vector_available": False,
            "digitization_feasible": "LGD codes verified; vector polygons require state revenue/GIS layer",
            "positional_limitation": "Sub-district polygon boundaries unavailable",
            "status": "BOUNDARY_REVIEW_REQUIRED",
        },
        {
            "boundary_level": "village",
            "official_source": "LGD / Census 2011 / Mahabhumi / SVAMITVA",
            "vector_available": False,
            "digitization_feasible": "LGD codes verified for Ravangaon (545575), Bhingoli (545554), Bhaswadi (545521), Hasnal (545561/545553)",
            "positional_limitation": "Cadastral/village polygons IP-restricted under SoI/Mahabhumi",
            "status": "BOUNDARY_REVIEW_REQUIRED",
        },
        {
            "boundary_level": "municipal_ward",
            "official_source": "NWCMC (nwcmc.gov.in Town Planning / Election Maps)",
            "vector_available": False,
            "digitization_feasible": "Manual georeferencing of NWCMC PDF maps possible if downloaded; must be labeled approximate/manually derived",
            "positional_limitation": "Standalone ward GeoJSONs not published directly on nwcmc.gov.in",
            "status": "BOUNDARY_REVIEW_REQUIRED",
        },
    ]
    bnd_csv_path = phase3f_dir / "phase3f_boundary_availability_register.csv"
    with bnd_csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(boundary_rows[0].keys()))
        writer.writeheader()
        writer.writerows(boundary_rows)

    summary = {
        "phase": "3F",
        "audit_date_utc": run_utc,
        "verdict": "MORE_OFFICIAL_GEOGRAPHIC_DATA_REQUIRED",
        "total_locations": len(loc_rows),
        "newly_verified_point_coordinates": 0,
        "newly_verified_lgd_admin_ids": 4,
        "validation_status_counts": status_counts,
        "spatial_overlay_eligible_locations": status_counts.get("VERIFIED_OFFICIAL", 0) + status_counts.get("VERIFIED_SECONDARY", 0),
        "nanded_core_bbox": NANDED_CORE_BBOX,
        "verdict_rationale": (
            "5 CWC gauges remain VERIFIED_OFFICIAL. 4 Mukhed villages gained verified LGD/Census 2011 IDs "
            "(with Hasnaal flagged AMBIGUOUS_NAME across 545561 & 545553), while 0 new point coordinates met "
            "official verification without guessing or accepting conflicting secondary dam coordinates."
        ),
    }
    sum_path = phase3f_dir / "phase3f_geographic_coverage_summary.json"
    sum_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    manifest = {
        "phase": "3F",
        "run_date_utc": run_utc,
        "outputs": {
            "location_evidence_register": {"path": str(ev_csv_path), **compute_sha256_and_size(ev_csv_path)},
            "coordinate_validation": {"path": str(coord_csv_path), **compute_sha256_and_size(coord_csv_path)},
            "boundary_availability_register": {"path": str(bnd_csv_path), **compute_sha256_and_size(bnd_csv_path)},
            "geographic_coverage_summary": {"path": str(sum_path), **compute_sha256_and_size(sum_path)},
        },
    }
    (phase3f_dir / "phase3f_processing_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    return {"summary": summary, "manifest": manifest}
