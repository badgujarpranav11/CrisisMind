"""Runner script for CrisisMind 3.1 Phase 2K NASA POWER Rainfall Ablation."""

from __future__ import annotations

import json

from backend.services.nanded_phase2k_rainfall_ablation_v31 import run_phase2k_rainfall_ablation


def main() -> None:
    res = run_phase2k_rainfall_ablation()
    print(json.dumps({"output_checksums": res["output_checksums"]}, indent=2))


if __name__ == "__main__":
    main()
