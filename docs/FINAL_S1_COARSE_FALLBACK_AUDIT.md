# Final S1 coarse-fallback audit

Generated 2026-12-10T03:15:52Z. Sources: `data/logs/pilot_S1_*.json`, `data/processed/pilot/S1/shoreline_positions_all.csv`, `data/processed/path_c_aoi_metrics.csv`.

## Why the fallback was invoked

`fine baseline rejected: 82 deg from the coast reference vs 45 deg for the coarse line`

The coarse pass (80 m) located the open coast and produced a 13.449 km line with 44.8° alignment to the Natural Earth coast. The fine pass (20 m) returned a line 82° off that reference, so `MAX_FINE_ALIGN_DEG = 55°` rejected it. The coarse line was simplified at 0.75 × coarse pixel size and used as the baseline. This is recorded in the `stage` and `fine_status` columns, not only in prose.

## Per-scene bridge accounting (recomputed from the CSV, not the console)

| scene | date | total | OK | bridged | rejected | max bridge m | median bridge m | Otsu | AOI cloud |
|---|---|---|---|---|---|---|---|---|---|
| LC08_L2SP_142051_20200113_02_T1 | 2020-01-13 | 134 | 128 | 0 | 6 | 0.0 | 0.0 | 0.1324 | 0.0161 |
| S2A_44PMV_20200525_0_L2A | 2020-05-25 | 134 | 112 | 9 | 22 | 30.0 | 22.5 | 0.0512 | 0.0086 |
| S2A_44PMV_20210311_1_L2A | 2021-03-11 | 134 | 124 | 3 | 10 | 22.5 | 22.5 | 0.064 | 0.0021 |
| LC08_L2SP_142051_20211201_02_T1 | 2021-12-01 | 134 | 70 | 0 | 64 | 0.0 | 0.0 | 0.2144 | 0.3488 |
| S2B_44PMV_20230105_0_L2A | 2023-01-05 | 134 | 110 | 3 | 24 | 22.5 | 22.5 | 0.115 | 0.1354 |
| LC09_L2SP_142051_20231231_02_T1 | 2023-12-31 | 134 | 130 | 0 | 4 | 0.0 | 0.0 | 0.1868 | 0.1386 |
| S2B_44PMV_20250203_0_L2A | 2025-02-03 | 134 | 126 | 0 | 8 | 0.0 | 0.0 | 0.1217 | 0.0012 |
| S2B_44PMV_20251220_0_L2A | 2025-12-20 | 134 | 87 | 3 | 47 | 22.5 | 22.5 | 0.2529 | 0.1911 |

Totals: 887 usable of 1072 observations; 18 bridged; maximum bridge 30.0 m; median bridge 22.5 m.

## Are bridged transects counted as direct observations?

Bridged transects are included in `transects_ok` because a position is produced. They are **not** indistinguishable from direct crossings: every bridged row carries a positive `gap_m`, whereas directly observed rows have `gap_m = nan`. The rule is a masked surf band no wider than 30 m at the waterline; the crossing is interpolated between the last valid land sample and first valid water sample. The gap length is retained and the original masked gap remains traceable in the per-scene positions file.

## Scientific assessment of a 30 m bridge

The observed maximum is 30.0 m, i.e. three 10 m pixels, which is the configured ceiling. At a 10 m grid and a 100 m transect spacing this is a local interpolation over a surf/cloud mask, not a claim that the shoreline was observed inside the gap. It is acceptable for a consistency/screening study provided bridged transects remain flagged (they do) and are not presented as independent observations. It would not be acceptable as survey-grade evidence.

Machine-readable: `data/results/s1_fallback_validation.csv`.
