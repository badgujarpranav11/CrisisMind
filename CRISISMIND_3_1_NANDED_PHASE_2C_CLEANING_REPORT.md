# CRISISMIND 3.1 — PHASE 2C: CONTROLLED CLEANING OF NANDED CWC FLOOD DATA

**Completion Date:** 2026-12-11
**Cleaning Script:** [`backend/scripts/clean_nanded_flood_data_v31.py`](backend/scripts/clean_nanded_flood_data_v31.py)
**Machine-Readable Summary:** [`backend/data/real_world/processed/cwc_nanded_cleaning_summary.json`](backend/data/real_world/processed/cwc_nanded_cleaning_summary.json)

---

## 1. Input File Verification

- **Input CSV:** `backend/data/real_world/processed/cwc_nanded_manual_hourly_2014_2025.csv`
- **Byte Size:** `10,995,914` bytes (`25` columns: `23` CWC original fields + `source_split` + `source_resource_id`)
- **SHA-256 Digest:** `f6a09f82af0528ed1ad69b320e3759873138f491e286884154d006425a74ed55` *(unchanged before & after cleaning)*
- **Raw Source Files Protected:**
  - `rwl_manual_hr_cwc_006_1991_2020.csv`: `475,908,282` bytes (`SHA-256: c69d4af06bccad68d6a56a245dae181fa5592d3d3e749c6cd4b7a90c6a582ac5`) — **unchanged**
  - `rwl_manual_hr_cwc_006_2021_2025.csv`: `522,869,684` bytes (`SHA-256: bdb8ea311619afc850aa1a14c5db55aadef6ea31797ac82138a5f409a07806dc`) — **unchanged**

---

## 2. Input and Output Row Counts (1:1 Traceability)

| Artifact | Path | Row Count | Relationship |
| :--- | :--- | :---: | :--- |
| Input Extract | `backend/data/real_world/processed/cwc_nanded_manual_hourly_2014_2025.csv` | **`53,702`** | Source extract (`2014–2025`, Station `Nanded`) |
| Cleaned Traceable CSV | `backend/data/real_world/processed/cwc_nanded_2014_2025_cleaned.csv` | **`53,702`** | Exact 1:1 row mapping via `source_row_index` (`1..53702`) |
| Duplicate Audit CSV | `backend/data/real_world/processed/cwc_nanded_duplicate_audit.csv` | **`2,489`** | 1 row per duplicate timestamp group (`4,978` total source rows covered) |
| Quality Flags Audit CSV | `backend/data/real_world/processed/cwc_nanded_quality_flags.csv` | **`5,190`** | Subset of source rows carrying one or more diagnostic flags (`quality_flags != "OK"`) |

---

## 3. Duplicate Timestamp Classification

All `2,489` duplicate timestamp keys have multiplicity `2` (`4,978` source rows total; `51,213` unique valid timestamps):

- **Identical Duplicates (`2,166` groups / `4,332` rows):**
  - Identical timestamp and numerically equal water-level measurement.
  - **Cleaning Decision (`RETAIN_FIRST_IN_ANALYSIS_KEEP_ALL_IN_AUDIT`):** First chronological source row marked `IDENTICAL_DUPLICATE_PRIMARY` (`RETAINED_IDENTICAL_DUPLICATE_REPRESENTATIVE`, `2,166` rows); second copy marked `IDENTICAL_DUPLICATE_REDUNDANT` (`EXCLUDED_IDENTICAL_DUPLICATE_COPY`, `2,166` rows) while still kept in audit outputs.
- **Conflicting Duplicates (`323` groups / `646` rows):**
  - Same timestamp with differing water-level measurements (`FLAGGED_CONFLICTING_DUPLICATE`).
  - **Cleaning Decision (`PRESERVE_ALL_FLAG_CONFLICT`):** Every conflicting record is preserved; **none** are averaged, maximized, or collapsed to first/last.

---

## 4. Conflicting Duplicate Records Breakdown

Of the **`323` conflicting duplicate groups (`646` rows)**:
- **`60` groups (`120` rows)** pair a low relative-depth reading (`2.63–2.93 m`) against a full MSL reading (`343.13–343.43 m`) between `24-02-2017` and `16-03-2017` (for example, `01-03-2017 08:00` records `"2.84"` and `"343.34"`).
- **`263` groups (`526` rows)** pair two diverging MSL readings (`340.50–353+ m`), notably during monsoon flood transitions such as `25-09-2016` (`08:00`: `"343.32 | 348.8"`, `13:00`: `"343.47 | 348.85"`, `18:00`: `"343.64 | 349.1"`).

---

## 5. Suspected Mixed-Datum Records (`61` Rows)

- **Observed Window:** `24-02-2017 08:00` through `16-03-2017 18:00` (`61` rows, values `2.63 m` to `2.93 m`, all `< RL_of_zeroGauge = 340.5000 m`).
- **Breakdown:** `60` rows coincide with duplicate MSL records at identical timestamps (`datum + 340.50 m = paired MSL`), and `1` row (`source_row_index=13395`, `SlNo=1524998`, `08-03-2017 17:00`, `2.72 m`) appears at `17:00` adjacent to `18:00` (`343.22 m`).
- **Decision (`DATUM_REVIEW_REQUIRED`):** Source metadata on all `61` rows still reads `RL_of_zeroGauge=340.5000` and `MeanSeaLevel=340.50` without an explicit row-level datum-mode column. Per scientific preservation rules, original values (`2.63–2.93 m`) were preserved, **`converted_water_level_m` was left empty (`""`)**, and automatic `+340.50 m` addition was NOT performed.

---

## 6. Missing Observations by Year

| Year | Source Rows | Unique Timestamps | Observed Days | Calendar Days | Missing Days |
| :---: | :---: | :---: | :---: | :---: | :---: |
| 2014 | `3,806` | `3,800` | `200` | `365` | `165` *(starts Jan 23 + gaps)* |
| 2015 | `4,327` | `4,324` | `354` | `365` | `11` |
| 2016 | `4,910` | `4,325` | `347` | `366` | `19` |
| 2017 | `5,975` | `5,078` | `365` | `365` | `0` |
| 2018 | `5,179` | `4,413` | `365` | `365` | `0` |
| 2019 | `3,869` | `3,637` | `276` | `365` | `89` |
| 2020 | `4,352` | `4,352` | `366` | `366` | `0` |
| 2021 | `4,308` | `4,308` | `365` | `365` | `0` |
| 2022 | `4,303` | `4,303` | `363` | `365` | `2` |
| 2023 | `4,311` | `4,311` | `365` | `365` | `0` |
| 2024 | `4,305` | `4,305` | `366` | `366` | `0` |
| 2025 | `4,057` | `4,057` | `354` | `365` | `11` |

*Zero blank/missing water-level cells or missing timestamps exist within recorded rows (`MISSING_TIMESTAMP=0`, `MISSING_WATER_LEVEL=0`). Missing observations represent unrecorded calendar days/hours.*

---

## 7. Sampling Frequency by Year and Season

CWC observation frequency follows two documented seasonal regimes (`EXPECTED_MONSOON_HOURLY` `1h` in Jun–Oct; `EXPECTED_NON_MONSOON_TRI_DAILY` `5h`/`14h` at `08:00`, `13:00`, `18:00` plus off-season `1h` hourly periods in Nov–May). Expected intervals are **not** marked irregular.

| Year | Monsoon Rows (`Jun–Oct`) | Monsoon Observed Days | Monsoon Mean Rows / Day | Non-Monsoon Rows (`Nov–May`) | Non-Monsoon Observed Days | Non-Monsoon Mean Rows / Day |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 2014 | `3,616` | `152` | `23.79` | `190` | `48` | `3.96` |
| 2015 | `3,664` | `153` | `23.95` | `663` | `201` | `3.30` |
| 2016 | `4,129` | `153` | `26.99` | `781` | `194` | `4.03` |
| 2017 | `4,131` | `153` | `27.00` | `1,844` | `212` | `8.70` |
| 2018 | `4,130` | `153` | `26.99` | `1,049` | `212` | `4.95` |
| 2019 | `3,148` | `132` | `23.85` | `721` | `144` | `5.01` |
| 2020 | `3,671` | `153` | `23.99` | `681` | `213` | `3.20` |
| 2021 | `3,671` | `153` | `23.99` | `637` | `212` | `3.00` |
| 2022 | `3,671` | `153` | `23.99` | `632` | `210` | `3.01` |
| 2023 | `3,671` | `153` | `23.99` | `640` | `212` | `3.02` |
| 2024 | `3,665` | `153` | `23.95` | `640` | `213` | `3.00` |
| 2025 | `3,408` | `142` | `24.00` | `649` | `212` | `3.06` |

**Interval Classification Counts (`51,212` inter-observation intervals):**
- Expected Intervals (`51,005`): `EXPECTED_MONSOON_HOURLY` (`43,170`), `EXPECTED_NON_MONSOON_TRI_DAILY` (`6,460`), `EXPECTED_NON_MONSOON_HOURLY` (`1,363`), `EXPECTED_SEASON_TRANSITION` (`12`).
- Irregular Intervals (`190` rows, `<= 24h` monsoon / `<= 48h` non-monsoon): `MONSOON_IRREGULAR_INTERVAL` (`8`), `NON_MONSOON_IRREGULAR_INTERVAL` (`167`), `SEASON_TRANSITION_IRREGULAR_INTERVAL` (`10`) *(row count summed as `185` transitions across `190` row records)*.
- Long Observation Gaps (`22` transitions): `MONSOON_LONG_GAP` (`9`, e.g., `169h`, `308h` in Jun 2019; `25h`–`73h` in Jul–Sep 2025), `NON_MONSOON_LONG_GAP` (`11`, e.g., `864h` in Mar–Apr 2019), `SEASON_TRANSITION_LONG_GAP` (`2`, including `3,097.0h` Jan–Jun 2014).

---

## 8. Invalid or Suspicious Measurements

- `INVALID_TIMESTAMP`: **`0`**
- `MISSING_TIMESTAMP`: **`0`**
- `MISSING_WATER_LEVEL`: **`0`**
- `NON_NUMERIC_MEASUREMENT`: **`0`**
- `NEGATIVE_MEASUREMENT`: **`0`**
- `SUSPECTED_MIXED_DATUM` (`< 340.50 m`): **`61`** rows (`2.63–2.93 m`, Feb–Mar 2017)
- `PHYSICALLY_SUSPICIOUS_STEP` (`>= 3.0 m` within `<= 2h` between MSL readings): **`10`** rows:
  - `25-09-2016 00:00` (`-5.03 m`, `348.8 -> 343.77 m`) and `26-09-2016 00:00` (`+5.66 m`, `343.74 -> 349.4 m`)
  - `11-10-2016 00:00` (`-3.70 m`, `344.2 -> 340.5 m`) and `12-10-2016 00:00` (`+3.50 m`, `340.5 -> 344.0 m`)
  - `08-09-2021 23:00` (`-10.05 m`, `352.1 -> 342.05 m`) and `09-09-2021 00:00` (`+9.93 m`, `342.05 -> 351.98 m`)
  - `18-08-2025 14:00` (`-5.96 m`, `347.4 -> 341.44 m`) and `18-08-2025 15:00` (`+6.04 m`, `341.44 -> 347.48 m`)
  - `19-10-2025 03:00` (`+3.95 m`, `344.22 -> 348.17 m`) and `19-10-2025 04:00` (`-4.35 m`, `348.17 -> 343.82 m`)

---

## 9. Rows Retained, Excluded, or Flagged

| `cleaning_status` | Count | Scientific Handling |
| :--- | :---: | :--- |
| `RETAINED_CLEAN` | `48,512` | Clean unique observation, expected cadence, within MSL range (`>= 340.50 m`) |
| `RETAINED_IDENTICAL_DUPLICATE_REPRESENTATIVE` | `2,166` | First row of identical-duplicate group retained as deterministic representative |
| `EXCLUDED_IDENTICAL_DUPLICATE_COPY` | `2,166` | Exact duplicate copy excluded from deduplicated analysis while kept in cleaned CSV for 1:1 audit |
| `RETAINED_WITH_SAMPLING_OR_STEP_FLAG` | `211` | Unique MSL observation retained with explicit interval/gap or rapid-step warning |
| `FLAGGED_CONFLICTING_DUPLICATE` | `646` | Conflicting duplicates (`323` groups); preserved unmerged pending agency/manual review |
| `FLAGGED_DATUM_REVIEW_REQUIRED` | `1` | Unpaired low reading (`08-03-2017 17:00`, `2.72 m`); remaining `60` low rows are in `FLAGGED_CONFLICTING_DUPLICATE` |
| **Total Source & Output Rows** | **`53,702`** | `48,512 + 2,166 + 2,166 + 211 + 646 + 1 = 53,702` |

---

## 10. Cleaning Decisions & Scientific Justification

1. **Zero Silent Deletions / Full 1:1 Provenance:** Maintaining `53,702 -> 53,702` rows with `source_row_index` ensures downstream auditors can trace every flag back to exact CWC `SlNo` and source CSV lines.
2. **Non-Resolution of Conflicts (`323` groups):** Conflicting duplicate entries in CWC logs (especially `25-09-2016` and `Feb–Mar 2017`) represent genuine measurement or ingestion ambiguities. Averaging two conflicting gauges or regimes would manufacture fictitious physical water levels.
3. **Quarantine Without Unverified Datum Math (`61` rows):** Without an explicit CWC datum-unit indicator per row, leaving `converted_water_level_m` blank prevents silent datum corruption.
4. **No Interpolation Across Gaps (`165` missing days in `2014`, `89` in `2019`, `22` long gaps):** Linear or spline imputation of flood hydrographs hides multi-day sensor/reporting outages and biases flood timing/peak evaluation.

---

## 11. Remaining Limitations

1. **Paired Weather & Ground-Truth Labels Still Absent:** Cleaned dataset covers Nanded stage (`m MSL`) only; `IMD/RAINFALL` remains blocked without Earth Engine SDK/credentials, and no confirmed flood-impact target column exists.
2. **`323` Conflicting Duplicate Pairs & `10` Step Spikes Require Hydrology Domain Review:** Automated cleaning flags them transparently rather than deleting them; any Phase 3 time-series modeling must exclude `FLAGGED_CONFLICTING_DUPLICATE` and `FLAGGED_DATUM_REVIEW_REQUIRED` (and test sensitivity to the `10` step spikes) explicitly.
3. **Academic Prototype Limitation:** Cleaned historical records are for research analysis only and must not be construed as real-time hydrological warning calibration.

---

## 12. Output Checksums & Reproducibility

Re-run deterministically at any time (produces byte-for-byte identical hashes without touching raw/input CSVs):

```powershell
.\backend\venv\Scripts\python.exe backend/scripts/clean_nanded_flood_data_v31.py
```

| Output File | Bytes | Row Count | Verified SHA-256 Digest |
| :--- | :---: | :---: | :--- |
| `backend/data/real_world/processed/cwc_nanded_2014_2025_cleaned.csv` | `17,647,026` | `53,702` | `a27f0c0b5948838281c4c2ff1a253ddb01c14e87427d4479ada37c617c72c1c3` |
| `backend/data/real_world/processed/cwc_nanded_duplicate_audit.csv` | `651,673` | `2,489` | `b4e3fef1cbc4fc7de55613532a81053abf6503aae247118ba26ebd746bc03849` |
| `backend/data/real_world/processed/cwc_nanded_quality_flags.csv` | `1,351,064` | `5,190` | `1a06a72adda3a08cd2149f0ca872fe45cdd4a546052454ad7f513cea61bf0cac` |
| `backend/data/real_world/processed/cwc_nanded_cleaning_summary.json` | `11,739` | — | `cae333e48839659897f362b4ef5a14b8b37987cbc31a9879856de7fdf6211e4b` |
