# CRISISMIND 3.1 — PHASE 2A: NANDED REAL-WORLD FLOOD DATA SOURCE AUDIT

**Audit Date:** 2026-12-11
**Project Track:** CrisisMind 3.1 Real-World Flood Workflow (`/api/v3/ml/real-world/*` — decoupled from CrisisMind 3.0 synthetic ML)
**Mode:** Read-Only Research & Data-Source Verification (No datasets downloaded into repository, no model training, no CrisisMind 3.0 files modified)

---

## Executive Summary

An empirical source audit was conducted across the Nanded District Disaster Management Plan (DDMP), Central Water Commission (CWC) Godavari datasets on the National Water Data Portal (NWDP / NWIC), and the India Meteorological Department (IMD) Daily Gridded Rainfall catalog on Google Earth Engine.

**Primary Feasibility Verdict:**
Using **2005–2006** alone as CrisisMind 3.1's primary machine-learning dataset is **NOT FEASIBLE** from these verified public sources:

1. In CWC's `River Water Level Manual Hourly CWC Godavari (1991-2020)` dataset, the **`Nanded` station contains zero observations before 2014** (`1991–2013: 0 rows`), so **no 2005 or 2006 hydrograph exists for Nanded City** in that resource.
2. Two older stations in Nanded District (`Yelli` downstream and `Betmogra` on the Manar tributary) exist in 2005–2006 but contain only **57–96 hourly rows per year** (a few isolated days rather than continuous seasonal coverage).
3. The Nanded DDMP documents **2005 (`355.70 m`)** and **2006 (`357.10 m`)** flood peaks only as annual summary figures without event start/end dates or explicit station/datum identifiers.

**Recommended Scientific Pivot:**
While **2005–2006** serves best as a **documented historical severity benchmark** (DDMP pp. 21–22), a continuous, multi-source real-world study for Nanded **IS FEASIBLE for 2014–2025**, where all five CWC Nanded District gauges overlap with `IMD/RAINFALL` (`1901–2025`), capturing real high-water episodes including **26 September 2016 (`349.90 m`)** and **28 September 2025 (`353.92 m`)** above CWC's `353.00 m` Warning Level.

---

## 1. Literature and Source Review

| Source Inspected | Exact URL / Identifier | Verification Status | Access Verified |
| :--- | :--- | :--- | :--- |
| Nanded Disaster Management Portal | `https://nanded.gov.in/en/disaster-management/` | Verified (HTTP 200) | District portal page (`Last Updated: 28.07.2025`), links Flood Action Plan & DDMP |
| Nanded District Disaster Management Plan (PDF) | `https://cdnbbsr.s3waas.gov.in/s36143cc48107351648de16d8367dc5db4/uploads/2025/03/202503061552392233.pdf` | **PARTIALLY VERIFIED** | HTTP 200, `1,100,345` bytes, `98` pages inspected; titled *"Updated Version 2022-23"*, uploaded March 2025 |
| CWC Manual Hourly Water Level — Godavari (1991–2020) | NWDP Resource `2b9fc001-0bb8-4577-b923-dbabbc6f063f` (`rwl_manual_hr_cwc_006_1991_2020.csv`) | **PARTIALLY VERIFIED** (2005–06 sparse/absent at Nanded; 2014–20 dense) | HTTP 200 (`475,908,282` bytes), CKAN DataStore active (`2,733,269` rows; `datastore_contains_all_records_of_source_file=true`) |
| CWC Manual Hourly Water Level — Godavari Maharashtra (2021–2025) | NWDP Resource `fd97393a-f830-421c-81c7-f836f1ec2f3d` (`rwl_manual_hr_cwc_006_2021_2025.csv`) | **PARTIALLY VERIFIED** | HTTP 200 (`522,869,684` bytes), CKAN DataStore active (`2,973,089` rows; **`datastore_contains_all_records_of_source_file=false`**) |
| CWC Telemetry Hourly — Godavari (1991–2020) | NWDP Resource `fe5618ae-c607-45d5-ab21-4a32886bd67c` (`rwl_tele_hr_cwc_006_1991_2020.csv`) | Auxiliary Reference | HTTP 200 (`79,926,803` bytes), `25,985` Nanded District rows (`8,513` at `Nanded`, e.g., `2019`) |
| Maharashtra SW Manual Hourly — Godavari (1991–2020 / 2021–2025) | NWDP Resources `950a98e8...` / `47f44704...` | Checked (No Nanded Data) | `0` records for `District="Nanded"` (covers Wainganga/Gondia basin stations such as `Deori Gond`) |
| IMD Daily Gridded Rainfall (`IMD/RAINFALL`) | `https://developers.google.com/earth-engine/datasets/catalog/IMD_RAINFALL` | **PARTIALLY VERIFIED** (Catalog verified; raster extraction requires GEE registration) | HTTP 200 official catalog metadata; `1900-12-31T03:00:00Z` to `2025-12-30T03:00:00Z` |

---

## 2. Historical Flood Evidence (Nanded DDMP)

Source inspected: *District Disaster Management Plan, Nanded — Updated Version 2022-23* (`nanded_ddmp.pdf`, `98` pages).

### 2.1 Documented 2005–2006 Flood Narrative (PDF Page 21, Section 3.1.A)
Verbatim summary in Section 3.1 (`History of Disasters in Nanded District — A. Flood`, **p. 21**):
- Critical flood situation occurred in parts of Nanded district during the **2005–06 floods**.
- Most rivers overflowed, causing **loss of life and property**.
- Floodwater inundated **standing crops**, inflicting heavy agricultural losses on farmers.
- **Most of the livestock** in affected zones was swept away.
- Some residents were **shifted to safe shelters**, while the plan notes **no subsequent structured rehabilitation** occurred.
- **Narrative Gap:** Exact calendar dates, flood duration, inundation depths, taluka-wise impact counts, and human mortality numbers are **not recorded** in Section 3.1.

### 2.2 Documented Godavari Water Levels (PDF Page 22, Section 3.2.A & Page 15, Section 2.5)
Table `History of Major Flood to River Godavari` (`Water level of Godavri River in Mtrs.`, **p. 22**):

| Year | Documented River Level (m) | Status vs CWC Nanded Warning/Danger (`353.00` / `354.00` m)* |
| :---: | :---: | :--- |
| 1969 | `356.62` | Above CWC Danger Level (`+2.62 m`) |
| 1973 | `354.26` | Above CWC Danger Level (`+0.26 m`) |
| 1975 | `354.63` | Above CWC Danger Level (`+0.63 m`) |
| 1983 | `355.60` | Above CWC Danger Level (`+1.60 m`) |
| **2005** | **`355.70`** | **Above CWC Danger Level (`+1.70 m`)** |
| **2006** | **`357.10`** | **Highest listed flood; above CWC Danger Level (`+3.10 m`)** |
| 2016 | `352.10` | Below `353.00 m` CWC Warning Level *(compare with CWC Nanded `349.90 m` on `26-09-2016`)* |

*\*CWC official flood-forecasting thresholds for Nanded (`Warning Level = 353.00 m`, `Danger Level = 354.00 m` via `cwc.gov.in`). Note DDMP p. 22 does not name the exact gauge site for its historical table.*

Relevant river/project FRL/RBL reference points documented in **Section 2.5 (`Division : Nanded Irrigation Divn.Nanded`, PDF p. 15)** include:
- `Nanded Old Bridge`: **`340.500` m** *(matches CWC `Station="Nanded"` `RL_of_zeroGauge=340.5000` m)*
- `S.C.V.P. Nanded`: **`355.000` m**
- `Nanded Chaitanyanagar`: `-` (not listed)
- Nearby structures: `Amdura Barrage` (`343.500 m`), `Purna river bridge` (`358.000 m`), `Gangakhed River` (`363.000 m`), `Digras Barrage` (`366.000 m`), `Dhalegaon River Bridge` (`386.570 m`), `Lower Manar project` (`393.890 m`), `Siddheshwar Project` (`413.260 m`), `Yeldari project` (`461.890 m`), `Jayakwadi Project` (`463.906 m`).

Major rivers listed in **Section 3.2.A (p. 22)**: Godavari, Painganga, Lendi, Manjara, Manar, and Kayadhu. District normal annual rainfall is listed as **`956 mm`** concentrated in June–September (**p. 14, p. 21**).

### 2.3 Flood-Prone Urban & Rural Locations (PDF Pages 23–24)
Table `Flood affected areas (Blue/Red Line) and demarcation of shelter station` (**pp. 23–24**):

- **Nanded Urban (Total = 9 listed, p. 23):** Navghat, Chaufala, Brahmapuri, Gadipura, Mondha Ghat, Khadakpura, Kautha, Asarjan, Vasarni.
- **Nanded Rural (p. 23 header states `Total = 39`, with `39` rows on p. 23 + `7` continuation rows on p. 24 = `46` area-shelter mappings):**
  - *Page 23:* Vajegaon, Brahmanwada, Wangi, Injegaon, Punegaon, Rahegaon *(listed twice)*, Sidhanath, Gadegaon, Wadi Janji, Gangabet, Wahegaon, Vishnupuri *(listed twice)*, Kottirth *(listed twice)*, Naleshwar, Sayal, Nasratpur, Khadkut, Hussapur, Taroda Bu, Taroda Khu, Nerali, Bondhar T/F Nerli, Chimegaon, Sangavi Bu, Mujampeth, Kakandi, Kiki, Vadi P., Pimplegaon M, Fattepur, Limbgaon, Rahati Bu, Thugaon, Sugaon Kh., Sugaon Bu, Waghi.
  - *Page 24 (Nanded Rural continuation):* Marlak Bu., Talani, Khadki (Marlak), Nila, Kasarkheda, Ekdara, Chikhali Bu.
- **Mudkhed Tahsil (Total = 10, p. 24):** Aamdura, Wasari, Shankhtirth, Chil pimpari, Rohi Pimpalgaon, Saregaon, Dhanaj, Jawala Murar, Jawala Fatka, Mudkhed.
- **Aardhapur Tahsil (Total = 12, p. 24):** Mendhala Bu., Mendhala Kh., Khadki, Shelgaon Bu, Kautha, Bhogaon, Swargaon, Gunpur, Sangavi Khu, Devud Bu., Devud Kh, Loni Kh. & Bu.
- **Bhokar Tahsil (14 rows listed, no count header printed, p. 24):** Dhanora, Renapur, Diwashi Bu., Mahagaon, Kolgaon Bu., Kolgaon Khu, Lagdud, Ravangaon, Diwashi Kh., Matul, Pimpledhav, Bendri, Pakitanda, Nanda Khurd.

### 2.4 DDMP Internal Document Limitations Observed
- Contains internal census inconsistencies (`28,76,259` on p. 13 Sec 2.1 vs `3,361,292` on p. 13 Sec 2.3 and p. 14).
- Contains copied coastal Maharashtra boilerplate text (references to *"seashores"*, *"salt pan workers"*, *"Mumbai-Goa highway"*, *"casaurina trees along the coast"*, and *"Port Office"* on pp. 34–35, 69, 85).
- Flood-zone tables enumerate villages and shelters, **not** historical event logs with flood dates.

---

## 3. CWC Station Investigation (NWDP / NWIC)

### 3.1 CSV Download Availability & Schema
Both target resources under package `river-water-level-manual-hourly-cwc-subernarekha` (*"River Water Level (Manual - Hourly), Central Water Commission (CWC)"*) provide **direct, unauthenticated HTTP 200 CSV downloads** as well as active CKAN `datastore_search` JSON endpoints (note `datastore_search_sql` is disabled):

- **`1991–2020` CSV:** `475,908,282` bytes (`~453.9 MiB`), `2,733,269` total basin rows (`datastore_contains_all_records_of_source_file=true`).
- **`2021–2025` CSV:** `522,869,684` bytes (`~498.6 MiB`), `2,973,089` rows currently indexed in DataStore (`datastore_contains_all_records_of_source_file=false` — full CSV verification required before Phase 2B ingestion).

**Verified Exact 23 CSV Columns:**
`SlNo`, `Station`, `Agency`, `State LGD Code`, `State`, `District LGD Code`, `District`, `Tehsil`, `Block`, `Village`, `River`, `Basin`, `Tributary`, `Subtributary`, `SubSubtributary`, `Local River`, `Latitude`, `Longitude`, `Is_DischargeDataAvailable`, `RL_of_zeroGauge`, `MeanSeaLevel`, `Data Acquisition Time`, `River Water Level Manual Hourly (meter)`.

- **Measurement Units & Format:** Meters (`m`), reported as water surface elevation referenced to Mean Sea Level (`m MSL` at `Nanded`, e.g., `340.50 m` zero-gauge -> readings `340.50–353.92 m`), NOT relative river depth above bed. Timestamps use `DD-MM-YYYY HH:MM` without explicit timezone offset.
- **Critical Schema Finding:** Although `Is_DischargeDataAvailable` reads `"Yes"` on Nanded records, **no river discharge column exists in either CSV**.

### 3.2 Nanded District Stations Found (`District = "Nanded"`, LGD Code `485`)

Five distinct CWC stations exist in `District="Nanded"` across both `1991–2020` (`116,648` district rows) and `2021–2025` (`105,964` district rows):

| Station | Tehsil | River / Tributary | Coordinates (Lat, Lon) | `RL_of_zeroGauge` (m) | `MeanSeaLevel` (m) | Rows (`1991–2020`) | Rows (`2021–2025` DS) | `2005` Rows | `2006` Rows | `2016` Rows |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`Nanded`** | NANDED | Godavari (`-`) | `19.1500, 77.3100` | `340.5000` | `340.50` | **`32,418`** *(2014–20 only)* | **`21,284`** | **`0`** | **`0`** | `4,910` |
| `Yelli` | NANDED | Godavari (`-`) | `19.0353, 77.4667` | `331.3000` | `331.30` | `22,590` | `21,256` | `96` | `57` | `4,386` |
| `Betmogra` | NANDED | Godavari / Maner | `18.7122, 77.5250` | `347.5000` | `0` | `22,024` | `21,107` | `83` | `73` | `2,946` |
| `Degloor` | NANDED | Godavari / Manjira | `18.5456, 77.5775` | `352.0000` | `352.00` | `32,552` | `21,154` | `0` | `0` | `4,898` |
| `Rui` | HADGAON | Godavari / Pranhita* | `19.5414, 77.5778` | `390.5000` | `400.00` | `7,064` | `21,163` | `0` | `0` | `0` |

*\*Sub-basin classification recorded verbatim from CWC CSV metadata (`Rui` displays inconsistent `RL_of_zeroGauge=390.50` vs `MeanSeaLevel=400.00`; `Betmogra` displays `MeanSeaLevel=0`).*

### 3.3 Why 2005–2006 Cannot Be Studied from These CWC Records
- **Zero `Nanded` City coverage in 1991–2013:** Year-by-year queries confirm `Station="Nanded"` has **`0` rows for every year 1991–2013** (and **`0` rows in `1961–1990`**), beginning only in **2014** (`2014: 3,806`, `2015: 4,327`, `2016: 4,910`, `2017: 5,975`, `2018: 5,179`, `2019: 3,869`, `2020: 4,352`, `2021–2025: 4,057–4,311/yr`).
- **Pre-2014 Nanded District sparseness (`Yelli` & `Betmogra`):** Across the entire `1991–2013` span, all Nanded District stations combined hold only `33–247` rows/year (`2005: 179`, `2006: 130`), compared with `7,829–21,623` rows/year during `2014–2020`.
- Inspection of all 2005–2006 rows at `Yelli` and `Betmogra` shows only a handful of disconnected dates (e.g., `01-08-2005`, `23-08-2005`, `11-12-2005`, `11-05-2006`, `11-06-2006`, `23-08-2006`), reaching `346.35 m` at `Yelli` on `11-06-2006`. These fragments are unusable for continuous supervised time-series modeling.

### 3.4 Cadence, Gauge Datum & Recent High-Water Events (`2014–2025`)
- **Seasonal Observation Frequency:** Inspection of `Station="Nanded"` in `2016` (`4,910` rows) reveals a **two-regime manual schedule**:
  - **Lean / non-monsoon months (`Nov–May`):** `55–207` readings/month concentrated at **3 fixed hours/day (`08:00`, `13:00`, `18:00`)** (`534–541` annual hits at those hours vs `156–158` at other hours).
  - **Monsoon flood season (`Jun–Oct`):** Continuous **hourly observations (`808–837` rows/month)** covering ~24 readings/day.
- **Verified Quality Issues Found:**
  - `Nanded` (`2016`) contains **duplicate timestamps** in raw data (e.g., `26-09-2016 08:00` recorded twice at `349.85 m`).
  - `Nanded` (`2016`) peaked at **`349.90 m`** (`26-09-2016 11:00`), whereas DDMP p. 22 lists `2016 = 352.10 m` — a **`2.20 m` discrepancy** showing DDMP p. 22 likely draws from a distinct gauge or barrage site (e.g., `S.C.V.P. Nanded`, `355.000 m`).
  - `Nanded` (`2021–2025`, `21,284` rows in DataStore) has `0` duplicates, `0` missing water-level cells, full 12-month coverage in 2025, and a verified peak of **`353.92 m` on `28-09-2025 07:00–10:00`** (above CWC's `353.00 m` Warning Level and `0.08 m` below its `354.00 m` Danger Level).

---

## 4. IMD Rainfall Investigation

Verified directly from Google Earth Engine Catalog (`https://developers.google.com/earth-engine/datasets/catalog/IMD_RAINFALL`):

- **Dataset ID:** `ee.ImageCollection("IMD/RAINFALL")` (Producer: India Meteorological Department, CRS Pune).
- **Temporal Availability:** `1900-12-31T03:00:00Z` to `2025-12-30T03:00:00Z` (1-day cadence; covers both `2005–2006` and `2014–2025`).
- **Band & Units:** `rainfall` in millimeters (**`mm`**), estimated catalog range `0` to `979.14 mm`.
- **Daily Measurement Window:** Each asset labeled `YYYYMMDD` represents **24-hour accumulated rainfall from `08:30 IST (03:00 UTC)` on `YYYYMMDD-1` to `08:30 IST (03:00 UTC)` on `YYYYMMDD`**.
- **Spatial Resolution & Method:** Regular **`0.25° × 0.25°`** grid (`27,830` m nominal pixel size) across Indian mainland (`6.375°N–38.625°N`, `66.375°E–100.125°E`), interpolated via Shepard's (1968) inverse-distance weighting from up to `6,955` quality-controlled rain gauges.
- **District Extraction Method:** Sample pixels covering Nanded District bounds (`18°15'–19°55'N`, `77°–78°25'E`) and/or upstream Godavari/Manjara/Purna basin polygons using Earth Engine (`reduceRegions` / pixel centroids matching CWC stations such as `(19.15, 77.31)`). Requires free Earth Engine registration for research/education/nonprofit use.
- **Gridded vs Station Limitations:**
  - `~27.8 km` pixels smooth localized intense storms and convective cloudburst peaks relative to point rain gauges.
  - Interpolation accuracy depends on time-varying active station counts near Nanded.
  - Strictly daily (`24h`) accumulation prevents sub-daily storm-intensity modeling unless paired with hourly gauge stage.
  - **Crucial hydrological caveat:** Nanded sits mid-basin on the Godavari downstream of **Jayakwadi, Majalgaon, Yeldari, and Siddheshwar** reservoirs; river levels at Nanded are heavily driven by **upstream catchment rainfall and dam releases**, not local Nanded grid-cell rainfall alone.

---

## 5. Geographic Coverage & Alignment

- **District Bounds (DDMP p. 13):** `18°15'` to `19°55'` N, `77°` to `78°25'` E (`10,502 km²`, `16` talukas).
- **CWC Gauge Footprint:** Covers central Nanded City (`Nanded`: `19.1500, 77.3100`), downstream mainstem (`Yelli`: `19.0353, 77.4667`), southern Maner/Manjira tributaries (`Betmogra`: `18.7122, 77.5250`; `Degloor`: `18.5456, 77.5775`), and northern Hadgaon (`Rui`: `19.5414, 77.5778`). Upstream Godavari/Purna stations outside Nanded District (e.g., in Parbhani, Jalna, Aurangabad, Beed) also exist in the basin-wide CWC CSV (`2.73M` / `2.97M` rows).
- **IMD Grid Overlay:** At `0.25°` (`~27.8 km`), roughly `12–16` grid cells intersect Nanded District, enabling spatially aligned pixel lookup for every CWC gauge coordinate as well as upstream sub-basin averages.

---

## 6. Data Quality and Missingness

- **DDMP (PDF):** No raw time series; `2005`/`2006`/`2016` table lacks gauge IDs, dates, and zero-gauge metadata; contains `39` vs `46` rural row-count labeling drift across pp. 23–24.
- **CWC Manual Hourly CSVs (`1991–2020`, `2021–2025`):**
  - Massive structural regime shift at **2014**: sparse non-continuous fragments pre-2014 (`0` rows at `Nanded` in `1991–2013`) vs continuous sub-daily/hourly series in `2014–2025`.
  - Seasonal observation cadence shift (`3` readings/day in Nov–May vs `24` readings/day in Jun–Oct) means raw row counts cannot be naively averaged without time-weighted daily aggregation.
  - Confirmed duplicate timestamps (`26-09-2016 08:00` at `Nanded`), missing/zeroed `MeanSeaLevel` on `Betmogra` (`0`), mismatched zero-gauge vs MSL metadata on `Rui` (`390.50` vs `400.00`), and missing actual discharge column despite `Is_DischargeDataAvailable="Yes"`.
  - `2021–2025` CKAN DataStore indexes a subset or snapshot (`datastore_contains_all_records_of_source_file=false`), so final validation MUST run against the full downloaded CSV checksum in Phase 2B rather than DataStore alone.
- **IMD (`IMD/RAINFALL`):** Mainland land-mask applied; active station count varies historically; `0.25°` aggregation smooths point extremes.

---

## 7. Licensing

| Source | License / Terms | Academic Non-Commercial Suitability | Key Obligations |
| :--- | :--- | :--- | :--- |
| **Nanded DDMP** | Official Government District Portal (`nanded.gov.in`) | Suitable for academic citation | Cite District Disaster Management Authority (DDMA), Collector Office Nanded |
| **CWC / NWDP CSVs** | CKAN metadata states **`Other (Open)`** (`Data Access Control: Public`, `license_url: None`) | Suitable for non-commercial academic use; **re-verify NWIC/NDSAP terms** | Cite Central Water Commission (CWC) / National Water Informatics Centre (NWIC), Ministry of Jal Shakti |
| **IMD Gridded Rainfall** | **Strict Non-Commercial** IMD CRS Pune terms via Google Earth Engine | **Permitted for non-commercial academic research only** | Commercial reproduction prohibited without competent authority permission; **must acknowledge IMD & cite Pai et al. (2014), `doi:10.54302/mausam.v65i1.851`**; accept no-warranty disclaimer |

---

## 8. Compatibility & Feasibility Comparison Table

### Source Comparison Matrix

| Source | Variables | Time Range Verified | Spatial Coverage | Format | License | Availability | Limitations | Verdict |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Nanded DDMP PDF** | Annual flood peaks (`m`), qualitative impact, river/dam FRL/RBL (`m`), urban/rural shelter tables | Historical flood years (`1969, 1973, 1975, 1983, 2005, 2006, 2016`); plan updated `2022-23` / `2025` | Nanded District (`16` talukas, urban + rural zones) | PDF (`98` pp.) | District Govt Public Portal | Direct HTTP 200 download verified | No event dates, no mortality/depth stats, unattributed flood-table gauge datum (`352.10` vs CWC `349.90` in 2016) | **PARTIALLY VERIFIED** |
| **CWC Godavari `1991–2020` (`Nanded` 2005–06 target)** | River Water Level (`m`), gauge metadata, lat/lon | `Nanded`: **`2014–2020`** only (`0` rows 1991–2013); `Yelli`/`Betmogra`: `57–96` rows in 2005–06 | 5 Nanded District gauges + Godavari basin | CSV (`453.9 MiB`) + CKAN API | `Other (Open)` (Public) | Direct HTTP 200 + full DataStore (`true`) | **Cannot study 2005–2006 event continuously**; duplicate timestamps; `3/day` vs `24/day` seasonal cadence; no discharge column | **PARTIALLY VERIFIED** *(2005–06 Nanded: **NOT AVAILABLE**; 2014–20: **VERIFIED**)* |
| **CWC Godavari Maharashtra `2021–2025`** | River Water Level (`m`), gauge metadata, lat/lon | `2021–2025` (`21,284` Nanded rows indexed, Jan–Dec) | 5 Nanded District gauges + Godavari basin | CSV (`498.6 MiB`) + CKAN API | `Other (Open)` (Public) | Direct HTTP 200 (`datastore_contains_all_records=false`) | DataStore incomplete vs raw CSV (`false`); no discharge column; naive `IST` timestamps | **PARTIALLY VERIFIED** |
| **CWC Discharge Variable** | `Is_DischargeDataAvailable` flag (`"Yes"`) | N/A | N/A | Metadata flag only | N/A | **No discharge values column in CSV** | Flagged `"Yes"`, absent from tabular schema | **NOT AVAILABLE** |
| **IMD Gridded Rainfall (`IMD/RAINFALL`)** | Daily 24h rainfall (`mm`) ending `08:30 IST` | `1900-12-31T03:00Z` to `2025-12-30T03:00Z` | Indian mainland (`0.25° × 0.25°`, `~27.8 km`) | Earth Engine `ImageCollection` | Non-commercial academic only (Pai et al., 2014) | Public catalog verified; extraction requires GEE auth | Coarse `~28 km` smoothing vs point gauges; daily accumulation; requires upstream catchment aggregation | **PARTIALLY VERIFIED** |

### Compatibility Findings (Alignment Assessment)

1. **Date & Time Compatibility:**
   - IMD daily totals accumulate **`08:30 IST (day t-1) -> 08:30 IST (day t)`**. CWC timestamps (`DD-MM-YYYY HH:MM`) represent IST wall-clock observations (using `08:00`, `13:00`, `18:00` in lean season and hourly in monsoon). Daily aggregation of CWC levels MUST be binned on the exact **`09:00 IST -> 08:00 IST` (or interpolated `08:30 IST`)** hydrological day to stay leak-free and aligned with IMD!
   - DDMP 2005–2006 lacks dates entirely and **cannot** be aligned row-by-row with daily rainfall or missing CWC `Nanded` observations.
2. **Geographic Compatibility:**
   - CWC gauge coordinates (`19.15, 77.31` etc.) align directly with IMD grid cells and DDMP taluka/river tables, provided **upstream Godavari & Purna/Manar stations + upstream catchment rainfall** are included rather than Nanded City's single grid cell alone.
3. **Rainfall vs River Level Compatibility:**
   - Strictly aligned only across **`2014–2025`** (`12` full monsoon seasons, `~4,380` days).
4. **Confirmed Flood Observation Gap (Critical Scientific Constraint):**
   - **Rainfall (`IMD`) is NOT a flood label.**
   - Neither IMD nor CWC CSVs contain confirmed community inundation/damage labels.
   - To avoid circular or fabricated targets in Phase 2B, modeling targets for `2014–2025` must be framed honestly and explicitly as either:
     1. **Hydrological Stage Threshold Exceedance** using official CWC operational alert/warning/danger benchmarks at `Nanded` (`>= 353.00 m` Warning Level / `>= 354.00 m` Danger Level — noting `2025` hit `353.92 m`, while extreme flood years `2005–2006` occurred prior to station coverage), **OR**
     2. **Historical Flood-Event Validation Labels** restricted strictly to documented disaster dates corroborated by official relief/damage bulletins (never inferred solely from heavy rain).

---

## 9. Recommended Next Steps (Contingent on Approval)

1. **Do NOT use `2005–2006` as the primary ML training dataset** — retain `2005 (355.70 m)` and `2006 (357.10 m)` in documentation and validation narratives as **historical extreme benchmarks** from the Nanded DDMP (pp. 21–22).
2. **Adopt `2014–2025` Nanded & Upstream Godavari Basin Cohort for Phase 2B:**
   - Download & verify SHA-256 checksums of CWC `rwl_manual_hr_cwc_006_1991_2020.csv` (filtering `2014–2020` for Nanded + key upstream CWC gauges such as `Yelli`, `Degloor`, `Betmogra`, `Rui`, plus upstream Parbhani/Jalna gauges) and `rwl_manual_hr_cwc_006_2021_2025.csv`.
   - Register/use non-commercial Google Earth Engine access to export `IMD/RAINFALL` daily spatial aggregates over both **Nanded District** and the **upstream Upper/Middle Godavari sub-basin** (`2014–2025`), citing Pai et al. (2014).
   - Search official Maharashtra Relief & Rehabilitation / CWC annual flood reports for documented **2014–2025 flood event dates** in Nanded (including September 2016 and September 2025) so hydrological peaks (`353.92 m` on `28-09-2025`) are cross-validated against ground-truth impact records before modeling.
3. **Pass All Extracted Tables Through Phase 1.1 Validation (`validate_real_flood_dataset`):**
   - Deduplicate raw CWC timestamp duplicates (`26-09-2016 08:00`) explicitly in a reproducible `processed/` build script while keeping `raw/` CSVs untouched with SHA-256 manifests (`is_synthetic=false`, `test_only=false` only after verification).

---

## 10. Unresolved Questions for Human Review Before Phase 2B

1. **Target Definition Policy:** Should the CrisisMind 3.1 Nanded real-world model target **CWC hydrograph/threshold exceedance** (`e.g., water level >= Warning Level 353.00 m` or continuous water-level surge prediction `m MSL` over 2014–2025), or do we wait until corroborated post-2014 ground-truth district flood-impact dates are sourced from official relief bulletins?
2. **Upstream Dam & Release Data:** Jayakwadi (`463.906 m`), Yeldari (`461.890 m`), Siddheshwar (`413.260 m`), and Vishnupuri (`355.000 m`) upstream releases strongly govern Nanded flooding (DDMP p. 15). Should Phase 2B also audit Maharashtra WRD / India-WRIS reservoir storage & outflow datasets for upstream gates, or treat their absence as an explicit model limitation?
3. **Gauge Datum Clarification:** Should District Administration / CWC Nanded (`02462-262566`, DDMP p. 92) documentation be consulted to confirm which specific gauge/barrage corresponds to DDMP p. 22's `352.10 m` (2016) vs CWC's `349.90 m` (`26-09-2016` at `19.15, 77.31`)?
4. **External GEE Access:** Does the team have an active non-commercial Google Earth Engine account (or prefer direct IMD Pune NetCDF/binary gridded download from `imdpune.gov.in`) for extracting the `2014–2025` daily rainfall grids?
