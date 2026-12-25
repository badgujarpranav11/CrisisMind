# CRISISMIND 3.1 — PHASE 3D: HISTORICAL SATELLITE FLOOD EVIDENCE & SAR ANALYSIS REPORT

**Audit Date:** 2026-12-12
**Branch:** `feature/crisismind-3.1`
**Target Point:** CWC `Nanded` (`19.1500°N, 77.3100°E`)
**Service:** [`backend/services/phase3d_sar_audit_v31.py`](backend/services/phase3d_sar_audit_v31.py)
**Runner:** [`backend/scripts/run_phase3d_sar_audit_v31.py`](backend/scripts/run_phase3d_sar_audit_v31.py)
**Outputs:** [`backend/data/real_world/phase3d/`](backend/data/real_world/phase3d/)

---

## Final Verdict: **`SATELLITE_ACQUISITION_BLOCKED`**

1. **CDSE OAuth2 Authentication Required:** Live unauthenticated product download from `https://zipper.dataspace.copernicus.eu/odata/v1/Products(<id>)/$value` returned **`HTTP 401 Unauthorized`** (verified with `verify=True`, zero credential fabrication or auth bypass). No `CDSE_ACCESS_TOKEN` or `CDSE_USERNAME`/`CDSE_PASSWORD` credentials are configured locally.
2. **Preprocessing & Water Classification Not Performed:** Because full `.SAFE` archives (`1.22–1.72 GB` per scene) could not be downloaded, SAR preprocessing (`esa_snappy`/`pyroSAR` absent locally) and VV/VH water-extent classification were **not performed** (`PREPROCESSING_NOT_PERFORMED_IMAGERY_BLOCKED`, `WATER_CLASSIFICATION_NOT_PERFORMED_NO_SAR_RASTERS`).
3. **12-Day Revisit Timing Limitation Discovered:** Even when CDSE credentials are supplied, the expanded catalog (`15` Sentinel-1A `IW_GRDH_1SDV` `DESCENDING` `VV&VH` scenes) shows **no Sentinel-1A overpass during `2024-09-01..2024-09-07`** (closest dates are `2024-08-30` pre-event and `2024-09-11` post-peak, 8 days after the `2024-09-03` `353.64 m` peak), while `NANDED_2025_09` has `2025-09-18` (pre-event) and `2025-09-30` (2 days after the `2025-09-28` `353.92 m` peak).

---

## 1. Cataloged Sentinel-1A Scenes (`phase3d_sar_scene_register.csv`)

All `15` scenes intersect `POINT(77.31 19.15)` (`IW`, `DESCENDING`, `VV&VH`, `Online = true`, Copernicus Free & Open Access):
- **`NANDED_2024_09` Window (`2024-08-01..2024-09-15`, `9` products):**
  - `2024-08-06T00:46:55Z` (`before_event`, `1.22 GB` COG / `1.72 GB` SAFE)
  - `2024-08-18T00:46:55Z` (`before_event`, `1.24 GB` COG / `1.72 GB` SAFE)
  - `2024-08-30T00:46:55Z` (`before_event`, `1.23 GB` COG / `1.72 GB` SAFE)
  - `2024-09-11T00:46:56Z` (`after_event`, `1.23 GB` COG / `1.72 GB` SAFE)
- **`NANDED_2025_09` Window (`2025-09-01..2025-10-05`, `6` products):**
  - `2025-09-06T00:46:47Z` (`before_event`, `1.23 GB` COG / `1.72 GB` SAFE)
  - `2025-09-18T00:46:47Z` (`before_event`, `1.25 GB` COG / `1.72 GB` SAFE)
  - `2025-09-30T00:46:47Z` (`after_event`, `1.24 GB` COG / `1.72 GB` SAFE)

---

## 2. Acquisition Blocker, Reproducible Procedure & Planned SAR Workflow

- **Blocker:** `HTTP 401 Unauthorized` on unauthenticated `zipper.dataspace.copernicus.eu` download.
- **Reproducible Acquisition Procedure:**
  1. Register a free CDSE account at `https://dataspace.copernicus.eu/`.
  2. Request an OAuth2 bearer token from `https://identity.dataspace.copernicus.eu/auth/realms/CDSE/protocol/openid-connect/token`.
  3. Stream-download the `COG.SAFE` products (`~1.23–1.25 GB` each) using `Authorization: Bearer <token>` and verify checksums.
- **Planned Preprocessing (`phase3d_preprocessing_audit.json`):** Orbit file -> Thermal noise removal -> Sigma0 calibration (`VV`/`VH`) -> Lee speckle filter -> Range-Doppler terrain correction (`Copernicus DEM GLO-30`, `EPSG:32643`) -> Coregistration -> Permanent water masking (`ESA WorldCover` class `80`, `165.46 km²` in Nanded Core) to avoid classifying dark agricultural fields or urban radar shadows as floodwater.

---

## 3. Historical Validation Register (`phase3d_validation_register.csv`)

| Event ID | Window | CWC Nanded Peak | Observed / Possible Floodwater (SAR) | Confirmed Historical Impact | Uncertainty |
| :--- | :--- | :---: | :---: | :--- | :--- |
| `NANDED_2024_09` | `2024-09-01..07` | `353.64 m` | `NOT_AVAILABLE_SAR_BLOCKED` | `YES` (`nanded.gov.in` beneficiary lists) | No S1A overpass during peak; `08-30` vs `09-11` only |
| `NANDED_2025_09` | `2025-09-20..29` | `353.92 m` | `NOT_AVAILABLE_SAR_BLOCKED` | `CORROBORATED_MULTI_SOURCE` (16 Vishnupuri gates) | S1A `09-18` vs `09-30` recession only |

---

## 4. References

1. Copernicus Data Space Ecosystem (CDSE) OData & Auth Documentation. `https://dataspace.copernicus.eu/`
2. Bonafilia, D. et al. (2020). *Sen1Floods11: Sentinel-1 flood segmentation*. CVPRW, `https://doi.org/10.1109/CVPRW50498.2020.00113`
3. Tellman, B. et al. (2021). *Satellite imaging reveals increased proportion of population exposed to floods*. Nature, `https://doi.org/10.1038/s41586-021-03695-w`
