# CRISISMIND 3.1 — PHASE 3F: LOCATION VERIFICATION & ADMINISTRATIVE BOUNDARY VALIDATION REPORT

**Validation Date:** 2026-12-12
**Branch:** `feature/crisismind-3.1`
**Service:** [`backend/services/phase3f_location_validation_v31.py`](backend/services/phase3f_location_validation_v31.py)
**Runner:** [`backend/scripts/run_phase3f_location_validation_v31.py`](backend/scripts/run_phase3f_location_validation_v31.py)
**Outputs:** [`backend/data/real_world/phase3f/`](backend/data/real_world/phase3f/)

---

## Final Verdict: **`MORE_OFFICIAL_GEOGRAPHIC_DATA_REQUIRED`**

- **Newly Verified Point Coordinates:** **`0`** (zero unverified or conflicting coordinates were accepted; `5` federal CWC gauge sites remain `VERIFIED_OFFICIAL`).
- **Newly Verified Official Administrative IDs (`LGD / Census 2011`):** **`4`** Mukhed taluka (`LGD 4109`) flood-affected villages (`Hasnaal`, `Ravangaon`, `Bhingoli`, `Baswadi`) were resolved to official LGD/Census 2011 village codes, and `Hasnaal` was explicitly caught as **`AMBIGUOUS_NAME`** across two distinct villages (`Hasnal P.Mu. 545561` vs `Hasnal P.D. 545553`).
- **Unresolved Locations (`17` total):** `11` `BOUNDARY_REVIEW_REQUIRED`, `1` `AMBIGUOUS_NAME`, and `5` `COORDINATE_NOT_FOUND`.

---

## 1. Coordinate & Administrative Verification Results (`phase3f_coordinate_validation.csv`)

| Validation Status | Count | Locations | Scientific Basis |
| :--- | :---: | :--- | :--- |
| **`VERIFIED_OFFICIAL`** | `5` | `CWC Nanded`, `CWC Yelli`, `CWC Betmogra`, `CWC Degloor`, `CWC Rui` | Exact federal CWC NWDP coordinates (`8` decimals) |
| **`AMBIGUOUS_NAME`** | `1` | `Hasnaal` (`Mukhed Taluka LGD 4109`) | Resolves to two distinct Census/LGD villages: `Hasnal P.Mu.` (`545561`, pop `1,039`) & `Hasnal P.D.` (`545553`, pop `1,151`) |
| **`COORDINATE_NOT_FOUND`** | `5` | `Ravangaon` (`545575`), `Bhingoli` (`545554`), `Baswadi/Bhaswadi` (`545521`), `Kinwat/Bellori Nala`, `DDMP 337 Villages Roster` | LGD/Census IDs verified for Mukhed villages; official lat/lon or village polygons not yet acquired |
| **`BOUNDARY_REVIEW_REQUIRED`** | `11` | `Vishnupuri Barrage`, `9` Nanded City ghats/localities (`Govardhan Ghat`, `Nav Ghat`, `Nagina Ghat`, `Degloor Naka`, `Vasrani`, `Mujampeth`, `Gadipura`, `Siddhanathpuri`, `Chouphala`), `Nanded City Relief-Listed Wards` | `Vishnupuri` has conflicting secondary coordinates (`19.46°N` vs `19.11–19.13°N`; `77.288°E` vs `76.526°E`); Nanded City localities require `NWCMC` ward map digitization |

---

## 2. Administrative Boundary Investigation (`phase3f_boundary_availability_register.csv`)

- **District & Taluka (`Survey of India` / `LGD`):** LGD codes confirmed (`Nanded Taluka = 04100`, `Mukhed Taluka = 4109`), but official vector polygons remain IP-restricted (`BOUNDARY_REVIEW_REQUIRED`).
- **Village Polygons (`Mahabhumi` / `SVAMITVA` / `SoI`):** Official cadastral/village polygons are not publicly downloadable without agency authorization.
- **Municipal Ward Boundaries (`NWCMC`, `nwcmc.gov.in`):** Standalone ward GeoJSONs are not published directly on `nwcmc.gov.in`. Manual georeferencing of official Town Planning / election PDF maps is feasible if downloaded, but any digitized boundary must be explicitly labeled **approximate and manually derived**, never as an authoritative government GIS layer.

---

## 3. Reassessed Geographic Coverage

- **Spatial Overlay Eligible Locations:** `5` (`VERIFIED_OFFICIAL` CWC gauges only). No additional locations could be added to Phase 3E's local overlays without violating the zero-interpolation/zero-guesswork rule.
- **Mechanism Separation Preserved:** Riverine (`Nanded`, `Yelli`, `Vishnupuri`, ghats), tributary (`Mukhed` Lendi villages, `Kinwat`, `Betmogra`, `Degloor`, `Rui`), and urban waterlogging (`Nanded City Relief Wards`) remain strictly separated.
