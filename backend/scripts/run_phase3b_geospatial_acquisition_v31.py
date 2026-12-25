"""Runner script for CrisisMind 3.1 Phase 3B Geospatial Dataset Acquisition."""

from __future__ import annotations

import json

from backend.services.phase3b_geospatial_acquisition_v31 import run_phase3b_acquisition


def main() -> None:
    res = run_phase3b_acquisition()
    summary = {
        "datasets_count": len(res["manifest"]["datasets"]),
        "sentinel1_catalog_summary": res["audit"]["sentinel1_catalog_summary"],
        "osm_waterways_count": res["audit"]["vector_quality_checks"]["feature_count"],
    }
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
