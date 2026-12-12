# Final cross-sensor scientific validation

Generated 2026-12-10T03:15:52Z. Source: `data/results/cross_sensor_metrics_S*.csv` and `data/results/cross_sensor_transects_S*.csv`.

## What was compared

For each candidate pair, the Landsat and Sentinel-2 waterlines are sampled on the **same transects** in the same projected grid, within a small acquisition-date separation. Disagreement is `landsat_m - sentinel2_m` along the transect. This is a consistency measurement between two sensors, not an accuracy measurement.

## Per-site results

| site | successful pairs | common transects | median of pair medians m | pooled median |diff| m | block-bootstrap 95% CI low | CI high | median RMSE m | median p95 |diff| m |
|---|---|---|---|---|---|---|---|---|
| S1 | 6/8 | 476 | 5.12 | 5.15 | 4.39 | 6.11 | 44.34 | 14.88 |
| S2 | 6/8 | 488 | 5.95 | 6.88 | 5.43 | 8.93 | 35.37 | 16.3 |
| S3 | 8/8 | 539 | 7.47 | 8.97 | 7.68 | 9.81 | 48.3 | 26.08 |
| S4 | 6/8 | 448 | 9.21 | 8.23 | 6.96 | 10.09 | 61.13 | 27.54 |

The confidence interval is a **block bootstrap** over contiguous groups of 10 transects (2000 resamples, seed 20261210). Treating adjacent 100 m-spaced transects as independent would understate uncertainty because shoreline error is spatially correlated.

## Interpretation

**What this supports:** median absolute disagreement between Landsat and Sentinel-2 of roughly 5–11 m at these sites, with method (index) sensitivity of roughly 4–12 m. The reliability screen separates lower- from higher-disagreement transects using only pre-outcome indicators.

**What this cannot support:** absolute positional accuracy, bias correction, tide-normalised positions, or geographic transferability. There is no independent reference shoreline; tide (FES2022) and wave (ERA5) forcing are unavailable, so part of every disagreement is a real water-level difference between acquisitions. Cross-sensor agreement must never be described as ground truth.

Machine-readable: `final_pair_manifest.csv`, `final_four_site_summary.csv`.
