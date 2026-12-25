# CRISISMIND 3.1 — PHASE 3E: NANDED MICRO-LEVEL GEOGRAPHIC EXPOSURE ASSESSMENT REPORT

**Assessment Date:** 2026-12-12
**Branch:** `feature/crisismind-3.1`
**Study Coverage:** Nanded Core (`18.50–19.65°N, 77.00–78.00°E`, `EPSG:4326` / `EPSG:32643`)
**Service:** [`backend/services/phase3e_microlevel_exposure_v31.py`](backend/services/phase3e_microlevel_exposure_v31.py)
**Runner:** [`backend/scripts/run_phase3e_microlevel_exposure_v31.py`](backend/scripts/run_phase3e_microlevel_exposure_v31.py)
**Outputs:** [`backend/data/real_world/phase3e/`](backend/data/real_world/phase3e/)

---

## Final Verdict: **`READY_WITH_LIMITATIONS`**

1. **Controlled Overlays Completed for `5` Coordinate-Verified Locations:** Local `~1 km` (`±0.009°`) Copernicus DEM GLO-30 (`EGM2008`), Horn 3×3 slope, ESA WorldCover 2021 (`10 m`), `3×3 km` WorldPop 2020 (`~1 km`), and `1:10M` Natural Earth river proximity overlays were computed for all `5` official CWC gauge sites (`Nanded`, `Yelli`, `Betmogra`, `Degloor`, `Rui`) inside Nanded Core.
2. **Zero Coordinate or Polygon Fabrication:** All `17` Phase 3A locations lacking verified coordinates (`Govardhan Ghat`, `Hasnaal`, `Ravangaon`, `Vishnupuri`, `Nanded City Relief-Listed Wards`, etc.) are explicitly preserved as `SKIPPED_NO_VERIFIED_COORDINATES_OR_BOUNDARY` without map guessing or synthetic polygons.
3. **Authoritative Boundaries & SAR Still Missing:** Official district/taluka/village polygons (`Survey of India` / `Mahabhumi`), `NWCMC` ward vectors (PDF-only), and `Sentinel-1` `.SAFE` flood-extent rasters (`Phase 3D: SATELLITE_ACQUISITION_BLOCKED`) remain unavailable.

---

## 1. Data Sources, Licenses & Boundary Audit (`phase3e_boundary_source_register.csv`)

- **Geospatial Rasters & Vectors (from Phase 3B/3C):**
  - `Copernicus DEM GLO-30` (`N19E077`, `N18E077`, `~30 m`, `EGM2008`, Copernicus Open)
  - `ESA WorldCover 2021 v200` (`N18E075`, `10 m`, `CC BY 4.0`, `NoData = 0`)
  - `WorldPop 2020 India 1km` (`~1 km`, `CC BY 4.0`, `NoData = -99999`, model-based `ppp` estimates)
  - `Natural Earth 10m Rivers` (`1:10M`, `CC0`, generalized `Godavari` centerline)
- **Official Boundaries Audited:**
  - `Survey of India` / `LGD` (`district_and_taluka`, `village`): `UNAVAILABLE_OFFICIAL_POLYGONS` (LGD provides codes only; SoI/SVAMITVA polygons IP-restricted).
  - `NWCMC` (`municipal_ward`): `UNAVAILABLE_VECTOR_POLYGONS_PDF_ONLY` (community `Data{Meet}` GeoJSON not substituted as authoritative).

---

## 2. Coordinate Validation (`phase3e_location_validation.csv`)

- **Total Phase 3A Locations:** `22`
- **Verified Official Coordinates (`5`):** `LOC_NANDED_OLD_BRIDGE` (`19.1500°N, 77.3100°E`, `riverine`), `LOC_YELLI_GAUGE` (`19.0353°N, 77.4667°E`, `riverine`), `LOC_BETMOGRA_GAUGE` (`18.7122°N, 77.5250°E`, `tributary`), `LOC_DEGLOOR_GAUGE` (`18.5456°N, 77.5775°E`, `tributary`), `LOC_RUI_GAUGE` (`19.5414°N, 77.5778°E`, `tributary`). All `5` fall within `NANDED_CORE_BBOX` (`18.50–19.65°N, 77.00–78.00°E`).
- **Unresolved Coordinates (`17`):** Explicitly marked `UNKNOWN_NOT_INTERPOLATED` across `riverine`, `tributary_*`, and `urban_waterlogging` mechanisms.

---

## 3. Local Geographic Exposure Overlay Results (`phase3e_location_exposure_summary.csv`)

| Location | Mechanism | Point Elev (`m`) | `1 km` Mean Elev / Slope | `1 km` Flat `<2°` | `1 km` Built-Up / Crop / Water | `3×3 km` Est. Pop | `1:10M` River Dist | Hist. Evidence |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `CWC Nanded Old Bridge` | `riverine` | `360.98` | `358.73 m / 2.99°` | `46.79%` | `54.51% / 6.58% / 12.20%` | `114,394` | `1.140 km` | `1` (plus `3` city ward records) |
| `CWC Yelli Gauge` | `riverine` | `343.55` | `351.79 m / 2.77°` | `53.85%` | `3.12% / 41.53% / 12.92%` | `5,272` | `0.476 km` | `0` |
| `CWC Betmogra Gauge` | `tributary` | `385.74` | `370.58 m / 2.18°` | `61.92%` | `0.30% / 86.82% / 1.60%` | `1,773` | `25.80 km` | `0` |
| `CWC Degloor Gauge` | `tributary` | `377.75` | `373.83 m / 1.21°` | `84.50%` | `59.06% / 26.10% / 0.00%` | `29,183` | `39.26 km` | `0` |
| `CWC Rui Gauge` | `tributary` | `396.81` | `400.55 m / 1.32°` | `83.91%` | `1.62% / 72.99% / 1.55%` | `2,019` | `47.41 km` | `0` |

---

## 4. What Can and Cannot Be Concluded

- **Can Be Concluded:** Among the `5` coordinate-verified gauges, `CWC Nanded Old Bridge` and `CWC Degloor` sit in dense built-up/flat-terrain settings (`54.51%` and `59.06%` `1 km` built-up; `114,394` and `29,183` estimated `3×3 km` gridded population), whereas `Yelli`, `Betmogra`, and `Rui` are predominantly agricultural/rural (`41.5%–86.8%` cropland).
- **Cannot Be Concluded:** River proximity, low elevation, flat slope, or high WorldPop counts do **not** prove flood occurrence, inundation depth, return periods, or household risk. Village/ward-level exposure for the `17` un-geocoded locations (`Hasnaal`, `Ravangaon`, `Govardhan Ghat`, etc.) cannot be quantified until official polygons/centroids and `Sentinel-1` SAR inundation extents are acquired.
