# Final detached rebuild execution audit

Generated 2026-12-10T03:15:52Z by `pipeline/99_final_audit.py` from the run logs, stage exit codes and output mtimes.

## What “40→95” means

It is not a transect range, iteration count or threshold range. `40`→`95` names the **pipeline stage file numbers** in `pipeline/run_all.py`: stage `40_cross_sensor` is the first stage after pilot extraction, and `95_output_manifest` is the last. The full ordered set in a `run_all` invocation is:

`30_pilot_extract` → `40_cross_sensor` → `45_method_sensitivity` → `50_change_analysis` → `70_reliability_screening` → `60_figures` → `80_validate_outputs` → `85_site_report` → `90_ingest_study_areas` → `95_output_manifest`.

The detached job ran the whole `run_all.py` sequence twice: once for S1 and once for S2, with `--skip-aoi --skip-manifest` (AOIs and the scene inventory were already regenerated and were not to be touched again).

## Reconstructed execution

| site | start (UTC) | end (UTC) | window | stages exit 0 | python | failed stages |
|---|---|---|---|---|---|---|
| S1 | 2026-12-10T02:59:30Z | 2026-12-10T03:05:35Z | 2020-01-01..2025-12-31 | 10/10 | 3.14.6 | none |
| S2 | 2026-12-10T03:05:35Z | 2026-12-10T03:15:52Z | 2020-01-01..2025-12-31 | 10/10 | 3.14.6 | none |
| S3 | 2026-12-09T09:13:28Z | 2026-12-09T09:18:14Z | 2020-01-01..2025-12-31 | 10/10 | 3.14.6 | none |
| S4 | 2026-12-09T13:26:26Z | 2026-12-09T13:32:04Z | 2020-01-01..2025-12-31 | 10/10 | 3.14.6 | none |

Stage-level evidence:

| site | stage | result | seconds |
|---|---|---|---|
| S1 | 30_pilot_extract | OK | 64 |
| S1 | 40_cross_sensor | OK | 148 |
| S1 | 45_method_sensitivity | OK | 133 |
| S1 | 50_change_analysis | OK | 7 |
| S1 | 70_reliability_screening | OK | 2 |
| S1 | 60_figures | OK | 4 |
| S1 | 80_validate_outputs | OK | 2 |
| S1 | 85_site_report | OK | 1 |
| S1 | 90_ingest_study_areas | OK | 2 |
| S1 | 95_output_manifest | OK | 1 |
| S2 | 30_pilot_extract | OK | 170 |
| S2 | 40_cross_sensor | OK | 312 |
| S2 | 45_method_sensitivity | OK | 121 |
| S2 | 50_change_analysis | OK | 4 |
| S2 | 70_reliability_screening | OK | 2 |
| S2 | 60_figures | OK | 4 |
| S2 | 80_validate_outputs | OK | 2 |
| S2 | 85_site_report | OK | 0 |
| S2 | 90_ingest_study_areas | OK | 2 |
| S2 | 95_output_manifest | OK | 0 |
| S3 | 30_pilot_extract | OK | 66 |
| S3 | 40_cross_sensor | OK | 159 |
| S3 | 45_method_sensitivity | OK | 48 |
| S3 | 50_change_analysis | OK | 3 |
| S3 | 70_reliability_screening | OK | 2 |
| S3 | 60_figures | OK | 4 |
| S3 | 80_validate_outputs | OK | 2 |
| S3 | 85_site_report | OK | 0 |
| S3 | 90_ingest_study_areas | OK | 2 |
| S3 | 95_output_manifest | OK | 0 |
| S4 | 30_pilot_extract | OK | 101 |
| S4 | 40_cross_sensor | OK | 179 |
| S4 | 45_method_sensitivity | OK | 49 |
| S4 | 50_change_analysis | OK | 3 |
| S4 | 70_reliability_screening | OK | 1 |
| S4 | 60_figures | OK | 2 |
| S4 | 80_validate_outputs | OK | 1 |
| S4 | 85_site_report | OK | 0 |
| S4 | 90_ingest_study_areas | OK | 2 |
| S4 | 95_output_manifest | OK | 0 |

Log files:

* S1: `D:\Projects\Shoreshift\data\logs\run_all_S1_20261210T025930Z.log`
* S2: `D:\Projects\Shoreshift\data\logs\run_all_S2_20261210T030535Z.log`
* S3: `D:\Projects\Shoreshift\data\logs\run_all_S3_20261209T091328Z.log`
* S4: `D:\Projects\Shoreshift\data\logs\run_all_S4_20261209T132626Z.log`

## Order and side effects

1. S1 ran the ten stages above after the corrected AOI (coarse baseline, 13.449 km). Pilot extraction produced 887/1072 usable observations from 8 scenes.
2. S2 then ran the same ten stages against its corrected AOI (fine baseline, 15.003 km).
3. S3 and S4 were not rerun in this detached job: their AOI geometry is byte-identical to the delivered geometry, and their 2026-12-09 results remain the current outputs.

Results that were overwritten by design: S1 and S2 pilot positions, cross-sensor metrics and transects, index sensitivity, change rates, reliability tables, per-site figures, and the shared site report / manifest. No S3 or S4 result file was touched by the S1 or S2 run.

## Failed and skipped tasks

The stage table above is the authoritative record. A stage `rc=0` does not mean every scene or pair was usable; scene- and pair-level rejections are recorded in section 3 of `PATH_C_SITE_VERIFICATION.md` and in `final_pair_manifest.csv`.

Known pair-level non-successes are listed in `docs/FINAL_PAIRWISE_COMPARISON_AUDIT.md`. The S1 2020-10-27 pair was readable after the `s3://`→HTTPS rewrite but produced `TOO_FEW_COMMON_TRANSECTS`; it is not counted as a successful comparison.
