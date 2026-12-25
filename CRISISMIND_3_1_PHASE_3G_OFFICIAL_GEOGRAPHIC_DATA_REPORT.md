# CRISISMIND 3.1 — PHASE 3G: OFFICIAL GEOGRAPHIC DATA ACQUISITION & COORDINATE RESOLUTION REPORT

**Audit Date:** 2026-12-12
**Branch:** `feature/crisismind-3.1`
**Service:** [`backend/services/phase3g_official_acquisition_v31.py`](backend/services/phase3g_official_acquisition_v31.py)
**Runner:** [`backend/scripts/run_phase3g_official_acquisition_v31.py`](backend/scripts/run_phase3g_official_acquisition_v31.py)
**Outputs:** [`backend/data/real_world/phase3g/`](backend/data/real_world/phase3g/)

---

## Final Verdict: **`MORE_OFFICIAL_GEOGRAPHIC_DATA_REQUIRED`**

### Exact Counts
- **New verified coordinates:** **`0`**
- **Total verified coordinates:** **`5`** (`CWC Nanded`, `CWC Yelli`, `CWC Betmogra`, `CWC Degloor`, `CWC Rui`)
- **Official administrative IDs resolved:** **`4`** Mukhed taluka (`LGD 4109`) villages (`Hasnal P.Mu. 545561` / `Hasnal P.D. 545553`, `Ravangaon 545575`, `Bhingoli 545554`, `Bhaswadi 545521`)
- **Official boundary files acquired:** **`0`**
- **Approximate / digitized boundaries created:** **`0`** (zero downloadable ward map PDFs or boundary files exposed on probed endpoints)
- **Locations still unresolved:** **`17`** (`11` `BOUNDARY_REVIEW_REQUIRED`, `1` `AMBIGUOUS_NAME`, `5` `COORDINATE_NOT_FOUND`)
- **Sources blocked by access restrictions / network / SSL:** **`3`** (`SRC_CENSUS_2011` timeout, `SRC_INDIA_WRIS` SSL cert error, `SRC_SOI` SSL cert error), while **`5`** returned `HTTP 200` without bulk GIS/coordinate downloads (`SRC_LGD`, `SRC_MAHABHUMI`, `SRC_NANDED_DM`, `SRC_NWCMC`, `SRC_NWDP_CWC`).

---

## 1. Official Sources Investigated (`phase3g_official_source_register.csv`)

All probes executed on `2026-12-12T14:48:54Z` with standard SSL verification (`verify=True`):

| Source ID | Official Source & URL | HTTP / SSL Status | Coordinates / Geometry Supplied |
| :--- | :--- | :--- | :--- |
| `SRC_LGD` | Local Government Directory (`https://lgdirectory.gov.in/`) | `HTTP 200` (`HTML` interactive portal) | No bulk GIS/coordinate REST API |
| `SRC_MAHABHUMI` | Mahabhumi (`https://mahabhumi.gov.in/`) | `HTTP 200` (`HTML` portal) | No public village polygon/coordinate export |
| `SRC_CENSUS_2011` | Census of India (`https://censusindia.gov.in/`) | `BLOCKED_CONNECTION_TIMEOUT` | Unavailable |
| `SRC_NANDED_DM` | Nanded DM (`https://nanded.gov.in/en/disaster-management/`) | `HTTP 200` (`relevant_pdfs=0` on main page) | No vector polygons |
| `SRC_NWCMC` | NWCMC (`https://www.nwcmc.gov.in/`) | `HTTP 200` (`relevant_pdfs=0` on homepage) | No direct ward GeoJSON/PDF map link |
| `SRC_NWDP_CWC` | CWC NWDP CKAN (`https://nwdp.nwic.gov.in/api/3/action/package_search?q=Vishnupuri`) | `HTTP 200` (`count=0` for `Vishnupuri`) | `0` Vishnupuri dam datasets |
| `SRC_INDIA_WRIS` | India-WRIS (`https://indiawris.gov.in/wris/`) | `BLOCKED_SSL_CERT_VERIFICATION_ERROR` | Unavailable without OS CA fix / portal access |
| `SRC_SOI` | Survey of India (`https://onlinemaps.surveyofindia.gov.in/`) | `BLOCKED_SSL_CERT_VERIFICATION_ERROR` | Unavailable |

---

## 2. Priority Location Resolution & Boundary Inventory

- **A. Vishnupuri Barrage (`LOC_VISHNUPURI_SCVP`):** Remains `BOUNDARY_REVIEW_REQUIRED` (`0` Vishnupuri datasets in NWDP CKAN; `indiawris.gov.in` SSL blocked; conflicting secondary web coordinates `19.46°N` vs `19.11–19.13°N` rejected).
- **B. Mukhed Villages (`LGD 4109`):** `Hasnaal` remains `AMBIGUOUS_NAME` (`545561` vs `545553`); `Ravangaon` (`545575`), `Bhingoli` (`545554`), and `Bhaswadi` (`545521`) retain verified LGD/Census IDs with `COORDINATE_NOT_FOUND`.
- **C. Nanded Urban Locations:** `9` ghats/localities and `Nanded City Relief-Listed Wards` remain `BOUNDARY_REVIEW_REQUIRED` (no ward map PDFs or GeoJSONs found on `nwcmc.gov.in` homepage).
- **D. Boundary Inventory (`phase3g_boundary_inventory.csv`):** `0` official vector boundary files acquired across district, taluka, village, and municipal ward levels.
