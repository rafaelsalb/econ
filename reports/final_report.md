# Brazil macro model hub — final report

Generated: 2026-12-05T00:02:33

## Phase status

| Phase | State |
|---|---|
| 0 — data, benchmarks, registry, evaluator | Complete |
| 1 — New Keynesian, critic loop | Complete, `REJECTED` |
| 2 — Monetarist, FTPL, SFC | Complete: `UNESTIMABLE`, `REJECTED`, `REJECTED` |
| 3 — ensembles, fan, lockbox | Complete |

## School terminal states

| model | status | reason |
|---|---|---|
| new_keynesian | REJECTED | high-severity defects remain; no admissible revision targets the blocking defect |
| monetarist | UNESTIMABLE | high-severity defects remain |
| fiscal_ftpl | REJECTED | high-severity defects remain |
| pk_sfc | REJECTED | high-severity defects remain |

## Validation scoreboard (primary cells)

| model_id                      | target   |   horizon |   n |   rmse |   theil_u |   focus_ratio | satellite   |
|:------------------------------|:---------|----------:|----:|-------:|----------:|--------------:|:------------|
| focus_consensus               | gdp_qq   |         1 | 117 |  0.849 |     0.755 |       nan     | False       |
| ar                            | gdp_qq   |         1 | 117 |  1.075 |     0.956 |         1.266 | False       |
| bvar                          | gdp_qq   |         1 | 117 |  1.083 |     0.962 |         1.275 | False       |
| monetarist_hbvar_restricted   | gdp_qq   |         1 | 117 |  1.087 |     0.966 |         1.28  | True        |
| monetarist_divisia_restricted | gdp_qq   |         1 | 117 |  1.091 |     0.969 |         1.285 | True        |
| monetarist_restricted         | gdp_qq   |         1 | 117 |  1.091 |     0.969 |         1.285 | True        |
| ibc_bridge                    | gdp_qq   |         1 | 117 |  1.097 |     0.975 |         1.292 | False       |
| new_keynesian                 | gdp_qq   |         1 | 117 |  1.098 |     0.976 |         1.293 | True        |
| new_keynesian_restricted      | gdp_qq   |         1 | 117 |  1.098 |     0.976 |         1.293 | True        |
| new_keynesian_ss              | gdp_qq   |         1 | 117 |  1.098 |     0.976 |         1.293 | True        |
| new_keynesian_ss_restricted   | gdp_qq   |         1 | 117 |  1.098 |     0.976 |         1.293 | True        |
| fiscal_ftpl                   | gdp_qq   |         1 | 117 |  1.103 |     0.98  |         1.298 | True        |
| fiscal_ftpl_restricted        | gdp_qq   |         1 | 117 |  1.103 |     0.98  |         1.298 | True        |
| random_walk                   | gdp_qq   |         1 | 117 |  1.125 |     1     |         1.325 | False       |
| pk_sfc                        | gdp_qq   |         1 | 117 |  1.169 |     1.039 |         1.376 | False       |
| monetarist_divisia            | gdp_qq   |         1 | 117 |  1.224 |     1.088 |         1.442 | True        |
| pk_sfc_restricted             | gdp_qq   |         1 | 117 |  1.225 |     1.088 |         1.442 | False       |
| monetarist_hbvar              | gdp_qq   |         1 | 117 |  1.243 |     1.105 |         1.464 | True        |
| monetarist                    | gdp_qq   |         1 | 117 |  1.244 |     1.106 |         1.465 | True        |
| seasonal_naive                | gdp_qq   |         1 | 117 |  1.252 |     1.113 |         1.475 | False       |
| focus_consensus               | gdp_qq   |         4 | 108 |  1.03  |     0.767 |       nan     | False       |
| pk_sfc                        | gdp_qq   |         4 | 108 |  1.154 |     0.859 |         1.12  | False       |
| ar                            | gdp_qq   |         4 | 108 |  1.165 |     0.868 |         1.132 | False       |
| bvar                          | gdp_qq   |         4 | 108 |  1.182 |     0.88  |         1.147 | False       |
| new_keynesian                 | gdp_qq   |         4 | 108 |  1.185 |     0.882 |         1.151 | True        |
| new_keynesian_restricted      | gdp_qq   |         4 | 108 |  1.185 |     0.882 |         1.151 | True        |
| new_keynesian_ss              | gdp_qq   |         4 | 108 |  1.185 |     0.882 |         1.151 | True        |
| new_keynesian_ss_restricted   | gdp_qq   |         4 | 108 |  1.185 |     0.882 |         1.151 | True        |
| ibc_bridge                    | gdp_qq   |         4 | 108 |  1.187 |     0.884 |         1.153 | False       |
| fiscal_ftpl                   | gdp_qq   |         4 | 108 |  1.214 |     0.904 |         1.179 | True        |
| fiscal_ftpl_restricted        | gdp_qq   |         4 | 108 |  1.214 |     0.904 |         1.179 | True        |
| pk_sfc_restricted             | gdp_qq   |         4 | 108 |  1.217 |     0.906 |         1.182 | False       |
| monetarist_hbvar_restricted   | gdp_qq   |         4 | 108 |  1.239 |     0.922 |         1.203 | True        |
| monetarist_divisia_restricted | gdp_qq   |         4 | 108 |  1.243 |     0.926 |         1.207 | True        |
| monetarist_restricted         | gdp_qq   |         4 | 108 |  1.243 |     0.926 |         1.207 | True        |
| monetarist_hbvar              | gdp_qq   |         4 | 108 |  1.322 |     0.985 |         1.284 | True        |
| monetarist                    | gdp_qq   |         4 | 108 |  1.323 |     0.985 |         1.285 | True        |
| monetarist_divisia            | gdp_qq   |         4 | 108 |  1.33  |     0.991 |         1.292 | True        |
| random_walk                   | gdp_qq   |         4 | 108 |  1.343 |     1     |         1.304 | False       |
| seasonal_naive                | gdp_qq   |         4 | 108 |  1.343 |     1     |         1.304 | False       |
| new_keynesian_ss              | ipca_12m |         6 | 114 |  1.094 |     0.458 |         0.99  | False       |
| new_keynesian_restricted      | ipca_12m |         6 | 114 |  1.098 |     0.46  |         0.994 | False       |
| new_keynesian_ss_restricted   | ipca_12m |         6 | 114 |  1.1   |     0.461 |         0.996 | False       |
| focus_consensus               | ipca_12m |         6 | 114 |  1.105 |     0.463 |       nan     | False       |
| new_keynesian                 | ipca_12m |         6 | 114 |  1.143 |     0.479 |         1.035 | False       |
| fiscal_ftpl                   | ipca_12m |         6 | 114 |  1.171 |     0.491 |         1.06  | False       |
| fiscal_ftpl_restricted        | ipca_12m |         6 | 114 |  1.202 |     0.504 |         1.088 | False       |
| monetarist                    | ipca_12m |         6 | 114 |  1.314 |     0.551 |         1.189 | False       |
| monetarist_hbvar              | ipca_12m |         6 | 114 |  1.314 |     0.551 |         1.19  | False       |
| monetarist_hbvar_restricted   | ipca_12m |         6 | 114 |  1.453 |     0.609 |         1.315 | False       |
| monetarist_divisia_restricted | ipca_12m |         6 | 114 |  1.455 |     0.61  |         1.317 | False       |
| monetarist_restricted         | ipca_12m |         6 | 114 |  1.455 |     0.61  |         1.317 | False       |
| bvar                          | ipca_12m |         6 | 114 |  1.5   |     0.628 |         1.357 | False       |
| ar                            | ipca_12m |         6 | 114 |  1.503 |     0.63  |         1.361 | False       |
| monetarist_divisia            | ipca_12m |         6 | 114 |  1.537 |     0.644 |         1.391 | False       |
| pk_sfc                        | ipca_12m |         6 | 114 |  1.567 |     0.657 |         1.418 | False       |
| pk_sfc_restricted             | ipca_12m |         6 | 114 |  1.567 |     0.657 |         1.418 | False       |
| seasonal_naive                | ipca_12m |         6 | 114 |  1.608 |     0.674 |         1.455 | False       |
| random_walk                   | ipca_12m |         6 | 114 |  2.386 |     1     |         2.16  | False       |
| fiscal_ftpl                   | ipca_12m |        12 | 108 |  1.632 |     0.42  |         0.901 | False       |
| new_keynesian_ss              | ipca_12m |        12 | 108 |  1.698 |     0.436 |         0.937 | False       |
| new_keynesian_ss_restricted   | ipca_12m |        12 | 108 |  1.704 |     0.438 |         0.94  | False       |
| new_keynesian_restricted      | ipca_12m |        12 | 108 |  1.72  |     0.442 |         0.949 | False       |
| new_keynesian                 | ipca_12m |        12 | 108 |  1.761 |     0.453 |         0.972 | False       |
| fiscal_ftpl_restricted        | ipca_12m |        12 | 108 |  1.81  |     0.465 |         0.998 | False       |
| focus_consensus               | ipca_12m |        12 | 108 |  1.813 |     0.466 |       nan     | False       |
| monetarist                    | ipca_12m |        12 | 108 |  1.995 |     0.513 |         1.101 | False       |
| monetarist_hbvar              | ipca_12m |        12 | 108 |  1.996 |     0.513 |         1.101 | False       |
| ar                            | ipca_12m |        12 | 108 |  2.136 |     0.549 |         1.179 | False       |
| bvar                          | ipca_12m |        12 | 108 |  2.218 |     0.57  |         1.224 | False       |
| monetarist_hbvar_restricted   | ipca_12m |        12 | 108 |  2.231 |     0.573 |         1.231 | False       |
| monetarist_divisia_restricted | ipca_12m |        12 | 108 |  2.233 |     0.574 |         1.232 | False       |
| monetarist_restricted         | ipca_12m |        12 | 108 |  2.233 |     0.574 |         1.232 | False       |
| monetarist_divisia            | ipca_12m |        12 | 108 |  2.447 |     0.629 |         1.35  | False       |
| pk_sfc                        | ipca_12m |        12 | 108 |  2.453 |     0.631 |         1.353 | False       |
| pk_sfc_restricted             | ipca_12m |        12 | 108 |  2.453 |     0.631 |         1.353 | False       |
| seasonal_naive                | ipca_12m |        12 | 108 |  2.536 |     0.652 |         1.399 | False       |
| random_walk                   | ipca_12m |        12 | 108 |  3.891 |     1     |         2.146 | False       |
| focus_consensus               | selic    |        12 | 108 |  2.021 |     0.704 |       nan     | False       |
| new_keynesian_ss_restricted   | selic    |        12 | 108 |  2.491 |     0.868 |         1.232 | False       |
| new_keynesian_ss              | selic    |        12 | 108 |  2.528 |     0.881 |         1.251 | False       |
| new_keynesian                 | selic    |        12 | 108 |  2.812 |     0.98  |         1.391 | False       |
| new_keynesian_restricted      | selic    |        12 | 108 |  2.812 |     0.98  |         1.391 | False       |
| pk_sfc                        | selic    |        12 | 108 |  2.87  |     1     |         1.42  | True        |
| pk_sfc_restricted             | selic    |        12 | 108 |  2.87  |     1     |         1.42  | True        |
| random_walk                   | selic    |        12 | 108 |  2.87  |     1     |         1.42  | False       |
| seasonal_naive                | selic    |        12 | 108 |  2.87  |     1     |         1.42  | False       |
| monetarist                    | selic    |        12 | 108 |  3.107 |     1.083 |         1.538 | False       |
| monetarist_hbvar              | selic    |        12 | 108 |  3.108 |     1.083 |         1.538 | False       |
| ar                            | selic    |        12 | 108 |  3.142 |     1.095 |         1.554 | False       |
| monetarist_divisia_restricted | selic    |        12 | 108 |  3.293 |     1.147 |         1.63  | False       |
| monetarist_restricted         | selic    |        12 | 108 |  3.293 |     1.147 |         1.63  | False       |
| monetarist_hbvar_restricted   | selic    |        12 | 108 |  3.299 |     1.149 |         1.632 | False       |
| bvar                          | selic    |        12 | 108 |  3.378 |     1.177 |         1.671 | False       |
| monetarist_divisia            | selic    |        12 | 108 |  3.38  |     1.178 |         1.672 | False       |
| fiscal_ftpl                   | selic    |        12 | 108 |  3.97  |     1.383 |         1.965 | False       |
| fiscal_ftpl_restricted        | selic    |        12 | 108 |  3.97  |     1.383 |         1.965 | False       |

## Ensemble

| model_id                | method           | target   |   horizon |   n |   rmse |   theil_u |   focus_ratio |
|:------------------------|:-----------------|:---------|----------:|----:|-------:|----------:|--------------:|
| ensemble_combined_perf  | expanding-window | gdp_qq   |         0 | 120 |  0.855 |     0.749 |         1.04  |
| ensemble_combined_equal | equal            | gdp_qq   |         0 | 120 |  0.86  |     0.753 |         1.046 |
| ensemble_school_perf    | expanding-window | gdp_qq   |         0 | 120 |  0.891 |     0.78  |         1.084 |
| ensemble_school_equal   | equal            | gdp_qq   |         0 | 120 |  0.897 |     0.786 |         1.091 |
| ensemble_combined_equal | equal            | gdp_qq   |         1 | 117 |  0.987 |     0.878 |         1.163 |
| ensemble_combined_perf  | expanding-window | gdp_qq   |         1 | 117 |  0.995 |     0.884 |         1.171 |
| ensemble_school_equal   | equal            | gdp_qq   |         1 | 117 |  1.109 |     0.985 |         1.306 |
| ensemble_school_perf    | expanding-window | gdp_qq   |         1 | 117 |  1.119 |     0.994 |         1.318 |
| ensemble_combined_equal | equal            | gdp_qq   |         2 | 114 |  1.043 |     0.859 |         1.144 |
| ensemble_combined_perf  | expanding-window | gdp_qq   |         2 | 114 |  1.05  |     0.865 |         1.152 |
| ensemble_school_perf    | expanding-window | gdp_qq   |         2 | 114 |  1.15  |     0.947 |         1.261 |
| ensemble_school_equal   | equal            | gdp_qq   |         2 | 114 |  1.153 |     0.95  |         1.265 |
| ensemble_combined_equal | equal            | gdp_qq   |         3 | 111 |  1.09  |     0.827 |         1.127 |
| ensemble_combined_perf  | expanding-window | gdp_qq   |         3 | 111 |  1.099 |     0.834 |         1.136 |
| ensemble_school_perf    | expanding-window | gdp_qq   |         3 | 111 |  1.173 |     0.89  |         1.212 |
| ensemble_school_equal   | equal            | gdp_qq   |         3 | 111 |  1.177 |     0.893 |         1.217 |
| ensemble_combined_equal | equal            | gdp_qq   |         4 | 108 |  1.122 |     0.836 |         1.09  |
| ensemble_combined_perf  | expanding-window | gdp_qq   |         4 | 108 |  1.132 |     0.843 |         1.099 |
| ensemble_school_perf    | expanding-window | gdp_qq   |         4 | 108 |  1.202 |     0.895 |         1.167 |
| ensemble_school_equal   | equal            | gdp_qq   |         4 | 108 |  1.207 |     0.899 |         1.173 |
| ensemble_combined_equal | equal            | ipca_12m |         3 | 117 |  0.773 |     0.611 |         1.029 |
| ensemble_combined_perf  | expanding-window | ipca_12m |         3 | 117 |  0.78  |     0.617 |         1.038 |
| ensemble_school_perf    | expanding-window | ipca_12m |         3 | 117 |  0.82  |     0.649 |         1.092 |
| ensemble_school_equal   | equal            | ipca_12m |         3 | 117 |  0.826 |     0.653 |         1.099 |
| ensemble_combined_equal | equal            | ipca_12m |         6 | 114 |  1.204 |     0.505 |         1.09  |
| ensemble_combined_perf  | expanding-window | ipca_12m |         6 | 114 |  1.209 |     0.507 |         1.095 |
| ensemble_school_perf    | expanding-window | ipca_12m |         6 | 114 |  1.214 |     0.509 |         1.099 |
| ensemble_school_equal   | equal            | ipca_12m |         6 | 114 |  1.223 |     0.513 |         1.107 |
| ensemble_school_perf    | expanding-window | ipca_12m |        12 | 108 |  1.845 |     0.474 |         1.018 |
| ensemble_school_equal   | equal            | ipca_12m |        12 | 108 |  1.861 |     0.478 |         1.027 |
| ensemble_combined_equal | equal            | ipca_12m |        12 | 108 |  1.912 |     0.491 |         1.055 |
| ensemble_combined_perf  | expanding-window | ipca_12m |        12 | 108 |  1.93  |     0.496 |         1.065 |
| ensemble_combined_perf  | expanding-window | ipca_m   |         0 | 120 |  0.247 |     0.889 |         0.983 |
| ensemble_combined_equal | equal            | ipca_m   |         0 | 120 |  0.251 |     0.904 |         1     |
| ensemble_school_perf    | expanding-window | ipca_m   |         0 | 120 |  0.276 |     0.991 |         1.097 |
| ensemble_school_equal   | equal            | ipca_m   |         0 | 120 |  0.278 |     1.001 |         1.107 |
| ensemble_combined_perf  | expanding-window | ipca_m   |         1 | 119 |  0.275 |     0.75  |         1.02  |
| ensemble_combined_equal | equal            | ipca_m   |         1 | 119 |  0.276 |     0.754 |         1.025 |
| ensemble_school_perf    | expanding-window | ipca_m   |         1 | 119 |  0.289 |     0.788 |         1.071 |
| ensemble_school_equal   | equal            | ipca_m   |         1 | 119 |  0.291 |     0.794 |         1.08  |
| ensemble_combined_equal | equal            | ipca_m   |         2 | 118 |  0.28  |     0.724 |         0.991 |
| ensemble_combined_perf  | expanding-window | ipca_m   |         2 | 118 |  0.281 |     0.725 |         0.992 |
| ensemble_school_perf    | expanding-window | ipca_m   |         2 | 118 |  0.293 |     0.756 |         1.035 |
| ensemble_school_equal   | equal            | ipca_m   |         2 | 118 |  0.294 |     0.76  |         1.04  |
| ensemble_combined_perf  | expanding-window | ipca_m   |         3 | 117 |  0.291 |     0.688 |         0.998 |
| ensemble_combined_equal | equal            | ipca_m   |         3 | 117 |  0.291 |     0.689 |         0.999 |
| ensemble_school_perf    | expanding-window | ipca_m   |         3 | 117 |  0.301 |     0.713 |         1.033 |
| ensemble_school_equal   | equal            | ipca_m   |         3 | 117 |  0.302 |     0.716 |         1.038 |
| ensemble_combined_perf  | expanding-window | ipca_m   |         4 | 116 |  0.296 |     0.645 |         0.989 |
| ensemble_combined_equal | equal            | ipca_m   |         4 | 116 |  0.298 |     0.65  |         0.996 |
| ensemble_school_perf    | expanding-window | ipca_m   |         4 | 116 |  0.302 |     0.66  |         1.012 |
| ensemble_school_equal   | equal            | ipca_m   |         4 | 116 |  0.304 |     0.663 |         1.017 |
| ensemble_combined_perf  | expanding-window | ipca_m   |         5 | 115 |  0.298 |     0.65  |         0.965 |
| ensemble_combined_equal | equal            | ipca_m   |         5 | 115 |  0.299 |     0.654 |         0.97  |
| ensemble_school_perf    | expanding-window | ipca_m   |         5 | 115 |  0.305 |     0.666 |         0.988 |
| ensemble_school_equal   | equal            | ipca_m   |         5 | 115 |  0.306 |     0.668 |         0.991 |
| ensemble_combined_perf  | expanding-window | ipca_m   |         6 | 114 |  0.296 |     0.652 |         0.944 |
| ensemble_combined_equal | equal            | ipca_m   |         6 | 114 |  0.298 |     0.656 |         0.951 |
| ensemble_school_perf    | expanding-window | ipca_m   |         6 | 114 |  0.301 |     0.664 |         0.962 |
| ensemble_school_equal   | equal            | ipca_m   |         6 | 114 |  0.302 |     0.665 |         0.964 |
| ensemble_combined_perf  | expanding-window | ipca_m   |         7 | 113 |  0.291 |     0.685 |         0.929 |
| ensemble_combined_equal | equal            | ipca_m   |         7 | 113 |  0.293 |     0.688 |         0.934 |
| ensemble_school_perf    | expanding-window | ipca_m   |         7 | 113 |  0.297 |     0.697 |         0.946 |
| ensemble_school_equal   | equal            | ipca_m   |         7 | 113 |  0.297 |     0.698 |         0.948 |
| ensemble_combined_equal | equal            | ipca_m   |         8 | 112 |  0.287 |     0.749 |         0.92  |
| ensemble_combined_perf  | expanding-window | ipca_m   |         8 | 112 |  0.287 |     0.75  |         0.921 |
| ensemble_school_perf    | expanding-window | ipca_m   |         8 | 112 |  0.294 |     0.769 |         0.945 |
| ensemble_school_equal   | equal            | ipca_m   |         8 | 112 |  0.294 |     0.769 |         0.945 |
| ensemble_combined_equal | equal            | ipca_m   |         9 | 111 |  0.291 |     0.786 |         0.935 |
| ensemble_combined_perf  | expanding-window | ipca_m   |         9 | 111 |  0.292 |     0.789 |         0.938 |
| ensemble_school_perf    | expanding-window | ipca_m   |         9 | 111 |  0.302 |     0.817 |         0.972 |
| ensemble_school_equal   | equal            | ipca_m   |         9 | 111 |  0.303 |     0.819 |         0.974 |
| ensemble_combined_equal | equal            | ipca_m   |        10 | 110 |  0.292 |     0.785 |         0.94  |
| ensemble_combined_perf  | expanding-window | ipca_m   |        10 | 110 |  0.292 |     0.785 |         0.94  |
| ensemble_school_perf    | expanding-window | ipca_m   |        10 | 110 |  0.3   |     0.806 |         0.965 |
| ensemble_school_equal   | equal            | ipca_m   |        10 | 110 |  0.301 |     0.807 |         0.967 |
| ensemble_combined_perf  | expanding-window | ipca_m   |        11 | 109 |  0.296 |     0.771 |         0.954 |
| ensemble_combined_equal | equal            | ipca_m   |        11 | 109 |  0.297 |     0.772 |         0.956 |
| ensemble_school_perf    | expanding-window | ipca_m   |        11 | 109 |  0.302 |     0.787 |         0.974 |
| ensemble_school_equal   | equal            | ipca_m   |        11 | 109 |  0.303 |     0.788 |         0.975 |
| ensemble_combined_equal | equal            | ipca_m   |        12 | 108 |  0.308 |     0.783 |         0.986 |
| ensemble_combined_perf  | expanding-window | ipca_m   |        12 | 108 |  0.309 |     0.783 |         0.986 |
| ensemble_school_perf    | expanding-window | ipca_m   |        12 | 108 |  0.32  |     0.813 |         1.023 |
| ensemble_school_equal   | equal            | ipca_m   |        12 | 108 |  0.322 |     0.818 |         1.03  |
| ensemble_combined_perf  | expanding-window | selic    |         3 | 117 |  0.725 |     0.835 |         1.432 |
| ensemble_combined_equal | equal            | selic    |         3 | 117 |  0.851 |     0.981 |         1.682 |
| ensemble_school_perf    | expanding-window | selic    |         3 | 117 |  0.94  |     1.083 |         1.858 |
| ensemble_school_equal   | equal            | selic    |         3 | 117 |  0.959 |     1.105 |         1.895 |
| ensemble_combined_perf  | expanding-window | selic    |         6 | 114 |  1.484 |     0.918 |         1.446 |
| ensemble_combined_equal | equal            | selic    |         6 | 114 |  1.56  |     0.965 |         1.521 |
| ensemble_school_equal   | equal            | selic    |         6 | 114 |  1.736 |     1.074 |         1.692 |
| ensemble_school_perf    | expanding-window | selic    |         6 | 114 |  1.776 |     1.098 |         1.731 |
| ensemble_combined_equal | equal            | selic    |        12 | 108 |  2.748 |     0.958 |         1.36  |
| ensemble_combined_perf  | expanding-window | selic    |        12 | 108 |  2.777 |     0.968 |         1.374 |
| ensemble_school_equal   | equal            | selic    |        12 | 108 |  3.011 |     1.049 |         1.49  |
| ensemble_school_perf    | expanding-window | selic    |        12 | 108 |  3.138 |     1.093 |         1.553 |

## Lockbox

Opened once at 2026-11-24T01:12:23 · run `db620d60530fb7f6` · data hash `14b49d7a27ffc32f5b329420c1b05c08a4b37215bf3b644d6da8e29f982f8ca8`.

These results were produced from an earlier data snapshot and code than
the validation tables above, and are not recomputed. See
`docs/remediation/` for what has been corrected since.

| model_id        | target   |   horizon |   n |   rmse |   theil_u |   focus_ratio |
|:----------------|:---------|----------:|----:|-------:|----------:|--------------:|
| monetarist      | gdp_qq   |         1 |  75 |  2.624 |     0.647 |         0.908 |
| fiscal_ftpl     | gdp_qq   |         1 |  75 |  2.681 |     0.661 |         0.928 |
| ibc_bridge      | gdp_qq   |         1 |  75 |  2.72  |     0.671 |         0.942 |
| bvar            | gdp_qq   |         1 |  75 |  2.721 |     0.671 |         0.942 |
| ar              | gdp_qq   |         1 |  75 |  2.731 |     0.674 |         0.946 |
| pk_sfc          | gdp_qq   |         1 |  75 |  2.758 |     0.68  |         0.955 |
| focus_consensus | gdp_qq   |         1 |  75 |  2.888 |     0.713 |       nan     |
| seasonal_naive  | gdp_qq   |         1 |  75 |  3.56  |     0.878 |         1.233 |
| random_walk     | gdp_qq   |         1 |  75 |  4.054 |     1     |         1.403 |
| new_keynesian   | gdp_qq   |         1 |  75 |  4.672 |     1.153 |         1.618 |
| ibc_bridge      | gdp_qq   |         4 |  66 |  0.542 |     0.193 |         0.846 |
| monetarist      | gdp_qq   |         4 |  66 |  0.543 |     0.193 |         0.847 |
| ar              | gdp_qq   |         4 |  66 |  0.572 |     0.204 |         0.893 |
| focus_consensus | gdp_qq   |         4 |  66 |  0.641 |     0.228 |       nan     |
| fiscal_ftpl     | gdp_qq   |         4 |  66 |  0.649 |     0.231 |         1.012 |
| bvar            | gdp_qq   |         4 |  66 |  0.652 |     0.232 |         1.018 |
| pk_sfc          | gdp_qq   |         4 |  66 |  1.338 |     0.476 |         2.088 |
| new_keynesian   | gdp_qq   |         4 |  66 |  2.606 |     0.927 |         4.067 |
| random_walk     | gdp_qq   |         4 |  66 |  2.811 |     1     |         4.386 |
| seasonal_naive  | gdp_qq   |         4 |  66 |  2.811 |     1     |         4.386 |
| monetarist      | ipca_12m |         6 |  76 |  1.839 |     0.551 |         0.946 |
| bvar            | ipca_12m |         6 |  76 |  1.84  |     0.552 |         0.947 |
| pk_sfc          | ipca_12m |         6 |  76 |  1.866 |     0.559 |         0.96  |
| ar              | ipca_12m |         6 |  76 |  1.874 |     0.562 |         0.964 |
| focus_consensus | ipca_12m |         6 |  76 |  1.943 |     0.583 |       nan     |
| fiscal_ftpl     | ipca_12m |         6 |  76 |  2.238 |     0.671 |         1.152 |
| new_keynesian   | ipca_12m |         6 |  76 |  2.405 |     0.721 |         1.238 |
| seasonal_naive  | ipca_12m |         6 |  76 |  2.449 |     0.734 |         1.26  |
| random_walk     | ipca_12m |         6 |  76 |  3.336 |     1     |         1.717 |
| ar              | ipca_12m |        12 |  70 |  2.486 |     0.437 |         0.738 |
| monetarist      | ipca_12m |        12 |  70 |  2.54  |     0.446 |         0.754 |
| bvar            | ipca_12m |        12 |  70 |  2.547 |     0.448 |         0.756 |
| pk_sfc          | ipca_12m |        12 |  70 |  2.577 |     0.453 |         0.765 |
| focus_consensus | ipca_12m |        12 |  70 |  3.369 |     0.592 |       nan     |
| seasonal_naive  | ipca_12m |        12 |  70 |  3.879 |     0.682 |         1.151 |
| new_keynesian   | ipca_12m |        12 |  70 |  3.952 |     0.695 |         1.173 |
| fiscal_ftpl     | ipca_12m |        12 |  70 |  4.273 |     0.751 |         1.268 |
| random_walk     | ipca_12m |        12 |  70 |  5.689 |     1     |         1.688 |
| ar              | selic    |        12 |  70 |  2.876 |     0.686 |         0.859 |
| focus_consensus | selic    |        12 |  70 |  3.347 |     0.798 |       nan     |
| bvar            | selic    |        12 |  70 |  3.565 |     0.85  |         1.065 |
| monetarist      | selic    |        12 |  70 |  3.659 |     0.872 |         1.093 |
| pk_sfc          | selic    |        12 |  70 |  4.194 |     1     |         1.253 |
| random_walk     | selic    |        12 |  70 |  4.194 |     1     |         1.253 |
| seasonal_naive  | selic    |        12 |  70 |  4.194 |     1     |         1.253 |
| new_keynesian   | selic    |        12 |  70 |  5.65  |     1.347 |         1.688 |
| fiscal_ftpl     | selic    |        12 |  70 |  6.191 |     1.476 |         1.85  |

### Lockbox ensemble

| model_id                | target   |   horizon |   n |   rmse |   theil_u |   focus_ratio |
|:------------------------|:---------|----------:|----:|-------:|----------:|--------------:|
| ensemble_combined_perf  | gdp_qq   |         1 |  75 |  2.848 |     0.703 |         0.986 |
| ensemble_combined_equal | gdp_qq   |         1 |  75 |  2.857 |     0.705 |         0.989 |
| ensemble_school_perf    | gdp_qq   |         1 |  75 |  3.041 |     0.75  |         1.053 |
| ensemble_school_equal   | gdp_qq   |         1 |  75 |  3.048 |     0.752 |         1.055 |
| ensemble_combined_perf  | gdp_qq   |         4 |  66 |  0.834 |     0.297 |         1.302 |
| ensemble_combined_equal | gdp_qq   |         4 |  66 |  0.855 |     0.304 |         1.335 |
| ensemble_school_equal   | gdp_qq   |         4 |  66 |  1.007 |     0.358 |         1.571 |
| ensemble_school_perf    | gdp_qq   |         4 |  66 |  1.142 |     0.406 |         1.783 |
| ensemble_combined_perf  | ipca_12m |         6 |  76 |  1.879 |     0.563 |         0.967 |
| ensemble_combined_equal | ipca_12m |         6 |  76 |  1.893 |     0.567 |         0.974 |
| ensemble_school_equal   | ipca_12m |         6 |  76 |  1.941 |     0.582 |         0.999 |
| ensemble_school_perf    | ipca_12m |         6 |  76 |  1.971 |     0.591 |         1.014 |
| ensemble_combined_equal | ipca_12m |        12 |  70 |  2.886 |     0.507 |         0.857 |
| ensemble_combined_perf  | ipca_12m |        12 |  70 |  2.9   |     0.51  |         0.861 |
| ensemble_school_equal   | ipca_12m |        12 |  70 |  2.949 |     0.518 |         0.875 |
| ensemble_school_perf    | ipca_12m |        12 |  70 |  3.038 |     0.534 |         0.902 |
| ensemble_combined_perf  | selic    |        12 |  70 |  3.253 |     0.776 |         0.972 |
| ensemble_combined_equal | selic    |        12 |  70 |  3.345 |     0.797 |         0.999 |
| ensemble_school_perf    | selic    |        12 |  70 |  3.524 |     0.84  |         1.053 |
| ensemble_school_equal   | selic    |        12 |  70 |  3.693 |     0.881 |         1.103 |

## Interpretation

- School states: `fiscal_ftpl` is `REJECTED`, `monetarist` is `UNESTIMABLE`, `new_keynesian` is `REJECTED`, `pk_sfc` is `REJECTED`.
- `new_keynesian`: Cumulative six-month FX pass-through is not positive and significant; the external channel is refuted. A higher real rate does not lower the output gap; the demand channel is refuted.
- `fiscal_ftpl`: Monetary policy was active (long-run response above one); the FTPL regime does not hold. Deficit news does not raise inflation through the exchange rate (indirect effect not positive and significant).
- `pk_sfc`: Consumption does not rise with wealth relative to income. Wage costs do not raise prices.
- `fiscal_ftpl` (0.901), `new_keynesian_ss` (0.937), `new_keynesian_ss_restricted` (0.940), `new_keynesian_restricted` (0.949), `new_keynesian` (0.972), `fiscal_ftpl_restricted` (0.998) each beat Focus on validation for IPCA 12m h=12 (RMSE ratio).
- No single model beats Focus on validation for Selic h=12.
- No ensemble beats Focus on validation for IPCA 12m h=12.
- No ensemble beats Focus on validation for Selic h=12.
- `ar` (0.738), `monetarist` (0.754), `bvar` (0.756), `pk_sfc` (0.765) each beat Focus on the lockbox for IPCA 12m h=12 (RMSE ratio).
- `ar` (0.859) beats Focus on the lockbox for Selic h=12 (RMSE ratio).
- `ensemble_combined_equal` (0.857), `ensemble_combined_perf` (0.861), `ensemble_school_equal` (0.875), `ensemble_school_perf` (0.902) each beat Focus on the lockbox for IPCA 12m h=12 (RMSE ratio).
- `ensemble_combined_perf` (0.972), `ensemble_combined_equal` (0.999) each beat Focus on the lockbox for Selic h=12 (RMSE ratio).
- The ensemble is a diagnostic synthesis, not a validated forecast.
- The lockbox is a one-time reading. It must not be reused for selection.

## Reproducibility

Every run is identified by a hash of models, config, seed, data and code.
The registry is append-only; the model cards and decisions are in `specs/`.
