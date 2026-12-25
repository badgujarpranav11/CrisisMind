# CRISISMIND 3.1 — PHASE 3A: NANDED MICRO-LEVEL FLOOD STUDY & GEOGRAPHIC EVIDENCE AUDIT

**Audit Date:** 2026-12-12
**Branch:** `feature/crisismind-3.1`
**Study Region:** Nanded District, Maharashtra (Godavari River & Tributaries)
**Scope:** Geographical & Historical Flood-Evidence Audit Only (Zero ML Retraining, Zero Synthetic Polygons, Zero CrisisMind 3.0 Changes)
**Deliverables:** [`backend/data/real_world/phase3a/`](backend/data/real_world/phase3a/)

---

## Final Verdict: **`READY_WITH_LIMITATIONS`**

1. **Geographic Evidence Grounded:** `22` unique locations (CWC gauges, Vishnupuri S.C.V.P. barrage, Nanded City ghats/wards, Mukhed/Kinwat tributary settlements, and the DDMP 337-village roster) and `12` source-linked historical flood evidence records (`2006–2025`) are documented with strict separation between **riverine**, **tributary**, and **urban waterlogging** mechanisms.
2. **Open-Access Geospatial Foundation Verified:** Official & open-license DEM (`Copernicus GLO-30`, `SRTM`), LULC (`ESA WorldCover 10 m`), SAR flood extent (`Copernicus Sentinel-1`), population (`WorldPop`), and administrative directories (`LGD` Nanded Taluka `04100`) are audited for Phase 3B acquisition.
3. **Key Limitations Preventing Unqualified Readiness:** Public redistributable **village polygon boundaries** (`SoI`/`SVAMITVA`), **NWCMC municipal ward shapefiles** (available only as PDFs or unverified community GeoJSONs), and the **full 337-village DDMP tabular roster** are not yet digitized into vector polygons, and coordinates for non-CWC-gauge settlements remain explicitly `UNKNOWN` rather than approximated from maps.

---

## 1. Abstract

Phases 2A–2L established Nanded's river-stage forecasting research foundation at the CWC `Nanded` Old Bridge gauge (`19.1500°N, 77.3100°E`). Phase 3A extends the research to the **micro-level geographical distribution of documented flood exposure** across Nanded district. Using the Nanded District Disaster Management Plan (DDMP 2022–23, uploaded March 2025), Collectorate beneficiary relief notices (`2021`, `2023`, `2024`, `2025`), PIB Army/SDRF rescue releases, CWC NWDP gauge metadata, and corroborated media/SitRep records, this audit registers `22` unique locations, `12` historical evidence entries, and `12` geospatial datasets. Crucially, the evidence proves that **three distinct flood mechanisms** operate in Nanded—Godavari mainstem riverine/dam-release flooding, tributary backwater/flash flooding (Lendi, Manjra, Bellori Nala), and urban stormwater waterlogging—so mainstem stage at Nanded Old Bridge alone cannot represent district-wide or ward-level flood exposure.

---

## 2. Study Area

- **District & Basin:** Nanded District, Marathwada region, Maharashtra, drained by the **Godavari River** mainstem (entering downstream of Parbhani/Gangakhed via **Vishnupuri S.C.V.P. Barrage**) and tributaries including **Asna**, **Purna**, **Lendi**, **Manjra**, **Manyad**, **Kayadhu**, **Payangaon**, and **Penganga/Bellori Nala**.
- **Federal Reference Gauge:** CWC `Nanded` (`19.1500°N, 77.3100°E`, `RL_of_zeroGauge = 340.5000 m`, Warning `353.00 m`, Danger `354.00 m`, HFL `357.10 m` on `06-08-2006`).
- **Additional CWC Gauges in Nanded District (Exact NWDP Coordinates):** `Yelli` (`19.0353°N, 77.4667°E`, `RL=331.30 m`), `Betmogra` (`18.7122°N, 77.5250°E`, `RL=347.50 m`), `Degloor` (`18.5456°N, 77.5775°E`, `RL=352.00 m`), and `Rui` (`19.5414°N, 77.5778°E`, `RL=390.50 m`).

---

## 3. Research Methodology

- **Strict Evidence Rules:** Every location and historical event is tied to a `source_id` in [`nanded_phase3a_source_register.json`](backend/data/real_world/phase3a/nanded_phase3a_source_register.json). Coordinates are recorded **only** when directly verified in official CWC NWDP records (`5` gauges); all other locations carry explicit `UNKNOWN_*` `coord_source` tags instead of map approximations.
- **Mechanism Separation:** Riverine overbank/dam-release flooding, tributary flash/backwater flooding, and urban pluvial waterlogging are classified separately.

---

## 4. Official Flood-Prone Locations & Historical Evidence

### A. Godavari Riverbank & Vishnupuri Barrage Reach (Nanded Taluka)
- **Vishnupuri Barrage (`S.C.V.P. Nanded`, DDMP p. 15, `FRL/RBL = 355.000 m`):** Gate releases drove downstream surges in Sept 2016 (`99.5%` storage), Sept 2021 (`>1,11,000` cusecs, CWC Nanded `353.10 m`), and Sept 2025 (`16` gates opened, `>2.5 lakh` cusecs, CWC Nanded `353.92 m`).
- **Nanded City Low-Lying Ghats & Wards (`2024–2025`):** Corroborated multi-source reporting (Sept 2025) and Collectorate beneficiary lists (`01–07 Sept 2024`, CWC `353.64 m`) identify **Govardhan Ghat**, **Nav Ghat**, **Nagina Ghat**, **Degloor Naka**, **Vasrani**, **Mujampeth**, **Gadipura**, **Siddhanathpuri**, and **Chouphala** as exposed to Godavari/Asna surges and urban drainage backwater.

### B. Urban Waterlogging Independent of Mainstem Warning Level
- **July 2023 (`2023-07-20 to 2023-07-28`):** Official `nanded.gov.in` beneficiary lists confirm household-goods water-inundation financial assistance in Nanded City while CWC Nanded Old Bridge stayed at **`345.13 m`** (`-7.87 m` below `353.00 m` Warning Level).
- **August 2025 (`2025-08-18 to 2025-08-19`):** Official `nanded.gov.in` (`17 Oct 2025`) house-damage beneficiary list confirms urban water-entry damage while mainstem CWC Nanded peaked at `348.42 m`.

### C. Tributary-Driven Rural Flood Exposure
- **Mukhed Taluka (`Hasnaal`, `Ravangaon`, `Bhingoli`, `Baswadi` — Lendi River):** PIB (`18–19 Aug 2025`) confirms Indian Army and SDRF rescue operations in Hasnaal and Ravangaon due to Lendi River / Lendi Dam backwaters and cloudbursts.
- **Kinwat Taluka (`Bellori Nala` — Penganga sub-basin):** July 2023 evacuations and inundation occurred in a separate sub-basin disconnected from Nanded Old Bridge.
- **DDMP District Roster (`337` Villages):** District administration reviews cite `337` flood-prone villages (*pur-pravan gawe*) across **Nanded, Mukhed, Biloli, Naigaon (Khairgaon), Dharmabad, and Kandhar** talukas along the Godavari, Asna, Payangaon, Manjra, Lendi, Kayadhu, and Manyad rivers; full tabular digitization from Collectorate PDFs remains pending.

---

## 5. Geospatial Dataset Availability, Licensing & Quality

Audited in [`nanded_geospatial_data_availability.csv`](backend/data/real_world/phase3a/nanded_geospatial_data_availability.csv):
- **Immediately Usable Open-Access Layers (`Phase 3B` Ready):**
  - **DEM:** `Copernicus GLO-30` (`30 m`, Copernicus Open with ESA/DLR/Airbus attribution) and `SRTM 1 arc-second` (`30 m`, U.S. Public Domain; note `~10–16 m` vertical error caveat in flat floodplains).
  - **LULC:** `ESA WorldCover` (`10 m`, 2020–2021, `CC BY 4.0`).
  - **Historical Flood Extent:** `Copernicus Sentinel-1 SAR` (`10 m` IW GRD, `2014–2025`, all-weather cloud-penetrating; requires Copernicus account/auth).
  - **Population Exposure:** `WorldPop` (`100 m`, `CC BY 4.0`; gridded estimate, not Census headcount).
- **Restricted / Partial Layers:**
  - **NRSC/Bhuvan (`CartoDEM`, `LULC`, `Flood Services`):** Non-commercial/research registration required; bulk scraping prohibited.
  - **Village & Ward Boundaries:** `LGD` (`https://lgdirectory.gov.in/`, Nanded Taluka `04100`) provides official IDs/hierarchy, while redistributable `Survey of India` village polygons remain IP-restricted, and `NWCMC` ward boundaries exist as PDF maps or unverified community GeoJSONs (`Data{Meet}`).
  - **India-WRIS River Network:** Portal had an SSL certificate chain issue in Phase 2J.

---

## 6. Data Gaps, Uncertainties & Scientific Restrictions

1. **No Synthetic Polygons or Coordinates:** `17` of `22` registered locations have `UNKNOWN_*` coordinates because official ward/village centroids or polygons are not yet acquired.
2. **Beneficiary PDFs Not Yet Ward-Geocoded:** `nanded.gov.in` beneficiary PDFs (`2023-07`, `2024-09`, `2025-08`) confirm urban damage but require manual/OCR ward extraction.
3. **Not an Inundation Model:** River proximity alone does not imply flooding; urban waterlogging events (`2023-07`) cannot be treated as riverine overbank floods; no hazard probabilities or operational warnings are claimed.

---

## 7. Recommended Next Research Phase (`Phase 3B`)

1. **Acquire Open Geospatial Layers:** Download `Copernicus GLO-30` DEM, `ESA WorldCover 10 m`, `WorldPop 100 m`, and `Sentinel-1 SAR` scenes for the verified `2024-09` and `2025-09` flood windows over Nanded.
2. **Digitize Official Boundaries & DDMP Roster:** Extract the `337`-village roster and `NWCMC` ward maps from official district/municipal PDFs and join with `LGD` codes (`04100` etc.).

---

## 8. References

1. District Disaster Management Authority (DDMA), Collectorate Nanded (2025). *District Disaster Management Plan, Nanded (Updated Version 2022–23)*, 98 pp. (p. 15, pp. 21–22). `https://cdnbbsr.s3waas.gov.in/s36143cc48107351648de16d8367dc5db4/uploads/2025/03/202503061552392233.pdf`
2. Central Water Commission (CWC) / NWIC. *River Water Level (Manual - Hourly) Godavari Basin 1991–2020 & 2021–2025*. `https://nwdp.nwic.gov.in/dataset/river-water-level-manual-hourly-cwc-subernarekha`
3. Central Water Commission (CWC). *Flood Forecasting & HFL Records (Nanded, Godavari)*. `https://cwc.gov.in/`
4. District Collector Office, Nanded. *Disaster Management & Beneficiary Relief Notices (2021, 2023-07, 2024-09, 2025-08)*. `https://nanded.gov.in/en/disaster-management/`
5. Press Information Bureau (PIB), Govt. of India (18–19 Aug 2025; 25 Sept 2016). *Army/SDRF Rescue & CWC Flood Advisories*. `https://pib.gov.in/`
6. The Hindu / Times of India / Sphere India (Sept 2025). *Nanded Godavari & Asna Flood Reporting*. `https://www.thehindu.com/`
7. NRSC / ISRO Bhuvan Open EO Data Archive. `https://bhuvan.nrsc.gov.in/`
8. Ministry of Panchayati Raj — Local Government Directory (LGD). `https://lgdirectory.gov.in/`
9. Survey of India Online Maps Portal. `https://onlinemaps.surveyofindia.gov.in/`
10. Copernicus Data Space Ecosystem (`GLO-30` DEM, `Sentinel-1` SAR). `https://dataspace.copernicus.eu/`
11. ESA WorldCover (`10 m`, CC BY 4.0). `https://esa-worldcover.org/`
12. WorldPop (`100 m`, CC BY 4.0). `https://www.worldpop.org/`
