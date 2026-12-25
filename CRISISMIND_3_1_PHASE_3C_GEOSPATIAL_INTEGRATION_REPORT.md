# CRISISMIND 3.1 — PHASE 3C: GEOSPATIAL INTEGRATION & PRELIMINARY SPATIAL ANALYSIS REPORT

**Processing Date:** 2026-12-12
**Branch:** `feature/crisismind-3.1`
**Verified Analysis Core:** `18.50–19.65°N, 77.00–78.00°E` (Nanded Core)
**Analysis CRS:** `EPSG:32643` (WGS 84 / UTM Zone 43N, meters)
**Service:** [`backend/services/phase3c_geospatial_integration_v31.py`](backend/services/phase3c_geospatial_integration_v31.py)
**Runner:** [`backend/scripts/run_phase3c_geospatial_integration_v31.py`](backend/scripts/run_phase3c_geospatial_integration_v31.py)
**Outputs:** [`backend/data/real_world/phase3c/`](backend/data/real_world/phase3c/)

---

## Final Verdict: **`READY_WITH_LIMITATIONS`**

1. **Verified Multi-Layer Integration:** Copernicus DEM GLO-30 (`N19E077` + `N18E077`), ESA WorldCover 2021 (`N18E075`), WorldPop 2020 India (`1 km`), and Natural Earth `1:10M` Godavari river centerlines were audited for bounds and integrated cleanly over the **Nanded Core (`18.50–19.65°N, 77.00–78.00°E`)** without altering Phase 3B raw files.
2. **Preliminary Spatial Findings Established:** Elevation (`287.6–615.9 m`), flat-terrain dominance (`73.63%` `< 2°` slope), cropland-dominated land cover (`76.94%`), gridded population (`~5.11M` across the `139 × 121` km² core box), and UTM Zone 43N gauge-to-centerline distances are quantified.
3. **Key Limitations:** `N18E077/N19E077` DEM and `N18E075` WorldCover miss the far-eastern (`> 78.0°E`) district edge; `1:10M` Natural Earth rivers miss tributaries (`Lendi`, `Asna`, `Bellori Nala`) and have `~1.14 km` generalization offset at Nanded Old Bridge; official village/ward polygons and Sentinel-1 `.SAFE` imagery remain unavailable.

---

## 1. Geographic Coverage Audit (`phase3c_coverage_audit.json`)

- **Original CRS:** `EPSG:4326` (WGS 84 degrees) across all Phase 3B inputs.
- **Target Analysis CRS:** `EPSG:32643` (WGS 84 / UTM Zone 43N, central meridian `75°E`, units: meters) via exact WGS84 Transverse Mercator projection.
- **Tile Coverage Findings:**
  - `DEM_COPERNICUS_N19E077` (`19–20°N, 77–78°E`) + `N18E077` (`18–19°N, 77–78°E`) and `LULC_ESA_WORLDCOVER_N18E075` (`18–21°N, 75–78°E`) **all overlap 100%** across `18.50–19.65°N, 77.00–78.00°E` (covering Nanded City and all `5` CWC gauges), while missing the eastern `> 78.0°E` strip of the wider district.
  - `POP_WORLDPOP_IND_2020_1KM` covers all of India (`6.75–35.51°N, 68.18–97.42°E`) and was cropped strictly to the Nanded Core window.

---

## 2. Elevation, Slope & Aspect Findings

- **Elevation (`nanded_elevation_summary.json`, `14,904,000` valid pixels, `0` invalid, `EGM2008`):**
  - Range: `287.612 m` to `615.864 m`, Mean: `409.586 m`, Median: `398.283 m`, `P10–P90`: `354.890–487.079 m`.
- **Slope & Aspect (`nanded_slope_summary.json`, Horn 3×3 on `dx = 29.224 m`, `dy = 30.715 m`):**
  - Mean slope: `2.117°`, Median: `1.112°`, Max: `37.373°`.
  - **`73.63%`** of Nanded Core is flat (`< 2°`), `16.73%` gentle (`2°–5°`), and `9.65%` steeper (`>= 5°`).
  - *Caveat:* Low elevation or flat slope alone is **not** proof of flood risk.

---

## 3. Land Cover & Population Distribution

- **ESA WorldCover 2021 (`nanded_landcover_summary.csv`, `10 m` within Nanded Core):**
  - `Cropland (40)`: `10,303.68 km²` (**`76.94%`**)
  - `Grassland (30)`: `1,240.10 km²` (`9.26%`)
  - `Tree cover (10)`: `1,195.52 km²` (`8.93%`)
  - `Built-up (50)`: `239.06 km²` (`1.79%`)
  - `Shrubland (20)`: `213.65 km²` (`1.60%`)
  - `Permanent water bodies (80)`: `165.46 km²` (`1.24%`)
  - `Bare / sparse vegetation (60)`: `34.57 km²` (`0.26%`); `Herbaceous wetland (90)`: `0.20 km²` (`0.0015%`).
- **WorldPop 2020 (`nanded_population_summary.json`, `139 × 121` window, `16,816` valid pixels, `3` NoData):**
  - Estimated gridded population inside the `18.50–19.65°N, 77.00–78.00°E` box: **`5,113,624`** (mean `304.09` per ~1 km² pixel, max `18,355.64`). This is a **model-based gridded estimate**, not an official Census headcount or village-level total.

---

## 4. River Proximity & Satellite Data Status

- **River Proximity (`nanded_river_proximity_analysis.csv`, UTM Zone 43N meters to `1:10M` Natural Earth Godavari):**
  - `CWC Nanded Old Bridge`: `1,140.2 m` (`1.140 km`) — illustrates `1:10M` polyline generalization offset (the gauge sits on the bridge itself).
  - `CWC Yelli`: `475.8 m` (`0.476 km`); `Betmogra`: `25.80 km`; `Degloor`: `39.26 km`; `Rui`: `47.41 km` (on tributaries/other sub-basins not represented in `1:10M` Natural Earth).
  - `17` Phase 3A locations with `UNKNOWN` coordinates were cleanly skipped (`SKIPPED_UNKNOWN_COORDINATES`).
- **Sentinel-1 SAR Status:** `6` scenes cataloged (`2` on `2024-08-30`, `4` on `2025-09-18/30`); full `.SAFE` download requires CDSE OAuth credentials. No flood classification was performed.

---

## 5. Recommended Phase 3D

1. Acquire `N18E078`/`N19E078` DEM & `N18E078` WorldCover if full eastern district coverage (`> 78.0°E`) is needed.
2. Digitize `NWCMC` ward boundaries and `LGD` village polygons, and acquire fine-scale tributary networks (`Lendi`, `Asna`, `Manjra`) plus CDSE OAuth credentials for `Sentinel-1` SAR flood-extent validation before any spatial exposure modeling.
