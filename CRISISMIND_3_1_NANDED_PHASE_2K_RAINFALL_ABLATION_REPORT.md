# CRISISMIND 3.1 — PHASE 2K: NASA POWER RAINFALL ABLATION REPORT

**Experiment Date:** 2026-12-12
**Target Station:** CWC `Nanded` (`19.1500°N, 77.3100°E`, `RL_of_zeroGauge = 340.5000 m`, `m MSL`)
**Scope:** Controlled Offline Research Ablation (Zero CrisisMind 3.0 Changes, Zero Phase 2B–2J Modifications)
**Service:** [`backend/services/nanded_phase2k_rainfall_ablation_v31.py`](backend/services/nanded_phase2k_rainfall_ablation_v31.py)
**Runner:** [`backend/scripts/run_nanded_phase2k_rainfall_ablation_v31.py`](backend/scripts/run_nanded_phase2k_rainfall_ablation_v31.py)
**Outputs:** [`backend/data/real_world/experiments/phase2k/`](backend/data/real_world/experiments/phase2k/)

---

## Final Scientific Verdict: **`NO_IMPROVEMENT`**

Adding causally aligned **NASA POWER `PRECTOTCORR`** daily precipitation (`2014–2025`, `0.5° × 0.625°` MERRA-2) to the Phase 2H `Config C2` baseline does **not** improve Nanded river-stage forecasting on identical matched held-out `2024–2025` test origins:
1. **Overall RMSE & MAE:** `Config C (C2 + NASA Rain)` is slightly worse than `Config B (Phase 2H C2)` in overall RMSE at all four horizons (`-0.08%` at `t+1h`, `-0.14%` at `t+6h`, `-0.26%` at `t+12h`, `-0.10%` at `t+24h`) and slightly worse in overall MAE (`+0.0005` to `+0.0065 m`).
2. **Dependence-Aware Uncertainty:** `48h` moving-block bootstrap 95% CIs for `RMSE(C2+Rain - C2)` include zero at all 4 horizons, while `MAE(C2+Rain - C2)` 95% CIs show a small statistically significant degradation (`> 0`) at `t+1h`, `t+6h`, and `t+12h`.
3. **High-Water & Warning-Level Performance:** At `>= 348 m` (`n = 362–367`), `C2 + Rain` fails to fix `C2`'s `t+24h` underprediction bias (`-2.1132 m` vs `-2.0740 m`) or negative NSE (`-2.0347` vs `-2.0296`). At `>= 353 m` (CWC Warning Level, `n = 51`), `C2 + Rain` degrades RMSE by `-9.38%` (`t+1h`), `-14.35%` (`t+6h`), and `-3.42%` (`t+12h`).

---

## 1. Rainfall Dataset Audit (Task 1)

Inspected all 4 raw JSONs in `backend/data/real_world/phase2j/raw/`, [nasa_power_manifest.json](file:///C:/Users/prana/CrisisMind/backend/data/real_world/phase2j/manifests/nasa_power_manifest.json), and [nasa_power_godavari_daily_precip_2014_2025.csv](file:///C:/Users/prana/CrisisMind/backend/data/real_world/phase2j/processed/nasa_power_godavari_daily_precip_2014_2025.csv):
- **Grid-Cell Distinctness:** All 4 named points (`Nanded [77.31, 19.15]`, `Dhalegaon [76.366, 19.2]`, `Gangakhed_WL [76.75, 18.98]`, `Zari [76.773, 19.395]`) have distinct daily series (`2,321–2,408` differing days out of `4,383`), though they represent spatially correlated adjacent `0.5° × 0.625°` MERRA-2 cells rather than independent point gauges.
- **Variable & Time Standard:** `PRECTOTCORR` (`mm/day`, MERRA-2 assimilation, `fill_value = -999.0`, `time_standard = "LST"` Local Solar Time).
- **Completeness & Zero Semantics:** `4,383 / 4,383` days per point (`0` missing `-999` values), with `2,073–2,151` explicit `0.0 mm` dry-day records per point.
- **License & Checksums:** Public Domain / NASA Open Data Policy (`CC0`-equivalent); processed CSV `SHA-256: 38A07C74E1916629C48E55626CEAD39114A3C2372A643239E3B021228C51FA79` (`1,758,439` bytes).

---

## 2. Causal Feature Availability (Task 2)

- Because NASA POWER `LST` daily totals cover `00:00–23:59 LST` (`~00:24 IST` next day in Nanded/Parbhani), a completed day `D` is strictly causal at hourly origin `ts` (in `IST`) only when:
  - `D <= ts.date() - 1 day` if `ts.hour >= 1`
  - `D <= ts.date() - 2 days` if `ts.hour == 0`
- All 7 antecedent days (`latest_d`, `prev_d`, `sum_3d`, `sum_7d` across the 4 points = `16` features) must fall inside the same chronological partition (`Train 2014–2022`, `Val 2023`, `Test 2024–2025`) as `ts`.
- **Operational Latency Note:** MERRA-2 is a retrospective reanalysis product (not a real-time gauge feed), so this experiment tests offline hydrological signal value only.

---

## 3. Controlled Ablation Results on Identical Matched Test Origins (Task 3)

Matched sample counts across all 3 configurations (`Train / Val / Test`): `30,455 / 3,636 / 6,833` (`t+1h`), `30,394 / 3,631 / 6,789` (`t+6h`), `30,353 / 3,626 / 6,747` (`t+12h`), `30,285 / 3,616 / 6,655` (`t+24h`).

| Horizon | Subset (`n`) | Config | MAE (m) | RMSE (m) | Bias (m) | NSE | RMSE vs C2 |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| `t+1h` | `test_all` (`6,833`) | `A: Persistence` | `0.0629` | `0.1532` | `-0.0005` | `0.9958` | `-23.90%` |
| `t+1h` | `test_all` (`6,833`) | `B: Phase 2H C2` | **`0.0588`** | **`0.1237`** | `+0.0004` | **`0.9973`** | `0.00%` |
| `t+1h` | `test_all` (`6,833`) | `C: C2 + NASA Rain` | `0.0593` | `0.1238` | `+0.0004` | `0.9973` | `-0.08%` |
| `t+1h` | `>= 348 m` (`362`) | `B / C (C2 / C2+Rain)` | `0.0854 / 0.0873` | `0.1385 / 0.1390` | `-0.0238 / -0.0241` | `0.9929 / 0.9929` | `-0.40%` |
| `t+1h` | `>= 353 m` (`51`) | `B / C (C2 / C2+Rain)` | `0.0812 / 0.0909` | `0.1159 / 0.1268` | `-0.0574 / -0.0596` | `0.8203 / 0.7850` | `-9.38%` |
| `t+6h` | `test_all` (`6,789`) | `A: Persistence` | **`0.3262`** | `0.6324` | `-0.0037` | `0.9295` | `-15.62%` |
| `t+6h` | `test_all` (`6,789`) | `B: Phase 2H C2` | `0.3344` | **`0.5470`** | `+0.0077` | **`0.9473`** | `0.00%` |
| `t+6h` | `test_all` (`6,789`) | `C: C2 + NASA Rain` | `0.3380` | `0.5477` | `+0.0061` | `0.9471` | `-0.14%` |
| `t+6h` | `>= 348 m` (`363`) | `B / C (C2 / C2+Rain)` | `0.5509 / 0.5649` | `0.8021 / 0.7995` | `-0.3372 / -0.3413` | `0.7645 / 0.7660` | `+0.32%` |
| `t+6h` | `>= 353 m` (`51`) | `B / C (C2 / C2+Rain)` | `0.4920 / 0.5699` | `0.6613 / 0.7562` | `-0.3203 / -0.3230` | `-4.8527 / -6.6527` | `-14.35%` |
| `t+12h` | `test_all` (`6,747`) | `A: Persistence` | `0.5231` | `0.9685` | `-0.0095` | `0.8355` | `-19.70%` |
| `t+12h` | `test_all` (`6,747`) | `B: Phase 2H C2` | **`0.5095`** | **`0.8091`** | `+0.0118` | **`0.8852`** | `0.00%` |
| `t+12h` | `test_all` (`6,747`) | `C: C2 + NASA Rain` | `0.5159` | `0.8112` | `+0.0060` | `0.8846` | `-0.26%` |
| `t+12h` | `>= 348 m` (`367`) | `B / C (C2 / C2+Rain)` | `1.0434 / 1.0691` | `1.4860 / 1.4867` | `-0.8689 / -0.8842` | `0.2068 / 0.2061` | `-0.05%` |
| `t+12h` | `>= 353 m` (`51`) | `B / C (C2 / C2+Rain)` | `0.9223 / 0.9819` | `1.2476 / 1.2903` | `-0.5810 / -0.5486` | `-19.83 / -21.28` | `-3.42%` |
| `t+24h` | `test_all` (`6,655`) | `A: Persistence` | `0.7256` | `1.3722` | `-0.0281` | `0.6709` | `-20.41%` |
| `t+24h` | `test_all` (`6,655`) | `B: Phase 2H C2` | **`0.6846`** | **`1.1396`** | `+0.0043` | **`0.7730`** | `0.00%` |
| `t+24h` | `test_all` (`6,655`) | `C: C2 + NASA Rain` | `0.6904` | `1.1408` | `-0.0087` | `0.7726` | `-0.10%` |
| `t+24h` | `>= 348 m` (`367`) | `B / C (C2 / C2+Rain)` | `2.1083 / 2.1379` | `2.9041 / 2.9066` | `-2.0740 / -2.1132` | `-2.0296 / -2.0347` | `-0.08%` |
| `t+24h` | `>= 353 m` (`51`) | `B / C (C2 / C2+Rain)` | `3.5521 / 3.4435` | `4.3312 / 4.2286` | `-3.4765 / -3.4134` | `-250.02 / -238.27` | `+2.37%` |

- **Note on `>= 353 m` (`n = 51`):** Only 51 correlated hourly observations from 2 events exist at `>= 353 m`; no warning-level reliability can be claimed.
- **Episode-Level (`2024–2025`):** `C2 + NASA Rain` slightly improves `NANDED_2025_09` (`n=216`, `1.356` vs `1.400 m` at `t+12h`, `2.505` vs `2.530 m` at `t+24h`), but worsens `NANDED_2025_08` (`n=10–15`, `2.017` vs `1.844 m` at `t+12h`) and `NANDED_2024_09` (`n=168` at `t+1h..t+12h`).

---

## 4. Statistical Validation (Task 4)

| Horizon | `48h` Block RMSE(`C2+Rain - C2`) 95% CI | `48h` Block MAE(`C2+Rain - C2`) 95% CI | `>=348m` Day-Cluster RMSE(`C2+Rain - C2`) 95% CI | Rising-Limb Day-Cluster RMSE(`C2+Rain - C2`) 95% CI |
| :---: | :---: | :---: | :---: | :---: |
| `t+1h` | `[-0.0001, +0.0004]` (Incl. 0) | `[+0.0002, +0.0008]` (Worse, Excl. 0) | `[-0.0019, +0.0039]` (Incl. 0) | `[-0.0011, +0.0005]` (Incl. 0) |
| `t+6h` | `[-0.0032, +0.0050]` (Incl. 0) | `[+0.0003, +0.0073]` (Worse, Excl. 0) | `[-0.0456, +0.0515]` (Incl. 0) | `[-0.0190, +0.0080]` (Incl. 0) |
| `t+12h` | `[-0.0058, +0.0106]` (Incl. 0) | `[+0.0003, +0.0127]` (Worse, Excl. 0) | `[-0.0653, +0.0904]` (Incl. 0) | `[-0.0244, +0.0344]` (Incl. 0) |
| `t+24h` | `[-0.0107, +0.0131]` (Incl. 0) | `[-0.0037, +0.0153]` (Incl. 0) | `[-0.0613, +0.0654]` (Incl. 0) | `[-0.0119, +0.0515]` (Incl. 0) |

- **Scientific Conclusion:** Causal `NASA POWER` daily rainfall provides **no statistically meaningful improvement** over `Config C2` (upstream stage gauges only). Because `D_latest` ends at `~00:24 IST` before same-day convective storms and `0.5° × 0.625°` MERRA-2 smooths local peaks without Vishnupuri/Jayakwadi dam-release data, adding it to linear Ridge slightly increases variance/MAE without solving `>= 24h` flood surges.
