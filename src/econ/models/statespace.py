"""Shared state-space toolkit (improvement plan A9).

One wrapper around statsmodels' unobserved-components models, so that every
latent variable (a neutral rate, trend inflation, an output gap) is estimated
the same way: on the as-of sample only, with a documented initialisation, a
convergence check, and the one-sided (filtered) estimate, never the two-sided
smoothed one, as the real-time value.
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass

import numpy as np
import pandas as pd
from statsmodels.tsa.statespace.structural import UnobservedComponents


class StateSpaceError(RuntimeError):
    pass


@dataclass
class LatentFit:
    filtered: pd.Series
    filtered_sd: pd.Series
    params: dict[str, float]
    converged: bool
    loglike: float
    signal_to_noise: float

    @property
    def last(self) -> float:
        return float(self.filtered.iloc[-1])


def _fit(model, maxiter: int = 200):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        res = model.fit(disp=False, maxiter=maxiter, method="lbfgs")
    return res


def local_level(
    y: pd.Series,
    min_obs: int = 36,
    snr_bounds: tuple[float, float] = (1e-4, 10.0),
) -> LatentFit:
    """Random-walk level plus noise, filtered one-sided.

    Initialisation is diffuse (exact diffuse filter). The level's variance
    ratio to the noise variance is reported; a fit that did not converge, or
    whose ratio sits on a bound, is flagged rather than silently used.
    """
    s = y.dropna().astype(float)
    if len(s) < min_obs:
        raise StateSpaceError(f"local level needs {min_obs} observations, got {len(s)}")
    model = UnobservedComponents(s.to_numpy(), level="llevel")
    res = _fit(model)
    params = dict(zip(model.param_names, np.asarray(res.params, dtype=float)))
    irregular = params.get("sigma2.irregular", np.nan)
    level = params.get("sigma2.level", np.nan)
    snr = float(level / irregular) if irregular and irregular > 0 else float("inf")
    converged = bool(res.mle_retvals.get("converged", False)) if res.mle_retvals else False
    filtered = pd.Series(res.filtered_state[0], index=s.index)
    sd = pd.Series(np.sqrt(np.maximum(res.filtered_state_cov[0, 0], 0.0)), index=s.index)
    lo, hi = snr_bounds
    if not np.isfinite(snr) or snr < lo or snr > hi:
        converged = False
    return LatentFit(
        filtered=filtered,
        filtered_sd=sd,
        params=params,
        converged=converged,
        loglike=float(res.llf),
        signal_to_noise=snr,
    )


def local_linear_trend(y: pd.Series, min_obs: int = 48) -> LatentFit:
    """Random-walk level with a random-walk slope (trend growth), one-sided."""
    s = y.dropna().astype(float)
    if len(s) < min_obs:
        raise StateSpaceError(f"local linear trend needs {min_obs} observations, got {len(s)}")
    model = UnobservedComponents(s.to_numpy(), level="lltrend")
    res = _fit(model)
    params = dict(zip(model.param_names, np.asarray(res.params, dtype=float)))
    converged = bool(res.mle_retvals.get("converged", False)) if res.mle_retvals else False
    filtered = pd.Series(res.filtered_state[0], index=s.index)
    sd = pd.Series(np.sqrt(np.maximum(res.filtered_state_cov[0, 0], 0.0)), index=s.index)
    irregular = params.get("sigma2.irregular", np.nan)
    level = params.get("sigma2.level", np.nan)
    snr = float(level / irregular) if irregular and irregular > 0 else float("inf")
    return LatentFit(filtered, sd, params, converged, float(res.llf), snr)
