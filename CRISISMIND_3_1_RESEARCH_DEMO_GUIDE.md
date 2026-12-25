# CRISISMIND 3.1 — RESEARCH DEMONSTRATION GUIDE (NANDED FLOOD STUDY)

*A plain-language walkthrough for academic project demonstration (Phases 2A–3K).*

---

## 1. The Nanded Flood-Study Problem
- **Why CrisisMind 3.0 Wasn't Enough:** The original CrisisMind 3.0 ML model was trained on **synthetic data** (`is_synthetic = True`) for generic 3-class risk (`Low`, `Medium`, `High`). Synthetic numbers cannot prove real-world flood forecasting accuracy.
- **Our Real-World Target:** **Nanded City** on the **Godavari River** in Maharashtra (Central Water Commission gauge `Nanded Old Bridge`, `RL_of_zeroGauge = 340.50 m MSL`, `Warning = 353.00 m`, `Danger = 354.00 m`, `HFL = 357.10 m` in `2006`).
- **Core Question:** Using only real government river, rainfall, and geographic data (`2014–2025`), how accurately can we forecast Nanded's water level `1 to 24 hours` ahead, and what geographic data is needed to map flood exposure at the village/ward level?

---

## 2. Real-World Datasets Acquired
We acquired and `SHA-256` checksum-verified real datasets without modifying or fabricating values:
1. **CWC Hourly River Stage (`2014–2025`):** `53,702` rows for `Nanded` (`50,879` clean timestamps) + `308,100` rows for upstream Godavari/Purna gauges (`Dhalegaon`, `Gangakhed`, `Zari`, etc.).
2. **CWC Daily Discharge (`2014–2025`):** `13,329` rows (`m³/s` at `08:00/08:30 IST`).
3. **NASA POWER Daily Precipitation (`2014–2025`):** `17,532` rows (`4,383` days × `4` points, `0` missing days, explicit `0.0 mm` dry days).
4. **Open-Access Geospatial Layers (`Nanded Core: 18.50–19.65°N, 77.00–78.00°E`):**
   - `Copernicus DEM GLO-30` (`30 m` elevation & Horn 3×3 slope)
   - `ESA WorldCover 2021` (`10 m` land cover)
   - `WorldPop 2020` (`~1 km` estimated gridded population)
   - `Natural Earth 1:10M` Godavari river centerline

---

## 3. Data-Quality Problems Discovered
Real-world Indian hydrological data had serious quality issues that would break a naive ML pipeline:
- **Duplicate & Conflicting Timestamps:** `2,489` duplicate pairs at Nanded (`323` with conflicting water levels — flagged and excluded rather than averaged).
- **Mixed-Datum & Sensor Spikes:** `61` rows in Feb–Mar 2017 (`2.63–2.93 m` gauge-height instead of `m MSL`), `383` `>500 m` outliers at `Gangakhed`, `3,688` negative rows at `Purna`, and a `2,576,385 m³/s` discharge outlier at `Nanded`.
- **Target Leakage Risk:** Downstream gauge `Yelli` peaks `1–13 hours` *after* Nanded — strictly excluded from predictors.
- **Rainy-Only CWC Rainfall Logs:** CWC daily rainfall (`8,442` rows) logged `0` explicit `0.0 mm` dry days and mixed 3-hourly totals into a daily table, making it unusable.

---

## 4. River-Stage Forecasting Experiments (Phases 2F–2K)
We used strict chronological splits (**Train `2014–2022`**, **Val `2023`**, **Test `2024–2025`**) and compared against Persistence (`y_hat = stage_t`):
- **Phase 2F (Nanded Stage-Only):** Good at `t+1h` (`+18.5%` RMSE vs Persistence), but lost to Persistence during `>= 348 m` high-water surges at `t+6h..t+24h` (`-14%` to `-21%`).
- **Phase 2H (`Config C2`: Nanded + 3 Upstream Gauges `Dhalegaon`, `Gangakhed`, `Zari`):** Beat Stage-Only across **all 4 horizons** (`+2.7%` at `1h`, `+10.5%` at `6h`, `+15.5%` at `12h`, `+13.5%` at `24h`) and eliminated `t+6h..t+12h` high-water losses (**`PARTIAL_IMPROVEMENT`**).
- **Phase 2I (Independent Robustness Audit):** Showed `t+24h` high-water (`>= 348 m`) still has negative `NSE = -2.03` and `-2.07 m` underprediction bias (`51%` of MSE is bias²) because **Vishnupuri & Jayakwadi dam gate releases** are missing, and only `51` correlated hours exist at `>= 353 m` Warning Level (`0` hours at `>= 354 m` Danger Level).
- **Phase 2K (Adding NASA POWER Daily Rainfall):** Resulted in **`NO_IMPROVEMENT`** (`-0.08%` to `-0.26%` RMSE vs `C2`), because coarse `0.5°` daily totals ending at `~00:24 IST` miss same-day convective storms.

---

## 5. Geospatial & Micro-Level Exposure Analysis (Phases 3A–3H)
- **Three Separate Flood Mechanisms:** Godavari mainstem/dam-release flooding (`Nanded City ghats`, `2024-09`, `2025-09`), tributary flash/backwater flooding (`Hasnaal`, `Ravangaon` on Lendi River, `2025-08`), and urban stormwater waterlogging (`2023-07`, when Nanded Old Bridge stayed at `345.13 m`).
- **Nanded Core Findings (`18.50–19.65°N, 77.00–78.00°E`):** `73.63%` flat terrain (`< 2°` slope), `76.94%` cropland, `1.79%` built-up (`54.51%` built-up within `1 km` of Nanded Old Bridge).
- **Strict Coordinate Honesty:** Only `5` federal CWC gauges have verified coordinates; `17` other flood-prone locations (including `Vishnupuri`, `Govardhan Ghat`, and `Hasnaal` — ambiguous between `545561` & `545553`) are kept unplotted rather than guessed.

---

## 6. Research Dashboard Functionality (Phases 3I–3K)
- **Completely Isolated:** Runs on `http://127.0.0.1:8031` (FastAPI) and `http://127.0.0.1:5173/research_v31.html` (React + Leaflet) without touching CrisisMind 3.0.
- **What It Shows:** Interactive map of the `5` verified CWC gauges, `1 km` local terrain/land-cover/WorldPop summaries, measured `2024–2025` peaks, clearly labelled experimental `t+1h..t+24h` forecast metrics, and a separate table of the `17` unplotted unresolved locations.

---

## 7. Current Limitations
1. No continuous Vishnupuri / Jayakwadi dam gate-outflow data (`m³/s`).
2. `Sentinel-1` SAR flood-extent `.SAFE` imagery blocked by missing CDSE OAuth2 credentials (`HTTP 401`).
3. Official district, taluka, village (`Survey of India` / `Mahabhumi`), and `NWCMC` ward polygons unavailable (4 formal academic request drafts prepared, not sent).
4. Not an operational flood-warning or household-risk system.

---

## 8. Future Research Requirements
1. Submit the 4 Phase 3I academic data requests to `MRSAC/Mahabhumi`, `NWCMC`, `GMIDC/WRD`, and `DDMA Nanded`.
2. Acquire sub-daily (`1h–3h`) rainfall (`GPM IMERG` / `IMD` radar) and `Sentinel-1` SAR flood-extent scenes (with CDSE account) for `2024–2025` inundation validation.
3. Re-evaluate `>= 24h` flood-peak models once Vishnupuri/Jayakwadi gate-release hydrographs are integrated.
