# Final fallback consistency audit

Generated 2026-12-10T03:15:52Z. Source: `data/processed/path_c_aoi_metrics.csv`.

| site | stage | fine_status (machine-readable) |
|---|---|---|
| S1 | coarse | fine baseline rejected: 82 deg from the coast reference vs 45 deg for the coarse line |
| S2 | fine | — |
| S3 | coarse | fine baseline rejected: it followed 6.8 km of a 15.0 km coarse stretch (ends 1.8 km apart vs 8.3 km) |
| S4 | fine | — |

S1 and S3 carry explicit coarse-fallback reasons in the machine-readable metrics table:

* S1: fine baseline rejected: 82 deg from the coast reference vs 45 deg for the coarse line
* S3: fine baseline rejected: it followed 6.8 km of a 15.0 km coarse stretch (ends 1.8 km apart vs 8.3 km)

S2 and S4 used the fine baseline and therefore have no fallback reason. That is not an inconsistency: the same two-pass rule was applied, and it accepted the fine line where the fine line followed the coarse coast.

## Shared parameters

| parameter | value | where |
|---|---|---|
| coarse grid | 80 m | 15_aoi_from_imagery.py |
| fine grid | 20 m | 15_aoi_from_imagery.py |
| corridor | 3000 m | path_c_aoi_metrics.csv |
| ROI trim | 15 km | 15_aoi_from_imagery.py |
| fine tolerance | 55° | 15_aoi_from_imagery.py |
| minimum waterline | 5 km | 15_aoi_from_imagery.py |
| max bridged surf gap | 30 m | shoreline/core.py (max_gap_m) |
| plausibility threshold range | NDWI -0.55..0.80; MNDWI -0.45..0.80; AWEI -0.60..0.80 | 30_pilot_extract.py |
| min OK transect fraction | 0.50 | 30_pilot_extract.py |

No site uses a different fallback parameter. The only site-specific difference is whether the fine pass passed the shared test. Cross-site comparability is therefore preserved, with the caveat that S1 and S3 baselines are coarser (smoothed 80 m pass) than S2 and S4 (20 m pass).

## Surf-gap bridging by site (separate from baseline fallback)

| site | observations | bridged | bridged share | max bridge m |
|---|---|---|---|---|
| S1 | 1072 | 18 | 1.7% | 30.0 |
| S2 | 600 | 0 | 0.0% | 0.0 |
| S3 | 1096 | 147 | 13.4% | 30.0 |
| S4 | 528 | 31 | 5.9% | 22.5 |

Bridging is a per-transect interpolation across a masked surf band, not a baseline choice. S2 has none; S1 and S4 are small; S3 has the largest share because its Sentinel-2 scenes carry extensive surf/cloud masking. This is a real quality difference between sites and is reported rather than hidden. Every bridged row keeps a positive `gap_m`, so bridged geometry remains distinguishable from direct crossings at transect level.
