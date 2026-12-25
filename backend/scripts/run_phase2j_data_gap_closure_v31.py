"""Runner script for CrisisMind 3.1 Phase 2J Data Gap Closure & NASA POWER Acquisition."""

from __future__ import annotations

import json

from backend.services.phase2j_data_gap_audit_v31 import run_phase2j_audit


def main() -> None:
    res = run_phase2j_audit(fetch_nasa_power=True)
    summary = {
        "phase": res["phase"],
        "sources_investigated": res["sources_investigated"],
        "ready_for_new_experiment": res["ready_for_new_experiment"],
        "nasa_power_rows": res["nasa_power_manifest"]["total_processed_rows"] if res["nasa_power_manifest"] else 0,
        "nasa_power_csv_checksum": res["nasa_power_manifest"]["processed_csv_checksum"] if res["nasa_power_manifest"] else None,
    }
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
