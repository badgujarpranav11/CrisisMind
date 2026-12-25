# IMD Daily Gridded Rainfall (`IMD/RAINFALL`) — Access Blocker Report

**Extraction Status:** `SOURCE_VERIFIED_ACCESS_BLOCKED`
**Data Extracted:** `False` *(no empty or synthetic rainfall CSVs were created)*

## 1. Dataset Specification
- **Asset Identifier:** `IMD/RAINFALL`
- **Official Catalog:** `https://developers.google.com/earth-engine/datasets/catalog/IMD_RAINFALL`
- **Spatial Resolution:** `0.25° × 0.25°` (`56` intersecting bounding-box cells across `18.25°N–20.00°N, 77.00°E–78.50°E`; station cell `19.25°N, 77.25°E`)
- **Units & Accumulation Convention:** `mm`, 24h daily total `08:30 IST (03:00 UTC) day D-1 to 08:30 IST (03:00 UTC) day D`
- **Citation:** Pai, D.S., Latha Sridhar, Rajeevan, M., Sreejith, O.P., Satbhai, N.S. and Mukhopadhyay, B., 2014: Development of a new high spatial resolution (0.25x0.25 degree) Long period (1901-2010) daily gridded rainfall data set over India and its comparison with existing data sets over the region. MAUSAM, 65(1), 1-18. DOI: 10.54302/mausam.v65i1.851
- **License Restriction:** Strict non-commercial academic/research terms; requires IMD acknowledgment and Pai et al. (2014) citation.

## 2. Exact Environment Blockers Verified
- `ee_sdk_installed`: `False`
- `credentials_file_exists`: `False`
- `ee_env_vars_present`: `[]`

Blockers observed:
- Python package 'earthengine-api' ('ee') is not installed in backend/venv.
- No Google Earth Engine credentials found (~/.config/earthengine/credentials or service-account env vars).

## 3. Prerequisites to Unblock Extraction
1. Install `earthengine-api` cleanly in an approved step (note: SDK installation alone does NOT grant access).
2. Register a non-commercial Google Earth Engine project/account authorized for Earth Engine API.
3. Authenticate locally via `earthengine authenticate` (or authorized service account) and confirm non-commercial access to `ee.ImageCollection('IMD/RAINFALL')`.
4. Alternatively, download official 0.25° gridded NetCDF/GRD files manually from IMD Pune (`imdpune.gov.in`) under non-commercial terms.
5. Re-run `backend/scripts/prepare_imd_rainfall_and_events_v31.py` once authorized.
