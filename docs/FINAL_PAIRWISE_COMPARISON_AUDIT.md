# Final pairwise comparison audit

Generated 2026-12-10T03:15:52Z. Source: `data/results/cross_sensor_metrics_S*.csv` (one row per candidate pair, including failures).

## Pair status by site

| site | candidate pairs | comparison success | too few common transects | skipped cloudy | read failed | other |
|---|---|---|---|---|---|---|
| S1 | 8 | 6 | 1 | 1 | 0 | 0 |
| S2 | 8 | 6 | 0 | 2 | 0 | 0 |
| S3 | 8 | 8 | 0 | 0 | 0 | 0 |
| S4 | 8 | 6 | 0 | 2 | 0 | 0 |

A pair is counted as a *candidate* by the date-separation rule only. `READ_SUCCESS` and `COMPARISON_SUCCESS` are separate columns in `data/results/final_pair_manifest.csv`.

## Every non-successful pair

| pair | scene A | date A | scene B | date B | read | comparison | reason |
|---|---|---|---|---|---|---|---|
| S1-P05 | LC08_L2SP_142051_20201027_02_T1 | 2020-10-27 | S2B_44PMV_20201027_0_L2A | 2020-10-27 | READ_SUCCESS | TOO_FEW_COMMON_TRANSECTS | TOO_FEW_COMMON_TRANSECTS |
| S1-P07 | LC09_L2SP_142051_20231231_02_T1 | 2023-12-31 | S2B_44PMV_20231231_0_L2A | 2023-12-31 | NOT_ATTEMPTED | SKIPPED_CLOUDY_AOI | SKIPPED_CLOUDY_AOI |
| S2-P02 | LC09_L2SP_142053_20251220_02_T1 | 2025-12-20 | S2B_44PLT_20251220_0_L2A | 2025-12-20 | NOT_ATTEMPTED | SKIPPED_CLOUDY_AOI | SKIPPED_CLOUDY_AOI |
| S2-P07 | LC09_L2SP_142052_20251220_02_T1 | 2025-12-20 | S2B_44PLT_20251220_0_L2A | 2025-12-20 | NOT_ATTEMPTED | SKIPPED_CLOUDY_AOI | SKIPPED_CLOUDY_AOI |
| S4-P01 | LC09_L2SP_143054_20230120_02_T1 | 2023-01-20 | S2A_44PKR_20230120_0_L2A | 2023-01-20 | NOT_ATTEMPTED | SKIPPED_CLOUDY_AOI | SKIPPED_CLOUDY_AOI |
| S4-P04 | LC09_L2SP_143053_20230120_02_T1 | 2023-01-20 | S2A_44PKR_20230120_0_L2A | 2023-01-20 | NOT_ATTEMPTED | SKIPPED_CLOUDY_AOI | SKIPPED_CLOUDY_AOI |

## S1 recovered `s3://` pair

The 2020-10-27 pair (`S2B_44PMV_20201027_0_L2A`) is readable after the `core.sign_href` rewrite to the public HTTPS Sentinel-2 bucket. It still reports `TOO_FEW_COMMON_TRANSECTS`, so it is excluded from S1's successful comparisons and S1 remains at 6 successful pairs. Data-access success did not become comparison success.

## Successful-pair metrics

| pair | date | common transects | median |diff| m | RMSE m | p95 |diff| m |
|---|---|---|---|---|---|
| S1-P01 | 2021-12-01 | 29 | 11.73 | 23.55 | 17.98 |
| S1-P02 | 2023-01-05 | 108 | 5.49 | 70.03 | 55.66 |
| S1-P03 | 2023-02-14 | 124 | 3.8 | 29.66 | 12.99 |
| S1-P04 | 2025-12-20 | 85 | 7.84 | 37.03 | 16.78 |
| S1-P06 | 2022-01-10 | 11 | 4.76 | 94.5 | 8.2 |
| S1-P08 | 2024-02-09 | 119 | 3.72 | 51.66 | 9.31 |
| S2-P01 | 2023-02-14 | 86 | 12.29 | 12.76 | -6.08 |
| S2-P03 | 2020-10-27 | 51 | 2.4 | 62.62 | 34.36 |
| S2-P04 | 2023-02-14 | 140 | 9.03 | 16.58 | 7.93 |
| S2-P05 | 2024-03-20 | 88 | 2.88 | 4.96 | 4.38 |
| S2-P06 | 2020-03-01 | 44 | 14.7 | 69.18 | 94.86 |
| S2-P08 | 2020-10-27 | 79 | 2.68 | 54.17 | 24.67 |
| S3-P01 | 2021-12-24 | 95 | 6.06 | 44.22 | 47.19 |
| S3-P02 | 2020-01-04 | 84 | 6.01 | 52.38 | 16.16 |
| S3-P03 | 2024-01-23 | 43 | 6.8 | 9.58 | 17.91 |
| S3-P04 | 2021-02-07 | 96 | 8.14 | 32.04 | 17.73 |
| S3-P05 | 2023-12-14 | 34 | 6.81 | 9.4 | 9.17 |
| S3-P06 | 2024-12-08 | 56 | 11.12 | 56.98 | 34.25 |
| S3-P07 | 2025-01-17 | 62 | 10.39 | 62.93 | 34.66 |
| S3-P08 | 2022-03-14 | 69 | 13.56 | 56.26 | 109.83 |
| S4-P02 | 2022-09-22 | 81 | 10.29 | 41.0 | 30.55 |
| S4-P03 | 2024-01-15 | 75 | 3.55 | 71.07 | 11.84 |
| S4-P05 | 2023-04-10 | 82 | 13.01 | 36.95 | 24.53 |
| S4-P06 | 2024-01-15 | 75 | 3.93 | 70.25 | 14.73 |
| S4-P07 | 2025-09-06 | 60 | 10.19 | 81.73 | 30.9 |
| S4-P08 | 2020-07-14 | 75 | 8.22 | 52.01 | 51.98 |

RMSE is reported but is not the headline statistic: a small number of transects cross a saltpan, reef or lagoon edge where the two water masks legitimately disagree about which water body is the shore. Those transects are retained and screened, never deleted.

Machine-readable: `data/results/final_pair_manifest.csv`.
