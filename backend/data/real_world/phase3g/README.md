# CrisisMind 3.1 — Phase 3G: Official Geographic Data Acquisition & Coordinate Resolution

This directory contains Phase 3G official government portal probe results, coordinate resolution records, and boundary availability inventories for Nanded (`feature/crisismind-3.1`).

## Contents
- `phase3g_official_source_register.csv` — Live HTTPS (`verify=True`) probe results for `8` official Indian government portals (`LGD`, `Mahabhumi`, `Census 2011`, `Nanded DM`, `NWCMC`, `NWDP CWC`, `India-WRIS`, `Survey of India`).
- `phase3g_location_resolution.csv` — Resolution table across all `22` locations (`5` `VERIFIED_OFFICIAL`, `17` unresolved).
- `phase3g_boundary_inventory.csv` — District, taluka, village, and NWCMC ward boundary availability (`0` official vector files acquired; `0` approximate boundaries fabricated).
- `phase3g_coordinate_validation.json` — Exact counts and `EPSG:4326` range checks.
- `phase3g_acquisition_manifest.json` — SHA-256 checksums and blocked sources.
- `metadata/official_portal_probe.json` — Raw portal probe & PDF-link scan diagnostics.
