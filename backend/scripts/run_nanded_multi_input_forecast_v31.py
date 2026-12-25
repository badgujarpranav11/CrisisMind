"""CrisisMind 3.1 — Phase 2H Multi-Input Hydrological Ablation Runner.

Usage:
    backend\\venv\\Scripts\\python.exe backend\\scripts\\run_nanded_multi_input_forecast_v31.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.services.nanded_multi_input_forecast_v31 import run_phase2h_ablation_experiment


def main() -> int:
    result = run_phase2h_ablation_experiment()
    print(json.dumps(result["outputs"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
