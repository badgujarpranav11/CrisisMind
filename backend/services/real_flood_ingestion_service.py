"""CrisisMind 3.1 - Real-World Flood Dataset Validation & Ingestion Service (Phase 1).

Provides read-only integrity verification, manifest governance, schema validation,
physical bounds checking, missingness reporting, duplicate detection, and SHA-256
checksum auditing for `/api/v3/ml/real-world/*` (decoupled from synthetic v3.0 ML).

Strict guarantees:
- Original CSV files are opened read-only and NEVER modified or repaired silently.
- Missing values are measured and reported transparently; values are NEVER invented.
- Unknown units are rejected; no implicit unit conversions are performed.
- Datasets with `is_synthetic=True` are strictly rejected from the real-world track.
- Datasets with `test_only=True` are strictly marked ineligible for model training.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
from pathlib import Path
from typing import Any

from pydantic import ValidationError

try:
    from services.geospatial_service import is_valid_coordinate
    from services.real_flood_schema import (
        CANONICAL_FEATURE_BOUNDS,
        REAL_WORLD_DISCLAIMER,
        SUPPORTED_UNITS_BY_FAMILY,
        MissingnessStat,
        RealFloodDatasetManifest,
        RealFloodValidationReport,
        ValidationErrorDetail,
        infer_feature_family,
        normalize_utc_naive,
        parse_iso_date_string,
    )
except ImportError:  # pragma: no cover - fallback when imported via backend.*
    from backend.services.geospatial_service import is_valid_coordinate
    from backend.services.real_flood_schema import (
        CANONICAL_FEATURE_BOUNDS,
        REAL_WORLD_DISCLAIMER,
        SUPPORTED_UNITS_BY_FAMILY,
        MissingnessStat,
        RealFloodDatasetManifest,
        RealFloodValidationReport,
        ValidationErrorDetail,
        infer_feature_family,
        normalize_utc_naive,
        parse_iso_date_string,
    )


MISSING_VALUE_TOKENS = frozenset({"", "na", "n/a", "null", "none", "nan"})
TRUTHY_SYNTHETIC_TOKENS = frozenset({"true", "1", "yes", "y", "synthetic", "simulated", "mock", "fabricated"})
FALSY_SYNTHETIC_TOKENS = frozenset({"false", "0", "no", "n", "real", "observed"})
SYNTHETIC_PROVENANCE_MARKERS = ("synthetic", "simulated", "mock", "fabricated", "dummy_ml_benchmark")


class ManifestValidationError(ValueError):
    """Raised when a real-world dataset manifest fails structural or policy validation."""

    def __init__(self, message: str, errors: list[ValidationErrorDetail] | None = None) -> None:
        super().__init__(message)
        self.errors = errors or []


def is_missing_token(value: Any) -> bool:
    """Return True if a raw CSV cell represents an explicit missing/blank value."""
    if value is None:
        return True
    return str(value).strip().lower() in MISSING_VALUE_TOKENS


def compute_file_sha256(file_path: str | Path, chunk_size: int = 65536) -> str:
    """Compute hex SHA-256 digest of a file opened read-only without modifying it."""
    path = Path(file_path)
    if not path.exists() or not path.is_file():
        raise FileNotFoundError(f"File not found for SHA-256 verification: {path}")

    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def _parse_manifest_dict(raw_data: dict[str, Any]) -> tuple[RealFloodDatasetManifest | None, list[ValidationErrorDetail]]:
    """Validate raw JSON dictionary into RealFloodDatasetManifest without raising uncaught Pydantic errors."""
    errors: list[ValidationErrorDetail] = []
    if not isinstance(raw_data, dict):
        errors.append(
            ValidationErrorDetail(
                code="INVALID_MANIFEST_TYPE",
                message="Manifest JSON root must be an object.",
            )
        )
        return None, errors

    raw_synthetic = raw_data.get("is_synthetic")
    is_syn_flagged = (
        raw_synthetic is True
        or (isinstance(raw_synthetic, int) and not isinstance(raw_synthetic, bool) and raw_synthetic == 1)
        or (isinstance(raw_synthetic, str) and raw_synthetic.strip().lower() in TRUTHY_SYNTHETIC_TOKENS)
    )
    if is_syn_flagged:
        errors.append(
            ValidationErrorDetail(
                code="SYNTHETIC_DATASET_REJECTED",
                column="is_synthetic",
                message=(
                    f"Manifest sets is_synthetic={raw_synthetic!r}. Synthetic datasets cannot enter "
                    "the real-world flood-data workflow."
                ),
            )
        )
        return None, errors

    try:
        manifest = RealFloodDatasetManifest.model_validate(raw_data)
        return manifest, []
    except ValidationError as exc:
        for item in exc.errors():
            loc = ".".join(str(part) for part in item.get("loc", ()))
            errors.append(
                ValidationErrorDetail(
                    code="INVALID_MANIFEST_FIELD",
                    column=loc or None,
                    message=item.get("msg", "Invalid manifest field."),
                )
            )
        return None, errors


def load_and_validate_manifest(
    manifest_path: str | Path,
    *,
    allow_test_only: bool = False,
    require_non_placeholder: bool = True,
) -> RealFloodDatasetManifest:
    """Load and strictly validate a real-world dataset manifest JSON file."""
    path = Path(manifest_path)
    if not path.exists() or not path.is_file():
        raise ManifestValidationError(
            f"Manifest file not found: {path}",
            [ValidationErrorDetail(code="MANIFEST_NOT_FOUND", message=f"Manifest file not found: {path}")],
        )

    try:
        raw_text = path.read_text(encoding="utf-8")
        raw_data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise ManifestValidationError(
            f"Invalid JSON in manifest file {path}: {exc}",
            [ValidationErrorDetail(code="INVALID_MANIFEST_JSON", message=f"Malformed manifest JSON: {exc}")],
        ) from exc

    manifest, parse_errors = _parse_manifest_dict(raw_data)
    if manifest is None:
        summary = "; ".join(err.message for err in parse_errors) or "Invalid manifest."
        raise ManifestValidationError(summary, parse_errors)

    policy_errors: list[ValidationErrorDetail] = []
    if require_non_placeholder:
        placeholders = manifest.find_placeholder_fields()
        if placeholders:
            policy_errors.append(
                ValidationErrorDetail(
                    code="PLACEHOLDER_MANIFEST_REJECTED",
                    column=", ".join(placeholders),
                    message=(
                        f"Manifest contains unreplaced placeholder values in: {', '.join(placeholders)}."
                    ),
                )
            )

    if manifest.test_only and not allow_test_only:
        policy_errors.append(
            ValidationErrorDetail(
                code="TEST_ONLY_DATASET_REJECTED",
                column="test_only",
                message=(
                    "Manifest sets test_only=true and cannot be accepted as an operational or "
                    "training-eligible real-world dataset."
                ),
            )
        )

    if policy_errors:
        raise ManifestValidationError("; ".join(err.message for err in policy_errors), policy_errors)

    return manifest


def check_training_eligibility(
    manifest: RealFloodDatasetManifest,
    report: RealFloodValidationReport | None = None,
) -> tuple[bool, list[str]]:
    """Fail-closed determination of whether a dataset is eligible for real-world model training."""
    reasons: list[str] = []

    if manifest.is_synthetic:
        reasons.append("Dataset has is_synthetic=True and is blocked from real-world training.")
    if manifest.test_only:
        reasons.append("Dataset has test_only=True and is ineligible for model training.")

    placeholders = manifest.find_placeholder_fields()
    if placeholders:
        reasons.append(f"Manifest retains placeholder values in: {', '.join(placeholders)}.")

    if report is None:
        reasons.append(
            "Validation report was not supplied (report=None); training eligibility requires a completed "
            "checksum and CSV validation report."
        )
    else:
        if not report.checksum_verified:
            reasons.append("CSV SHA-256 checksum verification did not pass.")
        if not report.is_valid or report.errors:
            reasons.append("CSV/manifest validation report contains blocking errors.")
        if report.row_count <= 0:
            reasons.append("Validated dataset contains zero valid observation rows.")

    return len(reasons) == 0, reasons


def read_csv_readonly(csv_path: str | Path) -> tuple[list[str], list[dict[str, str]], list[ValidationErrorDetail]]:
    """Read a CSV file safely without modifying bytes; detect header and structural anomalies."""
    path = Path(csv_path)
    errors: list[ValidationErrorDetail] = []

    if not path.exists() or not path.is_file():
        errors.append(ValidationErrorDetail(code="CSV_NOT_FOUND", message=f"CSV file not found: {path}"))
        return [], [], errors

    try:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.reader(handle)
            try:
                raw_headers = next(reader)
            except StopIteration:
                errors.append(ValidationErrorDetail(code="EMPTY_CSV", message="CSV file contains no header row."))
                return [], [], errors

            headers = [h.strip() for h in raw_headers]
            if not headers or any(not h for h in headers):
                errors.append(
                    ValidationErrorDetail(
                        code="INVALID_CSV_HEADER",
                        message="CSV header row contains empty column names.",
                    )
                )
                return headers, [], errors

            if len(set(headers)) != len(headers):
                seen: set[str] = set()
                dups = [col for col in headers if col in seen or seen.add(col)]
                errors.append(
                    ValidationErrorDetail(
                        code="DUPLICATE_CSV_HEADERS",
                        column=", ".join(dups),
                        message=f"CSV contains duplicate header names: {dups}",
                    )
                )
                return headers, [], errors

            rows: list[dict[str, str]] = []
            for row_num, values in enumerate(reader, start=1):
                if len(values) != len(headers):
                    errors.append(
                        ValidationErrorDetail(
                            code="MALFORMED_CSV_ROW",
                            row_index=row_num,
                            message=(
                                f"Row {row_num} has {len(values)} columns, expected {len(headers)}."
                            ),
                        )
                    )
                    continue
                rows.append(dict(zip(headers, values)))

            if not rows and not errors:
                errors.append(
                    ValidationErrorDetail(
                        code="NO_DATA_ROWS",
                        message="CSV contains a header row but zero observation records.",
                    )
                )

            return headers, rows, errors
    except UnicodeDecodeError as exc:
        errors.append(
            ValidationErrorDetail(
                code="INVALID_CSV_ENCODING",
                message=f"CSV must be valid UTF-8 text: {exc}",
            )
        )
        return [], [], errors
    except csv.Error as exc:
        errors.append(ValidationErrorDetail(code="CSV_PARSE_ERROR", message=f"CSV parsing error: {exc}"))
        return [], [], errors


def check_required_columns(
    headers: list[str],
    manifest: RealFloodDatasetManifest,
) -> tuple[list[str], list[ValidationErrorDetail]]:
    """Verify that every mapped target, feature, identifier, and metadata column exists in CSV headers."""
    header_set = set(headers)
    mapping = manifest.column_mapping
    required_cols: list[tuple[str, str]] = [("target_column", mapping.target_column)]

    for canonical_name, raw_col in mapping.feature_columns.items():
        required_cols.append((f"feature:{canonical_name}", raw_col))
    for id_col in mapping.identifier_columns:
        required_cols.append(("identifier", id_col))

    optional_meta = [
        ("date_column", mapping.date_column),
        ("latitude_column", mapping.latitude_column),
        ("longitude_column", mapping.longitude_column),
        ("provenance_column", mapping.provenance_column),
        ("is_synthetic_column", mapping.is_synthetic_column),
    ]
    for role, col_name in optional_meta:
        if col_name:
            required_cols.append((role, col_name))

    missing_columns: list[str] = []
    errors: list[ValidationErrorDetail] = []
    recorded_missing: set[str] = set()

    for role, col_name in required_cols:
        if col_name not in header_set and col_name not in recorded_missing:
            recorded_missing.add(col_name)
            missing_columns.append(col_name)
            errors.append(
                ValidationErrorDetail(
                    code="MISSING_REQUIRED_COLUMN",
                    column=col_name,
                    message=f"Required mapped column {col_name!r} ({role}) is missing from CSV headers.",
                )
            )

    return missing_columns, errors


def validate_units(manifest: RealFloodDatasetManifest) -> tuple[list[ValidationErrorDetail], list[str]]:
    """Enforce explicit documented unit families and reject unsupported/custom units without implicit conversion."""
    errors: list[ValidationErrorDetail] = []
    warnings: list[str] = []

    for canonical_name, raw_col in manifest.column_mapping.feature_columns.items():
        declared_unit = manifest.units[canonical_name].strip().lower()
        inferred_family = infer_feature_family(canonical_name)
        explicit_family = manifest.feature_definitions[canonical_name].unit_family

        if inferred_family is not None and explicit_family is not None and explicit_family != inferred_family:
            errors.append(
                ValidationErrorDetail(
                    code="UNSUPPORTED_UNIT",
                    column=raw_col,
                    message=(
                        f"Feature '{canonical_name}' declares unit_family={explicit_family!r} "
                        f"which conflicts with recognized measurement family {inferred_family!r}."
                    ),
                )
            )
            continue

        family = explicit_family or inferred_family
        if family is None:
            errors.append(
                ValidationErrorDetail(
                    code="UNSUPPORTED_UNIT",
                    column=raw_col,
                    message=(
                        f"Custom feature '{canonical_name}' (column '{raw_col}') with unit "
                        f"{manifest.units[canonical_name]!r} lacks a recognized measurement family or explicit "
                        "feature_definitions.unit_family. Unknown custom units are rejected rather than assumed safe."
                    ),
                )
            )
            continue

        allowed_units = SUPPORTED_UNITS_BY_FAMILY[family]
        if declared_unit not in allowed_units:
            errors.append(
                ValidationErrorDetail(
                    code="UNSUPPORTED_UNIT",
                    column=raw_col,
                    message=(
                        f"Feature '{canonical_name}' declares unsupported unit {manifest.units[canonical_name]!r} "
                        f"for family '{family}' (supported: {sorted(allowed_units)}). "
                        "Unknown units are not silently converted."
                    ),
                )
            )

    return errors, warnings


def calculate_missingness(rows: list[dict[str, str]], columns: list[str]) -> dict[str, MissingnessStat]:
    """Compute exact per-column missing counts and percentages without filling values."""
    total_rows = len(rows)
    stats: dict[str, MissingnessStat] = {}
    for col in columns:
        missing_count = sum(1 for row in rows if is_missing_token(row.get(col)))
        missing_pct = round((missing_count / total_rows) * 100.0, 2) if total_rows > 0 else 0.0
        stats[col] = MissingnessStat(
            total_rows=total_rows,
            missing_count=missing_count,
            missing_pct=missing_pct,
        )
    return stats


def detect_duplicates(
    rows: list[dict[str, str]],
    headers: list[str],
    manifest: RealFloodDatasetManifest,
) -> tuple[int, list[str], list[ValidationErrorDetail]]:
    """Detect duplicate records using configured identifier columns (or full row if none specified)."""
    id_cols = [c for c in manifest.column_mapping.identifier_columns if c in headers]
    key_cols = id_cols if id_cols else headers

    seen_keys: set[tuple[str, ...]] = set()
    duplicate_count = 0
    sample_keys: list[str] = []

    for row in rows:
        key = tuple(str(row.get(col, "")).strip() for col in key_cols)
        if key in seen_keys:
            duplicate_count += 1
            if len(sample_keys) < 10:
                sample_keys.append(" | ".join(f"{c}={v}" for c, v in zip(key_cols, key)))
        else:
            seen_keys.add(key)

    errors: list[ValidationErrorDetail] = []
    if duplicate_count > 0:
        col_label = ", ".join(id_cols) if id_cols else None
        errors.append(
            ValidationErrorDetail(
                code="DUPLICATE_RECORDS",
                column=col_label,
                message=(
                    f"Detected {duplicate_count} duplicate record(s) using key columns "
                    f"{key_cols}: sample={sample_keys[:3]}."
                ),
            )
        )
    return duplicate_count, sample_keys, errors


def _validate_target_cell(
    raw_value: str,
    row_index: int,
    target_col: str,
    manifest: RealFloodDatasetManifest,
) -> ValidationErrorDetail | None:
    """Validate one target cell against allowed values without inventing missing labels."""
    if is_missing_token(raw_value):
        return ValidationErrorDetail(
            code="MISSING_TARGET_VALUE",
            column=target_col,
            row_index=row_index,
            message=f"Row {row_index} has missing target value in {target_col!r}; labels cannot be invented.",
        )

    clean = raw_value.strip()
    allowed_strs = {str(v).strip().lower() for v in manifest.target_definition.allowed_values}
    if clean.lower() in allowed_strs:
        return None

    # Allow clean integer equivalents such as "1.0" when 1 is allowed
    try:
        numeric_val = float(clean)
        if math.isfinite(numeric_val) and numeric_val.is_integer():
            if str(int(numeric_val)) in allowed_strs:
                return None
    except ValueError:
        pass

    return ValidationErrorDetail(
        code="INVALID_TARGET_VALUE",
        column=target_col,
        row_index=row_index,
        message=(
            f"Row {row_index} target value {raw_value!r} in {target_col!r} is outside "
            f"target_definition.allowed_values ({manifest.target_definition.allowed_values})."
        ),
    )


def _validate_numeric_feature_cell(
    raw_value: str,
    row_index: int,
    canonical_name: str,
    raw_col: str,
    manifest: RealFloodDatasetManifest,
) -> ValidationErrorDetail | None:
    """Validate numeric parseability and physical bounds for one non-missing feature cell."""
    if is_missing_token(raw_value):
        return None

    try:
        numeric_val = float(raw_value.strip())
    except ValueError:
        return ValidationErrorDetail(
            code="INVALID_NUMERIC",
            column=raw_col,
            row_index=row_index,
            message=f"Row {row_index} has non-numeric value {raw_value!r} in {raw_col!r}.",
        )

    if not math.isfinite(numeric_val):
        return ValidationErrorDetail(
            code="INVALID_NUMERIC",
            column=raw_col,
            row_index=row_index,
            message=f"Row {row_index} has non-finite numeric value {raw_value!r} in {raw_col!r}.",
        )

    family = infer_feature_family(canonical_name)
    if family == "rainfall" and numeric_val < 0.0:
        return ValidationErrorDetail(
            code="NEGATIVE_RAINFALL",
            column=raw_col,
            row_index=row_index,
            message=f"Row {row_index} has negative rainfall value {numeric_val} in {raw_col!r}.",
        )

    if family == "humidity" and (numeric_val < 0.0 or numeric_val > 100.0):
        return ValidationErrorDetail(
            code="INVALID_HUMIDITY",
            column=raw_col,
            row_index=row_index,
            message=(
                f"Row {row_index} has out-of-range humidity value {numeric_val} in {raw_col!r} "
                "(expected [0.0, 100.0])."
            ),
        )

    bounds_checks: list[tuple[float, float]] = []
    if canonical_name in CANONICAL_FEATURE_BOUNDS:
        bounds_checks.append(CANONICAL_FEATURE_BOUNDS[canonical_name])
    feat_def = manifest.feature_definitions.get(canonical_name)
    if feat_def and feat_def.physical_bounds is not None:
        bounds_checks.append(feat_def.physical_bounds)

    for low, high in bounds_checks:
        if numeric_val < low or numeric_val > high:
            return ValidationErrorDetail(
                code="PHYSICAL_BOUNDS_EXCEEDED",
                column=raw_col,
                row_index=row_index,
                message=(
                    f"Row {row_index} value {numeric_val} in {raw_col!r} violates physical bounds [{low}, {high}]."
                ),
            )

    return None


def _validate_row_dates_and_coords(
    row: dict[str, str],
    row_index: int,
    headers_set: set[str],
    manifest: RealFloodDatasetManifest,
    temporal_bounds: tuple[Any, Any],
) -> list[ValidationErrorDetail]:
    """Validate optional date, temporal window, and coordinate pair for a single CSV row."""
    errors: list[ValidationErrorDetail] = []
    mapping = manifest.column_mapping
    start_dt, end_dt = temporal_bounds

    if mapping.date_column and mapping.date_column in headers_set:
        raw_date = row.get(mapping.date_column, "")
        if is_missing_token(raw_date):
            errors.append(
                ValidationErrorDetail(
                    code="MISSING_DATE_VALUE",
                    column=mapping.date_column,
                    row_index=row_index,
                    message=(
                        f"Row {row_index} has missing observation timestamp in configured date_column "
                        f"{mapping.date_column!r}; temporal range membership cannot be verified."
                    ),
                )
            )
        else:
            try:
                parsed_dt = parse_iso_date_string(raw_date, mapping.date_column)
                naive_utc_dt = normalize_utc_naive(parsed_dt)
                if naive_utc_dt < start_dt or naive_utc_dt > end_dt:
                    errors.append(
                        ValidationErrorDetail(
                            code="DATE_OUT_OF_RANGE",
                            column=mapping.date_column,
                            row_index=row_index,
                            message=(
                                f"Row {row_index} date {raw_date!r} falls outside manifest temporal_range "
                                f"[{manifest.temporal_range.start_date}, {manifest.temporal_range.end_date}]."
                            ),
                        )
                    )
            except ValueError as exc:
                errors.append(
                    ValidationErrorDetail(
                        code="INVALID_DATE",
                        column=mapping.date_column,
                        row_index=row_index,
                        message=f"Row {row_index}: {exc}",
                    )
                )

    lat_col = mapping.latitude_column
    lon_col = mapping.longitude_column
    if lat_col and lon_col and lat_col in headers_set and lon_col in headers_set:
        raw_lat = row.get(lat_col, "")
        raw_lon = row.get(lon_col, "")
        lat_missing = is_missing_token(raw_lat)
        lon_missing = is_missing_token(raw_lon)

        if lat_missing != lon_missing:
            errors.append(
                ValidationErrorDetail(
                    code="INVALID_COORDINATE",
                    column=lat_col if lat_missing else lon_col,
                    row_index=row_index,
                    message=f"Row {row_index} supplies only one half of latitude/longitude coordinate pair.",
                )
            )
        elif not lat_missing and not lon_missing:
            try:
                lat_val = float(raw_lat.strip())
                lon_val = float(raw_lon.strip())
            except ValueError:
                lat_val = float("nan")
                lon_val = float("nan")

            if not is_valid_coordinate(lat_val, lon_val):
                errors.append(
                    ValidationErrorDetail(
                        code="INVALID_COORDINATE",
                        column=f"{lat_col}, {lon_col}",
                        row_index=row_index,
                        message=(
                            f"Row {row_index} has invalid coordinate pair ({raw_lat!r}, {raw_lon!r}); "
                            "expected finite latitude in [-90, 90] and longitude in [-180, 180]."
                        ),
                    )
                )

    return errors


def _validate_row_provenance(
    row: dict[str, str],
    row_index: int,
    headers_set: set[str],
    manifest: RealFloodDatasetManifest,
) -> list[ValidationErrorDetail]:
    """Ensure row-level provenance and synthetic flags do not indicate synthetic data."""
    errors: list[ValidationErrorDetail] = []
    mapping = manifest.column_mapping

    if mapping.is_synthetic_column and mapping.is_synthetic_column in headers_set:
        raw_syn = row.get(mapping.is_synthetic_column, "")
        if is_missing_token(raw_syn):
            errors.append(
                ValidationErrorDetail(
                    code="MISSING_SYNTHETIC_FLAG",
                    column=mapping.is_synthetic_column,
                    row_index=row_index,
                    message=(
                        f"Row {row_index} is missing synthetic attestation value in "
                        f"{mapping.is_synthetic_column!r}; missing flags do not establish non-synthetic trust."
                    ),
                )
            )
        else:
            norm_syn = raw_syn.strip().lower()
            if norm_syn in TRUTHY_SYNTHETIC_TOKENS:
                errors.append(
                    ValidationErrorDetail(
                        code="SYNTHETIC_ROW_REJECTED",
                        column=mapping.is_synthetic_column,
                        row_index=row_index,
                        message=(
                            f"Row {row_index} indicates synthetic origin ({raw_syn!r}) in "
                            f"{mapping.is_synthetic_column!r}."
                        ),
                    )
                )
            elif norm_syn not in FALSY_SYNTHETIC_TOKENS:
                errors.append(
                    ValidationErrorDetail(
                        code="AMBIGUOUS_SYNTHETIC_FLAG",
                        column=mapping.is_synthetic_column,
                        row_index=row_index,
                        message=(
                            f"Row {row_index} has unrecognized synthetic flag value {raw_syn!r} in "
                            f"{mapping.is_synthetic_column!r}; expected explicit boolean false."
                        ),
                    )
                )

    if mapping.provenance_column and mapping.provenance_column in headers_set:
        raw_prov = row.get(mapping.provenance_column, "")
        if is_missing_token(raw_prov):
            errors.append(
                ValidationErrorDetail(
                    code="MISSING_PROVENANCE_VALUE",
                    column=mapping.provenance_column,
                    row_index=row_index,
                    message=(
                        f"Row {row_index} is missing provenance metadata in {mapping.provenance_column!r}; "
                        "missing provenance does not silently establish trust."
                    ),
                )
            )
        else:
            lowered = raw_prov.strip().lower()
            if any(marker in lowered for marker in SYNTHETIC_PROVENANCE_MARKERS):
                errors.append(
                    ValidationErrorDetail(
                        code="SYNTHETIC_PROVENANCE_REJECTED",
                        column=mapping.provenance_column,
                        row_index=row_index,
                        message=(
                            f"Row {row_index} provenance {raw_prov!r} indicates synthetic/simulated origin."
                        ),
                    )
                )

    return errors


def validate_real_flood_dataset(
    csv_path: str | Path,
    manifest_path: str | Path,
    *,
    allow_test_only: bool = False,
    require_non_placeholder: bool = True,
) -> RealFloodValidationReport:
    """Run full read-only checksum, manifest, schema, bounds, duplicate, and missingness validation.

    Returns an auditable `RealFloodValidationReport` without altering the source CSV
    or inventing missing values.
    """
    csv_p = Path(csv_path)
    manifest_p = Path(manifest_path)

    errors: list[ValidationErrorDetail] = []
    warnings: list[str] = []

    computed_sha256: str | None = None
    if csv_p.exists() and csv_p.is_file():
        computed_sha256 = compute_file_sha256(csv_p)

    # 1. Read & parse manifest safely (collecting policy/schema rejections cleanly)
    manifest: RealFloodDatasetManifest | None = None
    raw_manifest_data: dict[str, Any] = {}
    if not manifest_p.exists() or not manifest_p.is_file():
        errors.append(ValidationErrorDetail(code="MANIFEST_NOT_FOUND", message=f"Manifest file not found: {manifest_p}"))
    else:
        try:
            raw_manifest_data = json.loads(manifest_p.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(
                ValidationErrorDetail(code="INVALID_MANIFEST_JSON", message=f"Malformed manifest JSON: {exc}")
            )
        else:
            manifest, parse_errors = _parse_manifest_dict(raw_manifest_data)
            errors.extend(parse_errors)

    if manifest is None:
        return RealFloodValidationReport(
            is_valid=False,
            training_eligible=False,
            verification_status=(
                "REJECTED_SYNTHETIC"
                if any(e.code == "SYNTHETIC_DATASET_REJECTED" for e in errors)
                else "INVALID_MANIFEST"
            ),
            dataset_id=str(raw_manifest_data.get("dataset_id")) if isinstance(raw_manifest_data, dict) and raw_manifest_data.get("dataset_id") else None,
            csv_path=str(csv_p),
            manifest_path=str(manifest_p),
            computed_sha256=computed_sha256,
            expected_sha256=str(raw_manifest_data.get("checksum_sha256")) if isinstance(raw_manifest_data, dict) and raw_manifest_data.get("checksum_sha256") else None,
            checksum_verified=False,
            errors=errors,
            warnings=warnings,
            provenance_summary={"is_synthetic": raw_manifest_data.get("is_synthetic")} if isinstance(raw_manifest_data, dict) else {},
        )

    # 2. Enforce placeholder and test_only manifest policies
    placeholders = manifest.find_placeholder_fields()
    if require_non_placeholder and placeholders:
        errors.append(
            ValidationErrorDetail(
                code="PLACEHOLDER_MANIFEST_REJECTED",
                column=", ".join(placeholders),
                message=f"Manifest contains unreplaced placeholder values in: {', '.join(placeholders)}.",
            )
        )

    if manifest.test_only:
        if not allow_test_only:
            errors.append(
                ValidationErrorDetail(
                    code="TEST_ONLY_DATASET_REJECTED",
                    column="test_only",
                    message=(
                        "Manifest has test_only=true and is rejected for real-world dataset ingestion/training."
                    ),
                )
            )
        else:
            warnings.append("Dataset is marked test_only=true; verified strictly as test data (training_eligible=False).")

    # 3. Verify SHA-256 checksum
    checksum_verified = False
    if computed_sha256 is None:
        errors.append(ValidationErrorDetail(code="CSV_NOT_FOUND", message=f"CSV file not found: {csv_p}"))
    elif computed_sha256.lower() != manifest.checksum_sha256.lower():
        errors.append(
            ValidationErrorDetail(
                code="CHECKSUM_MISMATCH",
                message=(
                    f"SHA-256 mismatch for {csv_p.name}: expected {manifest.checksum_sha256}, "
                    f"computed {computed_sha256}."
                ),
            )
        )
    else:
        checksum_verified = True

    # 4. Read CSV strictly read-only
    headers, rows, csv_errors = read_csv_readonly(csv_p)
    errors.extend(csv_errors)

    # 5. Check required mapped columns and units
    missing_columns, col_errors = check_required_columns(headers, manifest)
    errors.extend(col_errors)

    unit_errors, unit_warnings = validate_units(manifest)
    errors.extend(unit_errors)
    warnings.extend(unit_warnings)

    # 6. Compute missingness and duplicates for available headers
    headers_set = set(headers)
    missingness = calculate_missingness(rows, headers) if headers else {}
    for col, stat in missingness.items():
        if stat.missing_count > 0:
            warnings.append(
                f"Column {col!r} has {stat.missing_count}/{stat.total_rows} missing values "
                f"({stat.missing_pct}%); missing entries are preserved without imputation."
            )

    for canonical_name, raw_col in manifest.column_mapping.feature_columns.items():
        feat_def = manifest.feature_definitions.get(canonical_name)
        if feat_def and feat_def.required and raw_col in missingness and rows:
            if missingness[raw_col].missing_count == len(rows):
                errors.append(
                    ValidationErrorDetail(
                        code="ALL_VALUES_MISSING",
                        column=raw_col,
                        message=f"Required feature column {raw_col!r} contains 100% missing values.",
                    )
                )

    duplicate_count, duplicate_sample, dup_errors = (
        detect_duplicates(rows, headers, manifest) if rows and headers else (0, [], [])
    )
    errors.extend(dup_errors)

    # 7. Row-level target, numeric/bounds, dates, coordinates, and provenance checks
    start_dt = normalize_utc_naive(
        parse_iso_date_string(manifest.temporal_range.start_date, "temporal_range.start_date")
    )
    end_dt = normalize_utc_naive(
        parse_iso_date_string(manifest.temporal_range.end_date, "temporal_range.end_date")
    )
    # Include full end_date day when temporal_range.end_date is date-only
    if len(manifest.temporal_range.end_date.strip()) == 10:
        end_dt = end_dt.replace(hour=23, minute=59, second=59, microsecond=999999)

    target_col = manifest.column_mapping.target_column
    for idx, row in enumerate(rows, start=1):
        if target_col in headers_set:
            t_err = _validate_target_cell(row.get(target_col, ""), idx, target_col, manifest)
            if t_err is not None:
                errors.append(t_err)

        for canonical_name, raw_col in manifest.column_mapping.feature_columns.items():
            if raw_col in headers_set:
                f_err = _validate_numeric_feature_cell(row.get(raw_col, ""), idx, canonical_name, raw_col, manifest)
                if f_err is not None:
                    errors.append(f_err)

        errors.extend(_validate_row_dates_and_coords(row, idx, headers_set, manifest, (start_dt, end_dt)))
        errors.extend(_validate_row_provenance(row, idx, headers_set, manifest))

    is_valid = len(errors) == 0
    if not is_valid:
        status = "INVALID"
    elif manifest.test_only:
        status = "VALID_TEST_FIXTURE_ONLY"
    else:
        status = "VALID_SCHEMA_AND_CHECKSUM_ONLY"

    preliminary_report = RealFloodValidationReport(
        is_valid=is_valid,
        training_eligible=False,
        verification_status=status,
        dataset_id=manifest.dataset_id,
        csv_path=str(csv_p),
        manifest_path=str(manifest_p),
        computed_sha256=computed_sha256,
        expected_sha256=manifest.checksum_sha256,
        checksum_verified=checksum_verified,
        row_count=len(rows),
        column_count=len(headers),
        columns_found=headers,
        missing_columns=missing_columns,
        duplicate_count=duplicate_count,
        duplicate_keys_sample=duplicate_sample,
        missingness=missingness,
        errors=errors,
        warnings=warnings,
        provenance_summary={
            "source_name": manifest.source_name,
            "source_url": manifest.source_url,
            "archival_identifier": manifest.archival_identifier,
            "license": manifest.license,
            "retrieval_date": manifest.retrieval_date,
            "spatial_scope": manifest.spatial_scope,
            "temporal_range": manifest.temporal_range.model_dump(),
            "is_synthetic": manifest.is_synthetic,
            "test_only": manifest.test_only,
        },
        disclaimer=REAL_WORLD_DISCLAIMER,
    )

    eligible, eligibility_reasons = check_training_eligibility(manifest, preliminary_report)
    if not eligible and is_valid:
        for reason in eligibility_reasons:
            if reason not in preliminary_report.warnings:
                preliminary_report.warnings.append(reason)
    preliminary_report.training_eligible = eligible

    return preliminary_report
