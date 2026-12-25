"""CrisisMind 3.1 — Phase 2F Experimental Nanded River-Stage Forecasting Runner.

Usage:
    backend\\venv\\Scripts\\python.exe backend\\scripts\\run_nanded_stage_forecast_v31.py
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.services.nanded_stage_forecast_v31 import (
    DEFAULT_CLEANED_CSV,
    DEFAULT_EXPERIMENT_DIR,
    run_phase2f_experiment,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run CrisisMind 3.1 Phase 2F Nanded stage forecasting experiment")
    parser.add_argument("--cleaned-csv", type=Path, default=DEFAULT_CLEANED_CSV)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_EXPERIMENT_DIR)
    args = parser.parse_args()

    result = run_phase2f_experiment(
        cleaned_csv_path=args.cleaned_csv,
        experiment_dir=args.output_dir,
    )
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
