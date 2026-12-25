# CrisisMind 3.1 — Phase 3F: Location Verification & Administrative Boundary Improvement

This directory contains Phase 3F coordinate validation, LGD/Census 2011 administrative ID resolution, and boundary availability registers for Nanded (`feature/crisismind-3.1`).

## Contents
- `phase3f_location_evidence_register.csv` — All `22` locations with standardized names, LGD/registry IDs, flood mechanisms, and verification notes.
- `phase3f_coordinate_validation.csv` — Explicit validation statuses (`VERIFIED_OFFICIAL`, `AMBIGUOUS_NAME`, `COORDINATE_NOT_FOUND`, `BOUNDARY_REVIEW_REQUIRED`) with zero interpolated coordinates.
- `phase3f_boundary_availability_register.csv` — District, taluka, village, and NWCMC ward boundary availability & digitization constraints.
- `phase3f_geographic_coverage_summary.json` — Summary counts and `MORE_OFFICIAL_GEOGRAPHIC_DATA_REQUIRED` verdict.
- `phase3f_processing_manifest.json` — SHA-256 checksums for Phase 3F outputs.
