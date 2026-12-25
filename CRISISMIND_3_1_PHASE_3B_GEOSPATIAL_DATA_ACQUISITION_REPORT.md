# CRISISMIND 3.1 — PHASE 3B: REAL-WORLD GEOSPATIAL DATA ACQUISITION REPORT

**Acquisition Date:** `2026-12-12T14:14:20Z`
**Branch:** `feature/crisismind-3.1`
**Study Region:** Nanded District, Maharashtra (`18.45–19.85°N, 76.90–78.25°E`)
**Service:** [`backend/services/phase3b_geospatial_acquisition_v31.py`](backend/services/phase3b_geospatial_acquisition_v31.py)
**Runner:** [`backend/scripts/run_phase3b_geospatial_acquisition_v31.py`](backend/scripts/run_phase3b_geospatial_acquisition_v31.py)
**Deliverables:** [`backend/data/real_world/phase3b/`](backend/data/real_world/phase3b/)

---

## Final Verdict: **`READY_WITH_LIMITATIONS`**

1. **Genuinely Acquired & Validated:**
   - **DEM:** `Copernicus DEM GLO-30` (`N19E077` & `N18E077`, `30 m`, `EPSG:4326`, `EGM2008`)
   - **LULC:** `ESA WorldCover 2021 v200` (`N18E075`, `10 m`, `EPSG:4326`, `CC BY 4.0`)
   - **Population:** `WorldPop 2020 India 1km` (`EPSG:4326`, `CC BY 4.0`; estimated gridded population, distinct from official Census headcounts)
   - **Rivers:** `Natural Earth 10m` (`Godavari` mainstem centerline clipped to Nanded bbox, `CC0`)
   - **Sentinel-1 SAR Metadata:** `6` exact `IW_GRDH_1S` scenes cataloged via CDSE OData (`2` for `NANDED_2024_09`, `4` for `NANDED_2025_09`).
2. **Unavailable / Blocked:**
   - Official **village & NWCMC ward polygons** (`Survey of India` IP-restricted; `NWCMC` PDF-only; community `Data{Meet}` not treated as authoritative).
   - Fine-scale **tributary/drainage vectors** (`overpass-api.de` returned an IP ban; `indiawris.gov.in` failed standard SSL verification).
   - Full **Sentinel-1 `.SAFE` imagery** (`1.2–1.7 GB/scene` requires CDSE OAuth credentials; no flood classification performed in Phase 3B).

---

## 1. Acquired & Audited Dataset Inventory

| Dataset ID | Category | License | CRS & Resolution | Size (Bytes) | SHA-256 Digest | Status |
| :--- | :--- | :--- | :--- | :---: | :--- | :--- |
| `DEM_COPERNICUS_N19E077` | DEM | Copernicus Open | `EPSG:4326`, `~30 m`, `EGM2008` | `40,771,485` | `e8d75eaf5bc0148a145a2c2df604c56dfdcb54e4b5aebd3b265740d37b2e2160` | `ACQUIRED_AND_VALIDATED` |
| `DEM_COPERNICUS_N18E077` | DEM | Copernicus Open | `EPSG:4326`, `~30 m`, `EGM2008` | `39,715,598` | `51587b0a9af347ff0bfe95b51ccd4d145ffdf0f74fdf18ce0213028f8041d989` | `ACQUIRED_AND_VALIDATED` |
| `RIVERS_NATURAL_EARTH_10M_NANDED` | Rivers | `CC0` | `EPSG:4326`, `1:10M` | `55,236` | `a7c03db110548722c8420716ed9c27cf35d57ea0e2ba2768589eed4369f10dac` | `ACQUIRED_WITH_SCALE_LIMITATION` |
| `LULC_ESA_WORLDCOVER_N18E075` | LULC | `CC BY 4.0` | `EPSG:4326`, `10 m` | `98,525,091` | `edacd31016ab0b13fdf3d84de41c7dc1a9f42f8faadd5b8e21feef5eae2e4f75` | `ACQUIRED_AND_VALIDATED` |
| `SAR_SENTINEL1_METADATA` | SAR Catalog | Copernicus Open | `EPSG:4326`, `10 m IW GRD` | `2,011` | `b3f81c06d21c8528a99b7b5667da46cdec77e2c875056de9fd48605ea558a531` | `METADATA_ONLY_AUTH_REQUIRED_FOR_SAFE` |
| `POP_WORLDPOP_IND_2020_1KM` | Population | `CC BY 4.0` | `EPSG:4326`, `~1 km` | `19,086,801` | `9d92ea28c4eb7b9e30ab944f8594a5db032ace83c598312083498bd146379fcc` | `ACQUIRED_AND_VALIDATED` |
| `ADMIN_SOI_NWCMC_BOUNDARIES` | Admin Polygons | Restricted / PDF | — | `0` | — | `UNAVAILABLE_OFFICIAL_POLYGONS` |

---

## 2. Quality & Geographic Coverage Checks

From [`phase3b_geospatial_quality_audit.json`](backend/data/real_world/phase3b/phase3b_geospatial_quality_audit.json) (zero silent reprojection or resampling performed):
- **Copernicus DEM (`N19E077` & `N18E077`):** `3600 × 3600` 32-bit float GeoTIFFs covering `18.0–20.0°N, 77.0–78.0°E` (verified via TIFF IFD tags).
- **ESA WorldCover (`N18E075`):** `36000 × 36000` 8-bit GeoTIFF covering `18.0–21.0°N, 75.0–78.0°E`, `NoData = 0`.
- **WorldPop India (`2020`):** `3508 × 3451` 32-bit float GeoTIFF covering `6.75–35.51°N, 68.18–97.42°E`, `NoData = -99999`.
- **Natural Earth Rivers:** `1` valid `Godavari` mainstem geometry intersecting Nanded bbox (`0` invalid geometries).
- **Sentinel-1 SAR Catalog:** `2` scenes on `2024-08-30` (`NANDED_2024_09`) and `4` scenes on `2025-09-18` & `2025-09-30` (`NANDED_2025_09`).

---

## 3. Failed / Blocked Attempts & Recommended Next Phase

- **Blocked:** `overpass-api.de` returned an IP ban; `indiawris.gov.in` failed standard SSL verification; `Survey of India` / `NWCMC` official polygons remain unavailable without manual digitization.
- **Recommended Next Phase:** Install `rasterio`/`geopandas` in an isolated analysis environment, clip `Copernicus DEM`, `ESA WorldCover`, and `WorldPop` to Nanded's exact study extent, and acquire CDSE OAuth credentials if `Sentinel-1` SAR backscatter water-masking is pursued for `2024-09` and `2025-09`. No flood-risk maps or inundation predictions are claimed in Phase 3B.
