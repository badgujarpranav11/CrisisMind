"""Runner script for CrisisMind 3.1 Phase 3C.1 Independent Geospatial Quality Audit."""

from __future__ import annotations

import json

from backend.services.phase3c1_quality_audit_v31 import run_phase3c1_audit


def main() -> None:
    res = run_phase3c1_audit()
    print(
        json.dumps(
            {
                "verdict": res["summary"]["verdict"],
                "worldcover_finding": res["audit"]["worldcover_mismatch_investigation"]["finding"],
                "dem_seam_check": res["audit"]["dem_seam_check_19_00N"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
