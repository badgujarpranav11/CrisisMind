"""Runner script for CrisisMind 3.1 Phase 3G Official Geographic Data Acquisition."""

from __future__ import annotations

import json

from backend.services.phase3g_official_acquisition_v31 import run_phase3g_acquisition


def main() -> None:
    res = run_phase3g_acquisition()
    print(
        json.dumps(
            {
                "verdict": res["manifest"]["verdict"],
                "blocked_sources": res["manifest"]["blocked_sources"],
                "new_verified_coordinates": res["coord_val"]["new_verified_coordinates_count"],
                "total_verified_coordinates": res["coord_val"]["total_verified_coordinates_count"],
                "locations_still_unresolved": res["coord_val"]["locations_still_unresolved_count"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
