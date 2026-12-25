"""CrisisMind 3.1 — Phase 3I Formal Data Request Package & Research Dashboard Tests."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from backend.research_app_v31 import app as research_app
from backend.services.phase3b_geospatial_acquisition_v31 import REPO_ROOT, compute_sha256_and_size


PHASE3I_DIR = REPO_ROOT / "backend" / "data" / "real_world" / "phase3i"


def test_phase3i_request_drafts_and_manifest_integrity() -> None:
    """Verify all 4 academic request drafts, manifest checksums, and report verdict."""
    man_path = PHASE3I_DIR / "phase3i_dashboard_data_manifest.json"
    cov_path = PHASE3I_DIR / "phase3i_dashboard_coverage.json"
    report_path = REPO_ROOT / "CRISISMIND_3_1_PHASE_3I_RESEARCH_DASHBOARD_REPORT.md"

    assert man_path.exists()
    assert cov_path.exists()
    assert report_path.exists()
    assert (PHASE3I_DIR / "README.md").exists()

    man = json.loads(man_path.read_text(encoding="utf-8"))
    assert len(man["request_drafts"]) == 4
    for d in man["request_drafts"]:
        p = Path(d["path"])
        assert p.exists()
        assert compute_sha256_and_size(p)["sha256"] == d["sha256"]
        txt = p.read_text(encoding="utf-8")
        assert "CrisisMind 3.1" in txt
        assert "not submitted" in txt.lower()

    assert "RESEARCH_DASHBOARD_READY_WITH_LIMITATIONS" in report_path.read_text(encoding="utf-8")


def test_phase3i_research_dashboard_api_and_safeguards() -> None:
    """Verify isolated research API plots only 5 gauges, excludes 17 unresolved, and flags experimental status."""
    client = TestClient(research_app)

    health = client.get("/api/v31/research/health")
    assert health.status_code == 200
    assert health.json()["operational_warning_capability"] == "false"

    resp = client.get("/api/v31/research/nanded-dashboard")
    assert resp.status_code == 200
    data = resp.json()

    assert data["scientific_disclaimers"]["is_experimental"] is True
    assert data["scientific_disclaimers"]["not_operational_warning"] is True
    assert data["scientific_disclaimers"]["not_flood_probability_or_household_risk"] is True

    assert len(data["verified_gauges"]) == 5
    assert all(g["plotted_on_map"] is True for g in data["verified_gauges"])

    assert len(data["unresolved_locations"]) == 17
    assert all(u["plotted_on_map"] is False and u["latitude"] is None and u["longitude"] is None for u in data["unresolved_locations"])

    fcst_metrics = data["experimental_forecast_benchmarks"]["metrics"]
    assert len(fcst_metrics) == 24
    assert all(m["is_experimental"] is True and m["not_operational_warning"] is True for m in fcst_metrics)
