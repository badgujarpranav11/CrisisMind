"""CrisisMind 3.1 - Isolated Unit Tests for Real-World Flood Data Ingestion (Phase 1).

NOTICE: ALL CSV AND MANIFEST FIXTURES GENERATED IN THIS TEST SUITE ARE
TEST DATA ONLY CREATED IN PYTEST TEMPORARY DIRECTORIES. They do NOT represent
real-world flood observations and must never be treated as verified datasets.
"""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

import pytest

from services.real_flood_ingestion_service import (
    ManifestValidationError,
    check_training_eligibility,
    compute_file_sha256,
    load_and_validate_manifest,
    validate_real_flood_dataset,
)
from services.real_flood_schema import RealFloodDatasetManifest


EXAMPLE_MANIFEST_PATH = (
    Path(__file__).resolve().parent.parent
    / "data"
    / "real_world"
    / "manifests"
    / "manifest.example.json"
)


def _base_test_manifest(checksum: str, *, test_only: bool = False) -> dict:
    """Return an isolated TEST DATA ONLY manifest payload with zero real-world claims."""
    return {
        "dataset_id": "test-only-basin-fixture-v1",
        "source_name": "TEST DATA ONLY Unit Fixture Archive",
        "source_url": "https://hydro-test-archive.org/records/fixture-v1",
        "archival_identifier": "test-fixture-doi-001",
        "license": "CC-BY-4.0",
        "retrieval_date": "2025-02-01",
        "spatial_scope": "TEST DATA ONLY Synthetic-Free Basin Unit Bounds",
        "temporal_range": {
            "start_date": "2024-06-01",
            "end_date": "2024-09-30",
        },
        "target_definition": {
            "raw_label_type": "binary_flood_flag",
            "allowed_values": [0, 1],
            "definition_notes": "TEST DATA ONLY label definition for unit validation.",
        },
        "column_mapping": {
            "target_column": "flood_flag",
            "feature_columns": {
                "rainfall_mm": "rain_24h",
                "humidity_pct": "rh_pct",
                "river_level_m": "stage_m",
            },
            "identifier_columns": ["station_id", "obs_date"],
            "date_column": "obs_date",
            "latitude_column": "lat",
            "longitude_column": "lon",
            "provenance_column": "provenance_tag",
            "is_synthetic_column": "row_synthetic",
        },
        "feature_definitions": {
            "rainfall_mm": {
                "description": "TEST DATA ONLY 24h gauge rainfall",
                "unit": "mm",
                "required": True,
                "physical_bounds": [0.0, 2000.0],
            },
            "humidity_pct": {
                "description": "TEST DATA ONLY relative humidity",
                "unit": "%",
                "required": False,
                "physical_bounds": [0.0, 100.0],
            },
            "river_level_m": {
                "description": "TEST DATA ONLY gauge river stage",
                "unit": "m",
                "required": False,
                "physical_bounds": [-10.0, 100.0],
            },
        },
        "units": {
            "rainfall_mm": "mm",
            "humidity_pct": "%",
            "river_level_m": "m",
        },
        "is_synthetic": False,
        "checksum_sha256": checksum,
        "test_only": test_only,
    }


def _write_csv_and_manifest(
    tmp_path: Path,
    csv_text: str,
    manifest_overrides: dict | None = None,
    *,
    test_only: bool = False,
) -> tuple[Path, Path]:
    """Create temporary TEST DATA ONLY CSV and matching SHA-256 manifest in tmp_path."""
    csv_path = tmp_path / "test_only_observations.csv"
    csv_path.write_text(csv_text, encoding="utf-8", newline="")
    sha = hashlib.sha256(csv_path.read_bytes()).hexdigest()

    payload = _base_test_manifest(sha, test_only=test_only)
    if manifest_overrides:
        for key, value in manifest_overrides.items():
            payload[key] = copy.deepcopy(value)

    manifest_path = tmp_path / "test_only_manifest.json"
    manifest_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return csv_path, manifest_path


VALID_TEST_CSV = (
    "station_id,obs_date,lat,lon,rain_24h,rh_pct,stage_m,flood_flag,provenance_tag,row_synthetic\n"
    "STN-01,2024-07-10,18.5204,73.8567,145.2,88.0,4.8,1,TEST DATA ONLY,false\n"
    "STN-02,2024-07-11,18.5310,73.8610,12.0,64.5,1.9,0,TEST DATA ONLY,false\n"
)


def test_valid_manifest_and_example_placeholder_rejection(tmp_path: Path) -> None:
    """Valid manifest schema passes while manifest.example.json is rejected as placeholder/test-only."""
    csv_path, manifest_path = _write_csv_and_manifest(tmp_path, VALID_TEST_CSV, test_only=False)
    manifest = load_and_validate_manifest(manifest_path, allow_test_only=False, require_non_placeholder=True)
    assert isinstance(manifest, RealFloodDatasetManifest)
    assert manifest.is_synthetic is False

    report = validate_real_flood_dataset(csv_path, manifest_path)
    assert report.is_valid is True
    assert report.checksum_verified is True
    assert report.training_eligible is True
    assert report.errors == []
    assert report.row_count == 2

    # Ensure shipped manifest.example.json cannot be used as a real verified manifest
    assert EXAMPLE_MANIFEST_PATH.exists()
    with pytest.raises(ManifestValidationError) as exc_info:
        load_and_validate_manifest(EXAMPLE_MANIFEST_PATH, allow_test_only=False, require_non_placeholder=True)
    codes = {err.code for err in exc_info.value.errors}
    assert "PLACEHOLDER_MANIFEST_REJECTED" in codes
    assert "TEST_ONLY_DATASET_REJECTED" in codes


@pytest.mark.parametrize(
    "missing_field",
    ["dataset_id", "source_name", "license", "retrieval_date", "temporal_range", "checksum_sha256"],
)
def test_missing_mandatory_manifest_fields_rejected(tmp_path: Path, missing_field: str) -> None:
    """Omitting any mandatory manifest field must fail validation."""
    csv_path = tmp_path / "test_only.csv"
    csv_path.write_text(VALID_TEST_CSV, encoding="utf-8", newline="")
    payload = _base_test_manifest(hashlib.sha256(csv_path.read_bytes()).hexdigest())
    del payload[missing_field]

    manifest_path = tmp_path / "missing_field_manifest.json"
    manifest_path.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(ManifestValidationError):
        load_and_validate_manifest(manifest_path)

    report = validate_real_flood_dataset(csv_path, manifest_path)
    assert report.is_valid is False
    assert report.training_eligible is False
    assert any(err.code == "INVALID_MANIFEST_FIELD" for err in report.errors)


def test_synthetic_manifest_and_csv_row_rejected(tmp_path: Path) -> None:
    """Manifests or CSV rows marked synthetic must always be rejected."""
    csv_path, manifest_path = _write_csv_and_manifest(
        tmp_path,
        VALID_TEST_CSV,
        manifest_overrides={"is_synthetic": True},
    )
    with pytest.raises(ManifestValidationError) as exc_info:
        load_and_validate_manifest(manifest_path)
    assert any(err.code == "SYNTHETIC_DATASET_REJECTED" for err in exc_info.value.errors)

    report = validate_real_flood_dataset(csv_path, manifest_path)
    assert report.is_valid is False
    assert report.training_eligible is False
    assert report.verification_status == "REJECTED_SYNTHETIC"

    # Also test row-level synthetic flags in CSV
    bad_csv = (
        "station_id,obs_date,lat,lon,rain_24h,rh_pct,stage_m,flood_flag,provenance_tag,row_synthetic\n"
        "STN-01,2024-07-10,18.5204,73.8567,145.2,88.0,4.8,1,generated_synthetic,true\n"
    )
    csv_path2, manifest_path2 = _write_csv_and_manifest(tmp_path, bad_csv)
    report2 = validate_real_flood_dataset(csv_path2, manifest_path2)
    assert report2.is_valid is False
    error_codes = {err.code for err in report2.errors}
    assert "SYNTHETIC_ROW_REJECTED" in error_codes
    assert "SYNTHETIC_PROVENANCE_REJECTED" in error_codes


def test_test_only_dataset_rejected_for_training_eligibility(tmp_path: Path) -> None:
    """A test_only=true manifest is rejected by default and NEVER eligible for model training."""
    csv_path, manifest_path = _write_csv_and_manifest(tmp_path, VALID_TEST_CSV, test_only=True)

    with pytest.raises(ManifestValidationError) as exc_info:
        load_and_validate_manifest(manifest_path, allow_test_only=False)
    assert any(err.code == "TEST_ONLY_DATASET_REJECTED" for err in exc_info.value.errors)

    strict_report = validate_real_flood_dataset(csv_path, manifest_path, allow_test_only=False)
    assert strict_report.is_valid is False
    assert strict_report.training_eligible is False

    # Even when inspected explicitly as a test fixture, training_eligible MUST remain False
    fixture_report = validate_real_flood_dataset(csv_path, manifest_path, allow_test_only=True)
    assert fixture_report.is_valid is True
    assert fixture_report.training_eligible is False
    assert fixture_report.verification_status == "VALID_TEST_FIXTURE_ONLY"

    manifest = load_and_validate_manifest(manifest_path, allow_test_only=True)
    eligible, reasons = check_training_eligibility(manifest, fixture_report)
    assert eligible is False
    assert any("test_only=True" in reason for reason in reasons)


def test_missing_required_csv_columns_rejected(tmp_path: Path) -> None:
    """Missing mapped feature or target columns in CSV must fail validation."""
    missing_col_csv = (
        "station_id,obs_date,lat,lon,rh_pct,stage_m,flood_flag,provenance_tag,row_synthetic\n"
        "STN-01,2024-07-10,18.5204,73.8567,88.0,4.8,1,TEST DATA ONLY,false\n"
    )
    csv_path, manifest_path = _write_csv_and_manifest(tmp_path, missing_col_csv)
    report = validate_real_flood_dataset(csv_path, manifest_path)

    assert report.is_valid is False
    assert "rain_24h" in report.missing_columns
    assert any(err.code == "MISSING_REQUIRED_COLUMN" and err.column == "rain_24h" for err in report.errors)


def test_unsupported_unit_rejected_without_implicit_conversion(tmp_path: Path) -> None:
    """Unknown or non-canonical units must be rejected cleanly without guessing conversion factors."""
    csv_path, manifest_path = _write_csv_and_manifest(tmp_path, VALID_TEST_CSV)
    manifest_data = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest_data["feature_definitions"]["rainfall_mm"]["unit"] = "inches"
    manifest_data["units"]["rainfall_mm"] = "inches"
    manifest_path.write_text(json.dumps(manifest_data), encoding="utf-8")

    report = validate_real_flood_dataset(csv_path, manifest_path)
    assert report.is_valid is False
    assert any(err.code == "UNSUPPORTED_UNIT" and err.column == "rain_24h" for err in report.errors)


def test_invalid_numeric_negative_rainfall_and_invalid_humidity(tmp_path: Path) -> None:
    """Non-numeric values, negative rainfall, and out-of-range humidity must be flagged explicitly."""
    bad_numeric_csv = (
        "station_id,obs_date,lat,lon,rain_24h,rh_pct,stage_m,flood_flag,provenance_tag,row_synthetic\n"
        "STN-01,2024-07-10,18.52,73.85,not_a_num,88.0,4.8,1,TEST DATA ONLY,false\n"
        "STN-02,2024-07-11,18.53,73.86,-12.5,64.5,1.9,0,TEST DATA ONLY,false\n"
        "STN-03,2024-07-12,18.54,73.87,45.0,108.4,2.1,0,TEST DATA ONLY,false\n"
        "STN-04,2024-07-13,18.55,73.88,10.0,-4.0,1.5,0,TEST DATA ONLY,false\n"
        "STN-05,2024-07-14,18.56,73.89,inf,55.0,1.2,0,TEST DATA ONLY,false\n"
    )
    csv_path, manifest_path = _write_csv_and_manifest(tmp_path, bad_numeric_csv)
    report = validate_real_flood_dataset(csv_path, manifest_path)

    assert report.is_valid is False
    codes_by_row = {(err.row_index, err.code) for err in report.errors}
    assert (1, "INVALID_NUMERIC") in codes_by_row
    assert (2, "NEGATIVE_RAINFALL") in codes_by_row
    assert (3, "INVALID_HUMIDITY") in codes_by_row
    assert (4, "INVALID_HUMIDITY") in codes_by_row
    assert (5, "INVALID_NUMERIC") in codes_by_row


def test_missing_values_reported_without_fabrication(tmp_path: Path) -> None:
    """Missing feature cells are measured in missingness percentages without fabricating replacements."""
    missing_feature_csv = (
        "station_id,obs_date,lat,lon,rain_24h,rh_pct,stage_m,flood_flag,provenance_tag,row_synthetic\n"
        "STN-01,2024-07-10,18.52,73.85,120.0,NA,4.2,1,TEST DATA ONLY,false\n"
        "STN-02,2024-07-11,18.53,73.86,35.0,,1.8,0,TEST DATA ONLY,false\n"
        "STN-03,2024-07-12,18.54,73.87,null,70.0,2.0,0,TEST DATA ONLY,false\n"
        "STN-04,2024-07-13,18.55,73.88,5.0,62.0,1.4,0,TEST DATA ONLY,false\n"
    )
    before_bytes = missing_feature_csv.encode("utf-8")
    csv_path, manifest_path = _write_csv_and_manifest(tmp_path, missing_feature_csv)
    report = validate_real_flood_dataset(csv_path, manifest_path)

    assert report.is_valid is True
    assert report.missingness["rh_pct"].total_rows == 4
    assert report.missingness["rh_pct"].missing_count == 2
    assert report.missingness["rh_pct"].missing_pct == 50.0
    assert report.missingness["rain_24h"].missing_count == 1
    assert report.missingness["rain_24h"].missing_pct == 25.0
    assert any("preserved without imputation" in w for w in report.warnings)
    assert csv_path.read_bytes() == before_bytes


def test_missing_target_label_rejected_without_invention(tmp_path: Path) -> None:
    """Missing flood target labels must error rather than being inferred from rainfall."""
    missing_target_csv = (
        "station_id,obs_date,lat,lon,rain_24h,rh_pct,stage_m,flood_flag,provenance_tag,row_synthetic\n"
        "STN-01,2024-07-10,18.52,73.85,240.0,92.0,5.1,,TEST DATA ONLY,false\n"
    )
    csv_path, manifest_path = _write_csv_and_manifest(tmp_path, missing_target_csv)
    report = validate_real_flood_dataset(csv_path, manifest_path)

    assert report.is_valid is False
    assert any(err.code == "MISSING_TARGET_VALUE" and err.row_index == 1 for err in report.errors)


def test_duplicate_records_detected(tmp_path: Path) -> None:
    """Duplicate records matching identifier_columns must be reported accurately."""
    dup_csv = (
        "station_id,obs_date,lat,lon,rain_24h,rh_pct,stage_m,flood_flag,provenance_tag,row_synthetic\n"
        "STN-01,2024-07-10,18.52,73.85,120.0,88.0,4.2,1,TEST DATA ONLY,false\n"
        "STN-01,2024-07-10,18.52,73.85,125.0,89.0,4.3,1,TEST DATA ONLY,false\n"
    )
    csv_path, manifest_path = _write_csv_and_manifest(tmp_path, dup_csv)
    report = validate_real_flood_dataset(csv_path, manifest_path)

    assert report.is_valid is False
    assert report.duplicate_count == 1
    assert len(report.duplicate_keys_sample) == 1
    assert "STN-01" in report.duplicate_keys_sample[0]
    assert any(err.code == "DUPLICATE_RECORDS" for err in report.errors)


def test_invalid_date_and_out_of_range_date_rejected(tmp_path: Path) -> None:
    """Malformed ISO dates and dates outside manifest temporal_range must be rejected."""
    bad_date_csv = (
        "station_id,obs_date,lat,lon,rain_24h,rh_pct,stage_m,flood_flag,provenance_tag,row_synthetic\n"
        "STN-01,10/07/2024,18.52,73.85,50.0,80.0,2.2,0,TEST DATA ONLY,false\n"
        "STN-02,2023-01-15,18.53,73.86,20.0,70.0,1.5,0,TEST DATA ONLY,false\n"
    )
    csv_path, manifest_path = _write_csv_and_manifest(tmp_path, bad_date_csv)
    report = validate_real_flood_dataset(csv_path, manifest_path)

    assert report.is_valid is False
    codes_by_row = {(err.row_index, err.code) for err in report.errors}
    assert (1, "INVALID_DATE") in codes_by_row
    assert (2, "DATE_OUT_OF_RANGE") in codes_by_row


def test_invalid_and_incomplete_coordinates_rejected(tmp_path: Path) -> None:
    """Out-of-bounds or partial lat/lon coordinates must fail validation."""
    bad_coord_csv = (
        "station_id,obs_date,lat,lon,rain_24h,rh_pct,stage_m,flood_flag,provenance_tag,row_synthetic\n"
        "STN-01,2024-07-10,95.5,73.85,50.0,80.0,2.2,0,TEST DATA ONLY,false\n"
        "STN-02,2024-07-11,18.53,191.2,20.0,70.0,1.5,0,TEST DATA ONLY,false\n"
        "STN-03,2024-07-12,18.54,,15.0,65.0,1.2,0,TEST DATA ONLY,false\n"
    )
    csv_path, manifest_path = _write_csv_and_manifest(tmp_path, bad_coord_csv)
    report = validate_real_flood_dataset(csv_path, manifest_path)

    assert report.is_valid is False
    coord_errors = [err for err in report.errors if err.code == "INVALID_COORDINATE"]
    assert {err.row_index for err in coord_errors} == {1, 2, 3}


def test_checksum_mismatch_rejected(tmp_path: Path) -> None:
    """Mismatched SHA-256 checksum between manifest and CSV must fail integrity verification."""
    wrong_hash = "a" * 64
    csv_path, manifest_path = _write_csv_and_manifest(
        tmp_path,
        VALID_TEST_CSV,
        manifest_overrides={"checksum_sha256": wrong_hash},
    )
    report = validate_real_flood_dataset(csv_path, manifest_path)

    assert report.is_valid is False
    assert report.checksum_verified is False
    assert report.training_eligible is False
    assert report.computed_sha256 == compute_file_sha256(csv_path)
    assert any(err.code == "CHECKSUM_MISMATCH" for err in report.errors)


def test_original_csv_unmodified_after_validation(tmp_path: Path) -> None:
    """Validation must never mutate the source CSV file even when rows contain errors."""
    dirty_csv = (
        "station_id,obs_date,lat,lon,rain_24h,rh_pct,stage_m,flood_flag,provenance_tag,row_synthetic\n"
        "STN-01,2024-07-10,18.52,73.85,-5.0,115.0,NA,0,TEST DATA ONLY,false\n"
    )
    csv_path, manifest_path = _write_csv_and_manifest(tmp_path, dirty_csv)
    original_bytes = csv_path.read_bytes()
    original_sha = compute_file_sha256(csv_path)

    report = validate_real_flood_dataset(csv_path, manifest_path)
    assert report.is_valid is False
    assert csv_path.read_bytes() == original_bytes
    assert compute_file_sha256(csv_path) == original_sha


def test_check_training_eligibility_fail_closed_when_report_none(tmp_path: Path) -> None:
    """check_training_eligibility must fail closed when validation report is None."""
    _, manifest_path = _write_csv_and_manifest(tmp_path, VALID_TEST_CSV, test_only=False)
    manifest = load_and_validate_manifest(manifest_path, allow_test_only=False, require_non_placeholder=True)

    eligible, reasons = check_training_eligibility(manifest, report=None)
    assert eligible is False
    assert any("report=None" in reason for reason in reasons)


def test_missing_test_only_field_rejected(tmp_path: Path) -> None:
    """Omitting mandatory test_only field must fail manifest validation rather than defaulting to False."""
    csv_path = tmp_path / "test_only.csv"
    csv_path.write_text(VALID_TEST_CSV, encoding="utf-8", newline="")
    payload = _base_test_manifest(hashlib.sha256(csv_path.read_bytes()).hexdigest())
    del payload["test_only"]

    manifest_path = tmp_path / "no_test_only_manifest.json"
    manifest_path.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(ManifestValidationError):
        load_and_validate_manifest(manifest_path)

    report = validate_real_flood_dataset(csv_path, manifest_path)
    assert report.is_valid is False
    assert report.training_eligible is False
    assert any(err.code == "INVALID_MANIFEST_FIELD" and err.column == "test_only" for err in report.errors)


def test_strict_custom_feature_unit_policy_water_depth_ft_and_soil_moisture(tmp_path: Path) -> None:
    """Custom features without explicit unit_family and unsupported imperial units like water_depth_ft must fail."""
    # 1. water_depth_ft using unsupported imperial 'ft' must fail (no implicit ft -> m conversion)
    csv_depth = (
        "station_id,obs_date,lat,lon,rain_24h,depth_ft,flood_flag,provenance_tag,row_synthetic\n"
        "STN-01,2024-07-10,18.52,73.85,55.0,3.5,1,TEST DATA ONLY,false\n"
    )
    overrides_depth = {
        "column_mapping": {
            "target_column": "flood_flag",
            "feature_columns": {"rainfall_mm": "rain_24h", "water_depth_ft": "depth_ft"},
            "identifier_columns": ["station_id", "obs_date"],
            "date_column": "obs_date",
            "latitude_column": "lat",
            "longitude_column": "lon",
            "provenance_column": "provenance_tag",
            "is_synthetic_column": "row_synthetic",
        },
        "feature_definitions": {
            "rainfall_mm": {"description": "TEST DATA ONLY rainfall", "unit": "mm", "required": True},
            "water_depth_ft": {"description": "TEST DATA ONLY flood depth in feet", "unit": "ft", "required": False},
        },
        "units": {"rainfall_mm": "mm", "water_depth_ft": "ft"},
    }
    depth_dir = tmp_path / "depth"
    depth_dir.mkdir(exist_ok=True)
    csv_d, man_d = _write_csv_and_manifest(depth_dir, csv_depth, manifest_overrides=overrides_depth)
    rep_depth = validate_real_flood_dataset(csv_d, man_d)
    assert rep_depth.is_valid is False
    assert any(err.code == "UNSUPPORTED_UNIT" and err.column == "depth_ft" for err in rep_depth.errors)

    # 2. soil_moisture with arbitrary/unknown unit and omitted unit_family must fail
    csv_soil = (
        "station_id,obs_date,lat,lon,rain_24h,soil_val,flood_flag,provenance_tag,row_synthetic\n"
        "STN-01,2024-07-10,18.52,73.85,55.0,42.0,0,TEST DATA ONLY,false\n"
    )
    overrides_soil_bad = {
        "column_mapping": {
            "target_column": "flood_flag",
            "feature_columns": {"rainfall_mm": "rain_24h", "soil_moisture": "soil_val"},
            "identifier_columns": ["station_id", "obs_date"],
            "date_column": "obs_date",
            "latitude_column": "lat",
            "longitude_column": "lon",
            "provenance_column": "provenance_tag",
            "is_synthetic_column": "row_synthetic",
        },
        "feature_definitions": {
            "rainfall_mm": {"description": "TEST DATA ONLY rainfall", "unit": "mm", "required": True},
            "soil_moisture": {"description": "TEST DATA ONLY soil moisture", "unit": "custom_index", "required": False},
        },
        "units": {"rainfall_mm": "mm", "soil_moisture": "custom_index"},
    }
    soil_bad_dir = tmp_path / "soil_bad"
    soil_bad_dir.mkdir(exist_ok=True)
    csv_sb, man_sb = _write_csv_and_manifest(soil_bad_dir, csv_soil, manifest_overrides=overrides_soil_bad)
    rep_soil_bad = validate_real_flood_dataset(csv_sb, man_sb)
    assert rep_soil_bad.is_valid is False
    assert any(err.code == "UNSUPPORTED_UNIT" and err.column == "soil_val" for err in rep_soil_bad.errors)

    # 3. soil_moisture WITH explicit unit_family='percentage' and supported unit='%' must succeed
    overrides_soil_ok = copy.deepcopy(overrides_soil_bad)
    overrides_soil_ok["feature_definitions"]["soil_moisture"] = {
        "description": "TEST DATA ONLY soil moisture",
        "unit": "%",
        "unit_family": "percentage",
        "required": False,
        "physical_bounds": [0.0, 100.0],
    }
    overrides_soil_ok["units"]["soil_moisture"] = "%"
    soil_ok_dir = tmp_path / "soil_ok"
    soil_ok_dir.mkdir(exist_ok=True)
    csv_so, man_so = _write_csv_and_manifest(soil_ok_dir, csv_soil, manifest_overrides=overrides_soil_ok)
    rep_soil_ok = validate_real_flood_dataset(csv_so, man_so)
    assert rep_soil_ok.is_valid is True
    assert rep_soil_ok.training_eligible is True


def test_malformed_csv_structures_rejected(tmp_path: Path) -> None:
    """Empty CSVs, header-only CSVs, blank/duplicate headers, ragged rows, and non-UTF8 bytes must fail."""
    cases = [
        ("empty.csv", b"", "EMPTY_CSV"),
        (
            "header_only.csv",
            b"station_id,obs_date,lat,lon,rain_24h,rh_pct,stage_m,flood_flag,provenance_tag,row_synthetic\n",
            "NO_DATA_ROWS",
        ),
        (
            "blank_header.csv",
            b"station_id,,lat,lon,rain_24h,rh_pct,stage_m,flood_flag,provenance_tag,row_synthetic\n"
            b"STN-01,2024-07-10,18.52,73.85,10,50,1,0,TEST DATA ONLY,false\n",
            "INVALID_CSV_HEADER",
        ),
        (
            "dup_header.csv",
            b"station_id,rain_24h,lat,lon,rain_24h,rh_pct,stage_m,flood_flag,provenance_tag,row_synthetic\n"
            b"STN-01,2024-07-10,18.52,73.85,10,50,1,0,TEST DATA ONLY,false\n",
            "DUPLICATE_CSV_HEADERS",
        ),
        (
            "ragged_row.csv",
            b"station_id,obs_date,lat,lon,rain_24h,rh_pct,stage_m,flood_flag,provenance_tag,row_synthetic\n"
            b"STN-01,2024-07-10,18.52\n",
            "MALFORMED_CSV_ROW",
        ),
        (
            "bad_encoding.csv",
            b"\xff\xfe\x00\x00invalid_utf8_bytes",
            "INVALID_CSV_ENCODING",
        ),
    ]
    for idx, (fname, raw_bytes, expected_code) in enumerate(cases):
        case_dir = tmp_path / f"case_{idx}"
        case_dir.mkdir()
        csv_path = case_dir / fname
        csv_path.write_bytes(raw_bytes)
        payload = _base_test_manifest(hashlib.sha256(raw_bytes).hexdigest(), test_only=False)
        man_path = case_dir / "manifest.json"
        man_path.write_text(json.dumps(payload), encoding="utf-8")

        report = validate_real_flood_dataset(csv_path, man_path)
        assert report.is_valid is False
        assert report.training_eligible is False
        assert any(err.code == expected_code for err in report.errors), f"Expected {expected_code} for {fname}"


def test_missing_files_and_invalid_manifest_json(tmp_path: Path) -> None:
    """Missing CSV, missing manifest, and malformed JSON manifest must return structured blocking errors."""
    csv_path, manifest_path = _write_csv_and_manifest(tmp_path, VALID_TEST_CSV)

    rep_missing_csv = validate_real_flood_dataset(tmp_path / "does_not_exist.csv", manifest_path)
    assert rep_missing_csv.is_valid is False
    assert any(err.code == "CSV_NOT_FOUND" for err in rep_missing_csv.errors)

    rep_missing_man = validate_real_flood_dataset(csv_path, tmp_path / "missing_manifest.json")
    assert rep_missing_man.is_valid is False
    assert any(err.code == "MANIFEST_NOT_FOUND" for err in rep_missing_man.errors)

    bad_json_man = tmp_path / "bad_json.json"
    bad_json_man.write_text("{not_valid_json:", encoding="utf-8")
    rep_bad_json = validate_real_flood_dataset(csv_path, bad_json_man)
    assert rep_bad_json.is_valid is False
    assert any(err.code == "INVALID_MANIFEST_JSON" for err in rep_bad_json.errors)


def test_invalid_target_value_and_all_missing_required_feature(tmp_path: Path) -> None:
    """Unrecognized target labels and 100%-missing required features must fail validation."""
    bad_csv = (
        "station_id,obs_date,lat,lon,rain_24h,rh_pct,stage_m,flood_flag,provenance_tag,row_synthetic\n"
        "STN-01,2024-07-10,18.52,73.85,NA,88.0,4.8,maybe,TEST DATA ONLY,false\n"
        "STN-02,2024-07-11,18.53,73.86,,64.5,1.9,9,TEST DATA ONLY,false\n"
    )
    csv_path, manifest_path = _write_csv_and_manifest(tmp_path, bad_csv)
    report = validate_real_flood_dataset(csv_path, manifest_path)

    assert report.is_valid is False
    codes = {err.code for err in report.errors}
    assert "INVALID_TARGET_VALUE" in codes
    assert "ALL_VALUES_MISSING" in codes


def test_physical_bounds_exceeded_rejected(tmp_path: Path) -> None:
    """Values violating CANONICAL_FEATURE_BOUNDS or FeatureDefinition.physical_bounds must be rejected."""
    bounds_csv = (
        "station_id,obs_date,lat,lon,rain_24h,rh_pct,stage_m,flood_flag,provenance_tag,row_synthetic\n"
        "STN-01,2024-07-10,18.52,73.85,2500.0,88.0,4.8,1,TEST DATA ONLY,false\n"
        "STN-02,2024-07-11,18.53,73.86,25.0,64.5,150.0,1,TEST DATA ONLY,false\n"
    )
    csv_path, manifest_path = _write_csv_and_manifest(tmp_path, bounds_csv)
    report = validate_real_flood_dataset(csv_path, manifest_path)

    assert report.is_valid is False
    bound_errs = [err for err in report.errors if err.code == "PHYSICAL_BOUNDS_EXCEEDED"]
    assert {(err.row_index, err.column) for err in bound_errs} == {(1, "rain_24h"), (2, "stage_m")}


def test_manifest_schema_cross_field_and_column_mapping_rejections(tmp_path: Path) -> None:
    """Reversed dates, invalid URLs, missing provenance links, unit mismatches, unpaired coords, and overlaps fail."""
    csv_path = tmp_path / "valid.csv"
    csv_path.write_text(VALID_TEST_CSV, encoding="utf-8", newline="")
    sha = hashlib.sha256(csv_path.read_bytes()).hexdigest()

    bad_manifests = [
        {"temporal_range": {"start_date": "2024-10-01", "end_date": "2024-06-01"}},
        {"source_url": "ftp://unsupported.org/file.csv"},
        {"source_url": None, "archival_identifier": None},
        {"units": {"rainfall_mm": "mm/h", "humidity_pct": "%", "river_level_m": "m"}},
        {
            "column_mapping": {
                **_base_test_manifest(sha)["column_mapping"],
                "longitude_column": None,
            }
        },
        {
            "column_mapping": {
                **_base_test_manifest(sha)["column_mapping"],
                "date_column": "   ",
            }
        },
        {
            "column_mapping": {
                **_base_test_manifest(sha)["column_mapping"],
                "target_column": "rain_24h",
            }
        },
        {
            "column_mapping": {
                **_base_test_manifest(sha)["column_mapping"],
                "identifier_columns": ["station_id", "   "],
            }
        },
    ]

    for idx, overrides in enumerate(bad_manifests):
        payload = _base_test_manifest(sha, test_only=False)
        payload.update(copy.deepcopy(overrides))
        man_path = tmp_path / f"bad_schema_{idx}.json"
        man_path.write_text(json.dumps(payload), encoding="utf-8")

        report = validate_real_flood_dataset(csv_path, man_path)
        assert report.is_valid is False
        assert any(err.code == "INVALID_MANIFEST_FIELD" for err in report.errors), f"Case {idx} did not fail schema"


def test_full_row_duplicate_detection_without_identifiers(tmp_path: Path) -> None:
    """When identifier_columns is empty, exact duplicate full rows must still be detected."""
    dup_csv = (
        "station_id,obs_date,lat,lon,rain_24h,rh_pct,stage_m,flood_flag,provenance_tag,row_synthetic\n"
        "STN-01,2024-07-10,18.52,73.85,120.0,88.0,4.2,1,TEST DATA ONLY,false\n"
        "STN-01,2024-07-10,18.52,73.85,120.0,88.0,4.2,1,TEST DATA ONLY,false\n"
    )
    mapping_no_ids = copy.deepcopy(_base_test_manifest("0" * 64)["column_mapping"])
    mapping_no_ids["identifier_columns"] = []
    csv_path, manifest_path = _write_csv_and_manifest(
        tmp_path, dup_csv, manifest_overrides={"column_mapping": mapping_no_ids}
    )
    report = validate_real_flood_dataset(csv_path, manifest_path)

    assert report.is_valid is False
    assert report.duplicate_count == 1
    assert any(err.code == "DUPLICATE_RECORDS" for err in report.errors)


def test_utf8_bom_csv_handled_cleanly(tmp_path: Path) -> None:
    """UTF-8 BOM prefixed CSV files must parse mapped headers cleanly while preserving bytes."""
    bom_bytes = ("\ufeff" + VALID_TEST_CSV).encode("utf-8")
    csv_path = tmp_path / "bom_test_only.csv"
    csv_path.write_bytes(bom_bytes)
    payload = _base_test_manifest(hashlib.sha256(bom_bytes).hexdigest(), test_only=False)
    man_path = tmp_path / "bom_manifest.json"
    man_path.write_text(json.dumps(payload), encoding="utf-8")

    report = validate_real_flood_dataset(csv_path, man_path)
    assert report.is_valid is True
    assert report.missing_columns == []
    assert report.checksum_verified is True
    assert csv_path.read_bytes() == bom_bytes


def test_timezone_aware_dates_normalized_to_utc(tmp_path: Path) -> None:
    """Timezone-aware timestamps must convert to UTC before comparison rather than discarding offsets."""
    # Window is UTC 2024-06-01T00:00:00Z .. 2024-09-30T23:59:59Z.
    # Row 1: 2024-06-01T01:30:00+05:30 == 2024-05-31T20:00:00Z (BEFORE range start!)
    # Row 2: 2024-06-01T06:00:00+05:30 == 2024-06-01T00:30:00Z (INSIDE range!)
    tz_csv = (
        "station_id,obs_date,lat,lon,rain_24h,rh_pct,stage_m,flood_flag,provenance_tag,row_synthetic\n"
        "STN-01,2024-06-01T01:30:00+05:30,18.52,73.85,50.0,80.0,2.2,0,TEST DATA ONLY,false\n"
        "STN-02,2024-06-01T06:00:00+05:30,18.53,73.86,20.0,70.0,1.5,0,TEST DATA ONLY,false\n"
    )
    overrides = {
        "temporal_range": {
            "start_date": "2024-06-01T00:00:00Z",
            "end_date": "2024-09-30T23:59:59Z",
        }
    }
    csv_path, manifest_path = _write_csv_and_manifest(tmp_path, tz_csv, manifest_overrides=overrides)
    report = validate_real_flood_dataset(csv_path, manifest_path)

    assert report.is_valid is False
    date_errs = [err for err in report.errors if err.code == "DATE_OUT_OF_RANGE"]
    assert len(date_errs) == 1
    assert date_errs[0].row_index == 1


def test_missing_metadata_flags_do_not_establish_trust(tmp_path: Path) -> None:
    """Missing date, provenance, or synthetic flag cells on mapped columns must fail validation."""
    missing_meta_csv = (
        "station_id,obs_date,lat,lon,rain_24h,rh_pct,stage_m,flood_flag,provenance_tag,row_synthetic\n"
        "STN-01,,18.52,73.85,50.0,80.0,2.2,0,TEST DATA ONLY,false\n"
        "STN-02,2024-07-11,18.53,73.86,20.0,70.0,1.5,0,,false\n"
        "STN-03,2024-07-12,18.54,73.87,15.0,65.0,1.2,0,TEST DATA ONLY,\n"
        "STN-04,2024-07-13,18.55,73.88,10.0,60.0,1.1,0,TEST DATA ONLY,maybe\n"
    )
    csv_path, manifest_path = _write_csv_and_manifest(tmp_path, missing_meta_csv)
    report = validate_real_flood_dataset(csv_path, manifest_path)

    assert report.is_valid is False
    codes_by_row = {(err.row_index, err.code) for err in report.errors}
    assert (1, "MISSING_DATE_VALUE") in codes_by_row
    assert (2, "MISSING_PROVENANCE_VALUE") in codes_by_row
    assert (3, "MISSING_SYNTHETIC_FLAG") in codes_by_row
    assert (4, "AMBIGUOUS_SYNTHETIC_FLAG") in codes_by_row


def test_expanded_placeholder_and_string_synthetic_rejection(tmp_path: Path) -> None:
    """Common example domains, placeholder feature descriptions, and string is_synthetic flags are rejected."""
    csv_path, manifest_path = _write_csv_and_manifest(
        tmp_path,
        VALID_TEST_CSV,
        manifest_overrides={
            "source_url": "https://example.com/flood-records.csv",
            "feature_definitions": {
                **_base_test_manifest("0" * 64)["feature_definitions"],
                "rainfall_mm": {
                    "description": "PLACEHOLDER feature description",
                    "unit": "mm",
                    "required": True,
                },
            },
        },
    )
    report_ph = validate_real_flood_dataset(csv_path, manifest_path)
    assert report_ph.is_valid is False
    assert any(err.code == "PLACEHOLDER_MANIFEST_REJECTED" for err in report_ph.errors)

    # String "yes" for is_synthetic must yield SYNTHETIC_DATASET_REJECTED consistently
    csv_syn, man_syn = _write_csv_and_manifest(
        tmp_path, VALID_TEST_CSV, manifest_overrides={"is_synthetic": "yes"}
    )
    report_syn = validate_real_flood_dataset(csv_syn, man_syn)
    assert report_syn.is_valid is False
    assert report_syn.verification_status == "REJECTED_SYNTHETIC"
    assert any(err.code == "SYNTHETIC_DATASET_REJECTED" for err in report_syn.errors)
