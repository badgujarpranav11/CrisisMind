# CrisisMind 3.1 — Phase 3E: Nanded Micro-Level Geographic Exposure Assessment

This directory contains reproducible local geographic exposure overlays for coordinate-verified Nanded locations, keeping CrisisMind 3.0 and Phase 2A–3D artifacts untouched.

## Contents
- `phase3e_boundary_source_register.csv` — Audit of official district, taluka, village, and NWCMC ward boundary availability (`UNAVAILABLE_OFFICIAL_POLYGONS`).
- `phase3e_location_validation.csv` — Coordinate validation across all `22` Phase 3A locations (`5` verified, `17` `UNKNOWN_NOT_INTERPOLATED`).
- `phase3e_location_exposure_summary.csv` — Local `~1 km` DEM/slope/WorldCover and `3×3 km` WorldPop overlays for the `5` verified gauges (`17` skipped cleanly).
- `phase3e_geospatial_coverage_audit.json` — Summary of coverage, SAR block status, and polygon unavailability.
- `phase3e_processing_manifest.json` — SHA-256 checksums for all Phase 3E outputs.
