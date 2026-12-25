# CrisisMind 3.1 — Final Scientific & Technical Limitations

**Date:** `2026-12-13`
**Branch:** `feature/crisismind-3.1`
**Scope:** Nanded Real-World Flood Research Track (Phases 2A–3L)

> **Important Notice:** CrisisMind 3.1 is an **academic, offline research workflow**. It is **NOT** an operational flood-warning system and must **NOT** be used for emergency decision-making, evacuation alerts, or household-level risk assessment.

---

## 1. Hydrological & Meteorological Data Limitations

1. **Missing Reservoir & Dam Outflow Records:**
   - Timestamped outflow, gate-release, and spillway discharge records for **Vishnupuri Barrage (S.C.V.P. Nanded)** and **Jayakwadi Dam** remain unavailable in machine-readable public form.
   - Because Vishnupuri Barrage directly regulates downstream Nanded river stage, missing release data is a primary physical bottleneck for 12–24 hour stage forecasting.
2. **NASA POWER Daily Rainfall Ablation (`NO_IMPROVEMENT`):**
   - Phase 2K evaluated NASA POWER daily precipitation (`0.5° × 0.625°` MERRA-2 grid) aligned causally to hourly CWC stage forecasts.
   - Verdict: **`NO_IMPROVEMENT`** over the Phase 2H C2 multi-gauge baseline; coarse daily satellite-reanalysis rainfall does not capture sub-daily convective storms or reservoir-controlled stage rises.
3. **High-Water Underprediction & Sparse Extreme Samples:**
   - Phase 2I independent audit (`PARTIAL`) found that overall hourly metrics are dominated by ordinary stable-water periods, while C2 exhibits negative 24-hour NSE and underprediction bias at high water (`>= 348 m`), with very few observations near CWC warning (`353.0 m`) and danger (`354.0 m`) levels.
4. **Gauge Datum Uncertainty:**
   - Official zero-gauge elevation metadata conflicts between CWC and secondary references were documented in Phase 2J and preserved without forced correction.

---

## 2. Geospatial, Boundary & Satellite Limitations

1. **17 Unresolved Micro-Level Locations:**
   - Out of 22 registered Nanded flood-prone locations (Phase 3A), only **5 federal CWC gauge sites** (`Nanded`, `Yelli`, `Betmogra`, `Degloor`, `Rui`) have verified coordinates and are plotted on the research map.
   - The remaining **17 locations** (including Mukhed villages such as Hasnaal, Ravangaon, Bhingoli, Bhaswadi, and NWCMC urban wards/ghats) lack verified official coordinates or ward/village boundaries and are intentionally excluded from map plotting.
2. **Unavailable Authoritative Vector Boundaries:**
   - Official GIS polygons for Nanded district, Mukhed taluka, villages, and NWCMC municipal wards could not be acquired programmatically (portal timeouts/SSL/access restrictions). Formal academic data-request drafts were prepared in Phase 3I (`backend/data/real_world/phase3i/request_drafts/`) but have not been submitted.
3. **Sentinel-1 SAR Imagery Blocked (`SATELLITE_ACQUISITION_BLOCKED`):**
   - Phase 3D confirmed Copernicus Data Space Ecosystem download authentication was not configured, so no raw Sentinel-1 SAR imagery was downloaded, preprocessed, or classified for historical flood extent.
4. **Generalized Reference Layers:**
   - Distance-to-river metrics use the generalized `1:10M` Natural Earth Godavari centerline (missing smaller tributaries).
   - Population figures use WorldPop 2020 gridded estimates (`est.`), not official Census village/ward counts.

---

## 3. Technical & Browser Verification Limitations

1. **Automated Browser Inspection Unavailable:**
   - Chrome DevTools MCP (`DevToolsActivePort` ENOENT) and `playwright`/`selenium` are unavailable in this environment, so live browser DOM, Leaflet tile/marker paint, DevTools console, and responsive viewport checks require manual inspection in a user browser (`http://127.0.0.1:5173/research_v31.html`).
2. **Track Isolation:**
   - CrisisMind 3.0 (`backend/main.py` on port `8000`) uses synthetic demonstration data and remains intentionally separate from CrisisMind 3.1 (`backend/research_app_v31.py` on port `8031`).
3. **Launcher Port Guard:**
   - `START_CRISISMIND_3_1.ps1` refuses to kill pre-existing processes occupying ports `8000`, `8031`, or `5173`; any pre-existing services must be stopped manually or via `-Stop` (if started by the launcher).

---

## 4. Remaining Work Before Future Research Phases

1. Submit the Phase 3I academic data-request letters to MRSAC/Mahabhumi, NWCMC, GMIDC/Maharashtra WRD, and DDMA Nanded.
2. Acquire authenticated Sentinel-1 SAR scenes for documented September 2024 / September 2025 flood events.
3. Acquire timestamped Vishnupuri/Jayakwadi dam release series before attempting any new stage-forecasting model training.
4. Complete manual browser verification of `http://127.0.0.1:5173/research_v31.html` using the checklist in `CRISISMIND_3_1_PHASE_3K_BROWSER_VERIFICATION_REPORT.md`.
