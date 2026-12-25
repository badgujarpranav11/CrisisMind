# CRISISMIND 3.1 — PHASE 2H: MULTI-INPUT RIVER-STAGE FORECASTING & ABLATION REPORT

**Experiment Date:** 2026-12-12
**Target Station:** CWC `Nanded` (`19.1500°N, 77.3100°E`, `RL_of_zeroGauge = 340.5000 m`, `m MSL`)
**Scope:** Research-Only Controlled Multi-Input Ablation (NOT operational warning or CrisisMind 3.0 deployment)
**Isolated Service:** [`backend/services/nanded_multi_input_forecast_v31.py`](backend/services/nanded_multi_input_forecast_v31.py)
**Runner Script:** [`backend/scripts/run_nanded_multi_input_forecast_v31.py`](backend/scripts/run_nanded_multi_input_forecast_v31.py)
**Outputs:** [`backend/data/real_world/experiments/phase2h/`](backend/data/real_world/experiments/phase2h/)

---

## Final Scientific Verdict: **`PARTIAL_IMPROVEMENT`**

1. **Qualified Upstream Inputs:** **`Dhalegaon`** hourly stage (`50,500` clean timestamps, `0` below zero-gauge), **`Gangakhed W/L Station`** hourly stage (`49,723` clean timestamps after excluding `383` `>500 m` outliers & `1` `<362 m` row), **`Zari`** hourly stage (`50,819` clean timestamps after excluding `19` `<373 m` rows & conflicts), and **`Dhalegaon` + `Nanded` daily discharge** (`m³/sec`, excluding `2,576,385 m³/s` on `2021-09-23` at Nanded; `Train` coverage reduced to `~33.5%` due to missing `2015/2018/2020/2021` upstream Q days).
2. **Evaluated Configurations:** `Config A` (Persistence), `Config B` (Phase 2F Stage-Only Linear), `Config C1` (`+ Dhalegaon` stage), `Config C2` (`+ Dhalegaon, Gangakhed & Zari` upstream stages), `Config E` (`+ Dhalegaon & Nanded` daily Q on Tier 2 matched subset), and `Config F` (all qualified stage + discharge inputs on Tier 2 matched subset). **`Config D (Rainfall)` was `SKIPPED_UNQUALIFIED_RAINFALL`** (0 explicit `0.0 mm` logs across `8,442` CWC rows + `3,379` non-`08:30 IST` entries + blocked IMD grids).
3. **Did Multi-Input Outperform Phase 2F?** **Yes — partially and substantially in `Config C2`!** Adding qualified upstream Godavari & Purna hourly stages (`C2`) beat Phase 2F (`Config B`) in overall RMSE across **all four horizons** (`t+1h` `+2.66%`, `t+6h` `+10.52%`, `t+12h` `+15.45%`, `t+24h` `+13.53%`) and eliminated Config B's `-14%` to `-21%` losses against persistence at `t+6h` & `t+12h` high-water (`>= 348 m`) and rising-limb periods. However, minor overall MAE tradeoffs persist at `t+1h`/`t+6h` vs Persistence/Config B, daily discharge (`Config E/F`) did **not** reliably beat `Config C2` alone, and `+24h` high-water bias remains `-2.074 m` without Vishnupuri/Jayakwadi dam outflows and rainfall.

---

## 1. Pre-Modeling Data-Quality Qualification & Feature Register

Full JSON register saved to [`feature_availability_register.json`](backend/data/real_world/experiments/phase2h/feature_availability_register.json):

### A. Qualified Features (Causal at Origin `t`, Pure `Asia/Kolkata` IST)
- **`Nanded` Stage History (`m MSL`):** `50,879` clean timestamps (`RL=340.50 m`); Phase 2F causal lags (`t, t-1h, t-2h, t-3h, t-6h, t-24h`).
- **`Dhalegaon` Upstream Mainstem Stage (`383.90–410.00 m MSL`):** `50,500` clean timestamps (`46` conflicts excluded, **`0` below zero-gauge**, **`0` `>500 m` outliers**); causal lags `t, t-12h, t-24h` (`delta_24h`).
- **`Gangakhed W/L Station` Upstream Mainstem Stage (`362.00–390.00 m MSL`):** `49,723` clean timestamps (`383` `>500 m` decimal outliers up to `1823.75 m`, `1` row `346.75 m` `< 362 m`, `241` conflicts excluded); causal lags `t, t-12h` (`delta_12h`).
- **`Zari` Upstream Purna Tributary Stage (`373.00–405.00 m MSL`):** `50,819` clean timestamps (`19` `< 373 m`, rare `455 m` spikes, `197` conflicts excluded); causal lags `t, t-12h`.
- **`Dhalegaon` & `Nanded` Daily Discharge (`0–20,000 m³/sec`):** Latest `08:00/08:30 IST` observation strictly `<= origin t` within `24h` and same partition; excludes **`Nanded` `2021-09-23 = 2,576,385.0 m³/s`**; reduces Tier 2 Train coverage to `~33.5%` (`10,498–10,538` vs `30,285–30,455` in Tier 1).

### B. Excluded Inputs & Documented Reasons
1. **`CWC Manual Daily Rainfall` (`8,442` rows):** **`0` zeros logged** across all 7 stations (`min = 0.01–0.2 mm`) + `3,379` non-`08:30 IST` entries inflating 2016 Dhalegaon to `610` rows -> cannot distinguish `0 mm` dry days from missing gauge outages (`Config D` skipped cleanly).
2. **`IMD/RAINFALL` (GEE) & `IMD Pune NetCDF`:** `SOURCE_VERIFIED_ACCESS_BLOCKED` (missing SDK/auth & Windows SSL root CA error).
3. **`Purna` Hourly Stage:** `3,688` below-zero-gauge rows down to `-641.00 m` vs `RL=358.00 m`.
4. **`G.R.BRIDGE` Hourly Stage:** Only `15` rows in `2014`, `0` in `2015`, `MeanSeaLevel=0`, `6214 m` spikes (redundant with Gangakhed).
5. **`Jaikwadi Dam` Hourly Stage & Releases:** `zg=0.0`, `msl=0`, corruptions `0.305–46390.57 m`, `0` outflow discharge rows.
6. **`Vishnupuri S.C.V.P.` Releases:** `SOURCE_NOT_FOUND` as machine discharge CSV (`0` NWDP/SCADA records).
7. **`Yelli`, `Betmogra`, `Degloor`, `Rui`:** Downstream leakage (`Yelli` peaks `+1h` to `+13h` after Nanded) or wrong sub-basin.

---

## 2. Tier 1 Matched-Origin Ablation Results (`Train 2014–2022`, `Val 2023`, `Test 2024–2025`)

Identical test origins across `Config A` (Persistence), `Config B` (Stage-Only Ridge), `Config C1` (`+ Dhalegaon`), and `Config C2` (`+ Dhalegaon + Gangakhed + Zari`):

| Horizon | Test `n` | Config | Overall Test MAE / RMSE / NSE | Skill vs Pers (RMSE / MAE) | High-Water `>=348m` MAE / RMSE / Bias (`n~362–367`) | Rising Limb (`delta1h>=0.05m`) MAE / RMSE / Bias (`n~766–789`) |
| :---: | :---: | :--- | :---: | :---: | :---: | :---: |
| **`t+1h`** | `6,833` | `A: Persistence` | `0.0629 / 0.1532 / 0.9958` | `0.0% / 0.0%` | `0.1155 / 0.2043 / -0.005` | `0.1919 / 0.2869 / -0.170` |
| **`t+1h`** | `6,833` | `B: Stage-Only` | **`0.0549`** `/ 0.1270 / 0.9971` | `+17.1% /` **`+12.8%`** | `0.1094 / 0.1661 / -0.065` | `0.1470 / 0.2214 / -0.077` |
| **`t+1h`** | `6,833` | `C1: +Dhalegaon` | `0.0562 / 0.1257 / 0.9972` | `+17.9% / +10.7%` | `0.0968 / 0.1535 / -0.049` | `0.1418 / 0.2167 / -0.072` |
| **`t+1h`** | `6,833` | **`C2: +All 3 Upst`** | `0.0588 /` **`0.1237 / 0.9973`** | **`+19.3%`** `/ +6.5%` | **`0.0854 / 0.1385 / -0.024`** (`+32.2%` vs Pers) | **`0.1313 / 0.2063 / -0.053`** (`+28.1%` vs Pers) |
| **`t+6h`** | `6,789` | `A: Persistence` | **`0.3262`** `/ 0.6324 / 0.9295` | `0.0% / 0.0%` | `0.6767 / 1.0232 / -0.135` | `0.6473 / 0.9145 / -0.365` |
| **`t+6h`** | `6,789` | `B: Stage-Only` | `0.3457 / 0.6112 / 0.9342` | `+3.3% / -6.0%` | `0.9112 / 1.1672 / -0.694` (`-14.1%` vs Pers!) | `0.6802 / 0.9347 / -0.300` |
| **`t+6h`** | `6,789` | `C1: +Dhalegaon` | `0.3431 / 0.5863 / 0.9394` | `+7.3% / -5.2%` | `0.7357 / 1.0065 / -0.552` | `0.6256 / 0.8590 / -0.258` |
| **`t+6h`** | `6,789` | **`C2: +All 3 Upst`** | `0.3344 /` **`0.5470 / 0.9473`** | **`+13.5%`** `/ -2.5%` | **`0.5509 / 0.8021 / -0.337`** (`+21.6%` vs Pers, `+31.3%` vs B) | **`0.5173 / 0.7164 / -0.121`** (`+21.7%` vs Pers) |
| **`t+12h`** | `6,747` | `A: Persistence` | `0.5231 / 0.9685 / 0.8355` | `0.0% / 0.0%` | `1.2688 / 1.7816 / -0.455` | `0.9357 / 1.2790 / -0.358` |
| **`t+12h`** | `6,747` | `B: Stage-Only` | `0.5607 / 0.9570 / 0.8394` | `+1.2% / -7.2%` | `1.7442 / 2.1614 / -1.508` (`-21.3%` vs Pers!) | `1.0518 / 1.4565 / -0.469` |
| **`t+12h`** | `6,747` | `C1: +Dhalegaon` | `0.5380 / 0.8867 / 0.8621` | `+8.4% / -2.8%` | `1.3445 / 1.8326 / -1.200` | `0.9375 / 1.2890 / -0.388` |
| **`t+12h`** | `6,747` | **`C2: +All 3 Upst`** | **`0.5095 / 0.8091 / 0.8852`** | **`+16.5% / +2.6%`** | **`1.0434 / 1.4860 / -0.869`** (`+16.6%` vs Pers, `+31.3%` vs B) | **`0.7618 / 1.0323 / -0.206`** (`+19.3%` vs Pers) |
| **`t+24h`** | `6,655` | `A: Persistence` | `0.7256 / 1.3722 / 0.6709` | `0.0% / 0.0%` | `2.1706 / 2.9538 / -1.196` | `1.1729 / 1.6985 / -0.261` |
| **`t+24h`** | `6,655` | `B: Stage-Only` | `0.7493 / 1.3179 / 0.6965` | `+4.0% / -3.3%` | `2.9363 / 3.5342 / -2.777` (`-19.7%` vs Pers!) | `1.3374 / 2.0012 / -0.500` |
| **`t+24h`** | `6,655` | `C1: +Dhalegaon` | `0.7041 / 1.1916 / 0.7519` | `+13.2% / +3.0%` | `2.2517 / 3.0490 / -2.182` | `1.1510 / 1.7134 / -0.391` |
| **`t+24h`** | `6,655` | **`C2: +All 3 Upst`** | **`0.6846 / 1.1396 / 0.7730`** | **`+17.0% / +5.6%`** | **`2.1083 / 2.9041 / -2.074`** (`+1.7%` vs Pers, `+17.8%` vs B) | **`1.0340 / 1.5503 / -0.311`** (`+8.7%` vs Pers) |

---

## 3. Tier 2 Matched Daily Discharge Summary (`Train n=10,498–10,538`, `Test n=6,578–6,756`)

Evaluating `Config E` (`B + daily discharge`) and `Config F` (`C2 + daily discharge`) on the exact reduced `discharge_available` origins shows:
- **`Config E` (`+ daily Q` over `Config B`):** Minimal overall RMSE change (`+0.2%` to `+2.9%`) and **worsened `>= 348 m` RMSE** (`-0.44%` to `-1.32%` vs Config B; `-1.1%` to `-16.9%` vs Persistence).
- **`Config F` (`C2 + daily Q` vs `C2` alone on matched Tier 2 origins):** Slightly worse overall RMSE/high-water performance than `C2` alone across `1h`, `6h`, and `12h` (e.g., `6h >= 348m` RMSE degrades from `0.7847 m` in `C2` to `0.8668 m` in `F`, and at `24h >= 348m` from `2.8673 m` to `2.9616 m`), because daily `08:00 IST` snapshots lose sub-daily dynamics and shrink training coverage by two-thirds (`2015`, `2018`, `2020`, `2021` gaps).

---

## 4. Artifact Inventory, Checksums & Mandatory Research Assessment

- [feature_availability_register.json](file:///C:/Users/prana/CrisisMind/backend/data/real_world/experiments/phase2h/feature_availability_register.json) — `5,286` bytes, `SHA-256: 32cc1d0e6151e6a3b258fb577996cb5e0f0d067c251402666a5aef262ea4cff1`
- [nanded_multi_input_ablation_metrics.csv](file:///C:/Users/prana/CrisisMind/backend/data/real_world/experiments/phase2h/nanded_multi_input_ablation_metrics.csv) — `16,078` bytes, `SHA-256: 7de0fa5b693eb22979a607c886b44c58a1cd043e85f44b83837da0d4fc64c43b` (`108` rows)
- [nanded_multi_input_experiment_results.json](file:///C:/Users/prana/CrisisMind/backend/data/real_world/experiments/phase2h/nanded_multi_input_experiment_results.json) — `136,640` bytes, `SHA-256: b3fe869f219bd2a34dc56c491ad781e3f5975333e2d44f16fbc8019edd209332`
- [`models/`](backend/data/real_world/experiments/phase2h/models/): Isolated Ridge artifacts (`tier{1,2}_config_*_h{1,6,12,24}.joblib`).

**Academic Suitability:** **Yes (`PARTIAL_IMPROVEMENT`)** — clearly validates the physical hydrological gain of upstream Godavari/Purna gauges (`C2`) for `1h–12h` stage & surge forecasting over univariate `Config B`, while proving quantitatively why gridded rainfall (`IMD/RAINFALL`) and Vishnupuri/Jayakwadi dam gate-release records are required for reliable `>= 24h` flood peak prediction. Never integrate into CrisisMind 3.0 APIs or use for operational warnings.
