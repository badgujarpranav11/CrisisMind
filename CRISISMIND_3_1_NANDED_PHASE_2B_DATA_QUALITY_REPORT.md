# CRISISMIND 3.1 — PHASE 2B: NANDED REAL-WORLD DATA ACQUISITION & QUALITY REPORT

**Report Date:** 2026-12-11
**Project Scope:** CrisisMind 3.1 Real-World Flood Track (`Nanded District, Maharashtra — Godavari River, 2014–2025`)
**Acquisition Script:** [`backend/scripts/acquire_nanded_flood_data_v31.py`](backend/scripts/acquire_nanded_flood_data_v31.py)
**Machine-Readable Audit:** [`backend/data/real_world/processed/cwc_nanded_2014_2025_audit.json`](backend/data/real_world/processed/cwc_nanded_2014_2025_audit.json)
**Provenance Manifest:** [`backend/data/real_world/manifests/cwc_nanded_2014_2025.provenance.json`](backend/data/real_world/manifests/cwc_nanded_2014_2025.provenance.json)

---

## Classification Summary

| Dataset / Source | Classification | Access & Integrity Result |
| :--- | :--- | :--- |
| **CWC Godavari Manual Hourly (`1991–2020`, NWDP `2b9fc001...`)** | **VERIFIED SOURCE AND DOWNLOADED** | `475,908,282` bytes downloaded (`MD5` & size match CKAN `100%`; `2,733,269` CSV rows = DataStore total) |
| **CWC Godavari Manual Hourly Maharashtra (`2021–2025`, NWDP `fd97393a...`)** | **VERIFIED SOURCE AND DOWNLOADED** | `522,869,684` bytes downloaded (`MD5` & size match CKAN `100%`; `2,973,089` CSV rows = DataStore total despite `datastore_contains_all_records_of_source_file=false`) |
| **Derived CWC Nanded Extract (`2014–2025`)** | **VERIFIED SOURCE AND DOWNLOADED** *(Derived from raw CSVs)* | `53,702` rows (`10,995,914` bytes), raw timestamps & values preserved verbatim without deletion or imputation |
| **Derived September 2016 Event Extract** | **VERIFIED SOURCE AND DOWNLOADED** *(Derived from raw CSVs)* | `810` rows (`166,102` bytes) for `Station="Nanded"` in Sept 2016 |
| **IMD Daily Gridded Rainfall (`IMD/RAINFALL`, `0.25°`)** | **SOURCE VERIFIED, ACCESS BLOCKED** | Official Earth Engine catalog, terms, grid cells (`56` bbox / `(19.25, 77.25)` station cell) verified; extraction blocked locally (`earthengine-api` & GEE credentials absent) |
| **CWC Nanded Station `2005–2013` Series & Discharge Data** | **NOT VERIFIED / NOT AVAILABLE** *(in target CSVs)* | `0` rows for `Station="Nanded"` before 2014; `0` discharge columns in both CSVs despite `Is_DischargeDataAvailable="Yes"` |

---

## 1. Downloaded Datasets and Source References

| File | Origin / Derivation | Size (Bytes) | Exact SHA-256 Digest | MD5 Digest | Row Count |
| :--- | :--- | :---: | :--- | :--- | :---: |
| `backend/data/real_world/raw/rwl_manual_hr_cwc_006_1991_2020.csv` | Raw download (`https://nwdp.nwic.gov.in/.../2b9fc001-0bb8-4577-b923-dbabbc6f063f/download/rwl_manual_hr_cwc_006_1991_2020.csv`) | `475,908,282` | `c69d4af06bccad68d6a56a245dae181fa5592d3d3e749c6cd4b7a90c6a582ac5` | `9285c3a971b9beeadd0bb960dd291e0c` *(matches CKAN)* | `2,733,269` (`32,418` Nanded) |
| `backend/data/real_world/raw/rwl_manual_hr_cwc_006_2021_2025.csv` | Raw download (`https://nwdp.nwic.gov.in/.../fd97393a-f830-421c-81c7-f836f1ec2f3d/download/rwl_manual_hr_cwc_006_2021_2025.csv`) | `522,869,684` | `bdb8ea311619afc850aa1a14c5db55aadef6ea31797ac82138a5f409a07806dc` | `3628958c3ca4b98315794aa6f37fbfae` *(matches CKAN)* | `2,973,089` (`21,284` Nanded) |
| `backend/data/real_world/processed/cwc_nanded_manual_hourly_2014_2025.csv` | Derived extract (`Station == "Nanded"`, `2014–2025`) | `10,995,914` | `f6a09f82af0528ed1ad69b320e3759873138f491e286884154d006425a74ed55` | `fa0f8b094d4137024c66c223e53f64ea` | `53,702` |
| `backend/data/real_world/processed/cwc_nanded_sep_2016_extract.csv` | Derived extract (`Station == "Nanded"`, `Sept 2016`) | `166,102` | `56bf6573652349f9d98d42b39203aeb35f33bb3f872fde699f427837e098d228` | `3e4660c7d8e9a4a7bb397cb51dac272a` | `810` |

**Retrieval Timestamps (UTC):**
- `rwl_manual_hr_cwc_006_1991_2020.csv`: `2026-12-11T18:07:55.748370+00:00`
- `rwl_manual_hr_cwc_006_2021_2025.csv`: `2026-12-11T18:08:41.033796+00:00`

**CKAN DataStore vs Raw Source Verification:**
Although CKAN metadata for `2021–2025` sets `datastore_contains_all_records_of_source_file=false`, direct line-by-line inspection of the downloaded `522,869,684`-byte CSV confirms `2,973,089` CSV data rows (exactly matching DataStore's `2,973,089`, `row_difference=0`) and `21,284` Nanded rows (exactly matching Phase 2A DataStore query totals). Similarly, `1991–2020` shows `2,733,269` CSV rows = DataStore total (`row_difference=0`) and `32,418` Nanded rows (`100%` within `2014–2020`, `0` rows in `1991–2013`).

---

## 2. Exact Station and Geographic Coverage

Every one of the `53,702` extracted rows has identical metadata across all `12` years (`station_metadata_variants` count = `1`):

- **Station:** `Nanded` (`Agency: CWC`, `River: Godavari`, `Basin: Godavari`, `Tributary: -`)
- **Administrative Location:** `State: Maharashtra` (`LGD: 27`), `District: Nanded` (`LGD: 485`), `Tehsil: NANDED`
- **Coordinates:** `Latitude = 19.15000000° N`, `Longitude = 77.31000000° E`
- **No Station Mixing:** Other Nanded District stations (`Yelli`, `Degloor`, `Betmogra`, `Rui`) were excluded from the Nanded station extract and inspected separately only for September 2016 cross-validation.

---

## 3. Date Coverage and Sampling Frequency

- **Observed Range:** `23-01-2014 00:00` to `31-12-2025 18:00` (`51,213` unique timestamps across `53,702` rows).
- **Two-Regime Manual Observation Cadence (verified from hour histogram):**
  - Core manual observation hours (`08:00`, `13:00`, `18:00`) have **`4,916`**, **`4,891`**, and **`4,857`** records across `2014–2025` (baseline `3×/day` schedule year-round + extra duplicate readings).
  - Remaining `21` hours (`00:00`–`07:00`, `09:00`–`12:00`, `14:00`–`17:00`, `19:00`–`23:00`) have **`1,843–1,882`** records each, reflecting full **hourly (`24×/day`) monsoon/flood-season observations** (`Jun–Oct`) plus overlap merges.

| Year | Extracted Rows | Unique Days Observed | Calendar Days | Missing Days | Source Resource |
| :---: | :---: | :---: | :---: | :---: | :--- |
| 2014 | `3,806` | `200` | `365` | `165` *(starts Jan 23 + gaps)* | `1991_2020` |
| 2015 | `4,327` | `354` | `365` | `11` | `1991_2020` |
| 2016 | `4,910` | `347` | `366` | `19` | `1991_2020` |
| 2017 | `5,975` | `365` | `365` | `0` | `1991_2020` |
| 2018 | `5,179` | `365` | `365` | `0` | `1991_2020` |
| 2019 | `3,869` | `276` | `365` | `89` | `1991_2020` |
| 2020 | `4,352` | `366` | `366` | `0` | `1991_2020` |
| 2021 | `4,308` | `365` | `365` | `0` | `2021_2025` |
| 2022 | `4,303` | `363` | `365` | `2` | `2021_2025` |
| 2023 | `4,311` | `365` | `365` | `0` | `2021_2025` |
| 2024 | `4,305` | `366` | `366` | `0` | `2021_2025` |
| 2025 | `4,057` | `354` | `365` | `11` | `2021_2025` |

---

## 4. Missingness, Duplicates, and Anomalous Measurements

All raw records were **preserved verbatim** in `processed/cwc_nanded_manual_hourly_2014_2025.csv` without deletion or imputation:

- **Blank / Non-Numeric Cells:** `0` missing water-level cells, `0` non-numeric cells, `0` negative values.
- **Calendar Gaps:** Significant gaps occur in **2014 (`165` missing days)**, **2019 (`89` missing days)**, **2016 (`19` missing days)**, **2015 (`11`)**, **2025 (`11`)**, and **2022 (`2`)**.
- **Duplicate Timestamps (`2,489` duplicate keys -> `51,213` unique vs `53,702` total rows):**
  - **`2,166` identical-value duplicates** (same timestamp & identical reading).
  - **`323` conflicting-value duplicates** (same timestamp with *different* recorded values — e.g., `01-03-2017 08:00` records both `"2.84"` and `"343.34"`, and `25-09-2016 08:00` records both `"343.32"` and `"348.8"`).
- **Critical Datum Mixing Anomaly (`61` rows `< 340.50 m`):**
  - `61` rows between **`24-02-2017 08:00`** (`2.93 m`) and **`16-03-2017 18:00`** (`2.63 m`, dataset global minimum `overall_min_m`) record **gauge height above zero-gauge (`~2.63–2.93 m`)** instead of **MSL elevation (`~343.13–343.43 m`)**, creating an artificial `+340.50 m` jump on `08-03-2017` when mixed with MSL entries (`2.72 -> 343.22`).
- **Rapid Step Discontinuities (`32` jumps `>= 2.0 m` within `<= 2 h`):** Concentrated around dataset/season transitions (`10-10/11-10`, `01-12-2016`, `25-12-2016`), the `Feb–Mar 2017` relative-depth switch, and an anomalous oscillation on **`25-09-2016` (`±5.03 to 5.66 m`)**.
- **Official Warning/Danger Level Exceedances (`2014–2025`):**
  - `>= 353.00 m` (CWC Warning Level): **`65` rows** across `6` dates (`2021-09-29`, `2021-09-30`, `2024-09-03`, `2025-09-27`, `2025-09-28`, `2025-09-29`), peaking at **`353.92 m` on `28-09-2025 07:00`**.
  - `>= 354.00 m` (CWC Danger Level): **`0` rows** in `2014–2025` (max observed `353.92 m` is `0.08 m` below Danger Level).

---

## 5. Units and Measurement Metadata

- **Column:** `River Water Level Manual Hourly (meter)`
- **Units:** Meters (`m`), predominantly elevation above Mean Sea Level (`m MSL`, except the `61` un-converted Feb–Mar 2017 relative gauge-depth rows).
- **Zero-Gauge Elevation (`RL_of_zeroGauge`):** `340.5000 m` (`MeanSeaLevel: 340.50 m`), directly matching `Nanded Old Bridge (340.500 m)` in DDMP Section 2.5 (p. 15).
- **Timestamp Convention:** `DD-MM-YYYY HH:MM` (naive IST local wall-clock time; zero timezone suffix).
- **Discharge Flag Discrepancy:** `Is_DischargeDataAvailable` is `"Yes"`, yet **no discharge column exists in the CSV**.

---

## 6. IMD Rainfall Availability (`SOURCE VERIFIED, ACCESS BLOCKED`)

- **Catalog:** `ee.ImageCollection("IMD/RAINFALL")` (`https://developers.google.com/earth-engine/datasets/catalog/IMD_RAINFALL`), `0.25° × 0.25°` (`27,830 m` nominal pixel size), daily `rainfall` (`mm`), 24h accumulation `08:30 IST (day D-1) -> 08:30 IST (day D)`, `1900-12-31T03:00:00Z` to `2025-12-30T03:00:00Z` (covers September 2016 & 2014–2025).
- **Grid Intersection Geometry for Nanded (`DDMP bounds 18.25°N–19.9167°N, 77.00°E–78.4167°E`):**
  - Standard IMD grid centers (`6.5° + 0.25i, 66.5° + 0.25j`): `8` latitude centers (`18.25` .. `20.00`) × `7` longitude centers (`77.00` .. `78.50`) = **`56` bounding-box cells** (exact administrative polygon masking reduces this to `~12–16` district cells; upstream Godavari basin extraction would span upstream catchments).
  - Enclosing pixel center for CWC `Nanded` (`19.15°N, 77.31°E`): **`(19.25° N, 77.25° E)`**.
- **Verified Environment Blockers:**
  1. `earthengine-api` (`ee`) is **not installed** in `backend/venv` (nor `netCDF4`/`xarray`).
  2. No Earth Engine credentials (`~/.config/earthengine/credentials`, `EARTHENGINE_*`, or `GOOGLE_APPLICATION_CREDENTIALS`) exist on this machine.
  - Because unauthenticated/mock values are strictly prohibited, **`data_extracted = false`** and **no rainfall values were fabricated**.

---

## 7. September 2016 Event Investigation

From `backend/data/real_world/processed/cwc_nanded_sep_2016_extract.csv`:

- **Row Count & Cadence:** **`810` rows** across all `30` days of September 2016 (`0` missing calendar days, `0` gaps `> 1 h`). Every day has `27` rows (`24` hourly rows + `3` duplicate entries at `08:00`, `13:00`, `18:00` = **`90` duplicate timestamps**).
- **Recorded Range:** Min **`342.80 m`** (`28-09-2016 06:00`); **Peak `349.90 m` on `26-09-2016 11:00`**.
- **Comparison with CWC Thresholds:** The `349.90 m` peak sits `+9.40 m` above `RL_of_zeroGauge` (`340.50 m`), **`3.10 m` BELOW CWC Warning Level (`353.00 m`)**, and **`4.10 m` BELOW CWC Danger Level (`354.00 m`)**.
- **Internal Corruption Anomaly on `25-09-2016`:** Raw inspection of `24-09-2016` to `26-09-2016` reveals a split series inside the CWC CSV on `25-09-2016`:
  - The `24` hourly rows (`00:00–23:00`) drop abruptly by `-5.03 m` (`348.80 -> 343.77 m`) at midnight and hover around `343.24–343.77 m`.
  - Meanwhile, the **3 duplicate entries** at `08:00`, `13:00`, `18:00` continue smoothly up the flood hydrograph (`348.80`, `348.85`, `349.10 m`) connecting `24-09-2016 23:00` (`348.80 m`) directly to `26-09-2016 00:00` (`349.40 m`) and the **`349.90 m` peak (`26-09-2016 11:00`)**.
- **Scientific Restraint:** Because `349.90 m` at `Station="Nanded"` remained below CWC Warning (`353.00 m`) and Danger (`354.00 m`) levels and no verified September 2016 Nanded inundation log has yet been attached, **September 2016 is NOT labeled as a confirmed flood event** from water level alone.

---

## 8. Gauge-Datum Discrepancy Investigation (`349.90 m` vs `352.10 m`)

Comparing DDMP's `2016 = 352.10 m` (p. 22) against CWC's raw CSVs (`rwl_manual_hr_cwc_006_1991_2020.csv`) for **all Nanded District stations in September 2016**:

| Station | Coordinates | `RL_of_zeroGauge` (m) | `MeanSeaLevel` (m) | Sept 2016 Rows | Sept 2016 Peak (`m`) | Peak Time |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **`Nanded`** | `19.1500, 77.3100` | `340.5000` | `340.50` | `810` | **`349.90`** | `26-09-2016 11:00` |
| `Yelli` *(downstream)* | `19.0353, 77.4667` | `331.3000` | `331.30` | `810` | `346.22` | `26-09-2016 12:00` *(+1h after Nanded)* |
| `Betmogra` *(Maner trib.)* | `18.7122, 77.5250` | `347.5000` | `0` | `114` | `352.96` | `24-09-2016 08:00` |
| `Degloor` *(Manjira trib.)* | `18.5456, 77.5775` | `352.0000` | `352.00` | `800` | `360.96` | `24-09-2016 14:00` |

**Findings:**
1. Downstream `Yelli` peaked exactly **1 hour later (`26-09-2016 12:00`)** at `346.22 m` (`+14.92 m` above its `331.30 m` zero-gauge), corroborating the timing of CWC Nanded's `26-09-2016 11:00` peak (`+9.40 m` above its `340.50 m` zero-gauge).
2. CWC `Station="Nanded"` aligns with `Nanded Old Bridge` (`FRL/RBL = 340.500 m`, DDMP p. 15).
3. **Why DDMP p. 22 lists `352.10 m` (`+2.20 m` higher):** DDMP p. 22 omits both gauge name and datum. Three candidate explanations exist without guessing which applied: (a) DDMP cites an upstream/project gauge such as `S.C.V.P. Nanded` (`355.000 m`, DDMP p. 15) or Vishnupuri/Purna confluence rather than CWC Old Bridge; (b) `352.10 m` reflects a high-water mark from a different month (e.g., Aug or Oct 2016) or State Irrigation gauge; or (c) an agency datum offset. Direct confirmation from Nanded Irrigation Division / CWC Nanded (`02462-262566`) is required before mixing DDMP table heights with CWC series.

---

## 9. Licensing and Attribution

- **CWC / NWDP CSVs:** `Other (Open)` (`Data Access Control: Public`). Attribution required to **Central Water Commission (CWC)** and **National Water Informatics Centre (NWIC), Ministry of Jal Shakti, Government of India**.
- **IMD Rainfall:** Strict non-commercial academic/research license via **India Meteorological Department (CRS Pune)** & Google Earth Engine; **must cite Pai et al. (2014), MAUSAM 65(1):1–18, `doi:10.54302/mausam.v65i1.851`** and include IMD's no-warranty disclaimer.

---

## 10. Limitations and Recommended Next Steps

### Key Limitations
1. **IMD Rainfall Missing Due to Local Environment Blocker:** No Earth Engine credentials/SDK installed; **zero meteorological rainfall data is currently joined to CWC stage data**.
2. **Data Cleaning Rules Must Be Explicitly Defined Before ML:** The extracted CWC file contains `2,489` duplicate timestamps (`323` conflicting), `61` unconverted relative-depth rows (`2.63–2.93 m` in Feb–Mar 2017 vs `340.50 m` zero-gauge), and a `25-09-2016` hourly vs 3-hourly split.
3. **Zero Flood Events Reaching Danger Level in 2014–2025:** Peak Nanded stage in `2014–2025` is **`353.92 m` (`28-09-2025`)** (`Warning Level` exceeded on `6` dates; `Danger Level 354.00 m` exceeded `0` times). Downstream (`Yelli`) and upstream barrage data may be critical for hydrograph modeling.
4. **Academic Scope:** Historical stage analysis is NOT operational flood forecasting or automated alert dispatch.

### Recommended Next Step (Phase 2C / Phase 3 Pre-Requisites)
1. **Resolve IMD Access:** Obtain/authorize non-commercial Google Earth Engine credentials (or download verified NetCDF grids manually from `imdpune.gov.in`) to extract `2014–2025` daily `mm` grids for `(19.25°N, 77.25°E)` + upstream catchment polygons without inventing missing days.
2. **Author a Explicit Deterministic Cleaning Pipeline (Separate Derived Artifact):** Quarantining or explicitly converting the `61` verified Feb–Mar 2017 relative-depth rows (`+ 340.50 m` only where flagged against matching duplicate rows!), resolving `323` conflicting duplicates via documented deterministic policy, and aligning CWC hourly readings to IMD's `08:30–08:30 IST` accumulation window.
3. **Source Ground-Truth Flood Impact Logs (`2014–2025`):** Verify September 2025 (`353.92 m`), September 2021, and September 2016 official revenue/DDMA inundation reports before defining ML flood-occurrence labels.
