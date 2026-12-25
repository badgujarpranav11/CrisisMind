"""Runner script for CrisisMind 3.1 Phase 3F Location & Boundary Validation."""

from __future__ import annotations

import json

from backend.services.phase3f_location_validation_v31 import run_phase3f_validation


def main() -> None:
    res = run_phase3f_validation()
    print(json.dumps(res["summary"], indent=2))


if __name__ == "__main__":
    main()
