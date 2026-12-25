"""Generator script for CrisisMind 3.1 Phase 3I dashboard manifests and coverage JSON."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from backend.services.phase3b_geospatial_acquisition_v31 import REPO_ROOT, compute_sha256_and_size
from backend.services.phase3i_dashboard_service_v31 import build_nanded_research_dashboard_payload


DEFAULT_PHASE3I_DIR = REPO_ROOT / "backend" / "data" / "real_world" / "phase3i"


def main() -> None:
    DEFAULT_PHASE3I_DIR.mkdir(parents=True, exist_ok=True)
    run_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    payload = build_nanded_research_dashboard_payload()

    coverage = {
        "phase": "3I",
        "generated_utc": run_utc,
        "verdict": "RESEARCH_DASHBOARD_READY_WITH_LIMITATIONS",
        "verified_gauges_plotted": len(payload["verified_gauges"]),
        "unresolved_locations_excluded_from_map": len(payload["unresolved_locations"]),
        "experimental_metrics_rows": len(payload["experimental_forecast_benchmarks"]["metrics"]),
        "operational_warning_capability": False,
    }
    cov_path = DEFAULT_PHASE3I_DIR / "phase3i_dashboard_coverage.json"
    cov_path.write_text(json.dumps(coverage, indent=2), encoding="utf-8")

    draft_files = sorted((DEFAULT_PHASE3I_DIR / "request_drafts").glob("*.md"))
    manifest = {
        "phase": "3I",
        "generated_utc": run_utc,
        "verdict": "RESEARCH_DASHBOARD_READY_WITH_LIMITATIONS",
        "request_drafts": [
            {"name": p.name, "path": str(p), **compute_sha256_and_size(p)} for p in draft_files
        ],
        "coverage_json": {"path": str(cov_path), **compute_sha256_and_size(cov_path)},
        "isolated_backend_files": [
            "backend/services/phase3i_dashboard_service_v31.py",
            "backend/routers/research_v31.py",
            "backend/research_app_v31.py",
        ],
        "isolated_frontend_files": [
            "frontend/src/pages/NandedResearchDashboardV31.jsx",
            "frontend/src/pages/NandedResearchDashboardV31.css",
            "frontend/src/research_v31_main.jsx",
            "frontend/research_v31.html",
        ],
    }
    (DEFAULT_PHASE3I_DIR / "phase3i_dashboard_data_manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    print(json.dumps(coverage, indent=2))


if __name__ == "__main__":
    main()
