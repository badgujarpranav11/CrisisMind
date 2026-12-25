# CRISISMIND 3.1 — PHASE 3I: FORMAL DATA REQUEST PACKAGE & RESEARCH DASHBOARD REPORT

**Completion Date:** 2026-12-12
**Branch:** `feature/crisismind-3.1`
**Isolated Backend API:** [`backend/research_app_v31.py`](backend/research_app_v31.py) -> `/api/v31/research/nanded-dashboard`
**Isolated Frontend UI:** [`frontend/research_v31.html`](frontend/research_v31.html) -> [`frontend/src/pages/NandedResearchDashboardV31.jsx`](frontend/src/pages/NandedResearchDashboardV31.jsx)
**Deliverables:** [`backend/data/real_world/phase3i/`](backend/data/real_world/phase3i/)

---

## Final Verdict: **`RESEARCH_DASHBOARD_READY_WITH_LIMITATIONS`**

1. **Formal Academic Data-Request Package (`4` Drafts Prepared, Zero Sent):** Separate, concise, non-commercial academic request letters (without invented personal names, addresses, or designations) were created under `backend/data/real_world/phase3i/request_drafts/` for **MRSAC / Mahabhumi**, **NWCMC Town Planning**, **GMIDC / Maharashtra WRD**, and **DDMA / Collectorate Nanded**.
2. **Isolated Research Dashboard Implemented (Zero CrisisMind 3.0 Edits):**
   - **Backend (`backend/routers/research_v31.py`, `backend/research_app_v31.py`):** Serves ONLY verified Phase 2H/2I/2K/3A/3C/3D/3E/3H data without modifying `backend/main.py`.
   - **Frontend (`frontend/src/pages/NandedResearchDashboardV31.jsx`, `frontend/research_v31.html`):** Standalone React/Leaflet research page without modifying `frontend/src/App.jsx`.
3. **Scientific Safeguards Enforced:** Plots **only** the `5` verified CWC gauge sites (`Nanded`, `Yelli`, `Betmogra`, `Degloor`, `Rui`), keeps all `17` unresolved locations in a separate unplotted table (`plotted_on_map = false`), separates measured CWC observations from derived `1 km` / `Nanded Core` summaries and experimental offline stage forecasts, and prominently warns against operational or household-risk use.

---

## 1. Part A — Formal Academic Data-Request Drafts (`request_drafts/`)

1. [`01_mrsac_mahabhumi_boundaries_request.md`](backend/data/real_world/phase3i/request_drafts/01_mrsac_mahabhumi_boundaries_request.md) — Nanded district, taluka (`04100`, `4109`), and Mukhed village boundaries (`545561`, `545553`, `545575`, `545554`, `545521`).
2. [`02_nwcmc_town_planning_ward_maps_request.md`](backend/data/real_world/phase3i/request_drafts/02_nwcmc_town_planning_ward_maps_request.md) — NWCMC municipal ward boundaries & delimitation maps.
3. [`03_gmidc_wrd_vishnupuri_dam_request.md`](backend/data/real_world/phase3i/request_drafts/03_gmidc_wrd_vishnupuri_dam_request.md) — Vishnupuri Barrage (`S.C.V.P. Nanded`) official coordinates/ID & `2014–2025` Vishnupuri/Jayakwadi outflow discharges (`m³/s`).
4. [`04_ddma_collectorate_nanded_records_request.md`](backend/data/real_world/phase3i/request_drafts/04_ddma_collectorate_nanded_records_request.md) — Official `337` flood-prone villages roster with LGD codes & `2014–2025` relief/gauge clarifications.

---

## 2. Part B & C — Isolated Research Dashboard & Safeguards

- **API Endpoints (`uvicorn backend.research_app_v31:app --port 8031`):**
  - `GET /api/v31/research/health` (`operational_warning_capability: "false"`)
  - `GET /api/v31/research/nanded-dashboard`
- **Dashboard Sections:**
  1. Leaflet map plotting **only** the `5` verified CWC gauge sites with `1 km` DEM/slope/WorldCover, `3×3 km` WorldPop (`estimated, not Census`), and `1:10M` river distance popups.
  2. Measured CWC Nanded stage context (`RL = 340.50 m`, Warning `353.00 m`, Danger `354.00 m`, HFL `357.10 m`, `2024-09` `353.64 m`, `2025-09` `353.92 m`) + Nanded Core derived summaries.
  3. Experimental Phase 2H/2I/2K offline stage forecast metrics (`is_experimental = true`, `not_operational_warning = true`).
  4. Data provenance & missing-data limitations (reservoir releases, `NO_IMPROVEMENT` daily rainfall, `SATELLITE_ACQUISITION_BLOCKED`, missing official polygons).
  5. Separate table of `17` unresolved locations (`plotted_on_map = false`, `latitude = null`, `longitude = null`).
