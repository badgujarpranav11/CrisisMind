# CRISISMIND 3.1 — PHASE 3C.1: GEOSPATIAL COVERAGE CORRECTION & INDEPENDENT QUALITY AUDIT REPORT

**Audit Date:** 2026-12-12
**Branch:** `feature/crisismind-3.1`
**Service:** [`backend/services/phase3c1_quality_audit_v31.py`](backend/services/phase3c1_quality_audit_v31.py)
**Runner:** [`backend/scripts/run_phase3c1_quality_audit_v31.py`](backend/scripts/run_phase3c1_quality_audit_v31.py)
**Outputs:** [`backend/data/real_world/phase3c1/`](backend/data/real_world/phase3c1/)

---

## Final Verdict: **`READY_WITH_LIMITATIONS`**

1. **ESA WorldCover `N18E075` Mismatch Hypothesis Disproved:** Direct GeoTIFF IFD tag inspection (`width = 36000`, `height = 36000`, `pixel_scale = 1/12000°`, `tiepoint = (75.0°E, 21.0°N)`) proves `N18E075` is a **`3° × 3°` tile (`75.0–78.0°E, 18.0–21.0°N`)**, NOT a `1° × 1°` tile. It covers **`100.0%`** of Nanded Core (`18.50–19.65°N, 77.00–78.00°E`), and sampling `(19.15°N, 77.31°E)` returns `100` out of `100` pixels as class `50` (`Built-up`). Thus, Phase 3C's Nanded Core land-cover statistics are **valid for the rectangular core box** (while missing `> 78.0°E`).
2. **DEM Seam & Coverage Verified:** `N19E077` + `N18E077` cover `100.0%` of Nanded Core (`0` invalid pixels, `19.00°N` seam mean absolute difference `0.6465 m`, `EGM2008`), while missing `< 77.0°E` and `> 78.0°E` district margins.
3. **WorldPop Rectangular Over-Coverage Documented:** `5,113,624` is the valid-pixel sum (`16,816` valid, `3` NoData `-99999`) of estimated `people per ~1 km² pixel` (`ppp`) inside the `18.50–19.65°N × 77.00–78.00°E` rectangular box (`~13,440 km²`), which extends beyond Nanded district's official area (`~10,528 km²`) into neighboring districts/Telangana because no official district polygon mask exists.
4. **River Proximity Caveat Confirmed:** `1:10M` Natural Earth Godavari centerline has a `1,140.2 m` (`1.140 km`) generalization offset at Nanded Old Bridge and lacks tributaries; distances are approximate centerline distances, not flood-risk metrics.

---

## 1. Independent GeoTIFF Metadata & Coverage Audit (`phase3c1_raster_coverage_audit.json`)

| Dataset ID | Dimensions (`W × H`) | Pixel Scale (`deg`) | Actual Bounds (`lon × lat`) | CRS | NoData | Nanded Core Overlap |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `DEM_COPERNICUS_N19E077` | `3600 × 3600` | `0.00027778` | `77.0–78.0°E × 19.0–20.0°N` | `EPSG:4326` | `None` | `56.52%` (North) |
| `DEM_COPERNICUS_N18E077` | `3600 × 3600` | `0.00027778` | `77.0–78.0°E × 18.0–19.0°N` | `EPSG:4326` | `None` | `43.48%` (South) |
| `LULC_ESA_WORLDCOVER_N18E075` | `36000 × 36000` | `0.00008333` | `75.0–78.0°E × 18.0–21.0°N` | `EPSG:4326` | `0` | **`100.00%`** |
| `POP_WORLDPOP_IND_2020_1KM` | `3508 × 3451` | `0.00833333` | `68.18–97.42°E × 6.75–35.51°N` | `EPSG:4326` | `-99999` | **`100.00%`** |

---

## 2. Classification of Valid vs. Limited vs. Unavailable Results

- **Valid for Nanded Core (`18.50–19.65°N, 77.00–78.00°E`):** Copernicus DEM elevation (`287.6–615.9 m`) & Horn 3×3 slope (`73.63% < 2°`), ESA WorldCover 2021 (`76.94%` Cropland, `1.79%` Built-up).
- **Valid with Rectangular / Scale Caveats:** WorldPop 2020 (`5,113,624` estimated `ppp` in `~13,440 km²` rectangle, not Census or district-masked); Natural Earth `1:10M` river distances (`1.140 km` at Nanded Old Bridge).
- **Unavailable:** Official `Survey of India` / `NWCMC` village and ward polygons, eastern `> 78.0°E` DEM/WorldCover tiles, fine-scale tributary vectors, and `Sentinel-1` `.SAFE` imagery.
