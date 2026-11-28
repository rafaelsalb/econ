# Brazil macro model hub — final report

Generated: 2026-11-28T13:49:33

## Phase status

| Phase | State |
|---|---|
| 0 — data, benchmarks, registry, evaluator | Complete |
| 1 — New Keynesian, critic loop | Complete, `REJECTED` |
| 2 — Monetarist, FTPL, SFC | Complete: `REJECTED`, `REJECTED`, `REJECTED` |
| 3 — ensembles, fan, lockbox | Complete |

## School terminal states

| model | status | reason |
|---|---|---|
| new_keynesian | REJECTED | high-severity defects remain; no admissible revision targets the blocking defect |
| monetarist | REJECTED | high-severity defects remain |
| fiscal_ftpl | REJECTED | high-severity defects remain |
| pk_sfc | REJECTED | high-severity defects remain |

## Validation scoreboard (primary cells)

| model_id        | target   |   horizon |   n |   rmse |   theil_u |   focus_ratio | satellite   |
|:----------------|:---------|----------:|----:|-------:|----------:|--------------:|:------------|
| focus_consensus | gdp_qq   |         1 | 117 |  0.849 |     0.755 |       nan     | False       |
| monetarist      | gdp_qq   |         1 | 117 |  1.069 |     0.95  |         1.259 | True        |
| ar              | gdp_qq   |         1 | 117 |  1.075 |     0.956 |         1.266 | False       |
| bvar            | gdp_qq   |         1 | 117 |  1.083 |     0.962 |         1.275 | False       |
| ibc_bridge      | gdp_qq   |         1 | 117 |  1.097 |     0.975 |         1.292 | False       |
| random_walk     | gdp_qq   |         1 | 117 |  1.125 |     1     |         1.325 | False       |
| seasonal_naive  | gdp_qq   |         1 | 117 |  1.252 |     1.113 |         1.475 | False       |
| fiscal_ftpl     | gdp_qq   |         1 | 117 |  1.286 |     1.143 |         1.515 | True        |
| new_keynesian   | gdp_qq   |         1 | 117 |  1.296 |     1.152 |         1.527 | True        |
| pk_sfc          | gdp_qq   |         1 |  94 |  1.627 |     1.46  |         1.915 | False       |
| focus_consensus | gdp_qq   |         4 | 108 |  1.03  |     0.767 |       nan     | False       |
| pk_sfc          | gdp_qq   |         4 |  85 |  1.034 |     0.779 |         1.03  | False       |
| ar              | gdp_qq   |         4 | 108 |  1.165 |     0.868 |         1.132 | False       |
| bvar            | gdp_qq   |         4 | 108 |  1.182 |     0.88  |         1.147 | False       |
| ibc_bridge      | gdp_qq   |         4 | 108 |  1.187 |     0.884 |         1.153 | False       |
| monetarist      | gdp_qq   |         4 | 108 |  1.204 |     0.897 |         1.169 | True        |
| new_keynesian   | gdp_qq   |         4 | 108 |  1.232 |     0.918 |         1.197 | True        |
| random_walk     | gdp_qq   |         4 | 108 |  1.343 |     1     |         1.304 | False       |
| seasonal_naive  | gdp_qq   |         4 | 108 |  1.343 |     1     |         1.304 | False       |
| fiscal_ftpl     | gdp_qq   |         4 | 108 |  1.675 |     1.247 |         1.626 | True        |
| focus_consensus | ipca_12m |         6 | 114 |  1.105 |     0.463 |       nan     | False       |
| new_keynesian   | ipca_12m |         6 | 114 |  1.23  |     0.515 |         1.113 | False       |
| bvar            | ipca_12m |         6 | 114 |  1.5   |     0.628 |         1.357 | False       |
| ar              | ipca_12m |         6 | 114 |  1.503 |     0.63  |         1.361 | False       |
| monetarist      | ipca_12m |         6 | 114 |  1.516 |     0.635 |         1.372 | False       |
| seasonal_naive  | ipca_12m |         6 | 114 |  1.608 |     0.674 |         1.455 | False       |
| pk_sfc          | ipca_12m |         6 |  91 |  1.638 |     0.688 |         1.434 | False       |
| fiscal_ftpl     | ipca_12m |         6 | 114 |  1.705 |     0.714 |         1.543 | False       |
| random_walk     | ipca_12m |         6 | 114 |  2.386 |     1     |         2.16  | False       |
| new_keynesian   | ipca_12m |        12 | 108 |  1.798 |     0.462 |         0.992 | False       |
| focus_consensus | ipca_12m |        12 | 108 |  1.813 |     0.466 |       nan     | False       |
| ar              | ipca_12m |        12 | 108 |  2.136 |     0.549 |         1.179 | False       |
| bvar            | ipca_12m |        12 | 108 |  2.218 |     0.57  |         1.224 | False       |
| monetarist      | ipca_12m |        12 | 108 |  2.227 |     0.572 |         1.229 | False       |
| pk_sfc          | ipca_12m |        12 |  85 |  2.526 |     0.641 |         1.319 | False       |
| seasonal_naive  | ipca_12m |        12 | 108 |  2.536 |     0.652 |         1.399 | False       |
| fiscal_ftpl     | ipca_12m |        12 | 108 |  2.651 |     0.681 |         1.462 | False       |
| random_walk     | ipca_12m |        12 | 108 |  3.891 |     1     |         2.146 | False       |
| focus_consensus | selic    |        12 | 108 |  2.021 |     0.704 |       nan     | False       |
| new_keynesian   | selic    |        12 | 108 |  2.661 |     0.927 |         1.317 | False       |
| random_walk     | selic    |        12 | 108 |  2.87  |     1     |         1.42  | False       |
| seasonal_naive  | selic    |        12 | 108 |  2.87  |     1     |         1.42  | False       |
| pk_sfc          | selic    |        12 |  85 |  2.871 |     1     |         1.506 | True        |
| monetarist      | selic    |        12 | 108 |  3.136 |     1.092 |         1.551 | False       |
| ar              | selic    |        12 | 108 |  3.142 |     1.095 |         1.554 | False       |
| bvar            | selic    |        12 | 108 |  3.378 |     1.177 |         1.671 | False       |
| fiscal_ftpl     | selic    |        12 | 108 |  3.472 |     1.21  |         1.718 | False       |

## Ensemble

| model_id                | method           | target   |   horizon |   n |   rmse |   theil_u |   focus_ratio |
|:------------------------|:-----------------|:---------|----------:|----:|-------:|----------:|--------------:|
| ensemble_school_equal   | equal            | gdp_qq   |         0 | 120 |  0.765 |     0.671 |         0.931 |
| ensemble_combined_equal | equal            | gdp_qq   |         0 | 120 |  0.778 |     0.682 |         0.947 |
| ensemble_combined_perf  | expanding-window | gdp_qq   |         0 | 120 |  0.825 |     0.723 |         1.004 |
| ensemble_school_perf    | expanding-window | gdp_qq   |         0 | 120 |  0.845 |     0.74  |         1.027 |
| ensemble_school_equal   | equal            | gdp_qq   |         1 | 117 |  0.878 |     0.78  |         1.034 |
| ensemble_combined_equal | equal            | gdp_qq   |         1 | 117 |  0.901 |     0.801 |         1.061 |
| ensemble_combined_perf  | expanding-window | gdp_qq   |         1 | 117 |  0.96  |     0.854 |         1.131 |
| ensemble_school_perf    | expanding-window | gdp_qq   |         1 | 117 |  1.051 |     0.934 |         1.238 |
| ensemble_school_equal   | equal            | gdp_qq   |         2 | 114 |  0.937 |     0.771 |         1.027 |
| ensemble_combined_equal | equal            | gdp_qq   |         2 | 114 |  0.962 |     0.793 |         1.056 |
| ensemble_combined_perf  | expanding-window | gdp_qq   |         2 | 114 |  1.021 |     0.841 |         1.12  |
| ensemble_school_perf    | expanding-window | gdp_qq   |         2 | 114 |  1.1   |     0.906 |         1.206 |
| ensemble_school_equal   | equal            | gdp_qq   |         3 | 111 |  0.972 |     0.737 |         1.004 |
| ensemble_combined_equal | equal            | gdp_qq   |         3 | 111 |  1.011 |     0.767 |         1.045 |
| ensemble_combined_perf  | expanding-window | gdp_qq   |         3 | 111 |  1.068 |     0.81  |         1.104 |
| ensemble_school_perf    | expanding-window | gdp_qq   |         3 | 111 |  1.124 |     0.852 |         1.161 |
| ensemble_school_equal   | equal            | gdp_qq   |         4 | 108 |  1.027 |     0.765 |         0.997 |
| ensemble_combined_equal | equal            | gdp_qq   |         4 | 108 |  1.048 |     0.78  |         1.018 |
| ensemble_combined_perf  | expanding-window | gdp_qq   |         4 | 108 |  1.093 |     0.814 |         1.061 |
| ensemble_school_perf    | expanding-window | gdp_qq   |         4 | 108 |  1.14  |     0.849 |         1.107 |
| ensemble_combined_perf  | expanding-window | ipca_12m |         3 | 117 |  0.859 |     0.68  |         1.143 |
| ensemble_combined_equal | equal            | ipca_12m |         3 | 117 |  0.873 |     0.691 |         1.162 |
| ensemble_school_perf    | expanding-window | ipca_12m |         3 | 117 |  0.953 |     0.754 |         1.269 |
| ensemble_school_equal   | equal            | ipca_12m |         3 | 117 |  0.97  |     0.768 |         1.292 |
| ensemble_combined_perf  | expanding-window | ipca_12m |         6 | 114 |  1.332 |     0.558 |         1.205 |
| ensemble_combined_equal | equal            | ipca_12m |         6 | 114 |  1.352 |     0.567 |         1.224 |
| ensemble_school_perf    | expanding-window | ipca_12m |         6 | 114 |  1.425 |     0.597 |         1.29  |
| ensemble_school_equal   | equal            | ipca_12m |         6 | 114 |  1.452 |     0.608 |         1.314 |
| ensemble_combined_equal | equal            | ipca_12m |        12 | 108 |  2.036 |     0.523 |         1.123 |
| ensemble_combined_perf  | expanding-window | ipca_12m |        12 | 108 |  2.068 |     0.531 |         1.141 |
| ensemble_school_perf    | expanding-window | ipca_12m |        12 | 108 |  2.121 |     0.545 |         1.17  |
| ensemble_school_equal   | equal            | ipca_12m |        12 | 108 |  2.163 |     0.556 |         1.193 |
| ensemble_combined_perf  | expanding-window | ipca_m   |         0 | 120 |  0.253 |     0.912 |         1.009 |
| ensemble_combined_equal | equal            | ipca_m   |         0 | 120 |  0.26  |     0.934 |         1.033 |
| ensemble_school_perf    | expanding-window | ipca_m   |         0 | 120 |  0.275 |     0.989 |         1.094 |
| ensemble_school_equal   | equal            | ipca_m   |         0 | 120 |  0.282 |     1.015 |         1.123 |
| ensemble_combined_perf  | expanding-window | ipca_m   |         1 | 119 |  0.288 |     0.787 |         1.07  |
| ensemble_combined_equal | equal            | ipca_m   |         1 | 119 |  0.29  |     0.793 |         1.078 |
| ensemble_school_perf    | expanding-window | ipca_m   |         1 | 119 |  0.304 |     0.83  |         1.129 |
| ensemble_school_equal   | equal            | ipca_m   |         1 | 119 |  0.305 |     0.833 |         1.133 |
| ensemble_combined_perf  | expanding-window | ipca_m   |         2 | 118 |  0.297 |     0.767 |         1.049 |
| ensemble_combined_equal | equal            | ipca_m   |         2 | 118 |  0.3   |     0.774 |         1.059 |
| ensemble_school_perf    | expanding-window | ipca_m   |         2 | 118 |  0.313 |     0.808 |         1.106 |
| ensemble_school_equal   | equal            | ipca_m   |         2 | 118 |  0.315 |     0.813 |         1.112 |
| ensemble_combined_perf  | expanding-window | ipca_m   |         3 | 117 |  0.306 |     0.725 |         1.052 |
| ensemble_combined_equal | equal            | ipca_m   |         3 | 117 |  0.31  |     0.733 |         1.063 |
| ensemble_school_perf    | expanding-window | ipca_m   |         3 | 117 |  0.319 |     0.755 |         1.095 |
| ensemble_school_equal   | equal            | ipca_m   |         3 | 117 |  0.32  |     0.759 |         1.101 |
| ensemble_combined_perf  | expanding-window | ipca_m   |         4 | 116 |  0.311 |     0.68  |         1.043 |
| ensemble_combined_equal | equal            | ipca_m   |         4 | 116 |  0.316 |     0.69  |         1.058 |
| ensemble_school_perf    | expanding-window | ipca_m   |         4 | 116 |  0.319 |     0.696 |         1.067 |
| ensemble_school_equal   | equal            | ipca_m   |         4 | 116 |  0.32  |     0.698 |         1.07  |
| ensemble_combined_perf  | expanding-window | ipca_m   |         5 | 115 |  0.313 |     0.685 |         1.016 |
| ensemble_combined_equal | equal            | ipca_m   |         5 | 115 |  0.317 |     0.693 |         1.029 |
| ensemble_school_perf    | expanding-window | ipca_m   |         5 | 115 |  0.321 |     0.701 |         1.04  |
| ensemble_school_equal   | equal            | ipca_m   |         5 | 115 |  0.321 |     0.701 |         1.04  |
| ensemble_combined_perf  | expanding-window | ipca_m   |         6 | 114 |  0.312 |     0.689 |         0.998 |
| ensemble_combined_equal | equal            | ipca_m   |         6 | 114 |  0.316 |     0.696 |         1.009 |
| ensemble_school_equal   | equal            | ipca_m   |         6 | 114 |  0.319 |     0.704 |         1.02  |
| ensemble_school_perf    | expanding-window | ipca_m   |         6 | 114 |  0.319 |     0.704 |         1.02  |
| ensemble_combined_perf  | expanding-window | ipca_m   |         7 | 113 |  0.309 |     0.727 |         0.987 |
| ensemble_combined_equal | equal            | ipca_m   |         7 | 113 |  0.311 |     0.731 |         0.992 |
| ensemble_school_equal   | equal            | ipca_m   |         7 | 113 |  0.318 |     0.746 |         1.013 |
| ensemble_school_perf    | expanding-window | ipca_m   |         7 | 113 |  0.318 |     0.746 |         1.013 |
| ensemble_combined_equal | equal            | ipca_m   |         8 | 112 |  0.305 |     0.797 |         0.979 |
| ensemble_combined_perf  | expanding-window | ipca_m   |         8 | 112 |  0.305 |     0.798 |         0.981 |
| ensemble_school_perf    | expanding-window | ipca_m   |         8 | 112 |  0.317 |     0.829 |         1.019 |
| ensemble_school_equal   | equal            | ipca_m   |         8 | 112 |  0.317 |     0.829 |         1.019 |
| ensemble_combined_equal | equal            | ipca_m   |         9 | 111 |  0.305 |     0.824 |         0.98  |
| ensemble_combined_perf  | expanding-window | ipca_m   |         9 | 111 |  0.306 |     0.827 |         0.983 |
| ensemble_school_perf    | expanding-window | ipca_m   |         9 | 111 |  0.319 |     0.862 |         1.025 |
| ensemble_school_equal   | equal            | ipca_m   |         9 | 111 |  0.319 |     0.864 |         1.026 |
| ensemble_combined_perf  | expanding-window | ipca_m   |        10 | 110 |  0.306 |     0.822 |         0.984 |
| ensemble_combined_equal | equal            | ipca_m   |        10 | 110 |  0.307 |     0.823 |         0.985 |
| ensemble_school_perf    | expanding-window | ipca_m   |        10 | 110 |  0.32  |     0.858 |         1.027 |
| ensemble_school_equal   | equal            | ipca_m   |        10 | 110 |  0.32  |     0.859 |         1.028 |
| ensemble_combined_perf  | expanding-window | ipca_m   |        11 | 109 |  0.309 |     0.803 |         0.994 |
| ensemble_combined_equal | equal            | ipca_m   |        11 | 109 |  0.309 |     0.805 |         0.996 |
| ensemble_school_perf    | expanding-window | ipca_m   |        11 | 109 |  0.32  |     0.833 |         1.032 |
| ensemble_school_equal   | equal            | ipca_m   |        11 | 109 |  0.321 |     0.834 |         1.033 |
| ensemble_combined_equal | equal            | ipca_m   |        12 | 108 |  0.314 |     0.796 |         1.003 |
| ensemble_combined_perf  | expanding-window | ipca_m   |        12 | 108 |  0.315 |     0.801 |         1.008 |
| ensemble_school_equal   | equal            | ipca_m   |        12 | 108 |  0.323 |     0.82  |         1.032 |
| ensemble_school_perf    | expanding-window | ipca_m   |        12 | 108 |  0.323 |     0.82  |         1.033 |
| ensemble_combined_perf  | expanding-window | selic    |         3 | 117 |  0.723 |     0.832 |         1.427 |
| ensemble_combined_equal | equal            | selic    |         3 | 117 |  0.864 |     0.995 |         1.706 |
| ensemble_school_perf    | expanding-window | selic    |         3 | 117 |  0.913 |     1.052 |         1.804 |
| ensemble_school_equal   | equal            | selic    |         3 | 117 |  0.95  |     1.095 |         1.878 |
| ensemble_combined_perf  | expanding-window | selic    |         6 | 114 |  1.476 |     0.913 |         1.438 |
| ensemble_combined_equal | equal            | selic    |         6 | 114 |  1.545 |     0.956 |         1.506 |
| ensemble_school_equal   | equal            | selic    |         6 | 114 |  1.669 |     1.032 |         1.627 |
| ensemble_school_perf    | expanding-window | selic    |         6 | 114 |  1.714 |     1.06  |         1.67  |
| ensemble_combined_perf  | expanding-window | selic    |        12 | 108 |  2.664 |     0.928 |         1.318 |
| ensemble_combined_equal | equal            | selic    |        12 | 108 |  2.675 |     0.932 |         1.324 |
| ensemble_school_equal   | equal            | selic    |        12 | 108 |  2.81  |     0.979 |         1.391 |
| ensemble_school_perf    | expanding-window | selic    |        12 | 108 |  2.838 |     0.989 |         1.404 |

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

- All 4 school models are rejected on the validation window.
- `new_keynesian`: Output-gap coefficient in the NKPC is statistically insignificant; the card's core transmission refutation condition is triggered. FX pass-through coefficient is non-positive; the external channel violates the declared sign restriction.
- `monetarist`: ipca_12m h=6 does not improve on the Focus consensus (RMSE ratio 1.372, DM p=0.000). ipca_12m h=12 fails Mincer-Zarnowitz calibration (p=0.0374).
- `fiscal_ftpl`: Debt lowers inflation; the fiscal-inflation channel has the wrong sign. ipca_12m h=6 does not improve on the Focus consensus (RMSE ratio 1.543, DM p=0.000).
- `pk_sfc`: Consumption responds positively to the real rate; the interest-rate channel is refuted. Deflator inflation persistence is non-positive.
- `new_keynesian` (0.992) beats Focus on validation for IPCA 12m h=12 (RMSE ratio).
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
