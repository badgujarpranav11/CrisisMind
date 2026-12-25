"""CrisisMind 3.1 - Real-World Flood Dataset Schema, Manifest & Validation Contracts.

Defines Pydantic models and physical validation boundaries for the decoupled
real-world flood-data workflow under `/api/v3/ml/real-world/*` (Phase 1).

Design invariants:
- Real-world datasets MUST declare explicit provenance metadata and checksums.
- Datasets with `is_synthetic=True` are strictly rejected from the real-world track.
- Datasets with `test_only=True` are strictly ineligible for model training.
- Missing values and unavailable features are reported transparently; values are
  never fabricated or silently invented.
- Completely independent of CrisisMind 3.0's synthetic benchmark contracts.
"""

from __future__ import annotations

from datetime import datetime, timezone
import re
from typing import Any

from pydantic import BaseModel, Field, field_validator, model_validator

REAL_WORLD_DISCLAIMER = (
    "ACADEMIC DECISION-SUPPORT PROTOTYPE: Dataset validation confirms file integrity, "
    "schema conformance, and physical bounds only. Passing validation does NOT independently "
    "certify real-world hydrological accuracy, operational flood warning fitness, or "
    "official emergency dispatch readiness."
)

SHA256_PATTERN = re.compile(r"^[0-9a-fA-F]{64}$")
DATASET_ID_PATTERN = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._-]{1,99}$")
ISO_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})?)?$")

PLACEHOLDER_MARKERS = (
    "placeholder",
    "replace_with",
    "example.invalid",
    "example.com",
    "example.org",
    "example.net",
    "localhost",
    "127.0.0.1",
    "tbd",
    "todo",
    "changeme",
    "example_only",
)

AMBIGUOUS_UNITS = frozenset(
    {"unknown", "unk", "na", "n/a", "none", "null", "custom", "misc", "other", "unit", "units", "tbd", "-"}
)

# Canonical physical bounds for common real-world hydrometeorological attributes
CANONICAL_FEATURE_BOUNDS: dict[str, tuple[float, float]] = {
    "rainfall_mm": (0.0, 2000.0),
    "precipitation_mm": (0.0, 2000.0),
    "precip_mm": (0.0, 2000.0),
    "humidity_pct": (0.0, 100.0),
    "relative_humidity_pct": (0.0, 100.0),
    "temperature_c": (-60.0, 60.0),
    "river_level_m": (-10.0, 100.0),
    "river_discharge_m3s": (0.0, 500000.0),
    "elevation_m": (-450.0, 9000.0),
    "slope_deg": (0.0, 90.0),
    "soil_saturation_pct": (0.0, 100.0),
    "distance_to_water_m": (0.0, 200000.0),
}

# Explicit supported unit sets per canonical measurement family (no implicit conversion)
SUPPORTED_UNITS_BY_FAMILY: dict[str, set[str]] = {
    "rainfall": {"mm", "mm/24h", "mm/h", "mm/day"},
    "humidity": {"%", "pct", "percent"},
    "temperature": {"c", "°c", "degc", "celsius"},
    "distance_or_level": {"m", "meters"},
    "discharge": {"m3/s", "m^3/s", "cumecs"},
    "slope": {"deg", "degrees"},
    "percentage": {"%", "pct", "percent"},
    "binary_or_count": {"boolean", "binary", "count", "0/1", "1/0", "ratio", "index"},
}


def normalize_utc_naive(dt: datetime) -> datetime:
    """Convert timezone-aware datetimes to UTC before stripping tzinfo; keep naive datetimes as-is."""
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def parse_iso_date_string(value: str, field_name: str = "date") -> datetime:
    """Validate and parse an ISO-8601 date or datetime string."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty ISO date string (YYYY-MM-DD).")
    clean = value.strip()
    if not ISO_DATE_PATTERN.match(clean):
        raise ValueError(
            f"{field_name} must follow ISO-8601 format (YYYY-MM-DD or YYYY-MM-DDTHH:MM:SS), got: {value!r}."
        )
    normalized = clean.replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise ValueError(f"Invalid {field_name} calendar value {value!r}: {exc}") from exc


def contains_placeholder_marker(value: Any) -> bool:
    """Return True if a string value clearly contains placeholder/template text."""
    if not isinstance(value, str):
        return False
    lowered = value.strip().lower()
    if not lowered:
        return False
    if any(marker in lowered for marker in PLACEHOLDER_MARKERS):
        return True
    if lowered == "0" * 64:
        return True
    return False


def infer_feature_family(feature_name: str) -> str | None:
    """Map canonical feature name keywords to a measurement family for bounds/unit checks."""
    low = feature_name.lower()
    if "rain" in low or "precip" in low:
        return "rainfall"
    if "humid" in low:
        return "humidity"
    if "temp" in low:
        return "temperature"
    if "discharge" in low:
        return "discharge"
    if "slope" in low:
        return "slope"
    if "elevation" in low or "level" in low or "distance" in low or "depth" in low:
        return "distance_or_level"
    if "saturation" in low or "capacity" in low or low.endswith("_pct"):
        return "percentage"
    return None


class TemporalRange(BaseModel):
    """Inclusive observation start and end dates for a dataset."""

    start_date: str = Field(..., description="ISO date of earliest record (YYYY-MM-DD)")
    end_date: str = Field(..., description="ISO date of latest record (YYYY-MM-DD)")

    @model_validator(mode="after")
    def validate_order(self) -> TemporalRange:
        start_dt = normalize_utc_naive(parse_iso_date_string(self.start_date, "temporal_range.start_date"))
        end_dt = normalize_utc_naive(parse_iso_date_string(self.end_date, "temporal_range.end_date"))
        if start_dt > end_dt:
            raise ValueError(
                f"temporal_range.start_date ({self.start_date}) cannot be after end_date ({self.end_date})."
            )
        return self


class FeatureDefinition(BaseModel):
    """Metadata and explicit bounds/unit rules for one mapped real-world feature."""

    description: str = Field(..., min_length=3, max_length=500)
    unit: str = Field(..., min_length=1, max_length=64)
    unit_family: str | None = Field(
        default=None,
        description="Explicit measurement family from SUPPORTED_UNITS_BY_FAMILY when feature name is custom",
    )
    required: bool = Field(default=True)
    physical_bounds: tuple[float, float] | None = Field(default=None)

    @field_validator("unit", "description")
    @classmethod
    def require_non_blank(cls, value: str) -> str:
        clean = value.strip()
        if not clean:
            raise ValueError("Field cannot be empty or whitespace.")
        return clean

    @field_validator("unit")
    @classmethod
    def reject_ambiguous_unit(cls, value: str) -> str:
        clean = value.strip()
        if clean.lower() in AMBIGUOUS_UNITS:
            raise ValueError(
                f"Unit {value!r} is ambiguous and not permitted. Specify a concrete scientific unit."
            )
        return clean

    @field_validator("unit_family")
    @classmethod
    def validate_unit_family(cls, value: str | None) -> str | None:
        if value is None:
            return None
        clean = value.strip().lower()
        if not clean:
            raise ValueError("unit_family cannot be whitespace-only when provided.")
        if clean not in SUPPORTED_UNITS_BY_FAMILY:
            raise ValueError(
                f"Unsupported unit_family {value!r}; expected one of {sorted(SUPPORTED_UNITS_BY_FAMILY)}."
            )
        return clean

    @field_validator("physical_bounds")
    @classmethod
    def validate_bounds(cls, bounds: tuple[float, float] | None) -> tuple[float, float] | None:
        if bounds is not None and bounds[0] > bounds[1]:
            raise ValueError(f"physical_bounds lower bound ({bounds[0]}) exceeds upper bound ({bounds[1]}).")
        return bounds


class ColumnMapping(BaseModel):
    """Explicit mapping from raw CSV headers to canonical real-world fields."""

    target_column: str = Field(..., min_length=1)
    feature_columns: dict[str, str] = Field(..., min_length=1)
    identifier_columns: list[str] = Field(default_factory=list)
    date_column: str | None = Field(default=None)
    latitude_column: str | None = Field(default=None)
    longitude_column: str | None = Field(default=None)
    provenance_column: str | None = Field(default=None)
    is_synthetic_column: str | None = Field(default=None)

    @staticmethod
    def _clean_optional_col(value: str | None, field_name: str) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError(f"column_mapping.{field_name} cannot be empty or whitespace-only when supplied.")
        return stripped

    @model_validator(mode="after")
    def validate_mapping_values(self) -> ColumnMapping:
        self.target_column = self.target_column.strip()
        if not self.target_column:
            raise ValueError("column_mapping.target_column cannot be empty.")

        cleaned_features: dict[str, str] = {}
        seen_raw_cols: dict[str, str] = {}
        for canonical_name, raw_col in self.feature_columns.items():
            c_key = canonical_name.strip()
            r_val = raw_col.strip()
            if not c_key or not r_val:
                raise ValueError("column_mapping.feature_columns keys and values must be non-empty.")
            if r_val == self.target_column:
                raise ValueError(
                    f"column_mapping.target_column ({self.target_column!r}) cannot overlap with feature_columns."
                )
            if r_val in seen_raw_cols:
                raise ValueError(
                    f"Raw CSV column {r_val!r} is mapped to multiple canonical features: "
                    f"{seen_raw_cols[r_val]!r} and {c_key!r}."
                )
            seen_raw_cols[r_val] = c_key
            cleaned_features[c_key] = r_val
        self.feature_columns = cleaned_features

        cleaned_ids: list[str] = []
        seen_ids: set[str] = set()
        for raw_id in self.identifier_columns:
            clean_id = raw_id.strip()
            if not clean_id:
                raise ValueError("column_mapping.identifier_columns cannot contain empty or whitespace-only names.")
            if clean_id == self.target_column:
                raise ValueError(
                    f"column_mapping.target_column ({self.target_column!r}) cannot be used in identifier_columns."
                )
            if clean_id in seen_ids:
                raise ValueError(f"Duplicate identifier column {clean_id!r} in column_mapping.identifier_columns.")
            seen_ids.add(clean_id)
            cleaned_ids.append(clean_id)
        self.identifier_columns = cleaned_ids

        self.date_column = self._clean_optional_col(self.date_column, "date_column")
        self.latitude_column = self._clean_optional_col(self.latitude_column, "latitude_column")
        self.longitude_column = self._clean_optional_col(self.longitude_column, "longitude_column")
        self.provenance_column = self._clean_optional_col(self.provenance_column, "provenance_column")
        self.is_synthetic_column = self._clean_optional_col(self.is_synthetic_column, "is_synthetic_column")

        if bool(self.latitude_column) != bool(self.longitude_column):
            raise ValueError(
                "column_mapping.latitude_column and longitude_column must both be provided together or both omitted."
            )
        if self.latitude_column and self.latitude_column == self.longitude_column:
            raise ValueError("column_mapping.latitude_column and longitude_column must refer to distinct columns.")
        return self


class TargetDefinition(BaseModel):
    """Explicit specification of real-world flood target labels and allowed values."""

    raw_label_type: str = Field(..., min_length=3, max_length=120)
    allowed_values: list[str | int] = Field(..., min_length=2)
    definition_notes: str = Field(..., min_length=5, max_length=1000)


class RealFloodDatasetManifest(BaseModel):
    """Validated provenance and schema manifest for a real-world flood dataset."""

    dataset_id: str = Field(..., description="Unique alphanumeric dataset identifier")
    source_name: str = Field(..., min_length=3, max_length=200)
    source_url: str | None = Field(default=None)
    archival_identifier: str | None = Field(default=None)
    license: str = Field(..., min_length=2, max_length=160)
    retrieval_date: str = Field(..., description="ISO date when dataset was obtained")
    spatial_scope: str = Field(..., min_length=3, max_length=300)
    temporal_range: TemporalRange
    target_definition: TargetDefinition
    column_mapping: ColumnMapping
    feature_definitions: dict[str, FeatureDefinition] = Field(..., min_length=1)
    units: dict[str, str] = Field(..., min_length=1)
    is_synthetic: bool = Field(...)
    checksum_sha256: str = Field(...)
    test_only: bool = Field(
        ...,
        description="Mandatory flag: true marks test-only fixtures (ineligible for training), false marks real candidate datasets",
    )

    @field_validator("dataset_id")
    @classmethod
    def validate_dataset_id(cls, value: str) -> str:
        clean = value.strip()
        if not DATASET_ID_PATTERN.match(clean):
            raise ValueError(
                "dataset_id must match ^[a-zA-Z0-9][a-zA-Z0-9._-]{1,99}$ (no spaces or slashes)."
            )
        return clean

    @field_validator("source_name", "license", "spatial_scope")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        clean = value.strip()
        if not clean:
            raise ValueError("Mandatory provenance string cannot be blank.")
        return clean

    @field_validator("retrieval_date")
    @classmethod
    def validate_retrieval_date(cls, value: str) -> str:
        parse_iso_date_string(value, "retrieval_date")
        return value.strip()

    @field_validator("checksum_sha256")
    @classmethod
    def validate_checksum_format(cls, value: str) -> str:
        clean = value.strip().lower()
        if not SHA256_PATTERN.match(clean):
            raise ValueError("checksum_sha256 must be a valid 64-character hexadecimal SHA-256 digest.")
        return clean

    @field_validator("is_synthetic")
    @classmethod
    def reject_synthetic_flag(cls, value: bool) -> bool:
        if value:
            raise ValueError(
                "is_synthetic=True is prohibited in the real-world flood-data workflow. "
                "Keep synthetic benchmarks in CrisisMind 3.0 (/api/v3/ml)."
            )
        return value

    @model_validator(mode="after")
    def validate_cross_fields(self) -> RealFloodDatasetManifest:
        url = (self.source_url or "").strip()
        archival = (self.archival_identifier or "").strip()
        if not url and not archival:
            raise ValueError("Either source_url or archival_identifier must be provided.")
        if url and not (url.startswith("https://") or url.startswith("http://")):
            raise ValueError("source_url must start with 'http://' or 'https://' when supplied.")
        self.source_url = url or None
        self.archival_identifier = archival or None

        mapped_features = set(self.column_mapping.feature_columns.keys())
        defined_features = set(self.feature_definitions.keys())
        unit_keys = set(self.units.keys())

        missing_defs = sorted(mapped_features - defined_features)
        if missing_defs:
            raise ValueError(f"feature_definitions missing entries for mapped features: {missing_defs}")

        missing_units = sorted(mapped_features - unit_keys)
        if missing_units:
            raise ValueError(f"units mapping missing entries for mapped features: {missing_units}")

        for feat in mapped_features:
            if self.units[feat].strip().lower() != self.feature_definitions[feat].unit.strip().lower():
                raise ValueError(
                    f"Unit mismatch for feature '{feat}': units has {self.units[feat]!r} "
                    f"while feature_definitions specifies {self.feature_definitions[feat].unit!r}."
                )

        return self

    def find_placeholder_fields(self) -> list[str]:
        """Identify any fields containing template/placeholder values."""
        flagged: list[str] = []
        candidates = {
            "dataset_id": self.dataset_id,
            "source_name": self.source_name,
            "source_url": self.source_url,
            "archival_identifier": self.archival_identifier,
            "license": self.license,
            "spatial_scope": self.spatial_scope,
            "target_definition.raw_label_type": self.target_definition.raw_label_type,
            "target_definition.definition_notes": self.target_definition.definition_notes,
            "checksum_sha256": self.checksum_sha256,
        }
        for path, val in candidates.items():
            if contains_placeholder_marker(val):
                flagged.append(path)
        for feat, unit_val in self.units.items():
            if contains_placeholder_marker(unit_val):
                flagged.append(f"units.{feat}")
        for feat, feat_def in self.feature_definitions.items():
            if contains_placeholder_marker(feat_def.description):
                flagged.append(f"feature_definitions.{feat}.description")
            if contains_placeholder_marker(feat_def.unit):
                flagged.append(f"feature_definitions.{feat}.unit")
        return flagged


class MissingnessStat(BaseModel):
    """Per-column missing value summary."""

    total_rows: int
    missing_count: int
    missing_pct: float


class ValidationErrorDetail(BaseModel):
    """Structured diagnostic for a schema, bound, checksum, or integrity failure."""

    code: str
    message: str
    column: str | None = None
    row_index: int | None = None


class RealFloodValidationReport(BaseModel):
    """Auditable validation output for a real-world CSV + manifest pair."""

    is_valid: bool
    training_eligible: bool
    verification_status: str
    dataset_id: str | None = None
    csv_path: str
    manifest_path: str
    computed_sha256: str | None = None
    expected_sha256: str | None = None
    checksum_verified: bool = False
    row_count: int = 0
    column_count: int = 0
    columns_found: list[str] = Field(default_factory=list)
    missing_columns: list[str] = Field(default_factory=list)
    duplicate_count: int = 0
    duplicate_keys_sample: list[str] = Field(default_factory=list)
    missingness: dict[str, MissingnessStat] = Field(default_factory=dict)
    errors: list[ValidationErrorDetail] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    provenance_summary: dict[str, Any] = Field(default_factory=dict)
    disclaimer: str = REAL_WORLD_DISCLAIMER
