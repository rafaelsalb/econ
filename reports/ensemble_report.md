# Ensemble and disagreement — validation window

Validation end: 2019-12-31. Performance rows use expanding-window
weights from outcomes published by each origin. The weights listed below
are fitted on the whole window, for use after it.

## Ensemble scoreboard

| model_id                | method           | target   |   horizon |   n |   rmse |   theil_u |   mz_slope_p |   focus_ratio |
|:------------------------|:-----------------|:---------|----------:|----:|-------:|----------:|-------------:|--------------:|
| ensemble_combined_perf  | expanding-window | gdp_qq   |         0 | 120 |  0.855 |     0.749 |        0.5   |         1.04  |
| ensemble_combined_equal | equal            | gdp_qq   |         0 | 120 |  0.86  |     0.753 |        0.616 |         1.046 |
| ensemble_school_perf    | expanding-window | gdp_qq   |         0 | 120 |  0.891 |     0.78  |        0.847 |         1.084 |
| ensemble_school_equal   | equal            | gdp_qq   |         0 | 120 |  0.897 |     0.786 |        0.94  |         1.091 |
| ensemble_combined_equal | equal            | gdp_qq   |         1 | 117 |  0.987 |     0.878 |        0.962 |         1.163 |
| ensemble_combined_perf  | expanding-window | gdp_qq   |         1 | 117 |  0.995 |     0.884 |        0.873 |         1.171 |
| ensemble_school_equal   | equal            | gdp_qq   |         1 | 117 |  1.109 |     0.985 |        0.752 |         1.306 |
| ensemble_school_perf    | expanding-window | gdp_qq   |         1 | 117 |  1.119 |     0.994 |        0.621 |         1.318 |
| ensemble_combined_equal | equal            | gdp_qq   |         2 | 114 |  1.043 |     0.859 |        0.499 |         1.144 |
| ensemble_combined_perf  | expanding-window | gdp_qq   |         2 | 114 |  1.05  |     0.865 |        0.431 |         1.152 |
| ensemble_school_perf    | expanding-window | gdp_qq   |         2 | 114 |  1.15  |     0.947 |        0.458 |         1.261 |
| ensemble_school_equal   | equal            | gdp_qq   |         2 | 114 |  1.153 |     0.95  |        0.437 |         1.265 |
| ensemble_combined_equal | equal            | gdp_qq   |         3 | 111 |  1.09  |     0.827 |        0.366 |         1.127 |
| ensemble_combined_perf  | expanding-window | gdp_qq   |         3 | 111 |  1.099 |     0.834 |        0.379 |         1.136 |
| ensemble_school_perf    | expanding-window | gdp_qq   |         3 | 111 |  1.173 |     0.89  |        0.38  |         1.212 |
| ensemble_school_equal   | equal            | gdp_qq   |         3 | 111 |  1.177 |     0.893 |        0.374 |         1.217 |
| ensemble_combined_equal | equal            | gdp_qq   |         4 | 108 |  1.122 |     0.836 |        0.221 |         1.09  |
| ensemble_combined_perf  | expanding-window | gdp_qq   |         4 | 108 |  1.132 |     0.843 |        0.249 |         1.099 |
| ensemble_school_perf    | expanding-window | gdp_qq   |         4 | 108 |  1.202 |     0.895 |        0.256 |         1.167 |
| ensemble_school_equal   | equal            | gdp_qq   |         4 | 108 |  1.207 |     0.899 |        0.25  |         1.173 |
| ensemble_combined_equal | equal            | ipca_12m |         3 | 117 |  0.773 |     0.611 |        0.448 |         1.029 |
| ensemble_combined_perf  | expanding-window | ipca_12m |         3 | 117 |  0.78  |     0.617 |        0.381 |         1.038 |
| ensemble_school_perf    | expanding-window | ipca_12m |         3 | 117 |  0.82  |     0.649 |        0.524 |         1.092 |
| ensemble_school_equal   | equal            | ipca_12m |         3 | 117 |  0.826 |     0.653 |        0.484 |         1.099 |
| ensemble_combined_equal | equal            | ipca_12m |         6 | 114 |  1.204 |     0.505 |        0.588 |         1.09  |
| ensemble_combined_perf  | expanding-window | ipca_12m |         6 | 114 |  1.209 |     0.507 |        0.41  |         1.095 |
| ensemble_school_perf    | expanding-window | ipca_12m |         6 | 114 |  1.214 |     0.509 |        0.373 |         1.099 |
| ensemble_school_equal   | equal            | ipca_12m |         6 | 114 |  1.223 |     0.513 |        0.345 |         1.107 |
| ensemble_school_perf    | expanding-window | ipca_12m |        12 | 108 |  1.845 |     0.474 |        0.372 |         1.018 |
| ensemble_school_equal   | equal            | ipca_12m |        12 | 108 |  1.861 |     0.478 |        0.298 |         1.027 |
| ensemble_combined_equal | equal            | ipca_12m |        12 | 108 |  1.912 |     0.491 |        0.928 |         1.055 |
| ensemble_combined_perf  | expanding-window | ipca_12m |        12 | 108 |  1.93  |     0.496 |        0.813 |         1.065 |
| ensemble_combined_perf  | expanding-window | ipca_m   |         0 | 120 |  0.247 |     0.889 |        0.63  |         0.983 |
| ensemble_combined_equal | equal            | ipca_m   |         0 | 120 |  0.251 |     0.904 |        0.638 |         1     |
| ensemble_school_perf    | expanding-window | ipca_m   |         0 | 120 |  0.276 |     0.991 |        0.096 |         1.097 |
| ensemble_school_equal   | equal            | ipca_m   |         0 | 120 |  0.278 |     1.001 |        0.085 |         1.107 |
| ensemble_combined_perf  | expanding-window | ipca_m   |         1 | 119 |  0.275 |     0.75  |        0.765 |         1.02  |
| ensemble_combined_equal | equal            | ipca_m   |         1 | 119 |  0.276 |     0.754 |        0.823 |         1.025 |
| ensemble_school_perf    | expanding-window | ipca_m   |         1 | 119 |  0.289 |     0.788 |        0.061 |         1.071 |
| ensemble_school_equal   | equal            | ipca_m   |         1 | 119 |  0.291 |     0.794 |        0.052 |         1.08  |
| ensemble_combined_equal | equal            | ipca_m   |         2 | 118 |  0.28  |     0.724 |        0.955 |         0.991 |
| ensemble_combined_perf  | expanding-window | ipca_m   |         2 | 118 |  0.281 |     0.725 |        0.741 |         0.992 |
| ensemble_school_perf    | expanding-window | ipca_m   |         2 | 118 |  0.293 |     0.756 |        0.055 |         1.035 |
| ensemble_school_equal   | equal            | ipca_m   |         2 | 118 |  0.294 |     0.76  |        0.049 |         1.04  |
| ensemble_combined_perf  | expanding-window | ipca_m   |         3 | 117 |  0.291 |     0.688 |        0.642 |         0.998 |
| ensemble_combined_equal | equal            | ipca_m   |         3 | 117 |  0.291 |     0.689 |        0.899 |         0.999 |
| ensemble_school_perf    | expanding-window | ipca_m   |         3 | 117 |  0.301 |     0.713 |        0.04  |         1.033 |
| ensemble_school_equal   | equal            | ipca_m   |         3 | 117 |  0.302 |     0.716 |        0.037 |         1.038 |
| ensemble_combined_perf  | expanding-window | ipca_m   |         4 | 116 |  0.296 |     0.645 |        0.655 |         0.989 |
| ensemble_combined_equal | equal            | ipca_m   |         4 | 116 |  0.298 |     0.65  |        0.846 |         0.996 |
| ensemble_school_perf    | expanding-window | ipca_m   |         4 | 116 |  0.302 |     0.66  |        0.046 |         1.012 |
| ensemble_school_equal   | equal            | ipca_m   |         4 | 116 |  0.304 |     0.663 |        0.043 |         1.017 |
| ensemble_combined_perf  | expanding-window | ipca_m   |         5 | 115 |  0.298 |     0.65  |        0.697 |         0.965 |
| ensemble_combined_equal | equal            | ipca_m   |         5 | 115 |  0.299 |     0.654 |        0.926 |         0.97  |
| ensemble_school_perf    | expanding-window | ipca_m   |         5 | 115 |  0.305 |     0.666 |        0.056 |         0.988 |
| ensemble_school_equal   | equal            | ipca_m   |         5 | 115 |  0.306 |     0.668 |        0.055 |         0.991 |
| ensemble_combined_perf  | expanding-window | ipca_m   |         6 | 114 |  0.296 |     0.652 |        0.694 |         0.944 |
| ensemble_combined_equal | equal            | ipca_m   |         6 | 114 |  0.298 |     0.656 |        0.922 |         0.951 |
| ensemble_school_perf    | expanding-window | ipca_m   |         6 | 114 |  0.301 |     0.664 |        0.085 |         0.962 |
| ensemble_school_equal   | equal            | ipca_m   |         6 | 114 |  0.302 |     0.665 |        0.087 |         0.964 |
| ensemble_combined_perf  | expanding-window | ipca_m   |         7 | 113 |  0.291 |     0.685 |        0.883 |         0.929 |
| ensemble_combined_equal | equal            | ipca_m   |         7 | 113 |  0.293 |     0.688 |        0.897 |         0.934 |
| ensemble_school_perf    | expanding-window | ipca_m   |         7 | 113 |  0.297 |     0.697 |        0.107 |         0.946 |
| ensemble_school_equal   | equal            | ipca_m   |         7 | 113 |  0.297 |     0.698 |        0.107 |         0.948 |
| ensemble_combined_equal | equal            | ipca_m   |         8 | 112 |  0.287 |     0.749 |        0.79  |         0.92  |
| ensemble_combined_perf  | expanding-window | ipca_m   |         8 | 112 |  0.287 |     0.75  |        0.992 |         0.921 |
| ensemble_school_perf    | expanding-window | ipca_m   |         8 | 112 |  0.294 |     0.769 |        0.119 |         0.945 |
| ensemble_school_equal   | equal            | ipca_m   |         8 | 112 |  0.294 |     0.769 |        0.122 |         0.945 |
| ensemble_combined_equal | equal            | ipca_m   |         9 | 111 |  0.291 |     0.786 |        0.929 |         0.935 |
| ensemble_combined_perf  | expanding-window | ipca_m   |         9 | 111 |  0.292 |     0.789 |        0.762 |         0.938 |
| ensemble_school_perf    | expanding-window | ipca_m   |         9 | 111 |  0.302 |     0.817 |        0.13  |         0.972 |
| ensemble_school_equal   | equal            | ipca_m   |         9 | 111 |  0.303 |     0.819 |        0.129 |         0.974 |
| ensemble_combined_equal | equal            | ipca_m   |        10 | 110 |  0.292 |     0.785 |        0.755 |         0.94  |
| ensemble_combined_perf  | expanding-window | ipca_m   |        10 | 110 |  0.292 |     0.785 |        0.65  |         0.94  |
| ensemble_school_perf    | expanding-window | ipca_m   |        10 | 110 |  0.3   |     0.806 |        0.145 |         0.965 |
| ensemble_school_equal   | equal            | ipca_m   |        10 | 110 |  0.301 |     0.807 |        0.14  |         0.967 |
| ensemble_combined_perf  | expanding-window | ipca_m   |        11 | 109 |  0.296 |     0.771 |        0.464 |         0.954 |
| ensemble_combined_equal | equal            | ipca_m   |        11 | 109 |  0.297 |     0.772 |        0.528 |         0.956 |
| ensemble_school_perf    | expanding-window | ipca_m   |        11 | 109 |  0.302 |     0.787 |        0.168 |         0.974 |
| ensemble_school_equal   | equal            | ipca_m   |        11 | 109 |  0.303 |     0.788 |        0.166 |         0.975 |
| ensemble_combined_equal | equal            | ipca_m   |        12 | 108 |  0.308 |     0.783 |        0.521 |         0.986 |
| ensemble_combined_perf  | expanding-window | ipca_m   |        12 | 108 |  0.309 |     0.783 |        0.494 |         0.986 |
| ensemble_school_perf    | expanding-window | ipca_m   |        12 | 108 |  0.32  |     0.813 |        0.139 |         1.023 |
| ensemble_school_equal   | equal            | ipca_m   |        12 | 108 |  0.322 |     0.818 |        0.124 |         1.03  |
| ensemble_combined_perf  | expanding-window | selic    |         3 | 117 |  0.725 |     0.835 |        0.614 |         1.432 |
| ensemble_combined_equal | equal            | selic    |         3 | 117 |  0.851 |     0.981 |        0.503 |         1.682 |
| ensemble_school_perf    | expanding-window | selic    |         3 | 117 |  0.94  |     1.083 |        0.625 |         1.858 |
| ensemble_school_equal   | equal            | selic    |         3 | 117 |  0.959 |     1.105 |        0.583 |         1.895 |
| ensemble_combined_perf  | expanding-window | selic    |         6 | 114 |  1.484 |     0.918 |        0.822 |         1.446 |
| ensemble_combined_equal | equal            | selic    |         6 | 114 |  1.56  |     0.965 |        0.919 |         1.521 |
| ensemble_school_equal   | equal            | selic    |         6 | 114 |  1.736 |     1.074 |        0.324 |         1.692 |
| ensemble_school_perf    | expanding-window | selic    |         6 | 114 |  1.776 |     1.098 |        0.267 |         1.731 |
| ensemble_combined_equal | equal            | selic    |        12 | 108 |  2.748 |     0.958 |        0.409 |         1.36  |
| ensemble_combined_perf  | expanding-window | selic    |        12 | 108 |  2.777 |     0.968 |        0.372 |         1.374 |
| ensemble_school_equal   | equal            | selic    |        12 | 108 |  3.011 |     1.049 |        0.201 |         1.49  |
| ensemble_school_perf    | expanding-window | selic    |        12 | 108 |  3.138 |     1.093 |        0.169 |         1.553 |

## School weights fitted on the whole window

- **school:gdp_qq:0**: new_keynesian=0.292, fiscal_ftpl=0.290, monetarist=0.243, pk_sfc=0.176
- **school:gdp_qq:1**: new_keynesian=0.274, fiscal_ftpl=0.272, pk_sfc=0.242, monetarist=0.213
- **school:gdp_qq:2**: pk_sfc=0.267, new_keynesian=0.266, fiscal_ftpl=0.259, monetarist=0.207
- **school:gdp_qq:3**: pk_sfc=0.274, new_keynesian=0.262, fiscal_ftpl=0.253, monetarist=0.212
- **school:gdp_qq:4**: pk_sfc=0.277, new_keynesian=0.263, fiscal_ftpl=0.250, monetarist=0.211
- **school:ipca_12m:3**: new_keynesian=0.320, fiscal_ftpl=0.269, monetarist=0.224, pk_sfc=0.187
- **school:ipca_12m:6**: new_keynesian=0.308, fiscal_ftpl=0.294, monetarist=0.233, pk_sfc=0.164
- **school:ipca_12m:12**: fiscal_ftpl=0.337, new_keynesian=0.289, monetarist=0.225, pk_sfc=0.149
- **school:ipca_m:0**: new_keynesian=0.327, fiscal_ftpl=0.236, monetarist=0.220, pk_sfc=0.218
- **school:ipca_m:1**: new_keynesian=0.319, fiscal_ftpl=0.239, monetarist=0.237, pk_sfc=0.204
- **school:ipca_m:2**: new_keynesian=0.304, fiscal_ftpl=0.254, monetarist=0.230, pk_sfc=0.212
- **school:ipca_m:3**: new_keynesian=0.300, fiscal_ftpl=0.256, monetarist=0.236, pk_sfc=0.208
- **school:ipca_m:4**: new_keynesian=0.294, fiscal_ftpl=0.258, monetarist=0.242, pk_sfc=0.205
- **school:ipca_m:5**: new_keynesian=0.287, fiscal_ftpl=0.260, monetarist=0.244, pk_sfc=0.209
- **school:ipca_m:6**: new_keynesian=0.283, fiscal_ftpl=0.262, monetarist=0.242, pk_sfc=0.214
- **school:ipca_m:7**: new_keynesian=0.279, fiscal_ftpl=0.266, monetarist=0.234, pk_sfc=0.221
- **school:ipca_m:8**: new_keynesian=0.279, fiscal_ftpl=0.264, monetarist=0.241, pk_sfc=0.217
- **school:ipca_m:9**: new_keynesian=0.292, fiscal_ftpl=0.263, monetarist=0.233, pk_sfc=0.211
- **school:ipca_m:10**: new_keynesian=0.294, fiscal_ftpl=0.262, monetarist=0.237, pk_sfc=0.208
- **school:ipca_m:11**: new_keynesian=0.289, fiscal_ftpl=0.262, monetarist=0.238, pk_sfc=0.210
- **school:ipca_m:12**: new_keynesian=0.314, fiscal_ftpl=0.253, monetarist=0.232, pk_sfc=0.200
- **school:selic:3**: new_keynesian=0.321, pk_sfc=0.321, fiscal_ftpl=0.207, monetarist=0.150
- **school:selic:6**: new_keynesian=0.307, pk_sfc=0.305, monetarist=0.210, fiscal_ftpl=0.177
- **school:selic:12**: new_keynesian=0.305, pk_sfc=0.293, monetarist=0.250, fiscal_ftpl=0.153

## Disagreement (school dispersion)

| target   |   horizon |   std |
|:---------|----------:|------:|
| gdp_qq   |         0 | 0.357 |
| gdp_qq   |         1 | 0.312 |
| gdp_qq   |         2 | 0.235 |
| gdp_qq   |         3 | 0.196 |
| gdp_qq   |         4 | 0.18  |
| ipca_12m |         3 | 0.294 |
| ipca_12m |         6 | 0.469 |
| ipca_12m |        12 | 0.708 |
| ipca_m   |         0 | 0.093 |
| ipca_m   |         1 | 0.087 |
| ipca_m   |         2 | 0.087 |
| ipca_m   |         3 | 0.083 |
| ipca_m   |         4 | 0.084 |
| ipca_m   |         5 | 0.08  |
| ipca_m   |         6 | 0.079 |
| ipca_m   |         7 | 0.078 |
| ipca_m   |         8 | 0.078 |
| ipca_m   |         9 | 0.082 |
| ipca_m   |        10 | 0.084 |
| ipca_m   |        11 | 0.083 |
| ipca_m   |        12 | 0.076 |
| selic    |         0 | 0.231 |
| selic    |         3 | 0.377 |
| selic    |         6 | 0.554 |
| selic    |        12 | 0.983 |

School states: `fiscal_ftpl` is `REJECTED`, `monetarist` is `UNESTIMABLE`, `new_keynesian` is `REJECTED`, `pk_sfc` is `REJECTED`.
The ensemble is a diagnostic synthesis, not a validated forecast.
