# CRISISMIND 3.1 — PHASE 3H: ALTERNATIVE GEOGRAPHIC DATA ACQUISITION & RESEARCH CONTINUITY REPORT

**Assessment Date:** 2026-12-12
**Branch:** `feature/crisismind-3.1`
**Service:** [`backend/services/phase3h_alternative_acquisition_v31.py`](backend/services/phase3h_alternative_acquisition_v31.py)
**Runner:** [`backend/scripts/run_phase3h_alternative_acquisition_v31.py`](backend/scripts/run_phase3h_alternative_acquisition_v31.py)
**Outputs:** [`backend/data/real_world/phase3h/`](backend/data/real_world/phase3h/)

---

## Final Verdict: **`FORMAL_DATA_REQUEST_REQUIRED`**

- **Acquired vs. Identified Distinction:** `0` new official boundary/coordinate files were acquired in Phase 3H. All `5` alternative official channels documented below are **identified for future formal requisition or PDF/archive extraction**, not yet acquired.
- **Research Continuity on `5` Verified Gauges:** The `5` federal CWC gauge sites (`Nanded`, `Yelli`, `Betmogra`, `Degloor`, `Rui`) support a limited academic demonstration (Phase 2F–2K river-stage forecasting at Nanded + Phase 3E `1 km` terrain/LULC/WorldPop overlays), while all `17` unresolved locations remain strictly excluded from spatial analysis.

---

## 1. Alternative Official Data Channels (`phase3h_alternative_source_register.csv`)

1. **`ALT_OGD_DATA_GOV_IN` (`https://www.data.gov.in/`):** Government Open Data Platform India (`GODL`) for LGD/Census village & sub-district master tables (`IDENTIFIED_FOR_TARGETED_CATALOG_EXPORT`).
2. **`ALT_DCHB_NANDED_2011` (`https://censusindia.gov.in/`):** Census of India 2011 Series-28 Part XII-A & XII-B *District Census Handbook (DCHB) Nanded* PDFs (village directory + taluka maps; `censusindia.gov.in` timed out in Phase 3G — requires mirror/archive retrieval).
3. **`ALT_SEC_MAHARASHTRA_GAZETTE` (`https://mahasec.maharashtra.gov.in/`):** State Election Commission Maharashtra / Maharashtra Government Gazette for `NWCMC` ward delimitation schedules and maps (`IDENTIFIED_FOR_FORMAL_OR_GAZETTE_RETRIEVAL`).
4. **`ALT_CWC_NRLD_GMIDC` (`https://cwc.gov.in/`):** CWC National Register of Large Dams (NRLD) & Godavari Marathwada Irrigation Development Corporation (GMIDC) for official `Vishnupuri Barrage (S.C.V.P.)` coordinates and continuous gate-outflow logs (`IDENTIFIED_FOR_FORMAL_AGENCY_REQUEST`).
5. **`ALT_NANDED_DDMP_PDF` (`202503061552392233.pdf`, 98 pp.):** DDMA Collectorate Nanded DDMP 2022–23 (already cataloged in Phase 2D/3A: p. 15 S.C.V.P. FRL `355.00 m`, pp. 21–22 flood history; `337`-village roster extraction pending).

---

## 2. Formal Data-Request Feasibility & Draft Text (`phase3h_data_request_register.csv`)

All `4` formal requests are **drafted for future approval only** (`submitted = False`; no emails or RTI requests were sent):
- **`REQ_01_SOI_MAHABHUMI_BOUNDARIES`:** Request to `MRSAC / Mahabhumi` (`https://mahabhumi.gov.in/`, `https://mrsac.gov.in/`) for Nanded district, Mukhed taluka (`LGD 4109`), and village shapefiles (`545561`, `545553`, `545575`, `545554`, `545521`).
- **`REQ_02_NWCMC_WARD_MAPS`:** Request to `NWCMC Town Planning` (`https://www.nwcmc.gov.in/`) for official ward delimitation shapefiles/PDFs covering `Govardhan Ghat`, `Degloor Naka`, `Vasrani`, `Mujampeth`, `Gadipura`, `Siddhanathpuri`, and `Chouphala`.
- **`REQ_03_GMIDC_VISHNUPURI_RELEASES`:** Request to `GMIDC / Maharashtra WRD` (`https://wrd.maharashtra.gov.in/`) for official `Vishnupuri Barrage` & `Jayakwadi Dam` coordinates and `2014–2025` outflow discharge series (`m³/s`).
- **`REQ_04_DDMA_337_ROSTER`:** Request to `DDMA Collectorate Nanded` (`https://nanded.gov.in/en/disaster-management/`) for the tabular `337` flood-prone villages roster with LGD codes.

> **Draft Requisition Template (Academic Research Only):** *"Subject: Academic Research Data Request — Nanded District River-Stage & Flood Exposure Study (CrisisMind 3.1). We respectfully request official [boundary/outflow/roster] datasets for Nanded District (Maharashtra) solely for non-commercial academic flood research, with full agency attribution."*

---

## 3. Research Continuity & Geographic Uncertainty (`phase3h_geographic_uncertainty_register.csv`)

- **Supported (`5` verified CWC gauges):** Point & `1 km` buffer terrain/LULC/WorldPop characterization (Phase 3E) and `1h–12h` river-stage forecasting at Nanded (Phases 2F–2K).
- **Excluded (`17` unresolved locations):** All `17` locations (`Vishnupuri`, `9` Nanded City ghats/localities, `Nanded City Relief Wards`, `4` Mukhed villages, `Kinwat/Bellori`, `DDMP 337 Villages`) are explicitly listed in `phase3h_geographic_uncertainty_register.csv` with `included_in_current_spatial_analysis = False`.
- **Prohibited Claims:** `5` CWC gauges do **not** constitute district-wide coverage; ward-level exposure, Mukhed village flood extent, and operational warning capability cannot be claimed.
