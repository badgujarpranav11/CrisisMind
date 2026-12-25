"""Runner script for CrisisMind 3.1 Phase 3H Alternative Data Acquisition & Continuity."""

from __future__ import annotations

import json

from backend.services.phase3h_alternative_acquisition_v31 import run_phase3h_continuity


def main() -> None:
    res = run_phase3h_continuity()
    print(json.dumps(res["continuity"], indent=2))


if __name__ == "__main__":
    main()
