# Phase 3B Geospatial Acquisition Summary

- **Acquisition Date (UTC):** `2026-12-12T14:14:20Z`
- **Study Bounding Box:** `18.45–19.85°N, 76.90–78.25°E` (Nanded District, Maharashtra)
- **Acquired & Validated Rasters (`EPSG:4326`, zero silent reprojection/resampling):**
  - `DEM_COPERNICUS_N19E077` (`3600×3600`, `~30 m`, `EGM2008`, `40.77 MB`)
  - `DEM_COPERNICUS_N18E077` (`3600×3600`, `~30 m`, `EGM2008`, `39.72 MB`)
  - `LULC_ESA_WORLDCOVER_N18E075` (`36000×36000`, `10 m`, `CC BY 4.0`, `NoData=0`, `98.53 MB`)
  - `POP_WORLDPOP_IND_2020_1KM` (`3508×3451`, `~1 km`, `CC BY 4.0`, `NoData=-99999`, `19.09 MB`)
- **Acquired Vectors:** `RIVERS_NATURAL_EARTH_10M_NANDED` (`nanded_rivers_natural_earth.geojson`, `1` Godavari mainstem feature at `1:10M` scale, `CC0`).
- **Metadata Only / Unavailable:**
  - `SAR_SENTINEL1_METADATA`: `6` Sentinel-1 IW GRDH scenes cataloged via CDSE OData (`2` for `2024-09`, `4` for `2025-09`); `.SAFE` download (~1.2–1.7 GB/scene) requires CDSE OAuth credentials.
  - `ADMIN_SOI_NWCMC_BOUNDARIES`: Official village/ward polygons unavailable without Survey of India / municipal digitization.
