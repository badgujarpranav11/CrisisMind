# CRISISMIND 3.1 — PHASE 2F: EXPERIMENTAL RIVER-STAGE FORECASTING REPORT

**Experiment Date:** 2026-12-12
**Target Station:** CWC `Nanded` (`19.1500°N, 77.3100°E`, `RL_of_zeroGauge = 340.5000 m`, units `m MSL`)
**Scope:** Research-Only Autoregressive Baseline Experiment (NOT operational flood warning or dispatch)
**Isolated Service:** [`backend/services/nanded_stage_forecast_v31.py`](backend/services/nanded_stage_forecast_v31.py)
**Runner Script:** [`backend/scripts/run_nanded_stage_forecast_v31.py`](backend/scripts/run_nanded_stage_forecast_v31.py)
**Experiment Outputs:** [`backend/data/real_world/experiments/phase2f/`](backend/data/real_world/experiments/phase2f/)

---

## 1. Pre-Implementation Dataset Verification & Strict Exclusions

Verified directly from [`backend/data/real_world/processed/cwc_nanded_2014_2025_cleaned.csv`](backend/data/real_world/processed/cwc_nanded_2014_2025_cleaned.csv) (`17,647,026` bytes, `SHA-256: a27f0c0b5948838281c4c2ff1a253ddb01c14e87427d4479ada37c617c72c1c3`):

- **Total Source Rows Inspected:** `53,702` (`Station = "Nanded"` only; zero `Yelli` rows included).
- **Strict Exclusions Applied Deterministically (`2,823` rows excluded):**
  - `2,813` rows excluded across `EXCLUDED_IDENTICAL_DUPLICATE_COPY` (`2,166`), `FLAGGED_CONFLICTING_DUPLICATE` (`646`, including `25-09-2016`), and unpaired `FLAGGED_DATUM_REVIEW_REQUIRED` (`1`, covering all `61` `2.63–2.93 m` Feb–Mar 2017 mixed-datum rows).
  - `10` rows flagged `PHYSICALLY_SUSPICIOUS_STEP` (`>= 3.0 m` within `<= 2h`) excluded so sensor spikes do not corrupt derivative features or squared error.
- **Clean Unique Timestamps Retained:** **`50,879`** (`m MSL`).
- **Missing Inputs & Cadence:** Zero interpolation performed across gaps (`2014`: `165` missing days, `2019`: `89` missing days) or non-monsoon `3×/day` (`08:00`, `13:00`, `18:00`) windows. Requiring exact causal lags `{t, t-1h, t-2h, t-3h, t-6h, t-24h}` naturally isolates contiguous hourly sequences cleanly within each split.

---

## 2. Leakage Prevention & Chronological Partitioning

- **Strict Calendar Splits (Zero Crossing Windows):**
  - **Training:** `2014-01-01` to `2022-12-31` (`31,762–31,978` valid samples depending on horizon)
  - **Validation:** `2023-01-01` to `2023-12-31` (`3,629–3,649` samples; note `2023` peaked at `345.13 m`)
  - **Held-Out Testing:** `2024-01-01` to `2025-12-31` (`6,677–6,855` samples; includes `2024-09` `353.64 m` and `2025-09` `353.92 m` surges)
- **Strictly Causal Features at Origin `t` (`11` features):**
  `stage_t_m`, `stage_lag_1h_m`, `stage_lag_2h_m`, `stage_lag_3h_m`, `stage_lag_6h_m`, `stage_lag_24h_m`, `past_stage_std_m` (past lag window only), `sin_doy`, `cos_doy`, `sin_hour`, `cos_hour`.
- **Downstream Protection:** Zero `Yelli`, `Betmogra`, `Degloor`, or synthetic variables used.

---

## 3. Held-Out Test Performance (`2024–2025`, All Test Samples)

| Horizon | Model | Samples | MAE (m) | RMSE (m) | Bias (m) | NSE | RMSE Skill vs Persistence | MAE Skill vs Persistence | Beats Persistence (RMSE / MAE)? |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`t+1h`** | `persistence` | `6,855` | `0.0629` | `0.1531` | `-0.0006` | `0.9959` | `0.00%` | `0.00%` | Baseline |
| **`t+1h`** | **`linear_ar`** | `6,855` | **`0.0534`** | **`0.1247`** | `0.0000` | `0.9972` | **`+18.53%`** | **`+15.12%`** | **Yes / Yes** |
| **`t+1h`** | `hist_gradient_boosting` | `6,855` | `0.1060` | `0.2590` | `+0.0135` | `0.9881` | `-69.13%` | `-68.54%` | No / No |
| **`t+6h`** | `persistence` | `6,811` | `0.3259` | `0.6319` | `-0.0037` | `0.9297` | `0.00%` | `0.00%` | Baseline |
| **`t+6h`** | `linear_ar` | `6,811` | `0.3437` | `0.6085` | `+0.0065` | `0.9348` | `+3.70%` | `-5.47%` | Mixed (RMSE only) |
| **`t+6h`** | `hist_gradient_boosting` | `6,811` | `0.4031` | `0.6688` | `+0.0703` | `0.9213` | `-5.84%` | `-23.68%` | No / No |
| **`t+12h`** | `persistence` | `6,769` | `0.5228` | `0.9677` | `-0.0105` | `0.8360` | `0.00%` | `0.00%` | Baseline |
| **`t+12h`** | `linear_ar` | `6,769` | `0.5589` | `0.9545` | `+0.0108` | `0.8405` | `+1.37%` | `-6.89%` | Mixed (RMSE only) |
| **`t+12h`** | `hist_gradient_boosting` | `6,769` | `0.5861` | `0.9732` | `+0.0976` | `0.8341` | `-0.57%` | `-12.09%` | No / No |
| **`t+24h`** | `persistence` | `6,677` | `0.7246` | `1.3707` | `-0.0287` | `0.6719` | `0.00%` | `0.00%` | Baseline |
| **`t+24h`** | `linear_ar` | `6,677` | `0.7477` | `1.3159` | `+0.0109` | `0.6976` | `+4.00%` | `-3.19%` | Mixed (RMSE only) |
| **`t+24h`** | `hist_gradient_boosting` | `6,677` | `0.7473` | `1.2923` | `+0.1168` | `0.7084` | `+5.72%` | `-3.13%` | Mixed (RMSE only) |

*(Validation `2023` also showed `linear_ar` beating persistence at `+1h` [`RMSE 0.0589 vs 0.0659 m`, `+10.57%`] while `hist_gradient_boosting` underperformed persistence across all horizons `-7.82%` to `-35.27%`.)*

---

## 4. High-Water-Level Test Subsets (`2024–2025` Flood Surges)

| Horizon | High-Water Subset (`y_true`) | `persistence` MAE / RMSE (m) | `linear_ar` MAE / RMSE / Bias (m) | `hist_gradient_boosting` MAE / RMSE / Bias (m) | High-Water Finding |
| :---: | :--- | :---: | :---: | :---: | :--- |
| **`t+1h`** | `>= 346m` (`n=492`) | `0.1266 / 0.2183` | **`0.1092 / 0.1697`** (`-0.053`) | `0.6244 / 0.8422` (`+0.005`) | **`linear_ar` beats persistence (`+22.29%` RMSE)** |
| **`t+1h`** | `>= 348m` (`n=364`) | `0.1150 / 0.2038` | **`0.1030 / 0.1600`** (`-0.059`) | `0.7795 / 0.9682` (`+0.021`) | **`linear_ar` beats persistence (`+21.48%` RMSE)** |
| **`t+1h`** | `>= 350m` (`n=266`) | `0.0849 / 0.1595` | `0.0892 / 0.1385` (`-0.064`) | `0.9313 / 1.0878` (`+0.081`) | `linear_ar` beats RMSE (`+13.22%`), trails MAE slightly |
| **`t+6h`** | `>= 348m` (`n=365`) | **`0.6736 / 1.0204`** | `0.8968 / 1.1533` (`-0.679`) | `1.1757 / 1.4386` (`-0.404`) | **Both ML models lose to persistence** (`-13%` to `-41%` RMSE) |
| **`t+12h`** | `>= 348m` (`n=369`) | **`1.2634 / 1.7769`** | `1.7184 / 2.1399` (`-1.479`) | `1.7389 / 2.1868` (`-1.115`) | **Both ML models lose to persistence** (severe negative bias) |
| **`t+24h`** | `>= 348m` (`n=369`) | **`2.1603 / 2.9459`** | `2.9048 / 3.5079` (`-2.742`) | `2.6623 / 3.2916` (`-2.439`) | **Both ML models lose to persistence** (`-2.44` to `-2.74 m` bias) |

### Crucial Scientific Diagnosis
- **At `t+1h` nowcasting:** `linear_ar` genuinely outperforms Persistence (`+18.53%` RMSE overall, `+21.48%` at `>= 348 m`) by exploiting immediate hourly hydrograph slope inertia (`stage_t - stage_lag_1h`). `hist_gradient_boosting` severely underperforms on high stages because leaf regularization suppresses rare extreme extrapolation (e.g., at `2025-09-28 06:00 -> 07:00`, actual `353.92 m`, `linear_ar = 353.80 m`, `HGBR = 351.89 m`).
- **At `t+6h`, `t+12h`, and `t+24h`:** Neither `linear_ar` nor `hist_gradient_boosting` genuinely beats Persistence for flood peaks. Small overall RMSE gains (`1.37%–5.72%`) occur only because `>93%` of hours lie at low/receding baseflow where regression-to-the-mean damping reduces squared deviations, while actively **degrading flood-surge accuracy and underpredicting peaks by `-0.68 m` to `-3.12 m`** (documented directly in [`nanded_sep2025_episode_predictions.csv`](backend/data/real_world/experiments/phase2f/nanded_sep2025_episode_predictions.csv)).

---

## 5. Mandatory Answers to Final Report Questions

1. **Did the experiment complete successfully?** **Yes** — cleanly executed across all 4 chronological horizons with zero cross-partition leakage, zero modification of raw/cleaned CWC files, and full reproducibility.
2. **Which forecast horizons were evaluated?** **`t+1h`**, **`t+6h`**, **`t+12h`**, and **`t+24h`**.
3. **Do the models outperform persistence on the held-out test period?**
   - **`t+1h`:** **`linear_ar` clearly outperforms persistence** on overall test (`RMSE 0.1247 vs 0.1531 m`, `+18.53%`; `MAE 0.0534 vs 0.0629 m`, `+15.12%`) and high-water periods `>= 346–348 m` (`+21.48%` to `+22.29%` RMSE). `hist_gradient_boosting` fails to beat persistence.
   - **`t+6h`, `t+12h`, `t+24h`:** **No honest overall operational gain** — both ML models worsen MAE overall (`-3.1%` to `-23.7%`) and lose substantially to persistence during high-water flood periods (`y_true >= 346–350 m`), exhibiting heavy downward bias (`-0.61 m` to `-3.12 m`).
4. **Which limitations remain?** Only hourly monsoon regimes provide contiguous lag sequences (`~6.7k–6.9k` test hours vs `3×/day` non-monsoon); validation year `2023` had no flood peaks above `345.13 m`; tree models fail to extrapolate above rare training extremes; univariate stage lags regress high surges downward.
5. **Are additional rainfall and dam-release data necessary?** **Yes — strictly necessary.** Without `IMD/RAINFALL` catchment precipitation, upstream Godavari mainstem gauges (`Gangakhed`, `Dhalegaon`, `Purna`), and `S.C.V.P. Vishnupuri` / `Jayakwadi` gate-release time series, multi-hour (`>= 6h`) models cannot distinguish a sudden rising flood wave from seasonal mean reversion.
6. **Is the experiment suitable for further academic research?** **Yes, strictly as an academic baseline benchmark** demonstrating (a) where pure autoregressive stage inertia helps (`t+1h`), and (b) quantitatively why exogenous rainfall and upstream reservoir releases are indispensable for `>= 6h` flood-wave forecasting. Not suitable for live dashboard integration or operational warnings.

---

## 6. Artifact & Hash Inventory (`backend/data/real_world/experiments/phase2f/`)

- [`nanded_stage_forecast_experiment_results.json`](backend/data/real_world/experiments/phase2f/nanded_stage_forecast_experiment_results.json) — `46,805` bytes, `SHA-256: 0332ced89609a842f40901421c45c07ec8636228a431cb48b866439aebb29f3b`
- [`nanded_stage_forecast_metrics.csv`](backend/data/real_world/experiments/phase2f/nanded_stage_forecast_metrics.csv) — `6,565` bytes, `SHA-256: 8e1d7e64a39a85437803b2d9091719d7bc868bd3188c6d4e5de0f0fa09c0581d`
- [`nanded_sep2025_episode_predictions.csv`](backend/data/real_world/experiments/phase2f/nanded_sep2025_episode_predictions.csv) — `1,449` bytes, `SHA-256: 92ef57bdfc130d131020e22daa668e9595a538e4e6139336345783a3216f27ac`
- Model artifacts in `backend/data/real_world/experiments/phase2f/models/`: `nanded_stage_linear_ar_h{1,6,12,24}.joblib` and `nanded_stage_hgbr_h{1,6,12,24}.joblib`.
