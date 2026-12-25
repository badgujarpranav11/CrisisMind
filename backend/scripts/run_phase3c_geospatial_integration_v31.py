"""Runner script for CrisisMind 3.1 Phase 3C Geospatial Integration."""

from __future__ import annotations

import json

from backend.services.phase3c_geospatial_integration_v31 import run_phase3c_integration


def main() -> None:
    res = run_phase3c_integration()
    print(
        json.dumps(
            {
                "elev": res["elev_summary"],
                "slope": res["slope_summary"],
                "pop": res["pop_summary"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
