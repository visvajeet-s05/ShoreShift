# Final database and file integrity audit

Generated 2026-12-10T03:15:52Z. Source: `data/shoreshift.sqlite`, the results tree and the manifest.

## Database

`PRAGMA integrity_check` = **ok**; `PRAGMA foreign_key_check` = **0 violations**.

| table | rows |
|---|---|
| analyses | 1 |
| reference_shorelines | 0 |
| satellite_images | 0 |
| settings | 4 |
| study_areas | 7 |

Study areas: 7 rows, 0 duplicate IDs. The four Path C sites (S1–S4) all have `suitability_confirmed = 0`; the three legacy candidate sites retain their original flags.

**Scope limitation, stated plainly:** the database stores study areas and settings only. `satellite_images`, `reference_shorelines` and per-pair/transect records are **not** populated by the Path C pipeline; those artifacts live on the filesystem as CSV/GeoJSON. There are therefore no database rows pointing at missing Path C results, but the database is not a complete index of them. The final manifest closes that gap.

## Files and manifest reconciliation

The final manifest holds **2464 entries** across 13 kinds. Every entry was resolved on disk at generation time; `bytes` and `sha256_12` are computed from the file, not copied from a summary.

| kind | entries |
|---|---|
| aoi | 12 |
| aoi_metrics | 4 |
| doc | 14 |
| doc_archive | 1 |
| figure | 14 |
| final_table | 4 |
| log | 35 |
| pair | 32 |
| pilot_scene | 32 |
| result_summary | 8 |
| result_table | 24 |
| scene | 2277 |
| study_area | 7 |

Missing-file check: **0 entries with an empty hash.**

No destructive database correction was performed.
