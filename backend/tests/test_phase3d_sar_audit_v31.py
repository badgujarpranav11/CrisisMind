"""CrisisMind 3.1 — Phase 3D Historical Satellite Flood Evidence & SAR Audit Tests."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from backend.services.phase3b_geospatial_acquisition_v31 import compute_sha256_and_size
from backend.services.phase3d_sar_audit_v31 import DEFAULT_PHASE3D_DIR, REPO_ROOT


def test_phase3d_deliverables_and_honest_blocker_status() -> None:
    """Verify all Phase 3D deliverables exist and honestly record CDSE OAuth2 block."""
    required = [
        "phase3d_sar_scene_register.csv",
        "phase3d_acquisition_manifest.json",
        "phase3d_preprocessing_audit.json",
        "phase3d_water_evidence_summary.json",
        "phase3d_validation_register.csv",
        "README.md",
    ]
    for name in required:
        assert (DEFAULT_PHASE3D_DIR / name).exists(), f"Missing Phase 3D file: {name}"

    report_path = REPO_ROOT / "CRISISMIND_3_1_PHASE_3D_SAR_FLOOD_EVIDENCE_REPORT.md"
    assert report_path.exists()
    assert "SATELLITE_ACQUISITION_BLOCKED" in report_path.read_text(encoding="utf-8")

    man = json.loads((DEFAULT_PHASE3D_DIR / "phase3d_acquisition_manifest.json").read_text(encoding="utf-8"))
    assert man["unauthenticated_download_http_status"] == 401
    assert man["download_status"] == "BLOCKED_CDSE_OAUTH2_CREDENTIALS_REQUIRED"
    assert compute_sha256_and_size(Path(man["scene_register_checksum"]["path"]))["sha256"] == man["scene_register_checksum"]["sha256"]

    preproc = json.loads((DEFAULT_PHASE3D_DIR / "phase3d_preprocessing_audit.json").read_text(encoding="utf-8"))
    assert preproc["preprocessing_performed"] is False

    water = json.loads((DEFAULT_PHASE3D_DIR / "phase3d_water_evidence_summary.json").read_text(encoding="utf-8"))
    assert water["water_classification_performed"] is False


def test_phase3d_scene_and_validation_registers() -> None:
    """Verify 15 cataloged Sentinel-1 scenes and honest SAR vs historical impact separation."""
    scenes = list(csv.DictReader((DEFAULT_PHASE3D_DIR / "phase3d_sar_scene_register.csv").open(encoding="utf-8")))
    assert len(scenes) == 15
    for s in scenes:
        assert s["sensor_mode"] == "IW"
        assert "VV" in s["polarization"]
        assert int(s["size_bytes"]) > 1_000_000_000

    val_rows = list(csv.DictReader((DEFAULT_PHASE3D_DIR / "phase3d_validation_register.csv").open(encoding="utf-8")))
    assert len(val_rows) == 2
    for v in val_rows:
        assert v["observed_water_sar"] == "NOT_AVAILABLE_SAR_BLOCKED"
