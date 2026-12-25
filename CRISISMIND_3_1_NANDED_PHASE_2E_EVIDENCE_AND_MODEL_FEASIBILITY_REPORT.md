# CRISISMIND 3.1 — PHASE 2E: REAL-WORLD EVIDENCE VALIDATION & MODEL FEASIBILITY ASSESSMENT

**Assessment Date:** 2026-12-12
**Region:** Nanded District, Maharashtra (Godavari River Basin)
**Machine-Readable Event Review:** [`backend/data/real_world/events/nanded_event_evidence_review.csv`](backend/data/real_world/events/nanded_event_evidence_review.csv)
**Target Feasibility Assessment:** [`backend/data/real_world/events/nanded_model_target_feasibility.json`](backend/data/real_world/events/nanded_model_target_feasibility.json)
**Literature Survey:** [`backend/data/real_world/events/nanded_literature_survey.csv`](backend/data/real_world/events/nanded_literature_survey.csv)

---

## Executive Verdict

- **Overall CrisisMind 3.1 Supervised Flood-Impact / District Risk Verdict:** **`MORE_DATA_REQUIRED`**
- **Explicit Sub-Target Distinction:**
  1. **Target 1 — Short-Term CWC River-Stage Forecasting (`t+1h` to `t+24h`, numeric `m MSL`):** **`READY_WITH_LIMITATIONS`** *(experimental autoregressive time-series baseline feasible on `50,889` clean `2014–2025` Nanded observations, strictly without claiming operational flood warning or community inundation prediction, because rainfall and upstream reservoir releases are missing)*.
  2. **Target 2 — River-Stage Threshold Exceedance (`>= 353.00 m` Warning / `>= 354.00 m` Danger):** **`MORE_DATA_REQUIRED`** *(`0` hours `>= 354.00 m` Danger Level; only `65` hours across `3` episodes `>= 353.00 m`)*.
  3. **Target 3 — Localized Community Flood-Impact Classification (`0/1`):** **`NOT_SUITABLE_FOR_SUPERVISED_TRAINING`** *(only `5` post-2014 impact episodes spanning heterogeneous Godavari, tributary, and urban pluvial mechanisms without paired IMD rainfall, tributary gauges, or daily non-flood controls)*.
  4. **Target 4 — District Spatial Flood Susceptibility Mapping:** **`NOT_SUITABLE_FOR_SUPERVISED_TRAINING`** *(zero DEM, slope/drainage rasters, LULC, or georeferenced SAR inundation polygons acquired)*.

---

## 1. Event-by-Event Evidence Re-Assessment (`12` Events)

Re-assessing every record from Phase 2D (`nanded_flood_event_evidence.csv` and `nanded_event_source_register.json`) strictly against primary documentary scope, date precision, hydrological mechanism, and CWC `Station="Nanded"` alignment:

| Event ID | Documented Dates | Mechanism / Water Body | Phase 2D Class | Phase 2E Re-Assessment | CWC Nanded Alignment (`m MSL`) | ML Impact Label Suitable? | Key Documentary Limitation |
| :--- | :--- | :--- | :--- | :--- | :--- | :---: | :--- |
| `NANDED_HIST_1969` | `1969` (undated) | River Godavari (unattributed gauge) | `UNVERIFIED_EVENT_CANDIDATE` | **`INSUFFICIENT_EVIDENCE`** | Out of CSV range (`0` rows) | `False` | Bare annual figure (`356.62 m`) on DDMP p. 22; no date, gauge, datum, or impact log |
| `NANDED_HIST_1973` | `1973` (undated) | River Godavari (unattributed gauge) | `UNVERIFIED_EVENT_CANDIDATE` | **`INSUFFICIENT_EVIDENCE`** | Out of CSV range (`0` rows) | `False` | Bare annual figure (`354.26 m`); no date, gauge, datum, or impact log |
| `NANDED_HIST_1975` | `1975` (undated) | River Godavari (unattributed gauge) | `UNVERIFIED_EVENT_CANDIDATE` | **`INSUFFICIENT_EVIDENCE`** | Out of CSV range (`0` rows) | `False` | Bare annual figure (`354.63 m`); no date, gauge, datum, or impact log |
| `NANDED_HIST_1983` | `1983` (undated) | River Godavari (unattributed gauge) | `UNVERIFIED_EVENT_CANDIDATE` | **`INSUFFICIENT_EVIDENCE`** | Out of CSV range (`0` rows) | `False` | Bare annual figure (`355.60 m`); no date, gauge, datum, or impact log |
| `NANDED_HIST_2005` | `2005 Jul–Aug` | Godavari & district rivers | `VERIFIED_OFFICIAL_EVENT` | **`CONFIRMED_OFFICIAL_IMPACT`** | Out of CSV range (`0` Nanded rows) | `False` | DDMP Sec 3.1.A confirms losses & `355.70 m`, but exact dates & CWC hourly series missing |
| `NANDED_HIST_2006` | `2006-08-06` | River Godavari (CWC Nanded HFL) | `VERIFIED_OFFICIAL_EVENT` | **`CONFIRMED_OFFICIAL_IMPACT`** | `0` NWDP hourly rows (`357.10 m` CWC HFL) | `False` | Exact federal HFL confirmed (`06/08/2006 = 357.10 m`), outside `2014–2025` hourly CSV |
| `NANDED_2016_09_CANDIDATE` | `2016-09-25` to `10-02` | Godavari mainstem & Manjira/Maner tributaries | `UNVERIFIED_EVENT_CANDIDATE` | **`OFFICIAL_WARNING_ONLY`** | `349.90 m` (`26-09-2016`, `-3.10 m` vs Warning) | `False` | Primary federal doc (`pib.gov.in`) is warning only; `352.10` vs `349.90` unresolved; no 2016 Nanded City relief PDF |
| `NANDED_2021_08_09` | `2021-08` to `09-30` | Godavari / Vishnupuri Dam & monsoon rains | `VERIFIED_OFFICIAL_EVENT` | **`CONFIRMED_OFFICIAL_IMPACT`** | `353.10 m` (`30-09-2021`, `>= 353.00 m`) | `False` | `nanded.gov.in` compensation covers 2-month agricultural crop window, not exact hourly flood dates |
| `NANDED_2023_07` | `2023-07` (`~20–28 Jul`) | Urban stormwater drainage & `Bellori Nala` (Kinwat) | `VERIFIED_OFFICIAL_EVENT` | **`CONFIRMED_OFFICIAL_IMPACT`** | `345.13 m` (`28-07-2023`, `-7.87 m` vs Warning) | `False` | Month-level urban household relief notice; proves pluvial/nala damage unrelated to Godavari Old Bridge |
| `NANDED_2024_09` | `2024-09-01` to `09-07` | Godavari & Asna Rivers / urban drainage | `VERIFIED_OFFICIAL_EVENT` | **`CONFIRMED_OFFICIAL_IMPACT`** | `353.64 m` (`03-09-2024`, `>= 353.00 m`) | `False` | Coherent 7-day municipal house/destitution beneficiary window; lacks ward extent polygons & IMD rain |
| `NANDED_2025_08` | `2025-08-18` to `08-19` | `Lendi River` / Dam (`Mukhed`) & city cloudburst | `VERIFIED_OFFICIAL_EVENT` | **`CONFIRMED_OFFICIAL_IMPACT`** | `348.42 m` (`18-08-2025`, `±6 m` step flags) | `False` | PIB Army/SDRF rescue in Mukhed + `nanded.gov.in` city house-damage list; tributary/cloudburst mechanism |
| `NANDED_2025_09` | `2025-09-20` to `09-29` | Godavari & Asna Rivers / 16 gates Vishnupuri | `CORROBORATED_MULTI_SOURCE_EVENT` | **`CORROBORATED_MULTI_SOURCE_IMPACT`** | **`353.92 m`** (`28-09-2025`, dataset max) | `False` | Strong CWC exceedance + *The Hindu*/`TOI`/`Sphere India` corroboration; direct `nanded.gov.in` Sept-25 PDF unarchived |

*Crucial Audit Finding:* Re-assessment reveals that **all `12` events remain `suitable_as_ml_flood_impact_label = False`** as direct supervised flood-impact targets without spatial/date refinement and exogenous rainfall/dam features, because pre-2014 events lack CWC hourly records, `2016-09` is warning-only/unverified for mainstem city impact, `2021-08/09` and `2023-07` are multi-month/monthly relief summaries, and `2023-07` / `2025-08` occurred on tributaries/urban drains rather than Godavari Old Bridge overbank exceedance.

---

## 2. CWC Multi-Station Suitability & Discrepancy Audit

### A. Five Nanded District CWC Stations (`2014–2025` Verified Coverage)

| CWC Station | Rows (`2014–25`) | Coordinates | `RL_of_zeroGauge` / `MeanSeaLevel` (m) | Hydrological Position Relative to Nanded City | Modeling Suitability |
| :--- | :---: | :---: | :---: | :--- | :--- |
| **`Nanded`** | `53,702` (`50,889` clean analysis rows) | `19.1500°N, 77.3100°E` | `340.5000` / `340.50` *(consistent with DDMP p. 15 Old Bridge)* | Target mainstem station below `S.C.V.P. Vishnupuri` | **Clean core series** (`44,203` 1h pairs; `41,234` 24h windows) once Phase 2C conflicts (`646`), mixed datum (`61`), and step spikes (`10`) are excluded |
| `Yelli` | `42,322` | `19.0353°N, 77.4667°E` | `331.3000` / `331.30` | **Downstream** of Nanded (`+1h` lag on `26-09-2016`) | **Target leakage risk if used to predict `Nanded`**; valid only as downstream target or independent check |
| `Degloor` | `53,706` | `18.5456°N, 77.5775°E` | `352.0000` / `352.00` | Southern **Manjira** tributary (joins downstream) | Tributary monitoring only; cannot force upstream Nanded Old Bridge |
| `Betmogra` | `42,018` | `18.7122°N, 77.5250°E` | `347.5000` / **`0` (defective metadata)** | Southern **Maner** tributary | Tributary only; metadata has `MeanSeaLevel=0` |
| `Rui` | `28,227` (`2019–25` only) | `19.5414°N, 77.5778°E` | `390.5000` / **`400.00` (`9.5 m` mismatch)** | Northern Hadgaon (**Pranhita/Painganga** sub-basin) | Incomplete span (`2019–25`) + unresolved `390.50 vs 400.00` datum mismatch |

### B. Threshold Exceedance & Unresolved Discrepancies
1. **September 2016 `352.10 m` (DDMP p. 22) vs `349.90 m` (CWC `Nanded`, `26-09-2016 11:00`):** **`2.20 m` discrepancy remains UNRECONCILED.** DDMP p. 22 names neither gauge nor datum (`352.10` sits near upstream `S.C.V.P. Vishnupuri FRL = 355.000 m`), whereas CWC `Nanded Old Bridge` (`RL=340.50 m`) reached `349.90 m` and downstream `Yelli` corroborated that crest `+1h` later (`346.22 m` at `12:00`).
2. **25 September 2016 Conflicting CWC Records:** Cleanly verified inside `cwc_nanded_2014_2025_cleaned.csv`: `08:00` (`343.32` vs `348.8`), `13:00` (`343.47` vs `348.85`), `18:00` (`343.64` vs `349.1`) split the 24h series from the 3×/day manual entries; preserved unaveraged and excluded from model analysis.
3. **Warning Level Discrepancy (`351.00 m` vs `353.00 m`):** Official CWC Flood Forecasting SOP (`cwc.gov.in`) defines `Warning Level` normally as `Danger Level - 1.0 m` -> `354.00 - 1.00 = 353.00 m` (matching official CWC Godavari basin tables). One CWC web summary and September 2025 media (*The Hindu*) cited `351.00 m` (`3.0 m` below Danger Level). Across clean CWC Nanded records (`50,889` rows):
   - **`>= 351.00 m`:** `312` hours across `18` dates (`4` episodes)
   - **`>= 353.00 m`:** `65` hours across `6` dates (`3` episodes: `2021-09`, `2024-09`, `2025-09`)
   - **`>= 354.00 m`:** `0` hours (`0` dates)

---

## 3. Data Availability & Real-World Suitability Matrix

| Variable / Source | Status | Coverage & Resolution | Limitations / Action Required |
| :--- | :--- | :--- | :--- |
| **CWC Nanded Stage (`m MSL`)** | **READY (Cleaned, Phase 2C)** | `2014-01-23` to `2025-12-31`, `50,889` clean rows (`44,203` 1h pairs) | Missing `2014` (`165d`) & `2019` (`89d`); non-monsoon `3×/day`; zero discharge column |
| **Upstream Mainstem CWC Stations (`Gangakhed`, `Dhalegaon`, `Purna`)** | **NOT YET EXTRACTED** | Available in raw `rwl_manual_hr_cwc` CSVs outside `District="Nanded"` | Must inspect & extract upstream Parbhani/Beed/Jalna gauges before hydrologic routing |
| **IMD Gridded Rainfall (`IMD/RAINFALL`)** | **`SOURCE_VERIFIED_ACCESS_BLOCKED`** | `0.25° × 0.25°`, daily `08:30–08:30 IST`, `mm` (`1901–2025`) | Blocked locally (`earthengine-api` & GEE auth missing); install SDK & authorize GEE (or acquire `imdpune.gov.in` grids) |
| **Upstream Dam Outflows (`Vishnupuri S.C.V.P.`, `Jayakwadi`, `Yeldari`, `Siddheshwar`)** | **MISSING** | Gate releases (`2.07–2.77 lakh cusecs` in Sept 2025) drive city floods | Require Maharashtra WRD / India-WRIS daily/hourly outflow series |
| **Asna & Lendi Tributary Stage / Urban Drainage** | **MISSING** | `2023-07` & `2025-08` floods bypassed `Nanded Old Bridge` | Need tributary gauges / municipal drainage telemetry |
| **DEM / Terrain & LULC (`SRTM`/`CartoDEM`)** | **MISSING** | Required for spatial susceptibility (`Target 4`) | Acquire open Copernicus/SRTM `30 m` DEM & LULC rasters |
| **Sentinel-1 SAR Flood Extent (`2014–2025`)** | **MISSING** | Objective monsoon inundation polygons during cloud cover | Extract Sentinel-1 SAR / NRSC Bhuvan overlays for `2021`, `2024`, `2025` events |
| **DDMA Beneficiary & Event Ledger** | **COLLECTED (`12` rows, Phase 2D/2E)** | `2005–2025` (`5` confirmed post-2014 episodes) | Archive direct `nanded.gov.in` Sept-2025 PDF; enrich ward-level dates |

---

## 4. Assessment of Four Candidate Model Targets

Detailed schema stored in [`nanded_model_target_feasibility.json`](backend/data/real_world/events/nanded_model_target_feasibility.json):

1. **Target 1 — Short-Term River-Stage Forecasting (`t+1h` to `t+24h`):** **`READY_WITH_LIMITATIONS`** — Feasible as an **experimental autoregressive hydrologic benchmark** on `50,889` clean rows (`41,234` contiguous `24h` windows) using strict chronological splits (Train `2014–2022`, Val `2023`, Test `2024–2025`) evaluated with RMSE, MAE, NSE, KGE against naive persistence (`y(t)`). Must exclude downstream `Yelli`, conflicting `25-09-2016` rows, and `Feb–Mar 2017` mixed-datum rows. Cannot accurately foresee sudden dam releases without IMD rainfall and Vishnupuri/Jayakwadi outflows.
2. **Target 2 — River-Stage Threshold Exceedance (`>= 353.00 m` / `>= 354.00 m`):** **`MORE_DATA_REQUIRED`** — `0` positive examples at Danger Level (`354.00 m`) and only `65` hours across `3` episodes at Warning Level (`353.00 m`, `0.13%`). Exceedance is NOT community inundation.
3. **Target 3 — Localized Flood-Impact Classification (`0/1`):** **`NOT_SUITABLE_FOR_SUPERVISED_TRAINING`** — Only `5` heterogeneous post-2014 episodes, broad date intervals on `2021`/`2023`, zero rainfall/dam predictors, and unmapped negative controls.
4. **Target 4 — District Spatial Flood Susceptibility Mapping:** **`NOT_SUITABLE_FOR_SUPERVISED_TRAINING`** — No DEM, LULC, soil, or georeferenced flood polygons.

---

## 5. Literature Survey Summary (`13` Verified References)

Full structured survey saved in [`nanded_literature_survey.csv`](backend/data/real_world/events/nanded_literature_survey.csv) covering all six themes with verified DOIs/URLs:
- **River-Stage & Basin Forecasting:** Nevo et al. (2022, `10.5194/hess-26-4013-2022`), Durga Rao et al. (2011, `10.1007/s13753-011-0014-7`, Godavari 128-sub-basin routing with CWC Hyderabad validation).
- **Rainfall-Runoff & Validation Metrics:** Kratzert et al. (2018, `10.5194/hess-22-6005-2018`), Nash & Sutcliffe (1970, `10.1016/0022-1694(70)90255-6`), Gupta et al. (2009, `10.1016/j.jhydrol.2009.08.003` KGE), Pai et al. (2014, `10.54302/mausam.v65i1.851` IMD 0.25° grid).
- **Flood Susceptibility & Impact Classification:** Tehrany et al. (2014, `10.1016/j.jhydrol.2014.03.008`), Merz et al. (2013, `10.5194/nhess-13-53-2013`).
- **Remote Sensing Flood Extent:** Tellman et al. (2021, *Nature*, `10.1038/s41586-021-03695-w`), Bonafilia et al. (2020, `10.1109/CVPRW50498.2020.00113` Sen1Floods11 SAR).
- **Temporal & Spatial Leakage Prevention:** Roberts et al. (2017, *Ecography*, `10.1111/ecog.02881`), Bergmeir & Benítez (2012, `10.1016/j.ins.2011.12.028`).
- **Official Operational SOP:** CWC Standard Operating Procedure for Flood Forecasting (`https://cwc.gov.in/`).

---

## 6. Remaining Data Acquisition Requirements & Safe Next Steps

Before training any flood-impact or operational warning model (`Target 3` / `Target 4`), acquire:
1. **Unblock & extract `IMD/RAINFALL` (`2014–2025`)** via non-commercial Google Earth Engine authorization (or IMD Pune non-commercial grids) over both Nanded District and upstream Godavari/Purna/Manjara catchments.
2. **Extract upstream Godavari CWC mainstem gauges** (`Gangakhed`, `Dhalegaon`, `Purna`, etc.) already present in the raw NWDP basin CSVs (strictly excluding downstream `Yelli` from upstream predictors).
3. **Source Maharashtra WRD / India-WRIS reservoir outflows** for `S.C.V.P. Vishnupuri`, `Jayakwadi`, `Yeldari`, and `Siddheshwar`.
4. **Source Sentinel-1 SAR / NRSC Bhuvan flood-extent rasters & Copernicus/SRTM `30 m` DEM** for spatial inundation verification of `2021-09`, `2024-09`, `2025-08`, and `2025-09`.
5. **Archive direct `nanded.gov.in` Sept-2025 beneficiary PDF** and request CWC/Nanded Irrigation Division clarification on `352.10 vs 349.90 m` and `351.00 vs 353.00 m`.

If Phase 3A proceeds before IMD/dam data arrives, **only** an isolated, strictly offline **experimental Target 1 river-stage forecasting benchmark** (`READY_WITH_LIMITATIONS`, persistence + autoregressive stage lags on clean `2014–2025` series with chronological splits, kept 100% separate from CrisisMind 3.0 production APIs) is scientifically justified.

---

## 7. Deliverable Inventory & SHA-256 Digests

- [`backend/data/real_world/events/nanded_event_evidence_review.csv`](backend/data/real_world/events/nanded_event_evidence_review.csv) — `8,048` bytes, `SHA-256: b13fa4708092302559c90f1e3c3fcce579ca604eb1f883b50333fc9ef09e3550`
- [`backend/data/real_world/events/nanded_model_target_feasibility.json`](backend/data/real_world/events/nanded_model_target_feasibility.json) — `9,122` bytes, `SHA-256: a654ddca309c28ccd5efbdfea1788202272e5c026e4d10f6cb4ff5de45d5c5e1`
- [`backend/data/real_world/events/nanded_literature_survey.csv`](backend/data/real_world/events/nanded_literature_survey.csv) — `10,271` bytes, `SHA-256: 7687295b32ef7127a028750dfb8a579d1377b6881ca30bc2b4e2c6b784e208ed`
- [`backend/tests/test_phase2e_evidence_and_feasibility_v31.py`](backend/tests/test_phase2e_evidence_and_feasibility_v31.py) — Phase 2E schema, classification, citation, and count verification tests
- [`CRISISMIND_3_1_NANDED_PHASE_2E_EVIDENCE_AND_MODEL_FEASIBILITY_REPORT.md`](CRISISMIND_3_1_NANDED_PHASE_2E_EVIDENCE_AND_MODEL_FEASIBILITY_REPORT.md) — This report
