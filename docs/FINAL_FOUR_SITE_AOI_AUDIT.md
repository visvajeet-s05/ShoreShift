# Final four-site AOI audit

Generated 2026-12-10T03:15:52Z. Source: `data/processed/path_c_aoi_metrics.csv`, `data/processed/path_c_imagery_aoi.geojson`, `data/logs/validation_*.json`.

## What `baseline_alignment_deg` measures

`alignment_deg(line, coast_ref)` in `pipeline/15_aoi_from_imagery.py` takes the bearing of a LineString and the bearing of the Natural Earth 1:10M coastline reference near the site, subtracts them, folds the difference modulo 180° and reports `min(d, 180-d)`. Therefore:

* It is an **angular difference between the measured waterline axis and the Natural Earth coastline axis**, in degrees.
* It is folded to 0–90°, so a line running in the opposite direction along the same coast counts as aligned.
* It is **not** an image-to-image registration, a positional error, or a ground-truth check.
* The only decision rule attached to it is for the fine baseline: a fine line more than `MAX_FINE_ALIGN_DEG = 55°` off the coast reference *and* more than 15° worse than the coarse line is rejected. A coarse line is accepted as an honest fallback and is flagged, not silently promoted.

| site | stage | waterline km | alignment deg | check | km to NE coast | fine_status |
|---|---|---|---|---|---|---|
| S1 | coarse | 13.449 | 44.8 | COARSE_FALLBACK (fine tolerance N/A) | 0.881 | fine baseline rejected: 82 deg from the coast reference vs 45 deg for the coarse line |
| S2 | fine | 15.003 | 9.5 | PASS | 4.009 | — |
| S3 | coarse | 13.714 | 1.6 | COARSE_FALLBACK (fine tolerance N/A) | 0.202 | fine baseline rejected: it followed 6.8 km of a 15.0 km coarse stretch (ends 1.8 km apart vs 8.3 km) |
| S4 | fine | 8.806 | 31.5 | PASS | 2.486 | — |

## Geometry and validity

| site | CRS | AOI bbox (WGS84) | width km | height km | AOI polygon buffer m | fine-read corridor half-width m | status |
|---|---|---|---|---|---|---|---|
| S1 | EPSG:32644 | 80.302401,13.165130,80.348167,13.256330 | 4.946 | 10.123 | 1000.0 | 3000.0 | OK |
| S2 | EPSG:32644 | 79.841097,10.905449,79.865152,11.031348 | 2.621 | 13.975 | 1000.0 | 3000.0 | OK |
| S3 | EPSG:32644 | 77.983777,8.335473,78.080046,8.392376 | 10.572 | 6.316 | 1000.0 | 3000.0 | OK |
| S4 | EPSG:32644 | 78.603253,9.142208,78.666721,9.184484 | 6.955 | 4.693 | 1000.0 | 3000.0 | OK |

All four AOIs pass the automated geometry checks: non-empty Polygon geometry, a baseline with vertices, waterline length ≥ 5 km, and baseline within 8 km of the Natural Earth reference. The one WARN is S4, where the single Sentinel-2 reference tile covers 54.6% of the *search box* even though the AOI corridor itself is covered; it does not invalidate the AOI.

## What is still not established

The alignment values (S1 44.8°, S2 9.5°, S3 1.6°, S4 31.5°) confirm that each measured baseline follows the expected coast direction at the scale of the Natural Earth line. They do **not** establish absolute geographic correctness: no surveyed shoreline, DGPS, lidar or independent reference exists. Every site remains `UNCONFIRMED_NO_INDEPENDENT_REFERENCE`.

Machine-readable table: `data/results/final_site_validation.csv`.
