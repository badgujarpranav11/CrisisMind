# Nanded Flood Event Ground-Truth Evidence Directory

This directory contains independently verified flood-event evidence and source citations for **Nanded District, Maharashtra** (`CrisisMind 3.1`, Phase 2D):

- `nanded_flood_event_evidence.csv`: Verified chronological catalog of pre-2014 benchmarks (`1969`, `1973`, `1975`, `1983`, `2005`, `2006`) and `2014–2025` candidate/confirmed events (`2016-09`, `2021-08/09`, `2023-07`, `2024-09`, `2025-08`, `2025-09`), cross-referenced against the Phase 2C cleaned CWC `Station="Nanded"` hourly series (`cwc_nanded_2014_2025_cleaned.csv`).
- `nanded_event_source_register.json`: Structured registry of all official primary and corroborated secondary source organizations, URLs, document titles, and reliability classifications.

## Scientific Labeling Guardrails

1. Rising river stage (`m MSL`) or heavy IMD rainfall (`mm`) alone **never** creates a confirmed flood label.
2. Unverified candidates (including `NANDED_2016_09_CANDIDATE` and undated `1969–1983` DDMP table rows) remain strictly marked `UNVERIFIED_EVENT_CANDIDATE` with `actual_flood_impact_confirmed = false`.
3. Full audit analysis and unresolved gauge-datum investigation (`349.90 m` CWC vs `352.10 m` DDMP in 2016) are documented in [`../../../../CRISISMIND_3_1_NANDED_PHASE_2D_RESEARCH_REPORT.md`](../../../../CRISISMIND_3_1_NANDED_PHASE_2D_RESEARCH_REPORT.md).
