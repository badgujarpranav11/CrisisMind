# CRISISMIND 3.1 — PHASE 2J: REAL-WORLD HYDROLOGICAL DATA GAP CLOSURE REPORT

**Audit Date:** 2026-12-12
**Target Station:** CWC `Nanded` (`19.1500°N, 77.3100°E`, `RL_of_zeroGauge = 340.5000 m`, `m MSL`)
**Scope:** Data Gap Investigation, Legitimate Acquisition, Datum Audit & Sept 2024 Episode Review (No Model Retraining, No CrisisMind 3.0 Changes)
**Service:** [`backend/services/phase2j_data_gap_audit_v31.py`](backend/services/phase2j_data_gap_audit_v31.py)
**Runner:** [`backend/scripts/run_phase2j_data_gap_closure_v31.py`](backend/scripts/run_phase2j_data_gap_closure_v31.py)
**Outputs:** [`backend/data/real_world/phase2j/`](backend/data/real_world/phase2j/)

---

## Executive Recommendation: **Partial Gap Closure — `READY_WITH_RESERVOIR_LIMITATION` (Conditional)**

1. **Daily Wet+Dry Rainfall Gap Closed (Open-Access Alternative Acquired):** Acquired and checksum-verified **NASA POWER `PRECTOTCORR`** (`0.5° × 0.625°` MERRA-2 bias-corrected daily precipitation, `2014-01-01 to 2025-12-31`, `17,532` rows across `Nanded`, `Dhalegaon`, `Gangakhed`, and `Zari`) with explicit `0.0 mm` dry-day records (`2,073–2,151` zero-mm days per point, `0` missing days).
2. **Reservoir Outflow Gap Still Open:** Continuous, machine-readable inflow/outflow discharge records for **Vishnupuri S.C.V.P.**, **Jayakwadi Dam**, and upstream Godavari reservoirs remain **unavailable** (`indiawris.gov.in` failed standard SSL verification; `wrd.maharashtra.gov.in` provides portal/Marathi daily storage bulletins without a public machine-readable outflow CSV API).
3. **Should a New Forecasting Experiment Run Next?** **Only as a controlled rainfall-ablation follow-up (`1h–12h` / `24h` stage benchmark)** if explicitly desired to test whether NASA POWER daily rainfall improves `t+24h` lead time over `Config C2`. **Do not** expect `>= 24h` flood-peak or warning-level (`>= 353 m`) reliability to be solved without continuous Vishnupuri/Jayakwadi dam-release records and sub-daily/0.25° gauge-interpolated rainfall.

---

## 1. Sources Investigated

| Source | Target Variable | Access / Protocol Result | Spatial / Temporal Resolution | License & Retrieval Route |
| :--- | :--- | :--- | :--- | :--- |
| **NASA POWER API v2 (`PRECTOTCORR`)** | Daily bias-corrected precipitation (`mm/day`) | **`ACQUIRED_AND_VALIDATED`** (`HTTP 200`, `verify=True`) | `0.5° × 0.625°` MERRA-2 grid; daily UTC (`2014–2025`, wet+dry) | Public Domain / NASA Open Data (`CC0`-equivalent, attribution requested); direct REST JSON API |
| **IMD Pune Gridded Rainfall** (`www.imdpune.gov.in/cmpg/Griddata/Rainfall_25_NetCDF.html`) | Daily gauge-interpolated rainfall (`mm/day`) | **`INTERACTIVE_FORM_ONLY`** (`HTTP 200` on `www.imdpune.gov.in`; `RF25.php` POST form; `netCDF4`/`xarray` absent locally) | `0.25° × 0.25°` (`135 × 129` India grid); daily `08:30 IST` | Free for academic/non-commercial research with IMD Pune & *Pai et al. (2014)* attribution; redistribution restricted |
| **Google Earth Engine (`IMD/RAINFALL`, `CHIRPS`, `IMERG`, `ERA5-Land`)** | Gridded daily rainfall | **`ACCESS_BLOCKED`** (`ee` SDK & GEE account credentials absent locally) | `0.05°` (`CHIRPS`) to `0.25°` (`IMD`) / `9 km` (`ERA5-Land`); daily | Free GEE research account + `earthengine-api` auth required; `CHIRPS` `CC0`, `ERA5-Land` Copernicus license |
| **India-WRIS** (`indiawris.gov.in/wris/`) | Reservoir storage, inflow/outflow, river gauges | **`SSL_CHAIN_ERROR`** (`SSLCertVerificationError` under standard `verify=True`; not bypassed) | Station/reservoir daily/seasonal | CWC / DoWR public portal; requires valid OS CA chain or manual portal export |
| **Maharashtra WRD** (`wrd.maharashtra.gov.in`) | Vishnupuri & Jayakwadi daily storage / releases | **`PORTAL_ONLY_NO_MACHINE_OUTFLOW_API`** (`HTTP 200`, Marathi daily storage *दैनंदिन पाणीसाठा* bulletins) | Daily storage/inflow/outflow bulletins | Govt. of Maharashtra WRD; requires formal agency requisition or manual PDF/bulletin extraction |

---

## 2. Data Successfully Acquired & Checksummed

- **Processed CSV:** [`backend/data/real_world/phase2j/processed/nasa_power_godavari_daily_precip_2014_2025.csv`](backend/data/real_world/phase2j/processed/nasa_power_godavari_daily_precip_2014_2025.csv) (`17,532` rows, `1,758,439` bytes, `SHA-256: 38A07C74E1916629C48E55626CEAD39114A3C2372A643239E3B021228C51FA79`)
- **Manifest:** [`backend/data/real_world/phase2j/manifests/nasa_power_manifest.json`](backend/data/real_world/phase2j/manifests/nasa_power_manifest.json) (retrieved `2026-12-12T13:51:52Z`, `verify=True`)
- **Raw JSONs Preserved Untouched in `backend/data/real_world/phase2j/raw/`:**
  - `Nanded` (`19.15°N, 77.31°E`): `4,383 / 4,383` days (`0` missing, `2,151` explicit `0.0 mm` days, `2,232` wet days, max `141.30 mm`), `SHA-256: EF6C5091086B0BF94CE25B7471DA4EC1486A04B3BAE83A1F2CF8175B669DCE66`
  - `Dhalegaon` (`19.20°N, 76.37°E`): `4,383 / 4,383` days (`0` missing, `2,096` explicit `0.0 mm` days, `2,287` wet days, max `75.34 mm`), `SHA-256: F7D43BFA85C8A2D2A5FBB8C3C7A5B4952086F08ED7D8BF0197329F727994761F`
  - `Gangakhed_WL` (`18.98°N, 76.75°E`): `4,383 / 4,383` days (`0` missing, `2,073` explicit `0.0 mm` days, `2,310` wet days, max `83.68 mm`), `SHA-256: 3DBDD4F2BC4354CA83996CC54115CDC67222921537B8E0CA2DB0CBDC35178EDE`
  - `Zari` (`19.39°N, 76.77°E`): `4,383 / 4,383` days (`0` missing, `2,142` explicit `0.0 mm` days, `2,241` wet days, max `70.76 mm`), `SHA-256: 75D942A9C7327B66C1298C894A2CFDCEE2C7FFF46F3C464740DBEDFA77078F95`

---

## 3. Data Still Unavailable
1. **Vishnupuri S.C.V.P. & Jayakwadi Dam Continuous Outflows (`m³/s`):** No public machine-readable time series of spillway/canal discharges or reservoir water levels was found. Press reports (e.g., "all 16 Vishnupuri gates opened") are indirect indicators and cannot be converted into discharge measurements.
2. **IMD `0.25°` Gauge-Interpolated Daily Rainfall (`2014–2025` NetCDF):** Requires interactive `RF25.php` form downloads per year plus `netCDF4`/`xarray` (or GEE credentials for `IMD/RAINFALL`).
3. **Sub-Daily (`1h–3h`) Gridded Rainfall:** NASA POWER daily `PRECTOTCORR` is a `0.5° × 0.625°` UTC daily product and cannot resolve convective sub-daily cloudbursts.

---

## 4. Gauge Datum & Quality Findings (No Auto-Correction Applied)
From [`audit_cwc_gauge_datums()`](backend/services/phase2j_data_gap_audit_v31.py):
- **`Nanded`:** `RL_of_zeroGauge = 340.5000 m`, `MeanSeaLevel = 340.50 m` (consistent). CWC Warning Level = `353.00 m`, Danger Level = `354.00 m`, HFL = `357.10 m` (`2006-08-06`). Unresolved: `61` mixed-datum rows & step spikes excluded without auto-conversion.
- **`Dhalegaon`:** `RL_of_zeroGauge = 383.9000 m`, `MeanSeaLevel = 398.00 m` (**metadata conflict** between `RL_of_zeroGauge` and `MeanSeaLevel` in CWC NWDP CSV; observed stages `383.90–398.22 m` match `RL=383.90 m`). `46` duplicate conflicts excluded.
- **`Gangakhed W/L Station`:** `RL_of_zeroGauge = 362.0000 m`, `MeanSeaLevel = 364.75 m` (**metadata conflict**), plus `383` `>500 m` decimal outliers (up to `1823.75 m`), `1` `<362 m` row, and `241` duplicate conflicts.
- **`Zari`:** `RL_of_zeroGauge = 373.0000 m`, `MeanSeaLevel = 373.00 m` (consistent), with `19` `<373 m` rows, rare `455 m` spikes, and `197` duplicate conflicts.

---

## 5. September 2024 Rapid-Rise Episode Evidence (`2024-08-30 to 2024-09-07`)
- **Confirmed Observations:**
  - **Hourly Stage:** `Nanded` rose `12.88 m` to `353.64 m` (`2024-09-03 05:00–06:00 IST`), `Dhalegaon` peaked at `395.98 m` (`2024-09-03 04:00`), `Gangakhed` peaked at `373.74 m` (`2024-09-03 05:00`), and `Zari` peaked at `383.84 m` (`2024-09-02 22:00`). All four stations surged almost simultaneously (`0–7h` lead).
  - **CWC Sub-Daily Rainfall:** CWC's `Manual Daily Rainfall (mm)` table actually logged **3-hourly** totals on `2024-09-01` and `2024-09-02` (`106.0 mm` sum at Nanded on `09-01`, `107.6 mm` on `09-02`), confirming intense local/catchment rain.
  - **NASA POWER Daily Rainfall (`Nanded` grid):** `1.53 mm` (`08-30`), `19.30 mm` (`08-31`), `55.38 mm` (`09-01`), `34.04 mm` (`09-02`), `25.99 mm` (`09-03`).
  - **CWC Daily Discharge (`08:00 IST`):** `Nanded` jumped from `500.0 m³/s` (`09-01`) to `4,886.051 m³/s` (`09-02`) and `6,950.294 m³/s` (`09-03`). `Dhalegaon` logged `0.0` on `08-30..09-01` and `09-04..07`, and `1,947.725 m³/s` (`09-02`).
- **Missing Information:** Exact hourly Vishnupuri/Jayakwadi gate-outflow hydrographs and `0.25°` IMD gauge-interpolated daily rainfall.
- **Hypothesis (Unverified Without Dam Data):** Simultaneous catchment-wide heavy rainfall plus unrecorded Vishnupuri gate releases likely compressed upstream-to-Nanded routing lead time, explaining why `Config C2` (upstream stage only) underpredicted `t+24h` on `2024-09-01`.

---

## 6. Impact on Phase 2I Limitations & Next-Step Recommendation
- **What Changed:** The "zero-rainfall / missing-dry-day" blocker is now closed with an open-access, checksum-verified `2014–2025` daily precipitation dataset (`NASA POWER PRECTOTCORR`).
- **What Did NOT Change:** Continuous Vishnupuri/Jayakwadi reservoir outflows remain unavailable, `>= 354 m` danger-level observations remain `0`, and `>= 353 m` warning-level observations remain `51` correlated hours.
- **Recommendation:** Do **not** integrate into CrisisMind 3.0. If further offline research is desired, a tightly scoped **Phase 2K** experiment can test adding `NASA POWER` daily rainfall (strictly causal UTC-day alignment) to `Config C2`, while explicitly noting that `>= 24h` flood-peak accuracy remains bounded by missing reservoir gate-release data.
