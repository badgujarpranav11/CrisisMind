# CRISISMIND 3.1 — PHASE 2D: IMD RAINFALL ACQUISITION & INDEPENDENT FLOOD-EVENT VERIFICATION REPORT

**Completion Date:** 2026-12-11
**Project Track:** CrisisMind 3.1 Real-World Flood Workflow (`Nanded District, Maharashtra — Godavari River, 2014–2025`)
**Processing & Validation Script:** [`backend/scripts/prepare_imd_rainfall_and_events_v31.py`](backend/scripts/prepare_imd_rainfall_and_events_v31.py)
**Blocker Metadata:** [`backend/data/real_world/rainfall/imd_rainfall_blocker_status.json`](backend/data/real_world/rainfall/imd_rainfall_blocker_status.json)
**Event Evidence CSV:** [`backend/data/real_world/events/nanded_flood_event_evidence.csv`](backend/data/real_world/events/nanded_flood_event_evidence.csv)
**Event Source Register:** [`backend/data/real_world/events/nanded_event_source_register.json`](backend/data/real_world/events/nanded_event_source_register.json)

---

## 1. Earth Engine & IMD Rainfall Access Status

### Environment Check (`backend/venv/Scripts/python.exe`)
- **`earthengine-api` (`ee`) installed:** **`False`**
- **GEE credentials file (`~/.config/earthengine/credentials`):** **`False`**
- **GEE/Google environment variables (`EARTHENGINE*`, `GEE*`, `GOOGLE*`):** **`[]` (None)**
- **Access Status:** **`SOURCE_VERIFIED_ACCESS_BLOCKED`**
- **Data Extracted:** **`False`** *(per scientific preservation rules, **zero** empty, mock, or synthetic CSVs were created in `backend/data/real_world/rainfall/`)*

### Verified IMD Catalog Specification (`IMD/RAINFALL`)
- **Catalog URL:** `https://developers.google.com/earth-engine/datasets/catalog/IMD_RAINFALL`
- **Resolution & Coverage:** `0.25° × 0.25°` gridded mainland daily rainfall (`56` intersecting bounding-box pixels across `18.25°N–20.00°N, 77.00°E–78.50°E`; CWC Nanded gauge `19.15°N, 77.31°E` maps to `IMD_025DEG_19p25N_77p25E`).
- **Units & Accumulation Convention:** Millimetres (`mm`), 24-hour accumulation ending **`08:30 IST (03:00 UTC)` day D-1 to `08:30 IST (03:00 UTC)` day D**.
- **License & Citation Requirement:** Strictly **non-commercial academic/research use only**; commercial use prohibited without competent IMD permission; requires explicit IMD acknowledgment, no-warranty disclaimer, and citation of **Pai et al. (2014), MAUSAM 65(1):1–18, DOI: `10.54302/mausam.v65i1.851`**.
- **Prerequisite to Unblock:** Install `earthengine-api` in an approved dependency step (note: installing the SDK alone does **not** grant access), register an authorized non-commercial Earth Engine project, authenticate via `earthengine authenticate` / service account, or alternatively source verified IMD Pune non-commercial gridded files from `imdpune.gov.in`.

---

## 2. Independent Nanded Flood-Event Research (`12` Event Records, `10` Registered Sources)

Multi-agency verification across **DDMA Collectorate Nanded (`nanded.gov.in` & DDMP PDF)**, **Central Water Commission (`cwc.gov.in` & NWDP Phase 2C cleaned dataset)**, **Press Information Bureau (`pib.gov.in`)**, and corroborated disaster/press reports produced `12` structured event records (`6` `VERIFIED_OFFICIAL_EVENT`, `1` `CORROBORATED_MULTI_SOURCE_EVENT`, and `5` `UNVERIFIED_EVENT_CANDIDATE`):

### A. Verified Official Events (`2014–2025` Paired with CWC `Station="Nanded"`)

| Event ID | Documented Dates | Mechanism / Location | Primary Official Evidence | CWC Nanded Peak (`m MSL`) | CWC Threshold Status | Classification |
| :--- | :--- | :--- | :--- | :---: | :--- | :--- |
| `NANDED_2021_08_09` | `2021-08` to `2021-09-30` | Agricultural / district flood losses; Vishnupuri release (`>1.11 lakh cusecs`) | `nanded.gov.in` Aug–Sept 2021 farmer flood/heavy-rain input-subsidy relief records | `353.10 m` (`2021-09-30 10:00`) | **Above Warning (`353.00 m`)** | `VERIFIED_OFFICIAL_EVENT` (`confirmed=true`) |
| `NANDED_2023_07` | `2023-07` (`~20–28 Jul`) | Nanded City urban household inundation & Kinwat `Bellori Nala` overflow | `nanded.gov.in` July 2023 Nanded City household-goods water-inundation financial assistance lists (incl. Phase-2) + *Indian Express* | `345.13 m` (`2023-07-28 05:00`) | Below Warning (`-7.87 m`) | `VERIFIED_OFFICIAL_EVENT` (`confirmed=true`) |
| `NANDED_2024_09` | `2024-09-01` to `2024-09-07` | Nanded City residential water entry, house damage & Asna/Godavari evacuations | `nanded.gov.in` beneficiary lists for `01–07 Sept 2024` house damage, household-goods & temporary destitution relief | `353.64 m` (`2024-09-03 06:00`) | **Above Warning (`+0.64 m`)** | `VERIFIED_OFFICIAL_EVENT` (`confirmed=true`) |
| `NANDED_2025_08` | `2025-08-18` to `2025-08-19` | Mukhed cloudburst (`Hasnaal`, `Ravangaon`, `Lendi River`) & Nanded City house damage | `pib.gov.in` Indian Army & SDRF rescue releases (`18 Aug 2025`) + `nanded.gov.in` (`17 Oct 2025`) Aug-2025 city house-damage beneficiary list | `348.42 m` (`2025-08-18 23:00`) | Below Warning (`-4.58 m`, `±6 m` step flags) | `VERIFIED_OFFICIAL_EVENT` (`confirmed=true`) |
| `NANDED_2025_09` | `2025-09-20` to `2025-09-29` | Godavari & Asna floods; all 16 Vishnupuri Dam gates opened (`2.07–2.77 lakh cusecs`); low-lying ghats/wards flooded | *The Hindu* (`24 Sept 2025`), *Times of India*, *Hitavada*, *Sphere India* + CWC Nanded dataset maximum (`28 Sept 2025`) | **`353.92 m`** (`2025-09-28 10:00`) | **Above Warning (`+0.92 m`, `-0.08 m` vs Danger)** | `CORROBORATED_MULTI_SOURCE_EVENT` (`confirmed=true`)* |

*\*Direct `nanded.gov.in` Sept-2025 beneficiary PDF was not directly archived during this search pass and remains recommended for archival alongside the August 2025 beneficiary list.*

### B. Pre-2014 Verified & Benchmark Records

- **`NANDED_HIST_2006` (`2006-08-06`):** Independently verified by **both** CWC's official flood-forecasting HFL (`357.10 m` recorded **`06/08/2006`**, `+3.10 m` above `354.00 m` Danger Level) and Nanded DDMP Sections 3.1.A / 3.2.A (`357.10 m`, `VERIFIED_OFFICIAL_EVENT`, `confirmed=true`). Zero hourly rows exist in CWC NWDP CSV for 2006.
- **`NANDED_HIST_2005` (`2005 Jul–Aug monsoon`):** Confirmed in Nanded DDMP Section 3.1.A (p. 21) and Section 3.2.A (p. 22, `355.70 m`) describing severe inundation, crop/livestock loss, and shelters (`VERIFIED_OFFICIAL_EVENT`, `confirmed=true`), though exact calendar event dates and gauge metadata are missing and CWC `Station="Nanded"` has `0` hourly rows.
- **`1969 (356.62 m)`, `1973 (354.26 m)`, `1975 (354.63 m)`, `1983 (355.60 m)`:** Single annual numbers in DDMP p. 22 without dates, gauge sites, datum metadata, or impact narratives — kept strictly as `UNVERIFIED_EVENT_CANDIDATE` (`confirmed=false`).

---

## 3. September 2016 Verification Status & Unresolved Gauge Discrepancy

### September 2016 Verification Result: **`UNVERIFIED_EVENT_CANDIDATE`** (`actual_flood_impact_confirmed = false`)
- **What is verified:**
  1. `pib.gov.in` confirms Ministry of Water Resources / CWC issued regional flood advisories around **`25 September 2016`** for the Godavari & Krishna basins (naming Marathwada / Nanded) amid heavy late-monsoon rainfall.
  2. Secondary hydrological/news reporting (`SANDRP`, *DNA*, *Times of India*, *Hindustan Times*) documents Vishnupuri reservoir reaching ~`99.5%` live storage with gate discharges downstream, regional Kharif crop loss across Marathwada, and evacuations in talukas such as Biloli/Mukhed.
  3. CWC raw basin data shows southern tributaries peaking in **early October 2016** (`Degloor` on Manjira: `364.85 m` on `01-10-2016 23:00`; `Betmogra` on Maner: `367.50 m` on `02-10-2016 08:00`), whereas Godavari mainstem stations peaked on **`26-09-2016`**: `Nanded` at **`349.90 m` (`11:00`)** and downstream `Yelli` 1 hour later at `346.22 m` (`12:00`).
- **Why September 2016 CANNOT be marked a confirmed mainstem Nanded City flood event:**
  1. At CWC `Station="Nanded"`, `349.90 m` remained **`3.10 m` below CWC Warning Level (`353.00 m`)** and **`4.10 m` below Danger Level (`354.00 m`)**.
  2. Raw CWC records on `25-09-2016` exhibit an unresolved `~5.0 m` split-series duplicate anomaly (`343.32–343.77 m` vs `348.80–349.10 m`).
  3. Zero Nanded City DDMA beneficiary relief lists or official district damage logs for September 2016 were found on `nanded.gov.in`.

### Unresolved Gauge Discrepancy (`352.10 m` DDMP vs `349.90 m` CWC Nanded)
- **Observation:** DDMP Section 3.2.A (p. 22) lists `"2016 | 352.10"` without date, station name, or vertical datum. CWC `Station="Nanded"` (`19.15°N, 77.31°E`, `RL_of_zeroGauge=340.5000 m`, matching DDMP p. 15 `Nanded Old Bridge 340.500 m`) reaches a 2016 maximum of **`349.90 m`** on `26-09-2016 11:00` — a **`2.20 m` discrepancy**.
- **Documented Causal Hypotheses (Unreconciled Pending Agency Gauge Logs):**
  1. DDMP p. 22 may refer to upstream `S.C.V.P. Nanded` / **Vishnupuri Barrage** (`FRL = 355.000 m`, DDMP p. 15) or a State Irrigation Division gauge rather than CWC's Old Bridge gauge.
  2. DDMP's `352.10 m` could reflect a distinct peak date/time not captured in CWC's manual hourly log or a distinct agency datum reference.
  3. Notice also a secondary CWC reference discrepancy discovered during review: most CWC basin tables list Nanded `Warning Level = 353.00 m`, whereas some 2025 press reports (*The Hindu*, one CWC summary) cite `351.00 m` (historical/older alert threshold); `Danger Level = 354.00 m` is consistent across CWC sources.
- **Preservation Decision:** Neither value has been altered, shifted, or reconciled artificially.

---

## 4. Key Scientific Finding for Future Modeling (Do Not Rely on Mainstem Stage Alone)

Cross-referencing official `nanded.gov.in` beneficiary lists against the cleaned CWC Nanded series proves **two distinct flood mechanisms in Nanded District**:
1. **Godavari Mainstem Surges** (`2021-09`: `353.10 m`; `2024-09`: `353.64 m`; `2025-09`: `353.92 m`): exceed `353.00 m` CWC Warning Level.
2. **Urban Pluvial & Tributary Flash Floods** (`2023-07`: mainstem `345.13 m`; `2025-08`: mainstem `348.42 m`): caused official Collectorate-verified residential water damage and Army/SDRF rescues (Mukhed/Lendi and Nanded urban wards) even while CWC `Station="Nanded"` stayed `4.58–7.87 m` below Warning Level.

---

## 5. File Inventory, SHA-256 Checksums & Test Summary

| Artifact | Purpose | Bytes | SHA-256 Digest |
| :--- | :--- | :---: | :--- |
| [`backend/scripts/prepare_imd_rainfall_and_events_v31.py`](backend/scripts/prepare_imd_rainfall_and_events_v31.py) | Fail-closed EE checker, 0.25° grid enumerator, area-weighted aggregator & event validator | — | — |
| [`backend/data/real_world/rainfall/imd_rainfall_blocker_status.json`](backend/data/real_world/rainfall/imd_rainfall_blocker_status.json) | Machine-readable GEE blocker diagnostics + 56 enumerated Nanded bounding-box cells | `19,164` | `66b2975aa4d66c995dbb3d9b75c87133ea7c94215fda009e638619de46fb1ae7` |
| [`backend/data/real_world/rainfall/IMD_RAINFALL_BLOCKER_REPORT.md`](backend/data/real_world/rainfall/IMD_RAINFALL_BLOCKER_REPORT.md) | Human-readable GEE SDK/credential blocker report & prerequisites | `2,171` | `aa53e75ea876cd6d7a3cd2c73bb350f092e0ccc3cd680f639629fa995b297da0` |
| [`backend/data/real_world/events/nanded_flood_event_evidence.csv`](backend/data/real_world/events/nanded_flood_event_evidence.csv) | 12-row verified & candidate flood-event ledger with CWC peak cross-references | `7,962` | `5eddf88181a0d4f6e1c1a43031262ba592d7afce2a9af6e09a70dac8bfd1a723` |
| [`backend/data/real_world/events/nanded_event_source_register.json`](backend/data/real_world/events/nanded_event_source_register.json) | 10-entry source registry (DDMA Nanded, CWC, NWDP, PIB, press corroboration) | `7,295` | `6e369a027035e4e9901068e20ae9c4fb4a8fd6a66c809671a90a6cd37bc5c827` |
| [`backend/data/real_world/events/README.md`](backend/data/real_world/events/README.md) | Event directory index & non-fabrication rules | `1,382` | `059aef484100bc0d2615e61bcf31909a311c069c35526f598230c567f30c72eb` |
| [`backend/tests/test_phase2d_imd_and_events_v31.py`](backend/tests/test_phase2d_imd_and_events_v31.py) | 7 unit/integrity tests (fail-closed EE block, grid traceability, missingness, event register) | — | — |

**Scope Stop Confirmation:** No model training, synthetic rainfall substitution, flood-label generation, API changes, frontend changes, or database edits were performed.
