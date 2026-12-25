# CRISISMIND 3.1 — PHASE 2G: REAL-WORLD HYDROLOGICAL DATA EXPANSION REPORT

**Completion Date:** 2026-12-12
**Target Basin / Station:** Godavari Basin upstream of CWC `Nanded` (`19.1500°N, 77.3100°E`, `RL_of_zeroGauge = 340.5000 m`)
**Phase 2G Isolation Directory:** [`backend/data/real_world/phase2g/`](backend/data/real_world/phase2g/)
**Acquisition Script:** [`backend/scripts/acquire_phase2g_hydrology_v31.py`](backend/scripts/acquire_phase2g_hydrology_v31.py)
**Source Register:** [`backend/data/real_world/phase2g/source_register.csv`](backend/data/real_world/phase2g/source_register.csv)
**Data Availability Audit:** [`backend/data/real_world/phase2g/data_availability.json`](backend/data/real_world/phase2g/data_availability.json)

---

## Executive Decision: **`GO_WITH_STRICT_LIMITATIONS` for Experimental Phase 2H**

**Conclusion:** Yes — **enough authentic real-world upstream hydrological inputs have now been acquired and checksum-verified across `2014–2025` to justify a controlled, offline Phase 2H multi-input ablation experiment** against Phase 2F's univariate baseline (`Train 2014–2022` / `Val 2023` / `Test 2024–2025`), provided Phase 2H cleans upstream decimal/datum anomalies without silent fabrication and retains explicit disclosure that **Vishnupuri/Jayakwadi dam gate outflows** and **0.25° IMD gridded rainfall** remain unavailable.

---

## 1. Source Audit & Phase 2G Classification Summary (`13` Evaluated Sources)

### A. Acquired Sources (`ACQUIRED_WITH_LIMITATIONS` — `7` entries)

1. **CWC Maharashtra Manual Daily Rainfall (`1991–2020` & `2021–2025`, `Other (Open)`):**
   - Raw files saved cleanly to `phase2g/raw/`:
     - `rainfall_manual_daily_cwc_mh_1991_2020.csv`: `19,790,184` bytes, `SHA-256: b4e85a8401962eb17ad0ea3b6443f582bbf0f52c92de3a34b05988b0271d7310` (`220,940` total state rows scanned with 2021–2025 split)
     - `rainfall_manual_daily_cwc_mh_2021_2025.csv`: `12,454,189` bytes, `SHA-256: ac9b2321075160cfbaff98ae9a8f317d4989d99edac504a26b932f43fb5b61de`
   - Derived catchment extract [`cwc_godavari_station_daily_rainfall_2014_2025.csv`](backend/data/real_world/phase2g/processed/cwc_godavari_station_daily_rainfall_2014_2025.csv): **`8,442` rows** (`1,580,164` bytes, `SHA-256: 5f9cce63198000b44d89b53d32c042e21851ee2c98b13310b497947b7d3bd7b4`), units `mm`, timestamp `DD-MM-YYYY 08:30 IST`:
     - `Dhalegaon` (`2,004` rows, `1,849` unique dates, `47` conflicts), `Nanded` (`1,505` rows, `1,313` unique, `8` conflicts), `Gangakhed W/L Station` (`1,237`), `Purna` (`1,168`), `G.R.BRIDGE` (`1,022`), `Zari` (`930`), `Jaikwadi Dam` (`576`).
     - *Limitation:* CWC station daily rainfall logs predominantly rainy days (`~13–45%` of calendar days across 2014–2025) and contains duplicates/conflicts; unlogged dates must NOT be naively converted without documenting agency reporting semantics.

2. **CWC Maharashtra Manual Daily River Discharge (`2001–2025`, `Other (Open)`):**
   - Raw file: `river_discharge_manual_daily_cwc_mh_2001_2025.csv` (`49,160,379` bytes, `SHA-256: d8c01bd33edc2caff192d162c3a98ced45aff5b6be91f46af8917da5213b9b9b`).
   - Derived extract [`cwc_godavari_daily_discharge_2014_2025.csv`](backend/data/real_world/phase2g/processed/cwc_godavari_daily_discharge_2014_2025.csv): **`13,329` rows** (`2,464,307` bytes, `SHA-256: 89523bdb860016471143737e82727e0e14b30b4c3493494813b78e543c558cff`), units `m3/sec`, timestamp `DD-MM-YYYY 08:00/08:30 IST`:
     - `Nanded` (`3,053` rows, `5` conflicts, **contains extreme outlier `max = 2,576,385.0 m³/s`**), `G.R.BRIDGE` (`2,814` rows, `max = 9,100.0`), `Zari` (`2,705` rows, `max = 1,500.0`), `Purna` (`2,650` rows, `Basin == "Godavari"` disambiguated from Tapi `Purna`, `max = 3,230.445`), `Dhalegaon` (`2,107` rows, `max = 10,838.398`).
     - `Gangakhed W/L Station`, `Jaikwadi Dam`, and `Vishnupuri` have **`0` rows** in this discharge CSV.

3. **Upstream CWC Hourly River Water Level (`2014–2025` Extracted from Untouched Phase 2B Raw CSVs):**
   - Derived extract [`cwc_godavari_upstream_hourly_stage_2014_2025.csv`](backend/data/real_world/phase2g/processed/cwc_godavari_upstream_hourly_stage_2014_2025.csv): **`308,100` rows** (`65,177,861` bytes, `SHA-256: 62cb21867674ff71d305d2197da98a89a71ba365ea057b3f1522889a1c6137cc`), units `m MSL` (mixed-datum/decimal issues noted):
     - **`Dhalegaon`** (`Parbhani`, `19.1997°N, 76.3664°E`, `RL=383.9000 m`): `52,570` rows (`50,546` unique, only `46` conflicts, **`0` below zero-gauge**, range `383.90–398.22 m`) -> **cleanest upstream predictor** (`30–42h` physical flood-wave lead before Nanded).
     - `Gangakhed W/L Station` (`52,457` rows, `241` conflicts, range `346.75–1823.75 m`), `G.R.BRIDGE` (`42,837` rows, `184` conflicts, range `364.00–6214.00 m`), `Purna` (`53,436` rows, `104` conflicts, **`3,688` below zero-gauge rows `-641.00..358.00 m`**), `Zari` (`53,451` rows, `197` conflicts, `19` below zero-gauge), `Jaikwadi Dam` (`53,349` rows, `279` conflicts, `zg=0.0`, decimal corruptions `0.305–46390.566 m`).

4. **Maharashtra SW Telemetry Hourly Rainfall (`2021–2025` cataloged):** `Nanded Nagapur_1` (`24,773` hits in `2021–2025`), NOT downloaded because `1991–2020` lacks Nanded telemetry (`0` hits) and would break the `2014–2022` training window.

### B. Blocked, Unavailable, or Excluded Sources

- **`SOURCE_VERIFIED_ACCESS_BLOCKED` (`2`):**
  1. `IMD/RAINFALL` (`0.25°` GEE grid): `earthengine-api` SDK and GEE credentials absent locally.
  2. `IMD Pune 0.25° NetCDF/Bin` (`https://www.imdpune.gov.in/cmpg/Griddata/Rainfall_25_NetCDF.html`): blocked by `SSL: CERTIFICATE_VERIFY_FAILED` (missing local Indian government root CA; TLS bypass prohibited).
- **`SOURCE_NOT_FOUND` (`2`):**
  1. `Vishnupuri Dam (S.C.V.P. Nanded)` continuous gate-discharge/release CSV: `0` records across NWDP CKAN (`vishnupuri=0`, CWC Discharge `0`, SCADA `0`); official WRD portal publishes daily storage summaries/press notices rather than machine CSV gate flows. Press gate counts are **never** converted into invented discharge numbers.
  2. `Jayakwadi Dam` continuous outflow discharge CSV: hourly water stage exists in CWC RWL (`Jaikwadi Dam`), but `0` measured reservoir outflow rows exist in CWC Daily Discharge or NWDP SCADA.
- **`NOT_HYDROLOGICALLY_RELEVANT` (`2`):**
  1. NWDP `Rainfall DistrictWise Daily IMD`: covers only **`2026-08-19` to `2026-12-11`** (`114` DataStore hits for Nanded) — does NOT overlap `2014–2025`.
  2. Downstream & neighboring gauges: **`Yelli`** (lagged Nanded by `+1h` in 2016/2021, `+13h` in 2024, `+10h` in 2025 — target leakage), **`Betmogra`** (Maner downstream), **`Degloor`** (Manjira downstream), **`Rui`** (northern Pranhita sub-basin). All strictly excluded.

---

## 2. Hydrological Alignment & Physical Travel-Time Verification

- **Verified Flood-Wave Peak Progression (CWC Upstream -> Nanded -> Downstream Yelli):**
  - **Sept 2016:** `Dhalegaon` (`2016-09-24 18:00`, `394.18 m`) -> `Purna` (`26-09 01:00`, `363.85 m`) -> `Gangakhed` (`26-09 02:00`, `372.44 m`) -> **`Nanded` (`26-09 11:00`, `349.90 m`)** -> `Yelli` (`26-09 12:00`, `+1h` downstream).
  - **Sept 2021:** `Dhalegaon` (`29-09 01:00`, `397.19 m`) -> `Gangakhed` (`29-09 12:00`, `373.90 m`) -> **`Nanded` (`30-09 10:00`, `353.10 m`)** -> `Yelli` (`30-09 11:00`, `+1h` downstream).
  - **Sept 2024:** `Zari` (`02-09 22:00`), `Dhalegaon` (`03-09 04:00`), `G.R.BRIDGE` (`03-09 05:00`) -> **`Nanded` (`03-09 06:00`, `353.64 m`)** -> `Purna` (`03-09 13:00`) -> `Yelli` (`03-09 19:00`, `+13h` downstream).
  - **Sept 2025:** `Dhalegaon` (`24-09 05:00`, `398.22 m`), `Jaikwadi` (`24-09 15:00`, `463.94 m`), `Gangakhed` (`25-09 02:00`, `375.49 m`) -> **`Nanded` (`28-09 10:00`, `353.92 m`)** -> `Yelli` (`28-09 20:00`, `+10h` downstream).
- **Timezone & Causal Alignment Rule for Phase 2H:** All CWC datasets use naive `Asia/Kolkata (IST, UTC+05:30)`. Any `08:30 IST` daily rainfall or daily discharge stamped on date `D` MUST only enter features for forecast origins `t >= D 08:30:00` (using only strictly past/origin timestamps).

---

## 3. Validation, Tests & Preservation Results

- **New Phase 2G Test Suite (`4` tests):** [`backend/tests/test_phase2g_hydrology_expansion_v31.py`](backend/tests/test_phase2g_hydrology_expansion_v31.py) verifying source register schema, all raw/derived SHA-256 checksums, `Yelli`/downstream exclusion, `Godavari` basin disambiguation (`Purna` vs Tapi `DHUPESHWAR`), and blocker honesty.
- **Full Regression Suite Verification:** Run across Phase 2G, 2F, 2E, 2D, 2C, Phase 1.1, and CrisisMind 3.0 ML suites after final file creation.
- **Raw & CrisisMind 3.0 Protection:** Phase 2B raw CWC CSVs (`475.9 MB` & `522.9 MB`), Phase 2C–2F artifacts, and all 9 CrisisMind 3.0 protected files remain untouched (`git diff --name-only` is empty).
