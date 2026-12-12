# Path C site verification

Generated 2026-12-10T03:15:49Z by `pipeline/85_site_report.py`. Numbers are copied from the tables named in each section; none are typed by hand.

## Scope and standing limitations

* No independent shoreline reference (survey, DGPS, lidar) exists in this project. Reference tiers S1–S4 remain **UNCONFIRMED**.
* Absolute positional accuracy, bias and geographic transfer are therefore **not** validated anywhere in this document.
* Tide (FES2022) and wave (ERA5) forcing are unavailable, so positions are not tidally corrected. Inter-sensor differences include water-level differences between acquisition times.
* Natural Earth 1:10M coastline is used only as a coarse cross-check of the imagery-derived axis; it is not the corridor source.
* Four sites is a small sample. Site-to-site statements are exploratory.

## 1. Corridor and transect baseline

The corridor axis is the **measured** MNDWI waterline of one Sentinel-2 L2A scene per site, not a generalised coastline. A coarse pass (80 m) locates the coast and the line is trimmed to the site ROI. A fine pass (20 m) then re-extracts it inside a 3 km corridor; when the fine line covers less than half of the coarse stretch, or turns across the coast direction, it is rejected and the smoothed coarse line is used instead. The stage column records which pass produced each baseline.

| site | status | reference scene | date | scene cloud % | AOI cloud | stage | Otsu | waterline km | baseline vertices | baseline align deg | AOI width km | AOI height km | anchor | km to NE coast |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| S1 | OK | `S2B_44PMV_20241026_0_L2A` | 2024-10-26 | 0.01 | 0.000 | coarse | -0.0130 | 13.45 | 45 | 44.8 | 4.95 | 10.12 | natural_earth_coastline | 0.88 |
| S2 | OK | `S2B_44PLT_20240916_0_L2A` | 2024-09-16 | 0.01 | 0.002 | fine | -0.0586 | 15.00 | 116 | 9.5 | 2.62 | 13.97 | natural_earth_coastline | 4.01 |
| S3 | OK | `S2C_43PHK_20250711_0_L2A` | 2025-07-11 | 0.23 | 0.005 | coarse | -0.2105 | 13.71 | 51 | 1.6 | 10.57 | 6.32 | natural_earth_coastline | 0.20 |
| S4 | OK | `S2C_43PHL_20250711_0_L2A` | 2025-07-11 | 3.75 | 0.176 | fine | -0.0938 | 8.81 | 168 | 31.5 | 6.96 | 4.69 | natural_earth_coastline | 2.49 |

* **S1** used the coarse baseline: fine baseline rejected: 82 deg from the coast reference vs 45 deg for the coarse line.
* **S3** used the coarse baseline: fine baseline rejected: it followed 6.8 km of a 15.0 km coarse stretch (ends 1.8 km apart vs 8.3 km).

Every reference scene above is a real Sentinel-2 L2A item whose identifier, date and cloud value come from the STAC response. The waterline is a thresholded image measurement, not a surveyed line.

## 2. Scene inventory

| site | sensor | scenes | first | last | median cloud % | query |
| --- | --- | --- | --- | --- | --- | --- |
| S1 | Landsat | 129 | 2020-01-13 | 2025-12-20 | 11.1 | SUCCESS |
| S1 | Sentinel-2 | 256 | 2020-01-16 | 2025-12-20 | 11.0 | SUCCESS |
| S2 | Landsat | 239 | 2020-01-05 | 2025-12-20 | 13.2 | SUCCESS |
| S2 | Sentinel-2 | 207 | 2020-01-11 | 2025-12-30 | 14.1 | SUCCESS |
| S3 | Landsat | 113 | 2020-01-04 | 2025-12-27 | 13.3 | SUCCESS |
| S3 | Sentinel-2 | 205 | 2020-01-04 | 2025-12-28 | 14.9 | SUCCESS |
| S4 | Landsat | 314 | 2020-01-04 | 2025-12-27 | 13.4 | SUCCESS |
| S4 | Sentinel-2 | 814 | 2020-01-04 | 2025-12-30 | 15.2 | SUCCESS |

540 Landsat/Sentinel-2 pairs fall within the configured date-separation window. Pair membership is a date rule only; it does not imply equal water level, view geometry or atmospheric state.

## 3. Pilot extraction

| site | index | grid | scenes extracted | transects OK | scenes |
| --- | --- | --- | --- | --- | --- |
| S1 | MNDWI | 1010x499 @ 10.0 m | 8 | 887/1072 | 8 |
| S2 | MNDWI | 1394x269 @ 10.0 m | 4 | 539/600 | 8 |
| S3 | MNDWI | 638x1067 @ 10.0 m | 8 | 768/1096 | 8 |
| S4 | MNDWI | 473x701 @ 10.0 m | 6 | 484/528 | 8 |

Every scene that was considered is listed below, including the ones rejected by the plausibility gates, so the extraction cannot silently drop an inconvenient date.

| site | scene | sensor | date | status | Otsu | transects OK | across gap |
| --- | --- | --- | --- | --- | --- | --- | --- |
| S1 | `LC08_L2SP_142051_20200113_02_T1` | landsat-8 | 2020-01-13 | EXTRACTED | 0.1324 | 128/134 | 0 |
| S1 | `S2A_44PMV_20200525_0_L2A` | sentinel-2 | 2020-05-25 | EXTRACTED | 0.0512 | 112/134 | 9 |
| S1 | `S2A_44PMV_20210311_1_L2A` | sentinel-2 | 2021-03-11 | EXTRACTED | 0.0640 | 124/134 | 3 |
| S1 | `LC08_L2SP_142051_20211201_02_T1` | landsat-8 | 2021-12-01 | EXTRACTED | 0.2144 | 70/134 | 0 |
| S1 | `S2B_44PMV_20230105_0_L2A` | sentinel-2 | 2023-01-05 | EXTRACTED | 0.1150 | 110/134 | 3 |
| S1 | `LC09_L2SP_142051_20231231_02_T1` | landsat-9 | 2023-12-31 | EXTRACTED | 0.1868 | 130/134 | 0 |
| S1 | `S2B_44PMV_20250203_0_L2A` | sentinel-2 | 2025-02-03 | EXTRACTED | 0.1217 | 126/134 | 0 |
| S1 | `S2B_44PMV_20251220_0_L2A` | sentinel-2 | 2025-12-20 | EXTRACTED | 0.2529 | 87/134 | 3 |
| S2 | `LE07_L2SP_142052_20200105_02_T1` | landsat-7 | 2020-01-05 | EXTRACTED | 0.1979 | 132/150 | 0 |
| S2 | `LE07_L2SP_142052_20200731_02_T1` | landsat-7 | 2020-07-31 | EXTRACTED | 0.1205 | 130/150 | 0 |
| S2 | `LE07_L2SP_142053_20210312_02_T1` | landsat-7 | 2021-03-12 | SKIPPED_CLOUDY_AOI | — | - | - |
| S2 | `LC09_L2SP_142053_20220211_02_T1` | landsat-9 | 2022-02-11 | SKIPPED_CLOUDY_AOI | — | - | - |
| S2 | `LC09_L2SP_142053_20230318_02_T1` | landsat-9 | 2023-03-18 | SKIPPED_TOO_FEW_CROSSINGS | 0.0054 | 52/150 | - |
| S2 | `LC09_L2SP_142053_20240217_02_T1` | landsat-9 | 2024-02-17 | SKIPPED_TOO_FEW_CROSSINGS | 0.0691 | 42/150 | - |
| S2 | `LC08_L2SP_142052_20250315_02_T1` | landsat-8 | 2025-03-15 | EXTRACTED | 0.2030 | 137/150 | 0 |
| S2 | `S2B_44PLT_20251230_0_L2A` | sentinel-2 | 2025-12-30 | EXTRACTED | 0.1833 | 140/150 | 0 |
| S3 | `LC08_L2SP_143054_20200104_02_T1` | landsat-8 | 2020-01-04 | EXTRACTED | 0.1677 | 119/137 | 1 |
| S3 | `LC08_L2SP_143054_20200714_02_T1` | landsat-8 | 2020-07-14 | EXTRACTED | -0.0751 | 113/137 | 3 |
| S3 | `LE07_L2SP_143054_20210404_02_T1` | landsat-7 | 2021-04-04 | EXTRACTED | 0.0516 | 107/137 | 0 |
| S3 | `S2A_43PHK_20220108_0_L2A` | sentinel-2 | 2022-01-08 | EXTRACTED | 0.0238 | 78/137 | 19 |
| S3 | `S2B_43PHK_20230128_0_L2A` | sentinel-2 | 2023-01-28 | EXTRACTED | 0.0282 | 92/137 | 34 |
| S3 | `S2B_43PHK_20230826_1_L2A` | sentinel-2 | 2023-08-26 | EXTRACTED | -0.1111 | 101/137 | 28 |
| S3 | `S2B_43PHK_20241029_0_L2A` | sentinel-2 | 2024-10-29 | EXTRACTED | -0.0555 | 75/137 | 32 |
| S3 | `S2C_43PHK_20251228_0_L2A` | sentinel-2 | 2025-12-28 | EXTRACTED | 0.0080 | 83/137 | 30 |
| S4 | `LC08_L2SP_143054_20200104_02_T1` | landsat-8 | 2020-01-04 | EXTRACTED | 0.1021 | 85/88 | 0 |
| S4 | `S2B_43PHL_20200712_1_L2A` | sentinel-2 | 2020-07-12 | EXTRACTED | -0.0649 | 81/88 | 4 |
| S4 | `S2B_43PHL_20210306_0_L2A` | sentinel-2 | 2021-03-06 | EXTRACTED | 0.1910 | 81/88 | 9 |
| S4 | `S2B_44PKR_20211121_1_L2A` | sentinel-2 | 2021-11-21 | EXTRACTED | 0.1591 | 79/88 | 4 |
| S4 | `LC08_L2SP_143054_20221008_02_T1` | landsat-8 | 2022-10-08 | SKIPPED_CLOUDY_AOI | — | - | - |
| S4 | `S2A_44PKR_20230910_0_L2A` | sentinel-2 | 2023-09-10 | EXTRACTED | -0.0627 | 73/88 | 0 |
| S4 | `S2B_44PKR_20250216_0_L2A` | sentinel-2 | 2025-02-16 | SKIPPED_IMPLAUSIBLE_THRESHOLD | -0.6677 | - | - |
| S4 | `S2B_43PHL_20251230_0_L2A` | sentinel-2 | 2025-12-30 | EXTRACTED | 0.1142 | 85/88 | 14 |

Positions are metres along each transect from the baseline, sampled at the sub-pixel crossing of the Otsu water mask. Cloud, shadow and implausible-reflectance pixels are excluded before thresholding; a transect that cannot produce one clean crossing is flagged, not filled. The one exception is a masked surf band no wider than 30 m at the waterline: there the crossing is interpolated between the last valid land and first valid water sample and counted under 'across gap'. S2 surf is frequently labelled cloud by the scene classification, so those counts are expected to be higher for Sentinel-2 than Landsat.

## 4. Cross-sensor consistency

Disagreement between sensors is a **consistency** measurement. It contains real change between acquisition times, water-level differences, resolution differences and registration error. It is not an accuracy estimate.

Pairs are also summarised by median because the RMSE is dominated by a few transects that cross a saltpan, reef or lagoon edge, where the two masks legitimately disagree about which water body is the shore. Those transects are kept in the distribution and screened in section 5, not silently deleted.

| site | pairs OK / attempted | median \|diff\| m | median RMSE m | median p95 \|diff\| m | median date gap d |
| --- | --- | --- | --- | --- | --- |
| S1 | 6 / 8 | 5.12 | 44.34 | 29.69 | 0.01 |
| S2 | 6 / 8 | 5.95 | 35.37 | 42.75 | 0.01 |
| S3 | 8 / 8 | 7.47 | 48.30 | 34.46 | 0.01 |
| S4 | 6 / 8 | 9.21 | 61.13 | 57.66 | 0.01 |

## 5. Reliability screening

Screening uses only indicators that exist before the disagreement is inspected (quality flags, spectral gradient at the waterline, unmasked fraction, date separation). The gradient threshold is calibrated on the earlier half of the pairs and applied unchanged to the later half. Transects where a sensor produced no valid crossing are counted as excluded, not as screened-out evidence.

| site | evaluable / rows | suitable | with limitations | insufficient evidence | no valid crossing | accepted share | median \|diff\| accepted m | median \|diff\| rejected m |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| S1 | 436 / 536 | 325 | 77 | 34 | 100 | 92.2% | 4.52 | 16.91 |
| S2 | 314 / 450 | 301 | 10 | 3 | 136 | 99.0% | 8.08 | 19.48 |
| S3 | 195 / 548 | 178 | 13 | 4 | 353 | 98.0% | 9.19 | 17.36 |
| S4 | 292 / 352 | 211 | 49 | 32 | 60 | 89.0% | 7.00 | 45.65 |

## 6. Index sensitivity

The same scenes are extracted with several water indices on the same transects. A method choice that moves the shoreline by more than the screened disagreement means the index itself is a source of spread, not a detail.

| site | comparison | scenes | median \|diff\| m | median signed m |
| --- | --- | --- | --- | --- |
| S1 | MNDWI vs AWEI | 3 | 10.96 | -1.90 |
| S1 | NDWI vs AWEI | 3 | 10.63 | -3.42 |
| S1 | NDWI vs MNDWI | 3 | 7.53 | -0.17 |
| S2 | MNDWI vs AWEI | 3 | 8.38 | +5.54 |
| S2 | NDWI vs AWEI | 3 | 7.40 | +2.87 |
| S2 | NDWI vs MNDWI | 3 | 5.92 | -1.06 |
| S3 | MNDWI vs AWEI | 3 | 9.44 | +1.07 |
| S3 | NDWI vs AWEI | 3 | 3.92 | -3.28 |
| S3 | NDWI vs MNDWI | 3 | 11.93 | -4.09 |
| S4 | MNDWI vs AWEI | 3 | 9.87 | -9.82 |
| S4 | NDWI vs AWEI | 3 | 6.26 | -5.88 |
| S4 | NDWI vs MNDWI | 3 | 5.11 | -3.78 |

## 7. Change rates

Per-transect linear rates use the screened disagreement floor; a rate smaller than the floor is reported as **NO_DETECTABLE_CHANGE**, which is not evidence of physical stability.

| site | transects | decision | count |
| --- | --- | --- | --- |
| S1 | 133 | DETECTABLE_ACCRETION | 1 |
| S1 | 133 | DETECTABLE_EROSION | 8 |
| S1 | 133 | INCONCLUSIVE | 6 |
| S1 | 133 | NO_DETECTABLE_CHANGE | 118 |
| S1 | 133 | disagreement floor (m) | 5.12 |
| S2 | 148 | DETECTABLE_EROSION | 2 |
| S2 | 148 | INCONCLUSIVE | 43 |
| S2 | 148 | NO_DETECTABLE_CHANGE | 103 |
| S2 | 148 | disagreement floor (m) | 5.95 |
| S3 | 135 | DETECTABLE_ACCRETION | 13 |
| S3 | 135 | DETECTABLE_EROSION | 3 |
| S3 | 135 | INCONCLUSIVE | 20 |
| S3 | 135 | NO_DETECTABLE_CHANGE | 99 |
| S3 | 135 | disagreement floor (m) | 7.47 |
| S4 | 88 | INCONCLUSIVE | 3 |
| S4 | 88 | NO_DETECTABLE_CHANGE | 85 |
| S4 | 88 | disagreement floor (m) | 9.21 |

## 8. Reproducing these numbers

```powershell
py pipeline\verify_environment.py
py pipeline\15_aoi_from_imagery.py --start 2024-01-01 --end 2025-12-31
py pipeline\20_scene_manifest.py --start 2020-01-01 --end 2025-12-31
py pipeline\30_pilot_extract.py --site S3 --max-scenes 8
py pipeline\40_cross_sensor.py --site S3 --max-pairs 8
py pipeline\45_method_sensitivity.py --site S3
py pipeline\50_change_analysis.py --site S3
py pipeline\70_reliability_screening.py --site S3
py pipeline\60_figures.py --sites S3
py pipeline\80_validate_outputs.py
py pipeline\85_site_report.py
py pipeline\95_output_manifest.py
```
