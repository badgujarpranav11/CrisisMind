# CRISISMIND 3.1 — FINAL RESEARCH CONSOLIDATION & ACADEMIC READINESS REPORT

**Project:** CrisisMind 3.1 Real-World Flood Forecasting & Hydrological Validation Track (Nanded Pilot)
**Consolidation Date:** 2026-12-12
**Target Gauge:** Central Water Commission (CWC) `Nanded` (`19.1500°N, 77.3100°E`, `RL_of_zeroGauge = 340.5000 m MSL`)
**Academic Readiness Verdict:** **`READY_WITH_LIMITATIONS`** *(Ready for academic demonstration and thesis/research defense; NOT ready for operational flood warning or CrisisMind 3.0 production deployment)*

---

## 1. Abstract

CrisisMind 3.0 provides a synthetic-data multi-class flood risk classification pipeline (`Low`, `Medium`, `High`) alongside urban digital-twin tooling, which cannot be treated as real-world hydrological forecasting. CrisisMind 3.1 (Phases 2A–2L) establishes a strictly isolated, reproducible, real-world hydrological research track for **Nanded District, Maharashtra (Godavari River Basin, 2014–2025)**. Across Phases 2A–2G, `5,706,358` raw CWC manual hourly records (`998.8 MB`), `53,702` Nanded target rows, `308,100` upstream Godavari/Purna hourly stage rows, `13,329` daily discharge rows, and `8,442` CWC rainfall rows were audited, SHA-256 checksummed, and cleaned without silent interpolation or downstream leakage (`Yelli` excluded). In Phase 2F, a univariate stage-only autoregressive baseline (`11` causal features) outperformed persistence at `t+1h` (`+18.53%` RMSE) but degraded below persistence on high-water (`>= 348 m`) periods at `t+6h..t+24h` (`-14%` to `-21%`). In Phase 2H, adding qualified upstream hourly stage gauges (`Dhalegaon`, `Gangakhed W/L Station`, `Zari` — `Config C2`) improved overall RMSE over Phase 2H's stage-only baseline across all horizons (`+2.66%` at `t+1h`, `+10.52%` at `t+6h`, `+15.45%` at `t+12h`, `+13.53%` at `t+24h`) and eliminated `t+6h..t+12h` high-water losses (`PARTIAL_IMPROVEMENT`), though `t+24h` high-water `NSE` remained negative (`-2.0296`, `-2.074 m` bias). Phase 2I's independent audit (`PARTIAL`) confirmed zero leakage and statistical significance via `48h` moving-block bootstrap, while exposing that `51.0%` of `t+24h` high-water MSE is underprediction bias due to missing Vishnupuri/Jayakwadi dam releases and that `>= 353 m` warning-level data contains only `51` correlated hours (`n = 0` at `>= 354 m` danger level). Phase 2J closed the daily wet+dry rainfall gap using open-access **NASA POWER `PRECTOTCORR`** (`17,532` rows, `2014–2025`, `0` missing days), and Phase 2K demonstrated that adding causal daily `0.5° × 0.625°` MERRA-2 rainfall yields **`NO_IMPROVEMENT`** over `Config C2` (`-0.08%` to `-0.26%` RMSE). The consolidated research track passes all **92 automated tests across 11 suites** with zero modifications to CrisisMind 3.0 production code.

---

## 2. Introduction

Machine learning flood-forecasting systems frequently fail when transitioning from synthetic benchmarks to real-world river basins due to unverified data quality, datum shifts, missing dry-day logs, temporal autocorrelation, and downstream leakage. CrisisMind 3.0's production ML service (`backend/services/ml_prediction_service.py`) explicitly flags its classifier as a synthetic benchmark (`is_synthetic=True`). CrisisMind 3.1 was initiated as a separate, research-only track anchored to **Nanded City** on the Godavari River, governed by strict fail-closed provenance, chronological splitting (`Train 2014–2022`, `Val 2023`, `Test 2024–2025`), and full separation from CrisisMind 3.0 APIs.

---

## 3. Problem Statement

Given real-world CWC hydrometeorological records for Nanded (`2014–2025`)—characterized by seasonal cadence shifts (`hourly` in monsoon vs `3×/day` in non-monsoon), duplicate/conflicting timestamps, mixed-datum corruptions, sparse rainy-only CWC rainfall logs, and absent continuous reservoir gate-release records from Vishnupuri S.C.V.P. and Jayakwadi Dam—can causally aligned upstream river-stage, discharge, and open-access satellite/reanalysis precipitation inputs reliably improve `1h–24h` river-stage forecasting at Nanded without data leakage or synthetic fabrication?

---

## 4. Objectives

1. Acquire, checksum, and audit official CWC river-stage, discharge, and rainfall records for Nanded and upstream Godavari/Purna stations (Phases 2A–2C, 2G).
2. Verify historical Nanded flood events against independent government/relief records and assess supervised target feasibility (Phases 2D–2E).
3. Establish strictly causal univariate (Phase 2F) and multi-input (Phase 2H) forecasting baselines with zero downstream leakage.
4. Independently audit fairness, flood-episode decomposition, high-water robustness, and dependence-aware statistical uncertainty (Phase 2I).
5. Investigate and close accessible hydrological data gaps (Phase 2J) and evaluate whether open-access daily precipitation improves `Config C2` (Phase 2K).
6. Consolidate all findings, limitations, and reproducibility checks for academic review (Phase 2L).

---

## 5. Literature Survey

All references below are verified in [`backend/data/real_world/events/nanded_literature_survey.csv`](backend/data/real_world/events/nanded_literature_survey.csv):

- **River-Stage Forecasting & Separation from Inundation:** *Nevo et al. (2022)* demonstrated operational ML stage forecasting across India/Bangladesh CWC-aligned gauges, separating hydrologic stage prediction from hydraulic inundation mapping and threshold alerting.
- **Godavari Basin & Reservoir Operations:** *Durga Rao et al. (2011)* showed in a 128-sub-basin Godavari model that distributed rainfall-runoff plus reservoir routing substantially extends flood lead times—explaining why single-gauge Nanded models cannot capture Vishnupuri/Jayakwadi gate operations.
- **Rainfall-Runoff & Time-Series ML:** *Kratzert et al. (2018)* established that sequence models (e.g., LSTM) require continuous multi-year meteorological forcing (precipitation/temperature) to learn basin storage memory. *Pai et al. (2014)* documented IMD's `0.25° × 0.25°` (`08:30 IST`) daily gridded rainfall methodology and its smoothing of localized cloudbursts.
- **Validation Under Rare Extremes & Autocorrelation:** *Nash & Sutcliffe (1970)* defined NSE; *Gupta et al. (2009)* decomposed MSE/NSE into correlation, bias, and variability (KGE), justifying Phase 2C's removal of mixed-datum spikes before evaluation. *Bergmeir & Benítez (2012)* and *Roberts et al. (2017)* proved that random K-fold CV leaks temporal/spatial autocorrelation and mandated contiguous chronological block splits—exposing the small effective count of independent warning-level episodes in Nanded.
- **Impact, Susceptibility & Remote Sensing:** *Merz et al. (2013)* and *Tehrany et al. (2014)* established that damage/susceptibility models require depth, velocity, DEM, LULC, and mapped flood polygons—justifying Phase 2E's rejection of supervised flood-impact classification from a single stage gauge. *Tellman et al. (2021)* and *Bonafilia et al. (2020)* highlighted Sentinel-1 SAR for all-weather monsoon flood-extent mapping.
- **Operational Thresholds:** *CWC SOP (2020)* defines Normal, Above Normal (`>= Warning Level`), Severe (`>= Danger Level`), and Extreme (`>= HFL`) stages, contextualizing Nanded's `353.00 m` Warning and `354.00 m` Danger levels.
- *(Note: Local DDMP tables and news notes citing `351.00 m` or unattributed pre-2014 peaks without dates/datums are explicitly flagged as unverified/legacy in Phase 2D–2E rather than treated as ground truth.)*

---

## 6. Nanded Pilot Study

- **Target Gauge:** CWC `Nanded` (`19.1500°N, 77.3100°E`, `RL_of_zeroGauge = 340.5000 m MSL`, `Warning = 353.00 m`, `Danger = 354.00 m`, `HFL = 357.10 m` on `2006-08-06`).
- **Upstream Qualified Network (Godavari Mainstem & Purna Tributary):**
  - `Dhalegaon` (`19.1997°N, 76.3664°E`, `RL = 383.90 m`, `30–42h` flood travel lead)
  - `Gangakhed W/L Station` (`18.9800°N, 76.7500°E`, `RL = 362.00 m`, `10–24h` lead)
  - `Zari` (`19.3947°N, 76.7733°E`, `RL = 373.00 m`, Purna/Dudhna tributary)
- **Strictly Excluded Gauges:** `Yelli` (downstream, peaks `+1h` to `+13h` after Nanded — target leakage), `Betmogra`/`Degloor` (downstream tributaries), `Rui` (Pranhita sub-basin), `Purna` (`3,688` below-zero-gauge rows), `G.R.BRIDGE` (`2014–2015` missing), `Jaikwadi Dam` (`zg=0.0`, `46,390 m` corruptions, `0` outflow rows).

---

## 7. Data Sources and Provenance

| Phase | Dataset | Rows / Size | SHA-256 (Primary Artifact) | Status |
| :---: | :--- | :--- | :--- | :--- |
| **2B** | CWC Manual Hourly (`1991–2020`, `2021–2025`) | `5,706,358` rows (`998.8 MB`) | `c69d4af0...` / `bdb8ea31...` | Raw preserved |
| **2C** | Cleaned Nanded (`2014–2025`) | `53,702` rows (`17.6 MB`) | `a27f0c0b...` | `50,879` clean timestamps |
| **2D–2E** | Nanded Event Evidence & Literature Survey | `12` events, `13` DOIs | `b13fa470...` / `7687295b...` | Verified (`3` test events) |
| **2G** | Upstream Hourly Stage (`2014–2025`) | `308,100` rows (`65.2 MB`) | `62cb2186...` | Qualified subset used |
| **2G** | CWC Daily Discharge (`2014–2025`) | `13,329` rows (`2.46 MB`) | `89523bdb...` | Reduced Train coverage (`~33.5%`) |
| **2G** | CWC Daily Rainfall (`2014–2025`) | `8,442` rows (`1.58 MB`) | `5f9cce63...` | Disqualified (`0` zero-mm logs) |
| **2J** | NASA POWER `PRECTOTCORR` (`2014–2025`) | `17,532` rows (`1.76 MB`) | `38a07c74...` | `0` missing; explicit `0.0 mm` |
| **2J** | Vishnupuri / Jayakwadi Dam Outflows | `0` machine CSVs | — | `SOURCE_NOT_FOUND` |

---

## 8. Data Preprocessing

- **Zero Silent Imputation or Averaging:** Conflicting duplicate timestamps (`323` pairs at Nanded) are flagged and excluded rather than averaged; identical duplicates (`2,166` pairs) retain one representative.
- **Mixed-Datum & Spike Protection:** `61` Feb–Mar 2017 mixed-datum rows (`2.63–2.93 m`) and `10` step spikes (`>= 3.0 m` in `<= 2h`) are excluded at Nanded; upstream stations enforce physical bounds (`Dhalegaon [383.9, 410.0]`, `Gangakhed [362.0, 390.0]`, `Zari [373.0, 405.0]`), rejecting `383` `>500 m` outliers at Gangakhed and `2,576,385 m³/s` at Nanded discharge.
- **Timezone & Causal Alignment:** All CWC series use naive `Asia/Kolkata` (IST). NASA POWER `LST` daily totals (`00:00–23:59 LST`) enter hourly features only for `D <= origin_date - 1` (`hour >= 1`) or `D <= origin_date - 2` (`hour == 0`).

---

## 9. System Architecture

CrisisMind 3.1 is **100% decoupled** from CrisisMind 3.0's production FastAPI routers, database, and frontend:
- Production CrisisMind 3.0 (`backend/main.py`, `backend/services/ml_prediction_service.py`, `backend/services/model_training_service.py`) remains untouched (`git diff --exit-code == 0`).
- Research pipelines reside exclusively in `backend/services/*_v31.py`, `backend/scripts/*_v31.py`, `backend/data/real_world/`, and `backend/tests/*_v31.py`.

---

## 10. Experimental Methodology

- **Strict Chronological Splits:** `Train (2014-01-01 to 2022-12-31)`, `Val (2023-01-01 to 2023-12-31)`, `Test (2024-01-01 to 2025-12-31)`, with zero partition-boundary crossings for any lag or target.
- **Horizons & Models:** `t+1h, t+6h, t+12h, t+24h` using `StandardScaler + Ridge(alpha=10.0)` (and `LinearRegression` / `HistGradientBoostingRegressor` in Phase 2F) evaluated on identical matched test origins (`n = 6,833`, `6,789`, `6,747`, `6,655` in Tier 1).
- **Dependence-Aware Uncertainty:** `48h` moving-block bootstrap (`B = 1,000`) for overall metrics and calendar-day cluster bootstrap (`B = 1,000`) for `>= 348 m` (`19–20` days) and rising-limb (`140–143` days) subsets.

---

## 11. Phase-Wise Results (2A–2K)

| Phase | Scope & Outcome | Key Quantitative Result | Verdict |
| :---: | :--- | :--- | :---: |
| **2A–2C** | Source audit, raw acquisition, controlled cleaning | `50,879` clean Nanded timestamps from `53,702` rows | `COMPLETED` |
| **2D–2E** | Event verification & target feasibility | `3` verified `2024–2025` test events; Target 1 feasible offline | `READY_WITH_LIMITATIONS` |
| **2F** | Univariate Nanded stage forecasting | `t+1h` RMSE `+18.53%` vs Pers; `t+6h..24h` `>=348m` loses `-14%..-21%` | `BASELINE_ESTABLISHED` |
| **2G** | Upstream Godavari/Purna expansion | `308,100` upstream stage rows; dam outflows & IMD blocked | `GO_WITH_LIMITATIONS` |
| **2H** | Multi-input ablation (`B`, `C1`, `C2`, `E`, `F`) | `C2` beats `B` RMSE at all horizons (`+2.7%` to `+15.5%`); `E/F` no gain | **`PARTIAL_IMPROVEMENT`** |
| **2I** | Independent validation & robustness audit | `51.0%` of `t+24h >=348m` MSE is bias² (`NSE=-2.03`); `n=51` at `>=353m` | **`PARTIAL`** |
| **2J** | Hydrological data gap closure | Acquired NASA POWER (`17,532` rows, `0` missing); dam outflows still missing | `PARTIAL_CLOSURE` |
| **2K** | NASA POWER causal rainfall ablation (`C2 + Rain`) | Overall RMSE `-0.08%..-0.26%` vs `C2`; block 95% CIs include `0` | **`NO_IMPROVEMENT`** |

---

## 12. Discussion: Synthetic vs. Real-World Comparison

| Dimension | CrisisMind 3.0 Synthetic ML | Phase 2F Univariate | Phase 2H `Config C2` | Phase 2K `C2 + NASA Rain` |
| :--- | :--- | :--- | :--- | :--- |
| **Data Origin** | Synthetic generator (`is_synthetic=True`) | Real CWC Nanded (`2014–2025`) | Real CWC Nanded + 3 upstream gauges | Phase 2H `C2` + NASA POWER `PRECTOTCORR` |
| **Task Type** | 3-class risk (`Low/Medium/High`) | Continuous stage (`m MSL`, `1h–24h`) | Continuous stage (`m MSL`, `1h–24h`) | Continuous stage (`m MSL`, `1h–24h`) |
| **Sample Regime** | IID synthetic rows | `50,879` autocorrelated hours | `6,655–6,833` matched test hours | `6,655–6,833` matched test hours |
| **Why Not Interchangeable** | Synthetic IID classification accuracy cannot be compared with chronological physical stage RMSE/NSE on regulated monsoon rivers. | Baseline univariate benchmark | Best real-world `1h–12h` RMSE baseline | Confirms daily `0.5°` reanalysis rain adds no gain over `C2` |

---

## 13. Limitations

1. **Missing Reservoir Gate-Release Data:** Continuous Vishnupuri S.C.V.P. and Jayakwadi outflow discharges (`m³/s`) are unavailable (`SOURCE_NOT_FOUND`), causing `-2.074 m` `t+24h` high-water underprediction bias.
2. **Gauge Datum Uncertainty:** Unresolved `RL_of_zeroGauge` vs `MeanSeaLevel` metadata conflicts at `Dhalegaon` (`383.90` vs `398.00 m`) and `Gangakhed` (`362.00` vs `364.75 m`), plus `Purna` datum corruption (`3,688` negative rows).
3. **Daily Rainfall vs. Hourly Forecasting Mismatch:** Causal daily `0.5° × 0.625°` NASA POWER totals end at `~00:24 IST`, missing same-day convective storms (e.g., `2024-09-01` `106.0 mm` 3-hourly CWC sum at Nanded).
4. **Limited Independent Flood Episodes & Warning/Danger Samples:** Only `19–20` high-water days (`5` contiguous `>= 348 m` episodes), `51` correlated hours at `>= 353 m` (CWC Warning), and `0` hours at `>= 354 m` (CWC Danger) exist in `2024–2025`.
5. **Phase 2K `NO_IMPROVEMENT` & No Operational Validation:** Models are offline Ridge benchmarks only and have zero operational validation or CrisisMind 3.0 API integration.

---

## 14. Future Scope

1. Acquire continuous hourly/daily **Vishnupuri S.C.V.P. and Jayakwadi Dam outflow hydrographs** via Maharashtra WRD / India-WRIS.
2. Acquire **sub-daily (`1h–3h`) satellite/radar rainfall** (e.g., GPM IMERG Early/Late or IMD Doppler radar) and `0.25°` IMD NetCDF grids.
3. Conduct agency datum audits for `Purna`, `Dhalegaon`, and `Gangakhed` before evaluating nonlinear sequence architectures (e.g., LSTM with reservoir + rainfall forcing).

---

## 15. Conclusion & Academic Readiness Verdict

- **Verdict:** **`READY_WITH_LIMITATIONS`**
- **Rationale:** CrisisMind 3.1 delivers a fully reproducible, leak-free, checksum-verified real-world hydrological research pipeline (`92` passing tests across `11` suites, `git diff --exit-code == 0`) with honest positive (`Config C2` upstream stage gains at `1h–12h`) and negative (`Config E/F` daily discharge, Phase 2K `NO_IMPROVEMENT` from daily MERRA-2 rainfall, `t+24h` reservoir-driven bias) scientific findings. It is ready for academic demonstration and critical defense, while explicitly prohibiting operational flood-warning claims or CrisisMind 3.0 integration.

---

## 16. References

1. Nevo, S. et al. (2022). *Flood forecasting with machine learning models in an operational framework*. HESS, 26, 4013–4032. `https://doi.org/10.5194/hess-26-4013-2022`
2. Durga Rao, K. H. V. et al. (2011). *A distributed model for real-time flood forecasting in the Godavari Basin using space inputs*. Natural Hazards, 59, 681–694. `https://doi.org/10.1007/s13753-011-0014-7`
3. Kratzert, F. et al. (2018). *Rainfall-runoff modelling using Long Short-Term Memory (LSTM) networks*. HESS, 22, 6005–6022. `https://doi.org/10.5194/hess-22-6005-2018`
4. Nash, J. E., & Sutcliffe, J. V. (1970). *River flow forecasting through conceptual models part I*. J. Hydrology, 10(3), 282–290. `https://doi.org/10.1016/0022-1694(70)90255-6`
5. Gupta, H. V. et al. (2009). *Decomposition of the mean squared error and NSE performance criteria*. J. Hydrology, 377(1–2), 80–91. `https://doi.org/10.1016/j.jhydrol.2009.08.003`
6. Pai, D. S. et al. (2014). *Development of a new high spatial resolution (0.25° × 0.25°) long period daily gridded rainfall data set over India*. Mausam, 65(1), 1–18. `https://doi.org/10.54302/mausam.v65i1.851`
7. Tehrany, M. S., Pradhan, B., & Jebur, M. N. (2014). *Flood susceptibility mapping using a novel ensemble weights-of-evidence and SVM*. J. Hydrology, 512, 332–343. `https://doi.org/10.1016/j.jhydrol.2014.03.008`
8. Merz, B., Kreibich, H., & Lall, U. (2013). *Multi-variate flood damage assessment*. NHESS, 13, 53–64. `https://doi.org/10.5194/nhess-13-53-2013`
9. Tellman, B. et al. (2021). *Satellite imaging reveals increased proportion of population exposed to floods*. Nature, 596, 80–86. `https://doi.org/10.1038/s41586-021-03695-w`
10. Bonafilia, D. et al. (2020). *Sen1Floods11: a georeferenced dataset to train and test deep learning flood algorithms for Sentinel-1*. CVPRW, 210–211. `https://doi.org/10.1109/CVPRW50498.2020.00113`
11. Roberts, D. R. et al. (2017). *Cross-validation strategies for data with temporal, spatial, hierarchical, or phylogenetic structure*. Ecography, 40(8), 913–929. `https://doi.org/10.1111/ecog.02881`
12. Bergmeir, C., & Benítez, J. M. (2012). *On the use of cross-validation for time series predictor evaluation*. Information Sciences, 191, 192–213. `https://doi.org/10.1016/j.ins.2011.12.028`
13. Central Water Commission (CWC) (2020). *Standard Operating Procedure for Flood Forecasting and Warning in India*. `https://cwc.gov.in/`
