# Final reproducibility audit

Generated 2026-12-10T03:15:52Z.

## Recorded environment

| item | value |
|---|---|
| Python | 3.14.6 |
| pixel cache | on |
| AOI source | Sentinel-2 L2A per site, measured MNDWI waterline |
| Landsat source | Planetary Computer landsat-c2-l2 (SAS signed) |
| Sentinel-2 source | Earth Search sentinel-s2-l2a (HTTPS asset rewrite) |
| date window | 2020-01-01 .. 2025-12-31 |
| random seed (bootstrap) | 20261210 |

## Commands

```powershell
py pipeline\15_aoi_from_imagery.py --start 2024-01-01 --end 2025-12-31
py pipeline\20_scene_manifest.py --start 2020-01-01 --end 2025-12-31
py pipeline\run_all.py --site S1 --skip-aoi --skip-manifest
py pipeline\run_all.py --site S2 --skip-aoi --skip-manifest
py pipeline\80_validate_outputs.py
py pipeline\85_site_report.py
py pipeline\90_ingest_study_areas.py
py pipeline\95_output_manifest.py
py pipeline\99_final_audit.py
```

## Hashes and logs

Input scene identifiers are in `data/processed/path_c_scene_inventory.csv`; pair identifiers and outcomes are in `data/results/final_pair_manifest.csv`; file hashes are in `data/results/FINAL_SHORESHIFT_MANIFEST.csv`. Per-stage stdout/stderr is in the `data/logs/run_all_*.log` files.

## Limitations

* The repository is not under version control, so there is no commit identifier. Script content is the reproducibility anchor; file hashes are recorded in the manifest.
* Satellite archives are live services; a rerun depends on the same STAC items remaining available and on the pixel cache state.
* S1/S2 reran with `--skip-aoi --skip-manifest`; AOI regeneration is documented but the exact upstream AOI run is preserved in `path_c_aoi_metrics.csv` and the AOI log.
