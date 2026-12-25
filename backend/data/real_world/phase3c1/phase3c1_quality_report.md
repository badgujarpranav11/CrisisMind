# Phase 3C.1 Independent Geospatial Quality Audit Summary

- **Verdict:** `READY_WITH_LIMITATIONS`
- **WorldCover `N18E075` Mismatch Investigation:** **Disproved.** ESA WorldCover uses `3° × 3°` tiles (`36000 × 36000` pixels at `1/12000°`), so `N18E075` spans `75.0–78.0°E, 18.0–21.0°N` (`100.0%` coverage of Nanded Core `18.50–19.65°N, 77.00–78.00°E`). Direct sampling at `(19.15°N, 77.31°E)` returns `100%` class `50` (`Built-up`).
- **DEM (`N18E077` + `N19E077`):** `100.0%` Nanded Core coverage, `0` gaps, `19.00°N` seam mean difference `0.6465 m`.
- **WorldPop 2020:** `5,113,624` is the valid-pixel sum (`16,816` valid, `3` NoData) of `ppp` (`people per ~1 km² pixel`) across the rectangular `~13,440 km²` box, which exceeds Nanded district's official area (`~10,528 km²`) because no district polygon mask exists.
- **River Proximity:** Approximate `EPSG:32643` distances to `1:10M` Natural Earth Godavari (`1.140 km` at Nanded Old Bridge due to generalization); not a flood-risk metric.
