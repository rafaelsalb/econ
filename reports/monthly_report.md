# Brazil macro model hub — monthly report

Origin: **2026-11-30** · data vintage: pseudo-real-time (release dates, no revision history)

## Latest forecasts

### IPCA 12-month accumulated (%)

| model_id           |    3 |    6 |   12 |
|:-------------------|-----:|-----:|-----:|
| ar                 | 4.6  | 3.87 | 5.72 |
| bvar               | 5.06 | 4.24 | 5.56 |
| fiscal_ftpl        | 5.4  | 5.33 | 6.06 |
| focus_consensus    | 4.98 | 4.08 | 5.29 |
| monetarist         | 5.19 | 4.89 | 5.29 |
| monetarist_divisia | 5.1  | 4.74 | 5.1  |
| monetarist_hbvar   | 5.19 | 4.89 | 5.29 |
| new_keynesian      | 5.44 | 4.95 | 5.48 |
| new_keynesian_ss   | 5.21 | 4.58 | 4.91 |
| pk_sfc             | 5.04 | 4.7  | 5.1  |
| random_walk        | 3.61 | 1.86 | 1.69 |
| seasonal_naive     | 4.63 | 4.63 | 4.63 |

### GDP q/q (%)

| model_id           |    0 |    1 |    2 |    3 |    4 |
|:-------------------|-----:|-----:|-----:|-----:|-----:|
| ar                 | 0.58 | 0.58 | 0.58 | 0.58 | 0.58 |
| bvar               | 0.68 | 0.67 | 0.62 | 0.58 | 0.58 |
| fiscal_ftpl        | 0.19 | 0.49 | 0.51 | 0.51 | 0.51 |
| focus_consensus    | 0.42 | 0.22 | 0.22 | 0.22 | 0.22 |
| ibc_bridge         | 0.23 | 0.54 | 0.55 | 0.55 | 0.55 |
| monetarist         | 0.16 | 0.46 | 0.49 | 0.52 | 0.54 |
| monetarist_divisia | 0.1  | 0.35 | 0.38 | 0.41 | 0.43 |
| monetarist_hbvar   | 0.16 | 0.46 | 0.49 | 0.52 | 0.54 |
| new_keynesian      | 0.22 | 0.54 | 0.55 | 0.55 | 0.55 |
| new_keynesian_ss   | 0.22 | 0.54 | 0.55 | 0.55 | 0.55 |
| pk_sfc             | 0.28 | 0.53 | 0.24 | 0.2  | 0.21 |
| random_walk        | 0.5  | 0.5  | 0.5  | 0.5  | 0.5  |
| seasonal_naive     | 0.2  | 1.1  | 0.5  | 0.5  | 0.5  |

### Selic target (%)

| model_id           |     3 |     6 |    12 |
|:-------------------|------:|------:|------:|
| ar                 | 13.66 | 13.52 | 13.18 |
| bvar               | 13.14 | 12.75 | 12.13 |
| fiscal_ftpl        | 14.39 | 14.84 | 15.25 |
| focus_consensus    | 13.62 | 13.44 | 13.06 |
| monetarist         | 13.58 | 13.47 | 13.19 |
| monetarist_divisia | 13.5  | 13.33 | 13.01 |
| monetarist_hbvar   | 13.58 | 13.47 | 13.19 |
| new_keynesian      | 13.67 | 13.45 | 13    |
| new_keynesian_ss   | 13.73 | 13.75 | 13.72 |
| pk_sfc             | 13.75 | 13.75 | 13.75 |
| random_walk        | 13.75 | 13.75 | 13.75 |
| seasonal_naive     | 13.75 | 13.75 | 13.75 |

## Validation scoreboard (primary cells)

| model_id                      | target   |   horizon |   n |   rmse |   theil_u |    dm_p |   mz_slope_p |   rank |
|:------------------------------|:---------|----------:|----:|-------:|----------:|--------:|-------------:|-------:|
| focus_consensus               | gdp_qq   |         1 | 117 |  0.849 |     0.755 |   0.002 |        0.473 |      1 |
| ar                            | gdp_qq   |         1 | 117 |  1.075 |     0.956 |   0.739 |        0.987 |      2 |
| bvar                          | gdp_qq   |         1 | 117 |  1.083 |     0.962 |   0.759 |        0.957 |      3 |
| monetarist_hbvar_restricted   | gdp_qq   |         1 | 117 |  1.087 |     0.966 |   0.773 |        0.889 |      4 |
| monetarist_divisia_restricted | gdp_qq   |         1 | 117 |  1.091 |     0.969 |   0.797 |        0.906 |      5 |
| monetarist_restricted         | gdp_qq   |         1 | 117 |  1.091 |     0.969 |   0.797 |        0.906 |      5 |
| ibc_bridge                    | gdp_qq   |         1 | 117 |  1.097 |     0.975 |   0.849 |        0.933 |      7 |
| new_keynesian                 | gdp_qq   |         1 | 117 |  1.098 |     0.976 |   0.857 |        0.921 |      8 |
| new_keynesian_restricted      | gdp_qq   |         1 | 117 |  1.098 |     0.976 |   0.857 |        0.921 |      8 |
| new_keynesian_ss              | gdp_qq   |         1 | 117 |  1.098 |     0.976 |   0.857 |        0.921 |      8 |
| new_keynesian_ss_restricted   | gdp_qq   |         1 | 117 |  1.098 |     0.976 |   0.857 |        0.921 |      8 |
| fiscal_ftpl                   | gdp_qq   |         1 | 117 |  1.103 |     0.98  |   0.869 |        0.621 |     12 |
| fiscal_ftpl_restricted        | gdp_qq   |         1 | 117 |  1.103 |     0.98  |   0.869 |        0.621 |     12 |
| random_walk                   | gdp_qq   |         1 | 117 |  1.125 |     1     | nan     |        0     |     14 |
| pk_sfc                        | gdp_qq   |         1 | 117 |  1.169 |     1.039 |   0.816 |        0.038 |     15 |
| monetarist_divisia            | gdp_qq   |         1 | 117 |  1.224 |     1.088 |   0.457 |        0.073 |     16 |
| pk_sfc_restricted             | gdp_qq   |         1 | 117 |  1.225 |     1.088 |   0.631 |        0.054 |     17 |
| monetarist_hbvar              | gdp_qq   |         1 | 117 |  1.243 |     1.105 |   0.304 |        0.013 |     18 |
| monetarist                    | gdp_qq   |         1 | 117 |  1.244 |     1.106 |   0.297 |        0.012 |     19 |
| seasonal_naive                | gdp_qq   |         1 | 117 |  1.252 |     1.113 |   0.164 |        0.001 |     20 |
| focus_consensus               | gdp_qq   |         4 | 108 |  1.03  |     0.767 |   0.028 |        0.509 |      1 |
| pk_sfc                        | gdp_qq   |         4 | 108 |  1.154 |     0.859 |   0.36  |        0.215 |      2 |
| ar                            | gdp_qq   |         4 | 108 |  1.165 |     0.868 |   0.403 |        0.374 |      3 |
| bvar                          | gdp_qq   |         4 | 108 |  1.182 |     0.88  |   0.459 |        0.259 |      4 |
| new_keynesian                 | gdp_qq   |         4 | 108 |  1.185 |     0.882 |   0.471 |        0.423 |      5 |
| new_keynesian_restricted      | gdp_qq   |         4 | 108 |  1.185 |     0.882 |   0.471 |        0.423 |      5 |
| new_keynesian_ss              | gdp_qq   |         4 | 108 |  1.185 |     0.882 |   0.471 |        0.423 |      5 |
| new_keynesian_ss_restricted   | gdp_qq   |         4 | 108 |  1.185 |     0.882 |   0.471 |        0.423 |      5 |
| ibc_bridge                    | gdp_qq   |         4 | 108 |  1.187 |     0.884 |   0.478 |        0.415 |      9 |
| fiscal_ftpl                   | gdp_qq   |         4 | 108 |  1.214 |     0.904 |   0.552 |        0.145 |     10 |
| fiscal_ftpl_restricted        | gdp_qq   |         4 | 108 |  1.214 |     0.904 |   0.552 |        0.145 |     10 |
| pk_sfc_restricted             | gdp_qq   |         4 | 108 |  1.217 |     0.906 |   0.58  |        0.254 |     12 |
| monetarist_hbvar_restricted   | gdp_qq   |         4 | 108 |  1.239 |     0.922 |   0.647 |        0.251 |     13 |
| monetarist_divisia_restricted | gdp_qq   |         4 | 108 |  1.243 |     0.926 |   0.662 |        0.237 |     14 |
| monetarist_restricted         | gdp_qq   |         4 | 108 |  1.243 |     0.926 |   0.662 |        0.237 |     14 |
| monetarist_hbvar              | gdp_qq   |         4 | 108 |  1.322 |     0.985 |   0.932 |        0.078 |     16 |
| monetarist                    | gdp_qq   |         4 | 108 |  1.323 |     0.985 |   0.936 |        0.078 |     17 |
| monetarist_divisia            | gdp_qq   |         4 | 108 |  1.33  |     0.991 |   0.961 |        0.079 |     18 |
| random_walk                   | gdp_qq   |         4 | 108 |  1.343 |     1     | nan     |        0.003 |     19 |
| seasonal_naive                | gdp_qq   |         4 | 108 |  1.343 |     1     | nan     |        0.003 |     19 |
| new_keynesian_ss              | ipca_12m |         6 | 114 |  1.094 |     0.458 |   0     |        0.22  |      1 |
| new_keynesian_restricted      | ipca_12m |         6 | 114 |  1.098 |     0.46  |   0     |        0.2   |      2 |
| new_keynesian_ss_restricted   | ipca_12m |         6 | 114 |  1.1   |     0.461 |   0     |        0.267 |      3 |
| focus_consensus               | ipca_12m |         6 | 114 |  1.105 |     0.463 |   0     |        0.071 |      4 |
| new_keynesian                 | ipca_12m |         6 | 114 |  1.143 |     0.479 |   0     |        0.174 |      5 |
| fiscal_ftpl                   | ipca_12m |         6 | 114 |  1.171 |     0.491 |   0     |        0.994 |      6 |
| fiscal_ftpl_restricted        | ipca_12m |         6 | 114 |  1.202 |     0.504 |   0     |        0.955 |      7 |
| monetarist                    | ipca_12m |         6 | 114 |  1.314 |     0.551 |   0     |        0.69  |      8 |
| monetarist_hbvar              | ipca_12m |         6 | 114 |  1.314 |     0.551 |   0     |        0.696 |      9 |
| monetarist_hbvar_restricted   | ipca_12m |         6 | 114 |  1.453 |     0.609 |   0.001 |        0.304 |     10 |
| monetarist_divisia_restricted | ipca_12m |         6 | 114 |  1.455 |     0.61  |   0.001 |        0.298 |     11 |
| monetarist_restricted         | ipca_12m |         6 | 114 |  1.455 |     0.61  |   0.001 |        0.298 |     11 |
| bvar                          | ipca_12m |         6 | 114 |  1.5   |     0.628 |   0     |        0.728 |     13 |
| ar                            | ipca_12m |         6 | 114 |  1.503 |     0.63  |   0     |        0.47  |     14 |
| monetarist_divisia            | ipca_12m |         6 | 114 |  1.537 |     0.644 |   0.013 |        0.88  |     15 |
| pk_sfc                        | ipca_12m |         6 | 114 |  1.567 |     0.657 |   0.019 |        0.665 |     16 |
| pk_sfc_restricted             | ipca_12m |         6 | 114 |  1.567 |     0.657 |   0.019 |        0.665 |     16 |
| seasonal_naive                | ipca_12m |         6 | 114 |  1.608 |     0.674 |   0.062 |        0.109 |     18 |
| random_walk                   | ipca_12m |         6 | 114 |  2.386 |     1     | nan     |        0     |     19 |
| fiscal_ftpl                   | ipca_12m |        12 | 108 |  1.632 |     0.42  |   0     |        0.244 |      1 |
| new_keynesian_ss              | ipca_12m |        12 | 108 |  1.698 |     0.436 |   0     |        0.135 |      2 |
| new_keynesian_ss_restricted   | ipca_12m |        12 | 108 |  1.704 |     0.438 |   0     |        0.412 |      3 |
| new_keynesian_restricted      | ipca_12m |        12 | 108 |  1.72  |     0.442 |   0     |        0.381 |      4 |
| new_keynesian                 | ipca_12m |        12 | 108 |  1.761 |     0.453 |   0     |        0.3   |      5 |
| fiscal_ftpl_restricted        | ipca_12m |        12 | 108 |  1.81  |     0.465 |   0     |        0.675 |      6 |
| focus_consensus               | ipca_12m |        12 | 108 |  1.813 |     0.466 |   0     |        0.137 |      7 |
| monetarist                    | ipca_12m |        12 | 108 |  1.995 |     0.513 |   0     |        0.621 |      8 |
| monetarist_hbvar              | ipca_12m |        12 | 108 |  1.996 |     0.513 |   0     |        0.617 |      9 |
| ar                            | ipca_12m |        12 | 108 |  2.136 |     0.549 |   0     |        0.807 |     10 |
| bvar                          | ipca_12m |        12 | 108 |  2.218 |     0.57  |   0     |        0.074 |     11 |
| monetarist_hbvar_restricted   | ipca_12m |        12 | 108 |  2.231 |     0.573 |   0     |        0.035 |     12 |
| monetarist_divisia_restricted | ipca_12m |        12 | 108 |  2.233 |     0.574 |   0     |        0.038 |     13 |
| monetarist_restricted         | ipca_12m |        12 | 108 |  2.233 |     0.574 |   0     |        0.038 |     13 |
| monetarist_divisia            | ipca_12m |        12 | 108 |  2.447 |     0.629 |   0.001 |        0.002 |     15 |
| pk_sfc                        | ipca_12m |        12 | 108 |  2.453 |     0.631 |   0.005 |        0.01  |     16 |
| pk_sfc_restricted             | ipca_12m |        12 | 108 |  2.453 |     0.631 |   0.005 |        0.01  |     16 |
| seasonal_naive                | ipca_12m |        12 | 108 |  2.536 |     0.652 |   0.014 |        0.054 |     18 |
| random_walk                   | ipca_12m |        12 | 108 |  3.891 |     1     | nan     |        0     |     19 |
| focus_consensus               | selic    |        12 | 108 |  2.021 |     0.704 |   0.118 |        0.873 |      1 |
| new_keynesian_ss_restricted   | selic    |        12 | 108 |  2.491 |     0.868 |   0.278 |        0.487 |      2 |
| new_keynesian_ss              | selic    |        12 | 108 |  2.528 |     0.881 |   0.362 |        0.428 |      3 |
| new_keynesian                 | selic    |        12 | 108 |  2.812 |     0.98  |   0.742 |        0.23  |      4 |
| new_keynesian_restricted      | selic    |        12 | 108 |  2.812 |     0.98  |   0.742 |        0.23  |      4 |
| pk_sfc                        | selic    |        12 | 108 |  2.87  |     1     | nan     |        0.165 |      6 |
| pk_sfc_restricted             | selic    |        12 | 108 |  2.87  |     1     | nan     |        0.165 |      6 |
| random_walk                   | selic    |        12 | 108 |  2.87  |     1     | nan     |        0.165 |      6 |
| seasonal_naive                | selic    |        12 | 108 |  2.87  |     1     | nan     |        0.165 |      6 |
| monetarist                    | selic    |        12 | 108 |  3.107 |     1.083 |   0.483 |        0.088 |     10 |
| monetarist_hbvar              | selic    |        12 | 108 |  3.108 |     1.083 |   0.481 |        0.087 |     11 |
| ar                            | selic    |        12 | 108 |  3.142 |     1.095 |   0.607 |        0.813 |     12 |
| monetarist_divisia_restricted | selic    |        12 | 108 |  3.293 |     1.147 |   0.023 |        0.072 |     13 |
| monetarist_restricted         | selic    |        12 | 108 |  3.293 |     1.147 |   0.023 |        0.072 |     13 |
| monetarist_hbvar_restricted   | selic    |        12 | 108 |  3.299 |     1.149 |   0.024 |        0.07  |     15 |
| bvar                          | selic    |        12 | 108 |  3.378 |     1.177 |   0.395 |        0.948 |     16 |
| monetarist_divisia            | selic    |        12 | 108 |  3.38  |     1.178 |   0     |        0.045 |     17 |
| fiscal_ftpl                   | selic    |        12 | 108 |  3.97  |     1.383 |   0.407 |        0.112 |     18 |
| fiscal_ftpl_restricted        | selic    |        12 | 108 |  3.97  |     1.383 |   0.407 |        0.112 |     18 |

## School model status

- **new_keynesian**: `REJECTED` after 2 rounds (variant R3, run `8ea400785c0f65b4`).
  - Reason: high-severity defects remain; no admissible revision targets the blocking defect.
  - Shown for reference only; this is not a validated school forecast.
- **monetarist**: `UNESTIMABLE` after 3 rounds (variant R3, run `7707b76de6ba3b6b`).
  - Reason: high-severity defects remain.
- **fiscal_ftpl**: `REJECTED` after 3 rounds (variant R3, run `56fc929a298a333d`).
  - Reason: high-severity defects remain.
  - Shown for reference only; this is not a validated school forecast.
- **pk_sfc**: `REJECTED` after 3 rounds (variant R3, run `e5c01b384448286c`).
  - Reason: high-severity defects remain.
  - Shown for reference only; this is not a validated school forecast.

School states: `fiscal_ftpl` is `REJECTED`, `monetarist` is `UNESTIMABLE`, `new_keynesian` is `REJECTED`, `pk_sfc` is `REJECTED`. See `reports/final_report.md` for the cross-school ensemble, disagreement and lockbox.

## Data and method notes

- Vintage: observations are filtered by `release_date <= origin`; revision history is not available for most series, so this is pseudo-real-time.
- Evaluation: final-vintage outcomes, joined only in the evaluator.
- Lockbox 2020-01..2026-10 is sealed for model selection; see the one-time lockbox report.
- The 12-month IPCA forecast is derived by compounding the monthly path.
- New Keynesian R3 is the terminal variant; the Phase 2 schools are Monetarist, Fiscal/FTPL and PK-SFC.
