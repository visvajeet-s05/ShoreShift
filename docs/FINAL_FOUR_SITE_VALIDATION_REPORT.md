# ShoreShift — final four-site validation report

Generated 2026-12-10T03:15:52Z from executed outputs by `pipeline/99_final_audit.py`.

## 1. Scope and Path C decision

Path C is **Inter-Sensor Consistency and Reliability-Aware Satellite Shoreline Change Assessment**. The project measures Landsat–Sentinel-2 consistency, method sensitivity, change detectability against a disagreement floor, and reliability screening. It does not claim absolute accuracy, because no verified independent reference shoreline exists.

**Agreed title for submission:**

> ShoreShift: An Inter-Sensor Consistency and Reliability-Aware Framework for Satellite-Derived Shoreline Change Assessment along the Tamil Nadu Coast

**Agreed research question:** how consistently can Landsat and Sentinel-2 measure shoreline positions across different coastal environments, and how can measurement disagreement and observable data-quality indicators be used to identify unreliable shoreline-change estimates?

**Status: `IMPLEMENTED_WITH_LIMITATIONS`.** The framework and all four site experiments are complete; absolute positional accuracy, bias correction, tide/wave normalisation and geographic transfer validation are not, and are not claimable without independent reference data. The pre-Path-C baseline audit that carried the earlier “calibrated uncertainty / held-out validation” title is archived at `docs/archive/PRE_PATH_C_BASELINE_AUDIT.md` and must not be cited for scope.

### 1.1 Submission checklist (each item is present in the reports below)

| required statement | where it is evidenced |
|---|---|
| 26 successful comparisons of 32 candidate pairs | §5 pair outcomes; `final_pair_manifest.csv` |
| site-wise disagreement including RMSE | §12 consistency table; `FINAL_CROSS_SENSOR_SCIENTIFIC_VALIDATION.md` |
| direct vs bridged transects distinguished | §7 bridge accounting; `FINAL_S1_COARSE_FALLBACK_AUDIT.md`; `gap_m` column |
| S1 and S3 coarse-baseline fallbacks explained | §7 and §8–11; `FINAL_FALLBACK_CONSISTENCY_AUDIT.md` |
| missing independent reference and hydrodynamic data | §17 limitations; `FINAL_CROSS_SENSOR_SCIENTIFIC_VALIDATION.md` |
| cross-sensor consistency is not absolute accuracy | §1 and §12 caveats; every scientific report |

## 2. Execution history

| site | start (UTC) | end (UTC) | stages exit 0 | failed stages |
|---|---|---|---|---|
| S1 | 2026-12-10T02:59:30Z | 2026-12-10T03:05:35Z | 10/10 |  |
| S2 | 2026-12-10T03:05:35Z | 2026-12-10T03:15:52Z | 10/10 |  |
| S3 | 2026-12-09T09:13:28Z | 2026-12-09T09:18:14Z | 10/10 |  |
| S4 | 2026-12-09T13:26:26Z | 2026-12-09T13:32:04Z | 10/10 |  |

## 3. Study areas and AOIs

| site | name | stage | waterline km | alignment deg | AOI bbox |
|---|---|---|---|---|---|
| S1 | Chennai-Ennore-Kattupalli | coarse | 13.449 | 44.8 | 80.302401,13.165130,80.348167,13.256330 |
| S2 | Cauvery delta | fine | 15.003 | 9.5 | 79.841097,10.905449,79.865152,11.031348 |
| S3 | Uvari-Tiruchendur | coarse | 13.714 | 1.6 | 77.983777,8.335473,78.080046,8.392376 |
| S4 | Gulf of Mannar (Valinokkam) | fine | 8.806 | 31.5 | 78.603253,9.142208,78.666721,9.184484 |

Alignment is the folded angular difference between the measured baseline and the Natural Earth 1:10M coastline. It is a coarse directional check, not a positional accuracy measure.

## 4. Satellite pair inventory

| site | Landsat scenes | Sentinel-2 scenes | date-rule candidate pairs |
|---|---|---|---|
| S1 | 129 | 256 | 85 |
| S2 | 239 | 207 | 137 |
| S3 | 113 | 205 | 67 |
| S4 | 314 | 814 | 251 |

## 5. Successful and failed comparisons

| site | attempted | success | too few transects | cloudy | read failed |
|---|---|---|---|---|---|
| S1 | 8 | 6 | 1 | 1 | 0 |
| S2 | 8 | 6 | 0 | 2 | 0 |
| S3 | 8 | 8 | 0 | 0 | 0 |
| S4 | 8 | 6 | 0 | 2 | 0 |

Failed comparisons are retained with explicit reasons in `final_pair_manifest.csv`.

## 6. S1 recovered pair

The 2020-10-27 pair is now readable via the HTTPS rewrite but returns `TOO_FEW_COMMON_TRANSECTS`. It remains excluded from successful comparisons. S1 therefore has 6 successful pairs, not 7.

## 7. S1 coarse fallback

Reason: fine baseline rejected: 82 deg from the coast reference vs 45 deg for the coarse line

Across 8 S1 scenes: 887 usable, 18 bridged, max bridge 30.0 m. Bridged rows are flagged by positive `gap_m`; the original masked gap remains traceable.

## 8–11. S2, S3, S4

| site | pilot scenes extracted/considered | observations | OK | bridged | pairs OK/attempted |
|---|---|---|---|---|---|
| S1 | 8/8 | 1072 | 887 | 18 | 6/8 |
| S2 | 4/8 | 600 | 539 | 0 | 6/8 |
| S3 | 8/8 | 1096 | 768 | 147 | 8/8 |
| S4 | 6/8 | 528 | 484 | 31 | 6/8 |

S2 accepted 4 of 8 pilot scenes; the rest were rejected by cloud or minimum-crossing gates. S3 and S4 retain their 2026-12-09 results because their AOI geometry is unchanged. Surf-gap bridging differs by site: S1 18, S2 0, S3 147, S4 31 transects (maximum 30 m). S3's high count reflects extensive Sentinel-2 surf/cloud masking and is a documented quality difference, not a silent fill.

## 12. Cross-sensor consistency

| site | median of pair medians m | pooled median m | 95% block CI | median RMSE m | method spread m |
|---|---|---|---|---|---|
| S1 | 5.12 | 5.15 | 4.39 – 6.11 | 44.34 | 15.44 |
| S2 | 5.95 | 6.88 | 5.43 – 8.93 | 35.37 | 25.85 |
| S3 | 7.47 | 8.97 | 7.68 – 9.81 | 48.3 | 23.51 |
| S4 | 9.21 | 8.23 | 6.96 – 10.09 | 61.13 | 13.23 |

These are consistency numbers, not accuracy numbers. Tide and wave forcing are unavailable, so water-level differences are inside every disagreement value.

## 13. Reliability screening

| site | evaluation evaluable | suitable | with limitations | insufficient | no valid crossing | median |diff| accepted | median |diff| rejected |
|---|---|---|---|---|---|---|---|
| S1 | 436 | 325 | 77 | 34 | 100 | 4.518 | 16.91 |
| S2 | 314 | 301 | 10 | 3 | 136 | 8.083 | 19.483 |
| S3 | 195 | 178 | 13 | 4 | 353 | 9.188 | 17.365 |
| S4 | 292 | 211 | 49 | 32 | 60 | 6.999 | 45.647 |

Thresholds are fitted on the earlier half of pairs and applied unchanged to the later half. The screen is descriptive, not a probabilistic accuracy guarantee.

## 14. Software verification

`pytest`: 76 passed in 4.18s. Output validation: 67 PASS / 0 FAIL / 1 WARN. Byte-compilation: exit 0.

## 15. Database and manifest reconciliation

Database integrity: ok; foreign-key violations: 0. Study areas: 7. Final manifest: 2464 resolved entries (`data/results/FINAL_SHORESHIFT_MANIFEST.csv` / `.json`).

The database holds study areas only; Path C scene/pair/transect artifacts are filesystem outputs indexed by the manifest. This is a documented scope limitation, not an orphaned-record failure.

## 16. Reproducibility

Stage commands, Python version, cache mode, date window, sources and file hashes are recorded. The repository is not under version control, so script content plus the manifest hash is the reproducibility anchor.

## 17. Scientific limitations

* No independent reference shoreline: absolute accuracy, bias and geographic transfer are unvalidated. S1–S4 reference tiers remain UNCONFIRMED.
* Tide (FES2022) and wave (ERA5) correction unavailable.
* Cross-sensor agreement is not ground truth.
* Four sites is a small, non-random sample.
* Coarse fallback baselines at S1/S3 are less precise than the fine baselines at S2/S4.
* Surf-gap bridging up to 30 m is interpolated, not observed.
* Reliability thresholds are site-fitted and descriptive.

## 18. Remaining blockers

* Absolute accuracy calibration / geographic transfer — **BLOCKED** by absence of verified independent reference data (20 candidates examined, 0 verified).
* Nothing else blocks the Path C consistency study.

## 19. Final completion decision

| dimension | verdict |
|---|---|
| Software implementation | FULLY_IMPLEMENTED_AND_VERIFIED |
| Data ingestion | VERIFIED |
| Four-site processing | COMPLETE |
| Cross-sensor experiment | EXECUTED |
| Fallback and quality control | VALIDATED_WITH_LIMITATIONS |
| Scientific reliability | CONSISTENCY_ONLY_NO_GROUND_TRUTH |
| Database and output integrity | PASS_WITH_LIMITATIONS |
| Reproducibility | PASS_WITH_LIMITATIONS |
| Documentation | COMPLETE |
| Research readiness | READY_WITH_DOCUMENTED_LIMITATIONS |

**Overall: IMPLEMENTED_WITH_LIMITATIONS.** The software and four-site processing are complete; the science is a defensible cross-sensor consistency and reliability study, not an absolute accuracy validation.

## 20. Completion gates

| gate | status | evidence |
|---|---|---|
| 1 detached rebuild completed | PASS | stage table above, all exit 0 |
| 2 S1 rebuild verified | PASS | pilot log, cross-sensor, validation |
| 3 S2 rebuild verified | PASS | pilot log, cross-sensor, validation |
| 4 S3 outputs verified | PASS_WITH_LIMITATIONS | 2026-12-09 results, 8/8 pairs |
| 5 S4 outputs verified | PASS_WITH_LIMITATIONS | 2026-12-09 results, S4 coverage WARN |
| 6 AOI and alignment validated | PASS_WITH_LIMITATIONS | angular check only, no ground truth |
| 7 every pair reconciled | PASS | final_pair_manifest.csv |
| 8 failed comparisons honest | PASS | TOO_FEW / SKIPPED retained |
| 9 S1 fallback and bridge validated | PASS_WITH_LIMITATIONS | 30 m ceiling, gap_m flag |
| 10 fallback consistency | PASS_WITH_LIMITATIONS | shared parameters, site reasons stored |
| 11 cross-sensor executed | PASS_WITH_LIMITATIONS | consistency only |
| 12 uncertainty / reliability audited | PASS_WITH_LIMITATIONS | descriptive screen |
| 13 database and file integrity | PASS_WITH_LIMITATIONS | DB holds study areas only |
| 14 software tests | PASS | 76 passed, 67 PASS validation |
| 15 manifest generated and reconciled | PASS | FINAL_SHORESHIFT_MANIFEST |
| 16 final report generated | PASS | this file |
| 17 reproducibility verified | PASS_WITH_LIMITATIONS | no VCS, logs and hashes present |
