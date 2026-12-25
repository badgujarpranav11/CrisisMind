# CrisisMind 3.1 — Nanded Real-World Data Acquisition Guide (Phase 2B)

This guide explains how to reproduce the traceable acquisition and read-only extraction of real-world **Central Water Commission (CWC) Godavari River water level records** (`2014–2025`) for **Nanded Station**, along with verification steps for **IMD 0.25-degree gridded rainfall**.

---

## Directory Responsibilities

- `raw/` — Exact unmodified source CSV files downloaded directly from official portals (`rwl_manual_hr_cwc_006_1991_2020.csv`, `rwl_manual_hr_cwc_006_2021_2025.csv`). **Never edit files inside `raw/`.**
- `processed/` — Derived station-filtered extracts (`cwc_nanded_manual_hourly_2014_2025.csv`, `cwc_nanded_sep_2016_extract.csv`) and machine-readable quality audits (`cwc_nanded_2014_2025_audit.json`).
- `manifests/` — Provenance records with SHA-256/MD5 checksums, retrieval timestamps, and license obligations (`cwc_nanded_2014_2025.provenance.json`).

---

## Reproducing the Extraction

### 1. Fresh Acquisition (downloads official CWC raw CSVs + extracts Nanded 2014–2025)

```powershell
.\backend\venv\Scripts\python.exe backend/scripts/acquire_nanded_flood_data_v31.py --station Nanded --start-year 2014 --end-year 2025
```

### 2. Re-run Extraction Locally Without Re-Downloading (`raw/` safety lock)

By default, the script **refuses to overwrite existing files in `raw/`**. To re-verify checksums and regenerate `processed/` extracts locally from already-downloaded raw files:

```powershell
.\backend\venv\Scripts\python.exe backend/scripts/acquire_nanded_flood_data_v31.py --use-existing-raw --station Nanded --start-year 2014 --end-year 2025
```

To replace an existing raw file intentionally, both flags are mandatory:

```powershell
.\backend\venv\Scripts\python.exe backend/scripts/acquire_nanded_flood_data_v31.py --overwrite-raw --confirm-overwrite YES
```

---

## Official Sources & Licenses

| Source | Identifier / URL | License |
| :--- | :--- | :--- |
| **CWC Manual Hourly Godavari (`1991–2020`)** | NWDP Resource `2b9fc001-0bb8-4577-b923-dbabbc6f063f` | `Other (Open)` (Public, NWIC/CWC) |
| **CWC Manual Hourly Godavari (`2021–2025`)** | NWDP Resource `fd97393a-f830-421c-81c7-f836f1ec2f3d` | `Other (Open)` (Public, NWIC/CWC) |
| **IMD Daily Gridded Rainfall (`0.25°`)** | Google Earth Engine `IMD/RAINFALL` (`https://developers.google.com/earth-engine/datasets/catalog/IMD_RAINFALL`) | Strict non-commercial academic use; cite Pai et al. (2014), `doi:10.54302/mausam.v65i1.851` |

---

## Data Integrity Policy

1. **No Mixing of Stations or Datums:** Only exact `Station == "Nanded"` (`19.15°N, 77.31°E`, `RL_of_zeroGauge = 340.5000 m`) is extracted into the station time series.
2. **No Silent Record Deletion or Imputation:** Duplicate timestamps and missing gaps are preserved in the extract and reported in the audit JSON.
3. **No Fabricated Rainfall or Labels:** If `earthengine-api` (`ee`) or Earth Engine credentials are unavailable, the script reports `SOURCE_VERIFIED_ACCESS_BLOCKED` and exits cleanly without inventing rainfall series.
4. **No Conflation of High Stage with Confirmed Floods:** River water levels (`m MSL`) alone do not constitute a verified community flood-event label.
