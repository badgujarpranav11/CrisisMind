# CrisisMind 3.1 — Phase 3B: Nanded Geospatial Datasets

This directory contains acquired open-access geospatial datasets, metadata audits, and SHA-256 manifests for Nanded District (`feature/crisismind-3.1`), kept 100% separate from CrisisMind 3.0 and Phase 2A–3A artifacts.

## Directory Structure
- `raw/` — Original untouched source rasters and vectors (`dem/`, `lulc/`, `population/`, `rivers/`).
- `processed/` — Reproducibly clipped/filtered vector extracts (`nanded_rivers_natural_earth.geojson`).
- `metadata/` — Catalog query outputs (`sentinel1_nanded_flood_scenes.json`).
- `manifests/` & `audits/` — Reserved for downstream Phase 3C processing manifests/audits.
- Root files: `phase3b_dataset_register.csv`, `phase3b_acquisition_manifest.json`, `phase3b_geospatial_quality_audit.json`, `phase3b_acquisition_summary.md`.
