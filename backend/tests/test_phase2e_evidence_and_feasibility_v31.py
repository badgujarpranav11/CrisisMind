"""CrisisMind 3.1 — Phase 2E Evidence Re-assessment & Feasibility Verification Tests.

Validates structural integrity, strict evidence classifications, non-imputation of
threshold/event labels, target-feasibility schema, and literature citation traceability
across Phase 2E outputs while verifying Phase 2B/2C/2D preservation.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

from backend.scripts.clean_nanded_flood_data_v31 import REPO_ROOT


EVENTS_DIR = REPO_ROOT / "backend" / "data" / "real_world" / "events"
PROCESSED_DIR = REPO_ROOT / "backend" / "data" / "real_world" / "processed"
RAINFALL_DIR = REPO_ROOT / "backend" / "data" / "real_world" / "rainfall"

ALLOWED_PHASE2E_CLASSES = {
    "CONFIRMED_OFFICIAL_IMPACT",
    "CORROBORATED_MULTI_SOURCE_IMPACT",
    "OFFICIAL_WARNING_ONLY",
    "UNVERIFIED_EVENT_CANDIDATE",
    "INSUFFICIENT_EVIDENCE",
}

ALLOWED_VERDICTS = {
    "READY_FOR_EXPERIMENTAL_MODEL_DEVELOPMENT",
    "READY_WITH_LIMITATIONS",
    "MORE_DATA_REQUIRED",
    "NOT_SUITABLE_FOR_SUPERVISED_TRAINING",
}


def test_phase2e_event_evidence_review_strictness() -> None:
    """Every event row uses Phase 2E taxonomy, valid source FK, and blocks unverified ML labels."""
    review_csv = EVENTS_DIR / "nanded_event_evidence_review.csv"
    phase2d_csv = EVENTS_DIR / "nanded_flood_event_evidence.csv"
    register_json = EVENTS_DIR / "nanded_event_source_register.json"

    assert review_csv.exists()
    register = json.loads(register_json.read_text(encoding="utf-8"))
    source_ids = {s["source_id"] for s in register["sources"]}

    with phase2d_csv.open(encoding="utf-8", newline="") as f:
        p2d_ids = [r["event_id"] for r in csv.DictReader(f)]
    with review_csv.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))

    assert [r["event_id"] for r in rows] == p2d_ids
    assert len(rows) == 12

    by_id = {r["event_id"]: r for r in rows}
    for row in rows:
        cls = row["phase2e_evidence_classification"]
        assert cls in ALLOWED_PHASE2E_CLASSES
        assert row["source_id"] in source_ids
        assert row["source_document_and_reference"].strip()
        assert row["evidence_limitations"].strip()
        confirmed = row["actual_flood_impact_confirmed"].strip().lower()
        assert confirmed in {"true", "false"}
        if cls in {"OFFICIAL_WARNING_ONLY", "UNVERIFIED_EVENT_CANDIDATE", "INSUFFICIENT_EVIDENCE"}:
            assert confirmed == "false"
        # None of the 12 regional/monthly/sparse records are directly valid hourly mainstem ML labels yet
        assert row["suitable_as_ml_flood_impact_label"].strip().lower() == "false"

    # Re-assessment downgrades undated 1969-1983 entries and treats Sept 2016 as OFFICIAL_WARNING_ONLY
    for y in ("NANDED_HIST_1969", "NANDED_HIST_1973", "NANDED_HIST_1975", "NANDED_HIST_1983"):
        assert by_id[y]["phase2e_evidence_classification"] == "INSUFFICIENT_EVIDENCE"
    assert by_id["NANDED_2016_09_CANDIDATE"]["phase2e_evidence_classification"] == "OFFICIAL_WARNING_ONLY"
    assert by_id["NANDED_2016_09_CANDIDATE"]["actual_flood_impact_confirmed"] == "false"
    assert by_id["NANDED_2024_09"]["phase2e_evidence_classification"] == "CONFIRMED_OFFICIAL_IMPACT"
    assert by_id["NANDED_2025_09"]["phase2e_evidence_classification"] == "CORROBORATED_MULTI_SOURCE_IMPACT"


def test_phase2e_model_target_feasibility_and_counts() -> None:
    """Target feasibility assessment evaluates all 4 targets and preserves distinction between stage & impact."""
    tf_path = EVENTS_DIR / "nanded_model_target_feasibility.json"
    assert tf_path.exists()
    data = json.loads(tf_path.read_text(encoding="utf-8"))

    assert data["overall_project_verdict"] == "MORE_DATA_REQUIRED"
    assert data["overall_project_verdict"] in ALLOWED_VERDICTS

    targets = {t["target_id"]: t for t in data["targets"]}
    assert set(targets.keys()) == {
        "TARGET_1_RIVER_STAGE_FORECASTING",
        "TARGET_2_THRESHOLD_EXCEEDANCE_CLASSIFICATION",
        "TARGET_3_LOCALIZED_FLOOD_IMPACT_CLASSIFICATION",
        "TARGET_4_DISTRICT_FLOOD_SUSCEPTIBILITY",
    }
    for t in targets.values():
        assert t["feasibility_status"] in ALLOWED_VERDICTS
        assert t["required_inputs"]
        assert t["missing_information"]
        assert t["leakage_risks"]
        assert t["validation_strategy"]
        assert t["scientific_limitations"]

    # Explicit distinction: Stage forecasting experimental-ready with limitations; Impact & Susceptibility NOT suitable
    assert targets["TARGET_1_RIVER_STAGE_FORECASTING"]["feasibility_status"] == "READY_WITH_LIMITATIONS"
    assert targets["TARGET_2_THRESHOLD_EXCEEDANCE_CLASSIFICATION"]["feasibility_status"] == "MORE_DATA_REQUIRED"
    assert targets["TARGET_3_LOCALIZED_FLOOD_IMPACT_CLASSIFICATION"]["feasibility_status"] == "NOT_SUITABLE_FOR_SUPERVISED_TRAINING"
    assert targets["TARGET_4_DISTRICT_FLOOD_SUSCEPTIBILITY"]["feasibility_status"] == "NOT_SUITABLE_FOR_SUPERVISED_TRAINING"

    # Cross-check exact clean CWC observation count quoted in Target 1
    cleaned_summary = json.loads((PROCESSED_DIR / "cwc_nanded_cleaning_summary.json").read_text(encoding="utf-8"))
    cs = cleaned_summary["cleaning_status_breakdown"]
    expected_clean = (
        cs["RETAINED_CLEAN"]
        + cs["RETAINED_IDENTICAL_DUPLICATE_REPRESENTATIVE"]
        + cs["RETAINED_WITH_SAMPLING_OR_STEP_FLAG"]
    )
    assert expected_clean == 50889
    assert "50,889" in targets["TARGET_1_RIVER_STAGE_FORECASTING"]["available_training_data"]


def test_phase2e_literature_survey_completeness_and_dois() -> None:
    """Literature survey covers all 6 required themes with valid DOI/official URL references."""
    lit_csv = EVENTS_DIR / "nanded_literature_survey.csv"
    assert lit_csv.exists()
    with lit_csv.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))

    assert len(rows) >= 12
    themes = " | ".join(r["theme"].lower() for r in rows)
    for expected_theme in (
        "river-stage",
        "rainfall-runoff",
        "susceptibility",
        "flood-impact",
        "remote sensing",
        "cross-validation",
    ):
        assert expected_theme in themes

    for row in rows:
        url = row["doi_or_official_url"].strip()
        assert url.startswith("https://doi.org/") or url.startswith("https://cwc.gov.in")
        assert int(row["publication_year"]) >= 1970
        assert row["limitation"].strip()
        assert row["relevance_to_crisismind_3_1"].strip()


def test_phase2e_report_and_phase2d_blocker_preserved() -> None:
    """Phase 2E comprehensive report exists and Phase 2D IMD blocker remains unbypassed."""
    report_md = REPO_ROOT / "CRISISMIND_3_1_NANDED_PHASE_2E_EVIDENCE_AND_MODEL_FEASIBILITY_REPORT.md"
    assert report_md.exists()
    text = report_md.read_text(encoding="utf-8")
    assert "MORE_DATA_REQUIRED" in text
    assert "READY_WITH_LIMITATIONS" in text
    assert "352.10" in text and "349.90" in text
    assert "351.00" in text and "353.00" in text

    blocker = json.loads((RAINFALL_DIR / "imd_rainfall_blocker_status.json").read_text(encoding="utf-8"))
    assert blocker["data_extracted"] is False
    assert blocker["extraction_status"] == "SOURCE_VERIFIED_ACCESS_BLOCKED"
