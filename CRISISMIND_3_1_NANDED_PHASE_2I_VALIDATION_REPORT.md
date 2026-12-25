# CRISISMIND 3.1 — PHASE 2I: INDEPENDENT VALIDATION & ROBUSTNESS AUDIT REPORT

**Audit Date:** 2026-12-12
**Target Station:** CWC `Nanded` (`19.1500°N, 77.3100°E`, `RL_of_zeroGauge = 340.5000 m`, `m MSL`)
**Scope:** Independent Read-Only Validation of Phase 2H Multi-Input Models (Zero Retraining, Zero CrisisMind 3.0 Changes)
**Audit Service:** [`backend/services/nanded_phase2i_validation_v31.py`](backend/services/nanded_phase2i_validation_v31.py)
**Runner Script:** [`backend/scripts/run_nanded_phase2i_validation_v31.py`](backend/scripts/run_nanded_phase2i_validation_v31.py)
**Outputs:** [`backend/data/real_world/experiments/phase2i/`](backend/data/real_world/experiments/phase2i/)

---

## Final Independent Validation Verdict: **`PARTIAL`**

1. **Fairness & Leakage Integrity (`PASS`):** Within Phase 2H Tier 1, `Config A (Persistence)`, `Config B (Stage-Only)`, `Config C1`, and `Config C2` are evaluated on **100% identical test timestamps**. Chronological splits (`2014–2022` Train, `2023` Val, `2024–2025` Test), `Asia/Kolkata` (IST) naive timestamps, causal upstream lags, and all 7 excluded-feature decisions pass with zero leakage.
2. **Genuine Upstream Skill (`PASS` for `1h–12h` RMSE, `PARTIAL` for MAE & `24h`):** Time-aware 48h moving-block bootstrap confirms `Config C2` beats Persistence and `Config B` in overall RMSE across all 4 horizons (`95% CI` excludes zero). However, overall MAE differences vs Persistence (`C2 - Pers`) include zero in their 95% block-bootstrap CIs at `t+6h`, `t+12h`, and `t+24h`, and `Config C2` vs matched Phase 2F `LinearRegression` at `t+1h` is only `+0.92%` RMSE (`0.1237` vs `0.1248 m`).
3. **High-Water & Warning-Level Limitations (`FAIL` for `>= 24h` / Warning-Level Readiness):** At `>= 348 m` (`n = 362–367` across only `19–20` calendar days and 5 contiguous episodes), `C2` has `t+24h` `NSE = -2.0296` and `-2.0740 m` bias (`51.0%` of MSE is `bias²`), and its day-cluster 95% CI vs Persistence includes zero at `t+6h` and `t+24h`. At `>= 351 m` (`n = 189–190`), `C2` is worse than Persistence at `t+24h` (`3.4508` vs `3.3857 m`). At `>= 353 m` (CWC Warning Level), only `n = 51` observations exist (`t+24h` bias `-3.4765 m`, `NSE = -250.02`). At `>= 354 m` (CWC Danger Level), **`n = 0`**.

---

## 1. Experimental Methodology

- **Zero Retraining:** Loaded pre-trained `.joblib` pipelines from `backend/data/real_world/experiments/phase2h/models/` (`Config B`, `C1`, `C2`) and `backend/data/real_world/experiments/phase2f/models/` (`nanded_stage_linear_ar_h{h}.joblib`, `nanded_stage_hgbr_h{h}.joblib`) and evaluated them on the exact Phase 2C cleaned Nanded series and Phase 2G upstream extracts.
- **No Event Relabeling:** Evaluated both the documented `2024–2025` events from [`nanded_event_evidence_review.csv`](backend/data/real_world/events/nanded_event_evidence_review.csv) (`NANDED_2024_09`, `NANDED_2025_08`, `NANDED_2025_09`) and contiguous `>= 348.0 m` episodes (`max_gap <= 6h`).
- **Dependence-Aware Resampling:** Used **48-hour moving-block bootstrap** (`B = 1,000`, seed `42`) on the full test series and **calendar-day cluster bootstrap** (`B = 1,000`, seed `42`) on `>= 348 m` high-water and `delta_1h >= 0.05 m` rising-limb subsets.

---

## 2. Fairness & Sample-Matching Audit (Phase 2F vs Phase 2H)

| Horizon | Phase 2F Test `n` | Phase 2H Tier 1 `n` | Exact Overlap | `2F`-Only `n` | `2F` Matched Linear AR RMSE (m) | `2H` Config B RMSE (m) | `2H` Config C2 RMSE (m) | `C2` vs Matched `2F` Linear AR |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `t+1h` | `6,855` | `6,833` | `6,833` | `22` | `0.1248` | `0.1270` | `0.1237` | `+0.92%` |
| `t+6h` | `6,811` | `6,789` | `6,789` | `22` | `0.6090` | `0.6112` | `0.5470` | `+10.19%` |
| `t+12h` | `6,769` | `6,747` | `6,747` | `22` | `0.9552` | `0.9570` | `0.8091` | `+15.29%` |
| `t+24h` | `6,677` | `6,655` | `6,655` | `22` | `1.3173` | `1.3179` | `1.1396` | `+13.49%` |

- **Finding:** Phase 2H Tier 1 has `22` fewer test origins than Phase 2F at every horizon because those `22` timestamps lacked one or more qualified upstream stage lags (`Dhalegaon`, `Gangakhed`, `Zari`). All Phase 2H Tier 1 test origins are a strict subset of Phase 2F (`0` Phase 2H-only origins), and Tier 2 (`6,578–6,756`) is a strict subset of Tier 1. On the exact matched intersection, Phase 2F's unregularized `LinearRegression` slightly outperforms Phase 2H's `Config B` Ridge (`0.1248` vs `0.1270 m` at `t+1h`), reducing `C2`'s `t+1h` RMSE gain from `+2.66%` (vs `Config B`) to `+0.92%` (vs matched Phase 2F `LinearRegression`).

---

## 3. Episode-Level & Ordinary-Water Decomposition

### A. Ordinary Stable-Water vs Active High-Water / Rising-Limb Share
Ordinary stable-water (`stage < 348 m` and `delta_1h < 0.05 m`) comprises **84.2%–84.8%** of all test rows (`5,602–5,793` samples) and accounts for **63.4%** (`t+1h`), **72.8%** (`t+6h`), **67.0%** (`t+12h`), and **46.5%** (`t+24h`) of `C2`'s total squared error (SSE):
- **Vs `Config B` (Stage-Only):** Most of `C2`'s SSE reduction over `Config B` comes from **active high-water/rising-limb periods** (`92.4%` at `t+1h`, `62.4%` at `t+6h`, `56.5%` at `t+12h`, `54.0%` at `t+24h`).
- **Vs Persistence (`Config A`):** At `t+24h`, `C2`'s SSE reduction over Persistence is larger in ordinary stable-water (`1,146.6 m²`) than in active periods (`378.1 m²`), whereas at `t+1h` active periods contribute more (`34.7 m²` vs `20.7 m²`).

### B. Documented `2024–2025` Events & Contiguous `>= 348 m` Episodes (from `nanded_phase2i_episode_metrics.csv`)
| Horizon | Episode / Event | `n` | Pers MAE / RMSE / Bias | Config B MAE / RMSE / Bias | Config C2 MAE / RMSE / Bias |
| :---: | :--- | :---: | :---: | :---: | :---: |
| `t+1h` | `NANDED_2024_09` (`2024-09-01..07`) | `168` | `0.171 / 0.302 / +0.006` | `0.144 / 0.243 / -0.017` | `0.146 / 0.229 / -0.009` |
| `t+1h` | `NANDED_2025_08` (`2025-08-18..19`) | `15` | `0.194 / 0.295 / -0.151` | `0.159 / 0.230 / -0.127` | `0.097 / 0.144 / -0.045` |
| `t+1h` | `NANDED_2025_09` (`2025-09-20..29`) | `216` | `0.103 / 0.178 / -0.030` | `0.102 / 0.149 / -0.071` | `0.069 / 0.117 / -0.025` |
| `t+6h` | `NANDED_2024_09` (`2024-09-01..07`) | `168` | `1.020 / 1.461 / +0.030` | `1.143 / 1.504 / -0.132` | `1.058 / 1.311 / -0.074` |
| `t+6h` | `NANDED_2025_09` (`2025-09-20..29`) | `216` | `0.598 / 0.911 / -0.179` | `0.842 / 1.071 / -0.655` | `0.495 / 0.716 / -0.329` |
| `t+12h` | `NANDED_2024_09` (`2024-09-01..07`) | `168` | `2.015 / 2.637 / +0.038` | `2.210 / 2.743 / -0.263` | `1.900 / 2.300 / -0.190` |
| `t+12h` | `NANDED_2025_09` (`2025-09-20..29`) | `216` | `1.155 / 1.650 / -0.347` | `1.630 / 2.001 / -1.281` | `1.020 / 1.400 / -0.812` |
| `t+24h` | `NANDED_2024_09` (`2024-09-01..07`) | `168` | `3.766 / 4.700 / +0.062` | `3.607 / 4.472 / -0.468` | `2.908 / 3.842 / -0.425` |
| `t+24h` | `NANDED_2025_09` (`2025-09-20..29`) | `216` | `2.129 / 2.774 / -0.651` | `2.745 / 3.217 / -2.236` | `1.977 / 2.530 / -1.812` |

Five contiguous `>= 348 m` episodes (`EP_1` in Sept 2024 `n=53`, `EP_2` in Aug 2025 `n=2–7`, `EP_3` in mid-Sept 2025 `n=80`, `EP_4` in late-Sept 2025 `n=86`, `EP_5` in late-Sept/Oct 2025 `n=141`) show `C2` consistently improves over `Config B` across `t+1h` to `t+12h`, while at `t+24h` `EP_1` (`5.172 m` RMSE) merely ties Persistence (`5.173 m`), `EP_5` (`2.477 m`) is slightly worse than Persistence (`2.429 m`), and `EP_2` (`n=7`) degrades (`4.268 m` vs `3.083 m` Pers).

---

## 4. High-Water & Warning/Danger-Level Robustness

| Horizon | Threshold | `n` | Pers RMSE (m) | Config B RMSE (m) | Config C2 RMSE (m) | C2 Bias (m) | C2 NSE | `Bias² / MSE` |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `t+6h` | `>= 348 m` (High-Water) | `363` | `1.0232` | `1.1672` | `0.8021` | `-0.3372` | `0.7645` | `17.7%` |
| `t+6h` | `>= 351 m` (Press Warning) | `189` | `0.8771` | `1.1591` | `0.8605` | `-0.4488` | `-0.2589` | `27.2%` |
| `t+6h` | `>= 353 m` (CWC Warning) | `51` | `0.5295` | `1.1507` | `0.6613` | `-0.3203` | `-4.8527` | `23.5%` |
| `t+12h` | `>= 348 m` (High-Water) | `367` | `1.7816` | `2.1614` | `1.4860` | `-0.8689` | `0.2068` | `34.2%` |
| `t+12h` | `>= 351 m` (Press Warning) | `190` | `1.8044` | `2.3994` | `1.7181` | `-1.0017` | `-3.9677` | `34.0%` |
| `t+12h` | `>= 353 m` (CWC Warning) | `51` | `1.5636` | `2.6102` | `1.2476` | `-0.5810` | `-19.8297` | `21.7%` |
| `t+24h` | `>= 348 m` (High-Water) | `367` | `2.9538` | `3.5342` | `2.9041` | `-2.0740` | `-2.0296` | `51.0%` |
| `t+24h` | `>= 351 m` (Press Warning) | `190` | `3.3857` | `4.2111` | `3.4508` | `-2.4673` | `-19.0406` | `51.1%` |
| `t+24h` | `>= 353 m` (CWC Warning) | `51` | `4.4742` | `5.5868` | `4.3312` | `-3.4765` | `-250.0217` | `64.4%` |
| All | `>= 354 m` (CWC Danger) | `0` | — | — | — | — | — | — |

- **Root Cause of Negative `t+24h` NSE (`-2.0296`):** At `>= 348 m`, `Bias²` (`4.30 m²`) accounts for **51.0%** of `C2`'s `MSE` (`8.43 m²`), exceeding the conditional target variance (`2.78 m²`). The 5 largest errors (`-8.78 m` to `-8.38 m`) occur on `2024-09-01 14:00–18:00` -> `2024-09-02 14:00–18:00`, when Nanded surged from `~343.6 m` to `~352.4 m` within 24 hours without Vishnupuri gate-release or rainfall inputs.
- **Warning/Danger Claim Guard:** Only `n = 51` correlated hours exist at `>= 353 m` (from 2 events) and `n = 0` at `>= 354 m`; warning-level or danger-level reliability **cannot** be claimed.

---

## 5. Statistical Uncertainty (Dependence-Aware Resampling)

| Horizon | Overall `48h` Block RMSE(`C2 - Pers`) 95% CI | Overall `48h` Block RMSE(`C2 - B`) 95% CI | Overall `48h` Block MAE(`C2 - Pers`) 95% CI | `>=348m` Day-Cluster (`19–20d`) RMSE(`C2 - Pers`) 95% CI | Rising-Limb Day-Cluster (`140–143d`) RMSE(`C2 - Pers`) 95% CI |
| :---: | :---: | :---: | :---: | :---: | :---: |
| `t+1h` | `[-0.0356, -0.0242]` (Excl. 0) | `[-0.0055, -0.0016]` (Excl. 0) | `[-0.0078, -0.0005]` (Excl. 0) | `[-0.1012, -0.0268]` (Excl. 0) | `[-0.0966, -0.0643]` (Excl. 0) |
| `t+6h` | `[-0.1153, -0.0597]` (Excl. 0) | `[-0.0942, -0.0369]` (Excl. 0) | `[-0.0133, +0.0276]` (**Incl. 0**) | `[-0.4276, +0.0065]` (**Incl. 0**) | `[-0.2572, -0.1336]` (Excl. 0) |
| `t+12h` | `[-0.2251, -0.1027]` (Excl. 0) | `[-0.2079, -0.0903]` (Excl. 0) | `[-0.0515, +0.0214]` (**Incl. 0**) | `[-0.4769, -0.1228]` (Excl. 0) | `[-0.3219, -0.1654]` (Excl. 0) |
| `t+24h` | `[-0.3839, -0.0955]` (Excl. 0) | `[-0.2863, -0.0844]` (Excl. 0) | `[-0.1100, +0.0143]` (**Incl. 0**) | `[-0.3942, +0.2307]` (**Incl. 0**) | `[-0.2727, -0.0329]` (Excl. 0) |

- Treating `19–20` high-water calendar days honestly shows that `C2`'s `>= 348 m` RMSE improvement over Persistence is statistically clear at `t+1h` and `t+12h`, but **not statistically separated from zero** at `t+6h` or `t+24h`.

---

## 6. Leakage & Feature-Availability Audit

- **All Horizons Passed (`all_horizons_passed = true`):** Every sample in `train`, `val`, and `test` across `t+1h, t+6h, t+12h, t+24h` uses naive `Asia/Kolkata` (IST) timestamps, remains strictly inside its chronological partition (`origin_ts`, `target_ts`, and all lags), uses only causal lags `<= origin_ts`, excludes `Yelli` and downstream/other-basin gauges, and preserves all 7 excluded-feature decisions from Phase 2H.

---

## 7. Recommendations for Next Research Phase

1. **Acquire Reservoir Outflows & Gridded Rainfall First:** Resolve `IMD/RAINFALL` access (GEE credentials or local SSL CA fix for IMD Pune NetCDF) and obtain Vishnupuri/Jayakwadi gate-release records before attempting `>= 24h` or warning-level flood forecasting.
2. **Do Not Integrate Into CrisisMind 3.0:** Keep all Phase 2F–2I models strictly offline and isolated from CrisisMind 3.0 APIs and operational warnings.
3. **Use `Config C2` Only as a `1h–12h` Research Baseline:** When rainfall and reservoir releases become available, benchmark against `Config C2` on matched origins using dependence-aware block/cluster uncertainty intervals.
