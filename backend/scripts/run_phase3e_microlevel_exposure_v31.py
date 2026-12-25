"""Runner script for CrisisMind 3.1 Phase 3E Micro-Level Geographic Exposure Assessment."""

from __future__ import annotations

import json

from backend.services.phase3e_microlevel_exposure_v31 import run_phase3e_exposure


def main() -> None:
    res = run_phase3e_exposure()
    print(json.dumps(res["coverage_audit"], indent=2))


if __name__ == "__main__":
    main()
