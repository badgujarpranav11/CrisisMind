# CrisisMind 3.1 — Phase 3C.1: Independent Geospatial Coverage & Quality Audit

This directory contains independent verification of Phase 3B/3C raster bounds, CRS, NoData, WorldCover tile extent, DEM seam continuity, WorldPop rectangular-box aggregation, and `1:10M` river proximity limitations.

## Deliverables
- `phase3c1_raster_coverage_audit.json` — Exact GeoTIFF IFD metadata, bounds, `EPSG:4326`, and Nanded Core overlap percentages.
- `phase3c1_layer_validity_register.csv` — Layer-by-layer validity classification.
- `phase3c1_corrected_landcover_summary.csv` — Re-verified ESA WorldCover statistics (`VALID_FOR_NANDED_CORE_RECTANGULAR_BBOX`).
- `phase3c1_corrected_spatial_summary.json` — Consolidated spatial summary with explicit caveats.
- `phase3c1_quality_report.md` — Concise audit summary.
