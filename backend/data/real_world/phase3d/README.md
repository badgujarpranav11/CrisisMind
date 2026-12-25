# CrisisMind 3.1 — Phase 3D: Historical Satellite Flood Evidence & SAR Audit

This directory contains Sentinel-1 SAR catalog metadata, CDSE authentication verification, preprocessing readiness audit, and historical validation registers for Nanded (`feature/crisismind-3.1`).

## Status
- **Acquisition Status:** `BLOCKED_CDSE_OAUTH2_CREDENTIALS_REQUIRED` (`HTTP 401` on unauthenticated product download).
- **Preprocessing & Water Classification:** Not performed (no `.SAFE` rasters downloaded; zero synthetic imagery or classifications created).

## Contents
- `phase3d_sar_scene_register.csv` — `15` cataloged Sentinel-1A `IW_GRDH_1SDV` products (`DESCENDING`, `VV&VH`) across `NANDED_2024_09` and `NANDED_2025_09` windows.
- `phase3d_acquisition_manifest.json` — CDSE OAuth2 blocker diagnostics, disk space check, and reproducible acquisition steps.
- `phase3d_preprocessing_audit.json` — Local SAR software check and SNAP/pyroSAR workflow specification.
- `phase3d_water_evidence_summary.json` — Honest `NOT_PERFORMED` status + Phase 3C permanent water reference (`165.46 km²`).
- `phase3d_validation_register.csv` — Separation of SAR status vs confirmed historical CWC/relief impact.
- `metadata/cdse_sentinel1_nanded_catalog_expanded.json` — Raw CDSE OData catalog JSON.
