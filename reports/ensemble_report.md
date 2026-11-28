# Ensemble and disagreement — validation window

Validation end: 2019-12-31. Performance rows use expanding-window
weights from outcomes published by each origin. The weights listed below
are fitted on the whole window, for use after it.

## Ensemble scoreboard

| model_id                | method           | target   |   horizon |   n |   rmse |   theil_u |   mz_slope_p |   focus_ratio |
|:------------------------|:-----------------|:---------|----------:|----:|-------:|----------:|-------------:|--------------:|
| ensemble_school_equal   | equal            | gdp_qq   |         0 | 120 |  0.765 |     0.671 |        0.487 |         0.931 |
| ensemble_combined_equal | equal            | gdp_qq   |         0 | 120 |  0.778 |     0.682 |        0.516 |         0.947 |
| ensemble_combined_perf  | expanding-window | gdp_qq   |         0 | 120 |  0.825 |     0.723 |        0.608 |         1.004 |
| ensemble_school_perf    | expanding-window | gdp_qq   |         0 | 120 |  0.845 |     0.74  |        0.293 |         1.027 |
| ensemble_school_equal   | equal            | gdp_qq   |         1 | 117 |  0.878 |     0.78  |        0.998 |         1.034 |
| ensemble_combined_equal | equal            | gdp_qq   |         1 | 117 |  0.901 |     0.801 |        0.966 |         1.061 |
| ensemble_combined_perf  | expanding-window | gdp_qq   |         1 | 117 |  0.96  |     0.854 |        0.777 |         1.131 |
| ensemble_school_perf    | expanding-window | gdp_qq   |         1 | 117 |  1.051 |     0.934 |        0.324 |         1.238 |
| ensemble_school_equal   | equal            | gdp_qq   |         2 | 114 |  0.937 |     0.771 |        0.792 |         1.027 |
| ensemble_combined_equal | equal            | gdp_qq   |         2 | 114 |  0.962 |     0.793 |        0.597 |         1.056 |
| ensemble_combined_perf  | expanding-window | gdp_qq   |         2 | 114 |  1.021 |     0.841 |        0.329 |         1.12  |
| ensemble_school_perf    | expanding-window | gdp_qq   |         2 | 114 |  1.1   |     0.906 |        0.042 |         1.206 |
| ensemble_school_equal   | equal            | gdp_qq   |         3 | 111 |  0.972 |     0.737 |        0.725 |         1.004 |
| ensemble_combined_equal | equal            | gdp_qq   |         3 | 111 |  1.011 |     0.767 |        0.475 |         1.045 |
| ensemble_combined_perf  | expanding-window | gdp_qq   |         3 | 111 |  1.068 |     0.81  |        0.292 |         1.104 |
| ensemble_school_perf    | expanding-window | gdp_qq   |         3 | 111 |  1.124 |     0.852 |        0.028 |         1.161 |
| ensemble_school_equal   | equal            | gdp_qq   |         4 | 108 |  1.027 |     0.765 |        0.122 |         0.997 |
| ensemble_combined_equal | equal            | gdp_qq   |         4 | 108 |  1.048 |     0.78  |        0.254 |         1.018 |
| ensemble_combined_perf  | expanding-window | gdp_qq   |         4 | 108 |  1.093 |     0.814 |        0.191 |         1.061 |
| ensemble_school_perf    | expanding-window | gdp_qq   |         4 | 108 |  1.14  |     0.849 |        0.022 |         1.107 |
| ensemble_combined_perf  | expanding-window | ipca_12m |         3 | 117 |  0.859 |     0.68  |        0.626 |         1.143 |
| ensemble_combined_equal | equal            | ipca_12m |         3 | 117 |  0.873 |     0.691 |        0.79  |         1.162 |
| ensemble_school_perf    | expanding-window | ipca_12m |         3 | 117 |  0.953 |     0.754 |        0.793 |         1.269 |
| ensemble_school_equal   | equal            | ipca_12m |         3 | 117 |  0.97  |     0.768 |        0.862 |         1.292 |
| ensemble_combined_perf  | expanding-window | ipca_12m |         6 | 114 |  1.332 |     0.558 |        0.907 |         1.205 |
| ensemble_combined_equal | equal            | ipca_12m |         6 | 114 |  1.352 |     0.567 |        0.75  |         1.224 |
| ensemble_school_perf    | expanding-window | ipca_12m |         6 | 114 |  1.425 |     0.597 |        0.923 |         1.29  |
| ensemble_school_equal   | equal            | ipca_12m |         6 | 114 |  1.452 |     0.608 |        0.841 |         1.314 |
| ensemble_combined_equal | equal            | ipca_12m |        12 | 108 |  2.036 |     0.523 |        0.562 |         1.123 |
| ensemble_combined_perf  | expanding-window | ipca_12m |        12 | 108 |  2.068 |     0.531 |        0.669 |         1.141 |
| ensemble_school_perf    | expanding-window | ipca_12m |        12 | 108 |  2.121 |     0.545 |        0.596 |         1.17  |
| ensemble_school_equal   | equal            | ipca_12m |        12 | 108 |  2.163 |     0.556 |        0.496 |         1.193 |
| ensemble_combined_perf  | expanding-window | ipca_m   |         0 | 120 |  0.253 |     0.912 |        0.094 |         1.009 |
| ensemble_combined_equal | equal            | ipca_m   |         0 | 120 |  0.26  |     0.934 |        0.086 |         1.033 |
| ensemble_school_perf    | expanding-window | ipca_m   |         0 | 120 |  0.275 |     0.989 |        0.122 |         1.094 |
| ensemble_school_equal   | equal            | ipca_m   |         0 | 120 |  0.282 |     1.015 |        0.208 |         1.123 |
| ensemble_combined_perf  | expanding-window | ipca_m   |         1 | 119 |  0.288 |     0.787 |        0.421 |         1.07  |
| ensemble_combined_equal | equal            | ipca_m   |         1 | 119 |  0.29  |     0.793 |        0.596 |         1.078 |
| ensemble_school_perf    | expanding-window | ipca_m   |         1 | 119 |  0.304 |     0.83  |        0.698 |         1.129 |
| ensemble_school_equal   | equal            | ipca_m   |         1 | 119 |  0.305 |     0.833 |        0.843 |         1.133 |
| ensemble_combined_perf  | expanding-window | ipca_m   |         2 | 118 |  0.297 |     0.767 |        0.512 |         1.049 |
| ensemble_combined_equal | equal            | ipca_m   |         2 | 118 |  0.3   |     0.774 |        0.789 |         1.059 |
| ensemble_school_perf    | expanding-window | ipca_m   |         2 | 118 |  0.313 |     0.808 |        0.62  |         1.106 |
| ensemble_school_equal   | equal            | ipca_m   |         2 | 118 |  0.315 |     0.813 |        0.414 |         1.112 |
| ensemble_combined_perf  | expanding-window | ipca_m   |         3 | 117 |  0.306 |     0.725 |        0.876 |         1.052 |
| ensemble_combined_equal | equal            | ipca_m   |         3 | 117 |  0.31  |     0.733 |        0.767 |         1.063 |
| ensemble_school_perf    | expanding-window | ipca_m   |         3 | 117 |  0.319 |     0.755 |        0.219 |         1.095 |
| ensemble_school_equal   | equal            | ipca_m   |         3 | 117 |  0.32  |     0.759 |        0.113 |         1.101 |
| ensemble_combined_perf  | expanding-window | ipca_m   |         4 | 116 |  0.311 |     0.68  |        0.896 |         1.043 |
| ensemble_combined_equal | equal            | ipca_m   |         4 | 116 |  0.316 |     0.69  |        0.424 |         1.058 |
| ensemble_school_perf    | expanding-window | ipca_m   |         4 | 116 |  0.319 |     0.696 |        0.424 |         1.067 |
| ensemble_school_equal   | equal            | ipca_m   |         4 | 116 |  0.32  |     0.698 |        0.341 |         1.07  |
| ensemble_combined_perf  | expanding-window | ipca_m   |         5 | 115 |  0.313 |     0.685 |        0.884 |         1.016 |
| ensemble_combined_equal | equal            | ipca_m   |         5 | 115 |  0.317 |     0.693 |        0.437 |         1.029 |
| ensemble_school_perf    | expanding-window | ipca_m   |         5 | 115 |  0.321 |     0.701 |        0.381 |         1.04  |
| ensemble_school_equal   | equal            | ipca_m   |         5 | 115 |  0.321 |     0.701 |        0.367 |         1.04  |
| ensemble_combined_perf  | expanding-window | ipca_m   |         6 | 114 |  0.312 |     0.689 |        0.847 |         0.998 |
| ensemble_combined_equal | equal            | ipca_m   |         6 | 114 |  0.316 |     0.696 |        0.443 |         1.009 |
| ensemble_school_equal   | equal            | ipca_m   |         6 | 114 |  0.319 |     0.704 |        0.44  |         1.02  |
| ensemble_school_perf    | expanding-window | ipca_m   |         6 | 114 |  0.319 |     0.704 |        0.418 |         1.02  |
| ensemble_combined_perf  | expanding-window | ipca_m   |         7 | 113 |  0.309 |     0.727 |        0.957 |         0.987 |
| ensemble_combined_equal | equal            | ipca_m   |         7 | 113 |  0.311 |     0.731 |        0.767 |         0.992 |
| ensemble_school_equal   | equal            | ipca_m   |         7 | 113 |  0.318 |     0.746 |        0.552 |         1.013 |
| ensemble_school_perf    | expanding-window | ipca_m   |         7 | 113 |  0.318 |     0.746 |        0.533 |         1.013 |
| ensemble_combined_equal | equal            | ipca_m   |         8 | 112 |  0.305 |     0.797 |        0.938 |         0.979 |
| ensemble_combined_perf  | expanding-window | ipca_m   |         8 | 112 |  0.305 |     0.798 |        0.918 |         0.981 |
| ensemble_school_perf    | expanding-window | ipca_m   |         8 | 112 |  0.317 |     0.829 |        0.534 |         1.019 |
| ensemble_school_equal   | equal            | ipca_m   |         8 | 112 |  0.317 |     0.829 |        0.534 |         1.019 |
| ensemble_combined_equal | equal            | ipca_m   |         9 | 111 |  0.305 |     0.824 |        0.887 |         0.98  |
| ensemble_combined_perf  | expanding-window | ipca_m   |         9 | 111 |  0.306 |     0.827 |        0.911 |         0.983 |
| ensemble_school_perf    | expanding-window | ipca_m   |         9 | 111 |  0.319 |     0.862 |        0.515 |         1.025 |
| ensemble_school_equal   | equal            | ipca_m   |         9 | 111 |  0.319 |     0.864 |        0.489 |         1.026 |
| ensemble_combined_perf  | expanding-window | ipca_m   |        10 | 110 |  0.306 |     0.822 |        0.955 |         0.984 |
| ensemble_combined_equal | equal            | ipca_m   |        10 | 110 |  0.307 |     0.823 |        0.968 |         0.985 |
| ensemble_school_perf    | expanding-window | ipca_m   |        10 | 110 |  0.32  |     0.858 |        0.49  |         1.027 |
| ensemble_school_equal   | equal            | ipca_m   |        10 | 110 |  0.32  |     0.859 |        0.465 |         1.028 |
| ensemble_combined_perf  | expanding-window | ipca_m   |        11 | 109 |  0.309 |     0.803 |        0.741 |         0.994 |
| ensemble_combined_equal | equal            | ipca_m   |        11 | 109 |  0.309 |     0.805 |        0.775 |         0.996 |
| ensemble_school_perf    | expanding-window | ipca_m   |        11 | 109 |  0.32  |     0.833 |        0.468 |         1.032 |
| ensemble_school_equal   | equal            | ipca_m   |        11 | 109 |  0.321 |     0.834 |        0.459 |         1.033 |
| ensemble_combined_equal | equal            | ipca_m   |        12 | 108 |  0.314 |     0.796 |        0.773 |         1.003 |
| ensemble_combined_perf  | expanding-window | ipca_m   |        12 | 108 |  0.315 |     0.801 |        0.699 |         1.008 |
| ensemble_school_equal   | equal            | ipca_m   |        12 | 108 |  0.323 |     0.82  |        0.387 |         1.032 |
| ensemble_school_perf    | expanding-window | ipca_m   |        12 | 108 |  0.323 |     0.82  |        0.37  |         1.033 |
| ensemble_combined_perf  | expanding-window | selic    |         3 | 117 |  0.723 |     0.832 |        0.391 |         1.427 |
| ensemble_combined_equal | equal            | selic    |         3 | 117 |  0.864 |     0.995 |        0.176 |         1.706 |
| ensemble_school_perf    | expanding-window | selic    |         3 | 117 |  0.913 |     1.052 |        0.64  |         1.804 |
| ensemble_school_equal   | equal            | selic    |         3 | 117 |  0.95  |     1.095 |        0.446 |         1.878 |
| ensemble_combined_perf  | expanding-window | selic    |         6 | 114 |  1.476 |     0.913 |        0.856 |         1.438 |
| ensemble_combined_equal | equal            | selic    |         6 | 114 |  1.545 |     0.956 |        0.709 |         1.506 |
| ensemble_school_equal   | equal            | selic    |         6 | 114 |  1.669 |     1.032 |        0.815 |         1.627 |
| ensemble_school_perf    | expanding-window | selic    |         6 | 114 |  1.714 |     1.06  |        0.794 |         1.67  |
| ensemble_combined_perf  | expanding-window | selic    |        12 | 108 |  2.664 |     0.928 |        0.534 |         1.318 |
| ensemble_combined_equal | equal            | selic    |        12 | 108 |  2.675 |     0.932 |        0.512 |         1.324 |
| ensemble_school_equal   | equal            | selic    |        12 | 108 |  2.81  |     0.979 |        0.305 |         1.391 |
| ensemble_school_perf    | expanding-window | selic    |        12 | 108 |  2.838 |     0.989 |        0.379 |         1.404 |

## School weights fitted on the whole window

- **school:gdp_qq:0**: monetarist=0.338, new_keynesian=0.305, fiscal_ftpl=0.291, pk_sfc=0.066
- **school:gdp_qq:1**: monetarist=0.357, fiscal_ftpl=0.246, new_keynesian=0.243, pk_sfc=0.154
- **school:gdp_qq:2**: monetarist=0.321, new_keynesian=0.247, fiscal_ftpl=0.217, pk_sfc=0.215
- **school:gdp_qq:3**: monetarist=0.295, pk_sfc=0.273, new_keynesian=0.257, fiscal_ftpl=0.176
- **school:gdp_qq:4**: pk_sfc=0.354, monetarist=0.261, new_keynesian=0.249, fiscal_ftpl=0.135
- **school:ipca_12m:3**: new_keynesian=0.351, monetarist=0.236, pk_sfc=0.212, fiscal_ftpl=0.202
- **school:ipca_12m:6**: new_keynesian=0.365, monetarist=0.240, pk_sfc=0.206, fiscal_ftpl=0.190
- **school:ipca_12m:12**: new_keynesian=0.382, monetarist=0.249, pk_sfc=0.193, fiscal_ftpl=0.176
- **school:ipca_m:0**: new_keynesian=0.361, monetarist=0.226, fiscal_ftpl=0.214, pk_sfc=0.199
- **school:ipca_m:1**: new_keynesian=0.294, monetarist=0.251, fiscal_ftpl=0.231, pk_sfc=0.225
- **school:ipca_m:2**: new_keynesian=0.296, monetarist=0.251, pk_sfc=0.232, fiscal_ftpl=0.221
- **school:ipca_m:3**: new_keynesian=0.297, monetarist=0.250, pk_sfc=0.236, fiscal_ftpl=0.217
- **school:ipca_m:4**: new_keynesian=0.291, monetarist=0.253, pk_sfc=0.234, fiscal_ftpl=0.222
- **school:ipca_m:5**: new_keynesian=0.284, monetarist=0.256, pk_sfc=0.235, fiscal_ftpl=0.225
- **school:ipca_m:6**: new_keynesian=0.281, monetarist=0.259, pk_sfc=0.232, fiscal_ftpl=0.228
- **school:ipca_m:7**: new_keynesian=0.277, monetarist=0.260, fiscal_ftpl=0.233, pk_sfc=0.229
- **school:ipca_m:8**: new_keynesian=0.279, monetarist=0.260, fiscal_ftpl=0.234, pk_sfc=0.226
- **school:ipca_m:9**: new_keynesian=0.282, monetarist=0.260, fiscal_ftpl=0.234, pk_sfc=0.225
- **school:ipca_m:10**: new_keynesian=0.287, monetarist=0.259, fiscal_ftpl=0.230, pk_sfc=0.223
- **school:ipca_m:11**: new_keynesian=0.288, monetarist=0.261, fiscal_ftpl=0.229, pk_sfc=0.222
- **school:ipca_m:12**: new_keynesian=0.283, monetarist=0.263, fiscal_ftpl=0.232, pk_sfc=0.223
- **school:selic:3**: pk_sfc=0.323, new_keynesian=0.309, fiscal_ftpl=0.257, monetarist=0.111
- **school:selic:6**: new_keynesian=0.306, pk_sfc=0.305, fiscal_ftpl=0.219, monetarist=0.170
- **school:selic:12**: new_keynesian=0.316, pk_sfc=0.271, monetarist=0.227, fiscal_ftpl=0.186

## Disagreement (school dispersion)

| target   |   horizon |   std |
|:---------|----------:|------:|
| gdp_qq   |         0 | 0.902 |
| gdp_qq   |         1 | 1     |
| gdp_qq   |         2 | 0.965 |
| gdp_qq   |         3 | 0.941 |
| gdp_qq   |         4 | 0.908 |
| ipca_12m |         3 | 0.29  |
| ipca_12m |         6 | 0.456 |
| ipca_12m |        12 | 0.731 |
| ipca_m   |         0 | 0.1   |
| ipca_m   |         1 | 0.07  |
| ipca_m   |         2 | 0.06  |
| ipca_m   |         3 | 0.057 |
| ipca_m   |         4 | 0.058 |
| ipca_m   |         5 | 0.058 |
| ipca_m   |         6 | 0.059 |
| ipca_m   |         7 | 0.06  |
| ipca_m   |         8 | 0.061 |
| ipca_m   |         9 | 0.061 |
| ipca_m   |        10 | 0.062 |
| ipca_m   |        11 | 0.063 |
| ipca_m   |        12 | 0.063 |
| selic    |         0 | 0.29  |
| selic    |         3 | 0.565 |
| selic    |         6 | 0.859 |
| selic    |        12 | 1.266 |

All four schools have a recorded `REJECTED` terminal state; the ensemble is a
diagnostic synthesis, not a validated PASS. The benchmark ensemble is the
stronger comparator.
