# CrisisMind 3.1 — Real-World Flood Data Directory

This directory houses provenance manifests and staging folders for the **CrisisMind 3.1 real-world flood-data workflow** (`backend/services/real_flood_schema.py` and `backend/services/real_flood_ingestion_service.py`).

> **Strict Separation Policy:** CrisisMind 3.0's synthetic benchmark (`backend/data/synthetic_flood_benchmark.csv`, `/api/v3/ml/*`) remains completely separate. Synthetic datasets and synthetic benchmark metrics must **never** be placed in this directory or presented as real-world flood validation.

---

## Directory Layout

- `manifests/` — JSON provenance and schema manifests (`*.json`), including `manifest.example.json` (template only).
- `raw/` — Read-only external public flood datasets obtained directly from authoritative repositories (not tracked in Git when large or external).
- `processed/` — Future validated/aligned outputs (Phase 2+, empty in Phase 1).

---

## Mandatory Manifest Fields

Every real-world dataset MUST be accompanied by a manifest conforming to `RealFloodDatasetManifest`:

| Field | Requirement |
| :--- | :--- |
| `dataset_id` | Unique alphanumeric slug (`^[a-zA-Z0-9][a-zA-Z0-9._-]{1,99}$`) |
| `source_name` | Official source organization or archive name |
| `source_url` / `archival_identifier` | At least one verifiable HTTP(S) URL or persistent archive identifier (e.g., DOI) |
| `license` | Dataset license terms |
| `retrieval_date` | ISO-8601 date (`YYYY-MM-DD`) when obtained |
| `spatial_scope` | Geographic region, basin, or station coverage |
| `temporal_range` | Inclusive `start_date` and `end_date` (ISO-8601) |
| `target_definition` | Label type, exact `allowed_values`, and definition notes |
| `column_mapping` | Explicit mapping of raw CSV headers to canonical fields (`target_column`, `feature_columns`, optional `identifier_columns`, `date_column`, `latitude_column`, `longitude_column`, `provenance_column`, `is_synthetic_column`; whitespace-only names and target/feature overlaps are rejected) |
| `feature_definitions` | Per-feature description, expected unit, optional explicit `unit_family` (mandatory for custom feature names), `required` flag, and optional `physical_bounds` |
| `units` | Explicit unit string per canonical feature (must match `feature_definitions`) |
| `is_synthetic` | MUST be `false` (`true` or synthetic string markers are strictly rejected) |
| `checksum_sha256` | Exact 64-character SHA-256 hex digest of the raw CSV file |
| `test_only` | **Mandatory** boolean flag (no default); `true` blocks the dataset from real-world model training |

---

## Scientific Integrity & Academic Limitations

1. **Read-Only Validation:** Ingestion reads raw CSV files strictly read-only and never repairs, alters, or overwrites source files.
2. **Fail-Closed Training Gate:** `check_training_eligibility()` requires a completed validation report (`report=None` is rejected), verified SHA-256 checksum, zero validation errors, `is_synthetic=false`, `test_only=false`, zero placeholders, and at least one valid row.
3. **No Fabricated Values:** Missing feature values (`""`, `NA`, `null`, `nan`) are measured and reported (`missing_count`, `missing_pct`) without filling or guessing missing entries. Missing flood targets (`MISSING_TARGET_VALUE`) and missing configured metadata (`MISSING_DATE_VALUE`, `MISSING_PROVENANCE_VALUE`, `MISSING_SYNTHETIC_FLAG`) fail validation rather than assuming trust.
4. **Strict Unit Governance & No Silent Conversions:** Custom feature names without a recognized measurement family must declare a valid `unit_family`; ambiguous, unknown, or mismatched measurement units raise explicit validation errors instead of heuristic rescaling.
5. **UTC-Normalized Temporal Checks:** Timezone-aware ISO timestamps are converted to UTC before `temporal_range` comparison rather than discarding offsets.
6. **No Inferred Flood Labels or Self-Certification:** Rainfall or meteorological records are not treated as confirmed flood events unless grounded in an explicit documented target column. Passing validation confirms file checksum integrity, manifest schema conformance, duplicate/date/coordinate checks, and physical bounds—it does **not** certify real-world hydrological reliability or emergency dispatch readiness.
