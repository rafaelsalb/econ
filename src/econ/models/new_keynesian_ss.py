"""New Keynesian state-space QPM, card v2.0.0 (specs/new_keynesian_ss.yaml).

Improvement plan, New Keynesian Phase 2: potential output, potential growth,
the output gap and the neutral rate are latent states estimated jointly with
the IS curve, the Phillips curve and the policy rule by maximum likelihood
with the Kalman filter (Kuttner, 1994; Laubach and Williams, 2003; Carabenciov
et al., 2008). The real-time state is the one-sided filtered estimate.

States: [y*, g, gap, gap_{-1}, r*, r*_{-1}]
  y*_t   = y*_{t-1} + g_{t-1} + e1
  g_t    = g_{t-1} + e2                       sd(e2) = SNR_G * sd(e1)
  gap_t  = a1*gap_{t-1} + a2*gap_{t-2} + a3*(r_{t-1} - r*_{t-1}) + e3
  r*_t   = r*_{t-1} + e4                      sd(e4) = SIGMA_RSTAR (calibrated)
Observations:
  y_t    = y*_t + gap_t                        (100 * log IBC-Br)
  pf_t   = c + b1*pf_{t-1} + (1 - b1)*pe_t + f*dfx3_{t-1} + b4*gap_{t-1} + u1
  i_t    = (1 - rho)*(r*_t + target_t) + rho*i_{t-1} + bp*(E_t - target_t)
           + by*gap_{t-1} + u2
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass

import numpy as np
import pandas as pd
from statsmodels.tsa.statespace.mlemodel import MLEModel

from ..config import ESTIMATION_START
from ..targets import month_of
from ..vintage import Panel
from .base import Forecast, validate_rows
from .common import gdp_rows, ipca_rows, selic_rows
from .new_keynesian import _gdp_satellite
from .phase2_common import diagnostics_payload, marked
from .school_common import (
    activity,
    ex_ante_real_rate,
    expectations_path,
    focus_monthly_path,
    free_weight,
    growth,
    targets,
)
from .transforms import sa
from .units import real_rate, to_monthly

START = pd.Period("2006-01", "M")
SNR_G = 0.05
SIGMA_RSTAR = 0.10
VARIANTS = ("R1",)
PARAMS = ["a1", "a2", "a3", "c", "b1", "f", "b4", "rho", "bp", "by",
          "log_s_ystar", "log_s_gap", "log_s_pi", "log_s_i"]
START_VALUES = [1.2, -0.3, -0.02, 0.0, 0.5, 0.01, 0.01, 0.9, 0.1, 0.02,
                np.log(0.3), np.log(0.8), np.log(0.15), np.log(0.3)]


class QPM(MLEModel):
    def __init__(self, endog: pd.DataFrame, exog: pd.DataFrame, restricted: bool = False):
        super().__init__(endog.to_numpy(), k_states=6, k_posdef=4, initialization="approximate_diffuse",
                         loglikelihood_burn=12)
        self.exog_data = exog
        self.restricted = restricted
        n = len(endog)
        self["design"] = np.zeros((3, 6, 1))
        self["obs_intercept"] = np.zeros((3, n))
        self["transition"] = np.zeros((6, 6, 1))
        self["state_intercept"] = np.zeros((6, n))
        sel = np.zeros((6, 4))
        sel[0, 0] = sel[1, 1] = sel[2, 2] = sel[4, 3] = 1.0
        self["selection"] = sel
        self["obs_cov"] = np.zeros((3, 3))
        self["state_cov"] = np.zeros((4, 4))

    @property
    def param_names(self):
        return PARAMS

    @property
    def start_params(self):
        return np.array(START_VALUES)

    def update(self, params, **kwargs):
        params = super().update(params, **kwargs)
        p = dict(zip(PARAMS, params))
        if self.restricted:
            p["b4"] = 0.0
        x = self.exog_data
        # Complex-step derivatives pass complex parameters: every matrix must
        # keep their dtype, or the gradient is silently zero.
        dt = np.result_type(params, float)
        Z = np.zeros((3, 6), dtype=dt)
        Z[0, 0] = Z[0, 2] = 1.0
        Z[1, 3] = p["b4"]
        Z[2, 4] = 1.0 - p["rho"]
        Z[2, 3] = p["by"]
        self["design"] = Z
        d = np.zeros((3, x.shape[0]), dtype=dt)
        d[1] = p["c"] + p["b1"] * x["pf_1"].to_numpy() + (1 - p["b1"]) * x["pe"].to_numpy() \
            + p["f"] * x["dfx3_1"].to_numpy()
        d[2] = (1 - p["rho"]) * x["target"].to_numpy() + p["rho"] * x["i_1"].to_numpy() \
            + p["bp"] * (x["e"].to_numpy() - x["target"].to_numpy())
        self["obs_intercept"] = d
        T = np.zeros((6, 6), dtype=dt)
        T[0, 0] = T[0, 1] = 1.0
        T[1, 1] = 1.0
        T[2, 2], T[2, 3], T[2, 5] = p["a1"], p["a2"], -p["a3"]
        T[3, 2] = 1.0
        T[4, 4] = 1.0
        T[5, 4] = 1.0
        self["transition"] = T
        c = np.zeros((6, x.shape[0]), dtype=dt)
        c[2] = p["a3"] * x["r_1"].to_numpy()
        self["state_intercept"] = c
        s_y = np.exp(p["log_s_ystar"])
        self["state_cov"] = np.diag(np.array(
            [s_y**2, (SNR_G * s_y) ** 2, np.exp(p["log_s_gap"]) ** 2, SIGMA_RSTAR**2], dtype=dt))
        self["obs_cov"] = np.diag(np.array(
            [1e-6, np.exp(p["log_s_pi"]) ** 2, np.exp(p["log_s_i"]) ** 2], dtype=dt))


@dataclass
class SSFit:
    params: dict[str, float]
    tstats: dict[str, float]
    cov: pd.DataFrame
    filtered: pd.DataFrame
    converged: bool
    loglike: float
    data: pd.DataFrame
    resid: pd.DataFrame
    stl: object
    weight: float


def _data(panel: Panel) -> tuple[pd.DataFrame, pd.DataFrame, object]:
    m0 = month_of(panel.origin)
    free = panel.monthly("ipca_free_m")
    stl = sa(free[free.index >= pd.Period(ESTIMATION_START, "M")])
    y = 100.0 * np.log(panel.monthly("ibc_br"))
    idx = pd.period_range(START, m0, freq="M")
    d = pd.DataFrame(index=idx)
    d["y"] = y.reindex(idx)
    d["pf"] = stl.adjusted.reindex(idx)
    d["i"] = panel.monthly("selic_target").reindex(idx)
    focus = panel.monthly("focus_ipca_12m")
    x = pd.DataFrame(index=idx)
    x["pf_1"] = stl.adjusted.shift(1).reindex(idx)
    x["pe"] = to_monthly(focus).reindex(idx)
    x["e"] = focus.reindex(idx)
    x["target"] = targets(idx)
    x["i_1"] = panel.monthly("selic_target").shift(1).reindex(idx)
    x["r_1"] = ex_ante_real_rate(panel).shift(1).reindex(idx)
    dfx = growth(panel.monthly("fx_usdbrl"))
    x["dfx3_1"] = dfx.rolling(3).sum().shift(1).reindex(idx)
    # Exogenous inputs missing at the ragged edge are held at their last value.
    x = x.ffill()
    # An observation whose exogenous inputs are missing is dropped (NaN), not invented.
    d.loc[x["pf_1"].isna(), "pf"] = np.nan
    return d, x, stl


def estimate(panel: Panel, restricted: bool = False) -> SSFit:
    d, x, stl = _data(panel)
    model = QPM(d, x, restricted)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        res = model.fit(disp=False, maxiter=400, method="lbfgs")
    params = dict(zip(PARAMS, np.asarray(res.params, float)))
    if restricted:
        params["b4"] = 0.0
    try:
        cov = pd.DataFrame(np.asarray(res.cov_params()), index=PARAMS, columns=PARAMS)
        se = np.sqrt(np.clip(np.diag(cov.to_numpy()), 0, None))
    except Exception:  # noqa: BLE001
        cov = pd.DataFrame(np.nan, index=PARAMS, columns=PARAMS)
        se = np.full(len(PARAMS), np.nan)
    tstats = {k: (params[k] / s if s and np.isfinite(s) and s > 0 else float("nan")) for k, s in zip(PARAMS, se)}
    filtered = pd.DataFrame(res.filtered_state.T, index=d.index,
                            columns=["ystar", "g", "gap", "gap_1", "rstar", "rstar_1"])
    resid = pd.DataFrame(res.forecasts_error.T, index=d.index, columns=["y", "pf", "i"])
    weight = free_weight(panel.monthly("ipca_m"), panel.monthly("ipca_free_m"), panel.monthly("ipca_admin_m"))
    converged = bool(res.mle_retvals.get("converged", False)) if res.mle_retvals else False
    return SSFit(params, tstats, cov, filtered, converged, float(res.llf), d, resid, stl, weight)


def simulate(panel: Panel, fit: SSFit, last: pd.Period, selic_path: pd.Series | None = None) -> dict:
    m0 = month_of(panel.origin)
    p = fit.params
    expected = expectations_path(panel, last)
    pe = to_monthly(expected)
    dfx = growth(panel.monthly("fx_usdbrl")).dropna()
    state = fit.filtered.loc[m0]
    gap = {m0 - 1: float(state["gap_1"]), m0: float(state["gap"])}
    rstar = float(state["rstar"])
    pf = {t: float(v) for t, v in fit.stl.adjusted.items() if t <= m0 - 1}
    i = {m0: float(panel.monthly("selic_target").loc[m0])}
    r = {m0: float(real_rate(i[m0], float(expected[m0])))}
    # m0's free inflation is not yet published: the Phillips curve gives it.
    for t in pd.period_range(m0, last, freq="M"):
        if t > m0:
            gap[t] = p["a1"] * gap[t - 1] + p["a2"] * gap[t - 2] + p["a3"] * (r[t - 1] - rstar)
            target = float(targets(pd.PeriodIndex([t]))[t])
            if selic_path is not None and t in selic_path.index:
                i[t] = float(selic_path.loc[t])
            else:
                i[t] = ((1 - p["rho"]) * (rstar + target) + p["rho"] * i[t - 1]
                        + p["bp"] * (float(expected[t]) - target) + p["by"] * gap[t - 1])
            r[t] = float(real_rate(i[t], float(expected[t])))
        dfx3 = sum(float(dfx.loc[t - k]) if t - k in dfx.index else 0.0 for k in (1, 2, 3))
        pf[t] = (p["c"] + p["b1"] * pf[t - 1] + (1 - p["b1"]) * pe[t]
                 + p["f"] * dfx3 + p["b4"] * gap[t - 1])
    idx = pd.period_range(m0, last, freq="M")
    free_nsa = fit.stl.reseasonalise(pd.Series({t: pf[t] for t in idx}))
    admin = focus_monthly_path(panel, "focus_ipca_admin_annual", panel.monthly("ipca_admin_m"), last)
    return {
        "headline": fit.weight * free_nsa + (1 - fit.weight) * admin.loc[idx],
        "selic": pd.Series({t: i[t] for t in idx}),
    }


class NewKeynesianSS:
    model_id = "new_keynesian_ss"
    school = "new_keynesian"
    restricted = False

    def __init__(self, variant: str = "R1"):
        if variant not in VARIANTS:
            raise ValueError(f"unknown variant {variant}")
        self.variant = variant

    def diagnostics(self, panel: Panel) -> dict:
        fit = estimate(panel, self.restricted)
        names = {"is": ["a1", "a2", "a3"], "pc": ["c", "b1", "f", "b4"], "rule": ["rho", "bp", "by"]}
        keymap = {"a1": "gap_1", "a2": "gap_2", "a3": "rr", "c": "const", "b1": "pi_1", "f": "dfx3_1",
                  "b4": "gap_1", "rho": "i_lag", "bp": "pi_gap", "by": "gap_1"}
        sample = fit.data.dropna(how="all")
        equations = {}
        for block, keys in names.items():
            resid_col = {"is": "y", "pc": "pf", "rule": "i"}[block]
            equations[block] = {
                "params": pd.Series({keymap[k]: fit.params[k] for k in keys}),
                "tstats": pd.Series({keymap[k]: fit.tstats[k] for k in keys}),
                "cov": fit.cov.loc[keys, keys].rename(index=keymap, columns=keymap),
                "resid": fit.resid[resid_col].dropna(),
                "rsquared": float("nan"),
                "condition": float("nan"),
            }
        rho = fit.params["rho"]
        return diagnostics_payload(
            panel, variant=self.variant, equations=equations, sample=sample,
            extra={
                "converged": fit.converged,
                "loglike": fit.loglike,
                "rstar": float(fit.filtered["rstar"].iloc[-1]),
                "potential_growth_annual": float(12 * fit.filtered["g"].iloc[-1]),
                "gap": float(fit.filtered["gap"].iloc[-1]),
                "taylor_long_run": float(fit.params["bp"] / (1 - rho)) if rho < 1 else None,
                "restricted": self.restricted,
            },
        )

    def forecast(self, panel: Panel, selic_path: pd.Series | None = None) -> list[Forecast]:
        fit = estimate(panel, self.restricted)
        m0 = month_of(panel.origin)
        paths = simulate(panel, fit, m0 + 14, selic_path)
        idx = pd.period_range(m0, m0 + 12, freq="M")
        rows = ipca_rows(paths["headline"].loc[idx], panel.monthly("ipca_m"), panel.origin)
        gdp = panel.quarterly("gdp_qq")
        rows += marked(gdp_rows(_gdp_satellite(panel), panel.origin, float(gdp.iloc[-1])),
                       "satellite_bridge; shared with ibc_bridge")
        rows += selic_rows(paths["selic"], panel.origin, float(panel.monthly("selic_target").iloc[-1]))
        return validate_rows(rows, self.model_id)


class NewKeynesianSSRestricted(NewKeynesianSS):
    model_id = "new_keynesian_ss_restricted"
    restricted = True
