# Brazil macro model hub — monthly report

Origin: **2026-10-30** · data vintage: pseudo-real-time (release dates, no revision history)

## Latest forecasts

### IPCA 12-month accumulated (%)

| model_id        |    3 |    6 |    12 |
|:----------------|-----:|-----:|------:|
| ar              | 6.11 | 5.36 |  6.39 |
| bvar            | 4.91 | 3.89 |  5.1  |
| fiscal_ftpl     | 4.62 | 3.3  |  3.81 |
| focus_consensus | 5.28 | 4.15 |  4.8  |
| monetarist      | 4.81 | 3.78 |  4.97 |
| new_keynesian   | 5.67 | 4.7  |  5.49 |
| pk_sfc          | 5.52 | 4.61 |  5.66 |
| random_walk     | 7.05 | 7.27 | 10.3  |
| seasonal_naive  | 4.58 | 4.58 |  4.58 |

### GDP q/q (%)

| model_id        |     0 |     1 |     2 |     3 |     4 |
|:----------------|------:|------:|------:|------:|------:|
| ar              |  0.58 |  0.58 |  0.58 |  0.58 |  0.58 |
| bvar            |  0.68 |  0.67 |  0.62 |  0.58 |  0.58 |
| fiscal_ftpl     |  0.29 |  0.28 |  0.29 |  0.3  |  0.3  |
| focus_consensus |  0.44 |  0.3  |  0.3  |  0.3  |  0.3  |
| ibc_bridge      |  0.53 |  0.56 |  0.56 |  0.56 |  0.56 |
| monetarist      |  0.68 |  0.7  |  0.58 |  0.55 |  0.55 |
| new_keynesian   |  1.07 |  1.2  |  0.92 |  0.83 |  0.79 |
| pk_sfc          | -2.01 | -1.36 | -0.88 | -0.6  | -0.44 |
| random_walk     |  0.5  |  0.5  |  0.5  |  0.5  |  0.5  |
| seasonal_naive  |  0.2  |  1.1  |  0.5  |  0.5  |  0.5  |

### Selic target (%)

| model_id        |     3 |     6 |    12 |
|:----------------|------:|------:|------:|
| ar              | 13.48 | 13.27 | 12.92 |
| bvar            | 12.26 | 11.93 | 11.54 |
| fiscal_ftpl     | 13.53 | 13.46 | 13.38 |
| focus_consensus | 13.42 | 13.17 | 12.67 |
| monetarist      | 12.53 | 12.26 | 11.91 |
| new_keynesian   | 13.42 | 13.21 | 12.89 |
| pk_sfc          | 13.75 | 13.75 | 13.75 |
| random_walk     | 13.75 | 13.75 | 13.75 |
| seasonal_naive  | 13.75 | 13.75 | 13.75 |

## Validation scoreboard (primary cells)

| model_id        | target   |   horizon |   n |   rmse |   theil_u |    dm_p |   mz_slope_p |   rank |
|:----------------|:---------|----------:|----:|-------:|----------:|--------:|-------------:|-------:|
| focus_consensus | gdp_qq   |         1 | 117 |  0.849 |     0.755 |   0.002 |        0.473 |      1 |
| monetarist      | gdp_qq   |         1 | 117 |  1.069 |     0.95  |   0.607 |        0.731 |      2 |
| ar              | gdp_qq   |         1 | 117 |  1.075 |     0.956 |   0.739 |        0.987 |      3 |
| bvar            | gdp_qq   |         1 | 117 |  1.083 |     0.962 |   0.759 |        0.957 |      4 |
| ibc_bridge      | gdp_qq   |         1 | 117 |  1.097 |     0.975 |   0.849 |        0.933 |      5 |
| random_walk     | gdp_qq   |         1 | 117 |  1.125 |     1     | nan     |        0     |      6 |
| seasonal_naive  | gdp_qq   |         1 | 117 |  1.252 |     1.113 |   0.164 |        0.001 |      7 |
| fiscal_ftpl     | gdp_qq   |         1 | 117 |  1.286 |     1.143 |   0.215 |        0.002 |      8 |
| new_keynesian   | gdp_qq   |         1 | 117 |  1.296 |     1.152 |   0.414 |        0.003 |      9 |
| pk_sfc          | gdp_qq   |         1 |  94 |  1.627 |     1.46  |   0.051 |        0.001 |     10 |
| focus_consensus | gdp_qq   |         4 | 108 |  1.03  |     0.767 |   0.028 |        0.509 |      1 |
| pk_sfc          | gdp_qq   |         4 |  85 |  1.034 |     0.779 |   0.234 |        0.939 |      2 |
| ar              | gdp_qq   |         4 | 108 |  1.165 |     0.868 |   0.403 |        0.374 |      3 |
| bvar            | gdp_qq   |         4 | 108 |  1.182 |     0.88  |   0.459 |        0.259 |      4 |
| ibc_bridge      | gdp_qq   |         4 | 108 |  1.187 |     0.884 |   0.478 |        0.415 |      5 |
| monetarist      | gdp_qq   |         4 | 108 |  1.204 |     0.897 |   0.531 |        0.417 |      6 |
| new_keynesian   | gdp_qq   |         4 | 108 |  1.232 |     0.918 |   0.613 |        0.037 |      7 |
| random_walk     | gdp_qq   |         4 | 108 |  1.343 |     1     | nan     |        0.003 |      8 |
| seasonal_naive  | gdp_qq   |         4 | 108 |  1.343 |     1     | nan     |        0.003 |      8 |
| fiscal_ftpl     | gdp_qq   |         4 | 108 |  1.675 |     1.247 |   0.169 |        0.001 |     10 |
| focus_consensus | ipca_12m |         6 | 114 |  1.105 |     0.463 |   0     |        0.071 |      1 |
| new_keynesian   | ipca_12m |         6 | 114 |  1.23  |     0.515 |   0     |        0.862 |      2 |
| bvar            | ipca_12m |         6 | 114 |  1.5   |     0.628 |   0     |        0.728 |      3 |
| ar              | ipca_12m |         6 | 114 |  1.503 |     0.63  |   0     |        0.47  |      4 |
| monetarist      | ipca_12m |         6 | 114 |  1.516 |     0.635 |   0     |        0.974 |      5 |
| seasonal_naive  | ipca_12m |         6 | 114 |  1.608 |     0.674 |   0.062 |        0.109 |      6 |
| pk_sfc          | ipca_12m |         6 |  91 |  1.638 |     0.688 |   0.004 |        0.156 |      7 |
| fiscal_ftpl     | ipca_12m |         6 | 114 |  1.705 |     0.714 |   0.002 |        0.052 |      8 |
| random_walk     | ipca_12m |         6 | 114 |  2.386 |     1     | nan     |        0     |      9 |
| new_keynesian   | ipca_12m |        12 | 108 |  1.798 |     0.462 |   0     |        0.505 |      1 |
| focus_consensus | ipca_12m |        12 | 108 |  1.813 |     0.466 |   0     |        0.137 |      2 |
| ar              | ipca_12m |        12 | 108 |  2.136 |     0.549 |   0     |        0.807 |      3 |
| bvar            | ipca_12m |        12 | 108 |  2.218 |     0.57  |   0     |        0.074 |      4 |
| monetarist      | ipca_12m |        12 | 108 |  2.227 |     0.572 |   0     |        0.037 |      5 |
| pk_sfc          | ipca_12m |        12 |  85 |  2.526 |     0.641 |   0.002 |        0.034 |      6 |
| seasonal_naive  | ipca_12m |        12 | 108 |  2.536 |     0.652 |   0.014 |        0.054 |      7 |
| fiscal_ftpl     | ipca_12m |        12 | 108 |  2.651 |     0.681 |   0.004 |        0.116 |      8 |
| random_walk     | ipca_12m |        12 | 108 |  3.891 |     1     | nan     |        0     |      9 |
| focus_consensus | selic    |        12 | 108 |  2.021 |     0.704 |   0.118 |        0.873 |      1 |
| new_keynesian   | selic    |        12 | 108 |  2.661 |     0.927 |   0.713 |        0.621 |      2 |
| random_walk     | selic    |        12 | 108 |  2.87  |     1     | nan     |        0.165 |      3 |
| seasonal_naive  | selic    |        12 | 108 |  2.87  |     1     | nan     |        0.165 |      3 |
| pk_sfc          | selic    |        12 |  85 |  2.871 |     1     | nan     |        0.229 |      5 |
| monetarist      | selic    |        12 | 108 |  3.136 |     1.092 |   0.543 |        0.821 |      6 |
| ar              | selic    |        12 | 108 |  3.142 |     1.095 |   0.607 |        0.813 |      7 |
| bvar            | selic    |        12 | 108 |  3.378 |     1.177 |   0.395 |        0.948 |      8 |
| fiscal_ftpl     | selic    |        12 | 108 |  3.472 |     1.21  |   0.217 |        0.033 |      9 |

## School model status

- **new_keynesian**: `REJECTED` after 1 rounds (variant R1, run `7fe5d2e5fe50c443`).
  - Reason: high-severity defects remain; no admissible revision targets the blocking defect.
  - Shown for reference only; this is not a validated school forecast.
- **monetarist**: `REJECTED` after 1 rounds (variant R1, run `af3322074ffe1aae`).
  - Reason: high-severity defects remain.
  - Shown for reference only; this is not a validated school forecast.
- **fiscal_ftpl**: `REJECTED` after 1 rounds (variant R1, run `dbdfdeea24133136`).
  - Reason: high-severity defects remain.
  - Shown for reference only; this is not a validated school forecast.
- **pk_sfc**: `REJECTED` after 1 rounds (variant R1, run `b31648f785642881`).
  - Reason: high-severity defects remain.
  - Shown for reference only; this is not a validated school forecast.

All 4 school models are rejected on the validation window. See `reports/final_report.md` for the cross-school ensemble, disagreement and lockbox.

## Data and method notes

- Vintage: observations are filtered by `release_date <= origin`; revision history is not available for most series, so this is pseudo-real-time.
- Evaluation: final-vintage outcomes, joined only in the evaluator.
- Lockbox 2020-01..2026-10 is sealed for model selection; see the one-time lockbox report.
- The 12-month IPCA forecast is derived by compounding the monthly path.
- New Keynesian R1 is the terminal variant; the Phase 2 schools are Monetarist, Fiscal/FTPL and PK-SFC.
