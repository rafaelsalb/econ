"""Shared seasonal treatment for every model (improvement plan A1).

Everything here is real-time by construction: a function sees only the series
it is given, and callers pass the as-of slice from `Panel`. Seasonal
adjustment is re-estimated at every origin; nothing is fitted on later data.

A model that works on adjusted data must hand back forecasts in the scored
definition. Monthly IPCA is scored unadjusted, so the projected seasonal
component is added back (`STLAdjustment.reseasonalise`).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.tsa.seasonal import STL


def _period_length(index: pd.PeriodIndex) -> int:
    freq = index.freqstr[0]
    if freq == "M":
        return 12
    if freq == "Q":
        return 4
    raise ValueError(f"no seasonal period for frequency {index.freqstr}")


def season_of(index: pd.PeriodIndex) -> np.ndarray:
    """Month (1..12) or quarter (1..4) of each period."""
    return index.month if _period_length(index) == 12 else index.quarter


def seasonal_dummies(index: pd.PeriodIndex, prefix: str = "s") -> pd.DataFrame:
    """Indicator columns for every season but the first.

    Use alongside a constant. Columns are named `s2`..`s12` (or `s2`..`s4`).
    """
    n = _period_length(index)
    season = season_of(index)
    cols = {f"{prefix}{k}": (season == k).astype(float) for k in range(2, n + 1)}
    return pd.DataFrame(cols, index=index)


def centred_seasonal_dummies(index: pd.PeriodIndex, prefix: str = "s") -> pd.DataFrame:
    """Seasonal contrasts that sum to zero over a year.

    Season k (k >= 2) gets 1, the first season gets -1 in every column. The
    constant then keeps its meaning as the annual mean, so a model can hold
    the seasonal effect at its estimated profile when forecasting.
    """
    n = _period_length(index)
    season = season_of(index)
    cols = {}
    for k in range(2, n + 1):
        cols[f"{prefix}{k}"] = np.where(season == k, 1.0, np.where(season == 1, -1.0, 0.0))
    return pd.DataFrame(cols, index=index)


def seasonal_effects(params: pd.Series, n: int, prefix: str = "s") -> dict[int, float]:
    """Each season's effect from centred-dummy coefficients (they sum to zero)."""
    effects = {k: float(params.get(f"{prefix}{k}", 0.0)) for k in range(2, n + 1)}
    effects[1] = -sum(effects.values())
    return effects


@dataclass
class STLAdjustment:
    """An STL decomposition estimated on the data available at one origin."""

    observed: pd.Series
    adjusted: pd.Series
    seasonal: pd.Series
    years: int = 3

    @property
    def period(self) -> int:
        return _period_length(self.observed.index)

    def factor(self, p: pd.Period) -> float:
        """Projected seasonal component for any period.

        The mean of the last `years` estimated components for the same season:
        STL's seasonal evolves slowly, and the newest cycle is the noisiest.
        """
        same = self.seasonal[season_of(self.seasonal.index) == season_of(pd.PeriodIndex([p]))[0]]
        return float(same.iloc[-self.years :].mean())

    def reseasonalise(self, path: pd.Series) -> pd.Series:
        """Add the projected seasonal component back to an adjusted path."""
        return pd.Series(
            [float(v) + self.factor(p) for p, v in path.items()], index=path.index
        )


def sa(series: pd.Series, method: str = "stl", robust: bool = True, years: int = 3) -> STLAdjustment:
    """Seasonally adjust an as-of series, re-estimated on exactly this sample.

    `method="stl"` is the only option: X-13ARIMA-SEATS needs an external binary
    and a dependency sign-off. The decomposition is additive, which suits
    rates such as monthly inflation; take logs first for levels.
    """
    if method != "stl":
        raise ValueError(f"unsupported seasonal adjustment method {method!r}")
    s = series.dropna().astype(float)
    period = _period_length(s.index)
    if len(s) < 3 * period:
        raise ValueError(f"STL needs at least {3 * period} observations, got {len(s)}")
    res = STL(s.to_numpy(), period=period, robust=robust).fit()
    seasonal = pd.Series(res.seasonal, index=s.index)
    return STLAdjustment(observed=s, adjusted=s - seasonal, seasonal=seasonal, years=years)


def seasonality_pvalue(series: pd.Series) -> float:
    """F-test that every season has the same mean (p-value).

    A large p-value means no detectable calendar pattern: the success test in
    the plans for adjusted data and for residuals.
    """
    s = series.dropna().astype(float)
    n = _period_length(s.index)
    if len(s) < 2 * n + 2:
        return float("nan")
    X = sm.add_constant(seasonal_dummies(s.index), has_constant="add")
    res = sm.OLS(s.to_numpy(), X.to_numpy()).fit()
    restriction = np.zeros((n - 1, n))
    restriction[:, 1:] = np.eye(n - 1)
    return float(res.f_test(restriction).pvalue)
