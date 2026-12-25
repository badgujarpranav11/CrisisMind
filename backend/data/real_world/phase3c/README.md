# CrisisMind 3.1 — Phase 3C: Nanded Geospatial Integration Outputs

This directory contains reproducible geospatial integration outputs for the **Nanded Core** (`18.50–19.65°N, 77.00–78.00°E`), derived strictly from Phase 3B source datasets without altering any raw files.

## Contents
- `phase3c_coverage_audit.json` — Geographic bounds & coverage audit across DEM, WorldCover, WorldPop, and Natural Earth rivers.
- `nanded_elevation_summary.json` — Copernicus DEM GLO-30 (`EGM2008`) elevation statistics (`14,904,000` valid pixels).
- `nanded_slope_summary.json` — Horn 3×3 slope & aspect statistics (`4138 × 3598`).
- `nanded_landcover_summary.csv` — ESA WorldCover 2021 (`10 m`) class-wise area & share within Nanded Core.
- `nanded_population_summary.json` — WorldPop 2020 (`~1 km`) estimated gridded population summary (not official Census counts).
- `nanded_river_proximity_analysis.csv` — UTM Zone 43N (`EPSG:32643`) distance from verified CWC gauges to generalized `1:10M` Natural Earth Godavari centerline.
- `phase3c_processing_manifest.json` — Checksums, CRS, and Sentinel-1 catalog summary.
- `processed/` & `derived/` — Compressed `.npz` elevation, slope, and aspect arrays.
