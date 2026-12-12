# Final uncertainty and reliability audit

Generated 2026-12-10T03:15:52Z. Source: `pipeline/30_pilot_extract.py`, `pipeline/70_reliability_screening.py`, `data/results/reliability_summary_S*.json`.

## Indicators

| indicator | units | source | status |
|---|---|---|---|
| Otsu threshold | index value | per-scene histogram | measured |
| waterline spectral gradient | index per pixel | image | measured |
| valid pixel fraction | 0–1 | mask | measured |
| cloud fraction over AOI | 0–1 | SCL / QA | measured |
| date separation | days | scene metadata | measured |
| bridge length `gap_m` | m | mask geometry | measured/interpolated |
| cross-sensor disagreement | m | paired transects | computed |
| reliability category | class | rule on the above | rule-based |
| tide / wave correction | — | FES2022 / ERA5 | unavailable |

## Screening design

Thresholds are fitted on the **earlier half of the pairs** and applied unchanged to the **later half**. Indicators are all pre-outcome (quality flags, gradient, valid fraction, date separation); the disagreement itself is not used to assign the category.

| site | gradient threshold | min valid frac | max date sep d | calibration evaluable/rows | evaluation evaluable/rows | eval median |diff| accepted m | eval median |diff| rejected m |
|---|---|---|---|---|---|---|---|
| S1 | 0.01 | 0.5 | 3.0 | 40/402 | 436/536 | 4.518 | 16.91 |
| S2 | 0.010312 | 0.5 | 3.0 | 174/450 | 314/450 | 8.083 | 19.483 |
| S3 | 0.008421 | 0.5 | 3.0 | 344/548 | 195/548 | 9.188 | 17.365 |
| S4 | 0.009957 | 0.5 | 3.0 | 156/176 | 292/352 | 6.999 | 45.647 |

The screen is a **reliability screen based on observable data-quality and consistency indicators**. It does not predict absolute shoreline accuracy, and no conformal-prediction calibration exists in this codebase (a repository search for `conformal` returns nothing).

Limitations: thresholds are site-fitted, four sites is a small sample, and the categories are descriptive rather than probabilistic. Bridged transects enter as ordinary positions with a `gap_m` flag; they are not separately down-weighted.
