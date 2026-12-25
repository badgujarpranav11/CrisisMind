"""Runner script for CrisisMind 3.1 Phase 2I Independent Validation & Robustness Audit."""

from __future__ import annotations

import json

from backend.services.nanded_phase2i_validation_v31 import run_phase2i_validation


def main() -> None:
    res = run_phase2i_validation()
    print(json.dumps({"verdict": res["verdict"], "output_checksums": res["output_checksums"]}, indent=2))


if __name__ == "__main__":
    main()
