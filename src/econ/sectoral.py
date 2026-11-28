"""PK Phase 2: sectoral financial balances (specs/pk_sfc.plan.md).

Godley's three balances, in % of GDP over twelve months: government
(`-nominal_balance_12m`), rest of the world (`-current_account_12m_gdp`) and
the domestic private sector, which is the residual of the identity and so
makes the three sum to zero by construction. The pre-registered claim
(docs/PREREGISTRATION.md, 2026-11-28 c) is Godley's: private-sector deficits
precede slower growth. It is tested in sample and with real-time forecasts.
Outcomes are joined only in `_outcomes`, for scoring.
"""

from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd
import statsmodels.api as sm

from .evaluate import clark_west
from .ingest import load_observations
from .vintage import Panel

AS_OF = date(2019, 12, 31)
START_Q = pd.Period("2004Q1", "Q")
ORIGINS = pd.period_range("2010Q1", "2019Q4", freq="Q")
T_THRESHOLD = 1.65
CW_ALPHA = 0.10
H = 4


def balances(panel: Panel) -> pd.DataFrame:
    """Quarter-end twelve-month balances, % of GDP, surplus positive."""
    gov = -panel.monthly("nominal_balance_12m")
    row = -panel.monthly("current_account_12m_gdp")
    m = pd.concat([gov.rename("government"), row.rename("rest_of_world")], axis=1).dropna()
    m["private"] = -(m["government"] + m["rest_of_world"])
    q = m.groupby(m.index.asfreq("Q")).last()
    complete = m.groupby(m.index.asfreq("Q")).size() == 3
    return q[complete]


def growth4(gdp_sa: pd.Series) -> pd.Series:
    """Four-quarter growth of the SA volume index, %."""
    return 100.0 * (gdp_sa / gdp_sa.shift(4) - 1.0)


def in_sample(obs: pd.DataFrame | None = None) -> dict:
    """z_{t+4} = a + b z_t + c private_t, 2004-2019, HAC errors."""
    panel = Panel.build(AS_OF, obs if obs is not None else load_observations())
    z = growth4(panel.quarterly("gdp_sa"))
    b = balances(panel)
    df = pd.concat([z.shift(-H).rename("lead"), z.rename("z"), b["private"]], axis=1).dropna()
    df = df[df.index >= START_Q]
    res = sm.OLS(df["lead"], sm.add_constant(df[["z", "private"]])).fit(
        cov_type="HAC", cov_kwds={"maxlags": H}, use_t=True
    )
    return {"n": int(res.nobs), "coef": float(res.params["private"]), "tstat": float(res.tvalues["private"])}


LAST_TARGET = pd.Period("2019Q4", "Q")


def _outcomes(obs: pd.DataFrame) -> pd.Series:
    """Final-vintage four-quarter growth, scoring only, purged after 2019Q4.

    2019Q4 GDP is published in 2020Q1, so the panel is built then; no target
    inside the read lockbox (2020 onwards) is scored.
    """
    z = growth4(Panel.build(date(2020, 3, 31), obs).quarterly("gdp_sa"))
    return z[z.index <= LAST_TARGET]


def real_time(obs: pd.DataFrame | None = None) -> pd.DataFrame:
    """Direct four-quarter-ahead forecasts at each quarter-end origin."""
    obs = obs if obs is not None else load_observations()
    rows = []
    for q in ORIGINS:
        origin = q.end_time.date()
        panel = Panel.build(origin, obs)
        z = growth4(panel.quarterly("gdp_sa"))
        b = balances(panel)["private"]
        last = z.dropna().index[-1]
        if last not in b.index:
            continue
        hist = pd.concat([z.shift(-H).rename("lead"), z.rename("z"), b.rename("private")], axis=1)
        hist = hist[(hist.index >= START_Q) & (hist.index + H <= last)].dropna()
        restricted = sm.OLS(hist["lead"], sm.add_constant(hist[["z"]])).fit()
        full = sm.OLS(hist["lead"], sm.add_constant(hist[["z", "private"]])).fit()
        rows.append({
            "origin": origin,
            "target_quarter": str(last + H),
            "restricted": float(restricted.params["const"] + restricted.params["z"] * z[last]),
            "full": float(full.params["const"] + full.params["z"] * z[last] + full.params["private"] * b[last]),
        })
    out = pd.DataFrame(rows)
    actual = _outcomes(obs)
    out["realized"] = [float(actual.get(pd.Period(t, "Q"), np.nan)) for t in out["target_quarter"]]
    return out.dropna()


def report(obs: pd.DataFrame | None = None) -> dict:
    obs = obs if obs is not None else load_observations()
    ins = in_sample(obs)
    rt = real_time(obs)
    e_r = (rt["restricted"] - rt["realized"]).to_numpy()
    e_f = (rt["full"] - rt["realized"]).to_numpy()
    stat, p = clark_west(e_r, e_f, rt["restricted"].to_numpy(), rt["full"].to_numpy(), H)
    sums = balances(Panel.build(AS_OF, obs)).sum(axis=1).abs().max()
    return {
        "in_sample": ins,
        "real_time": {"n": int(len(rt)), "rmse_ratio": float(np.sqrt(np.mean(e_f**2)) / np.sqrt(np.mean(e_r**2))),
                      "cw_stat": stat, "cw_p": p},
        "balances_sum_to_zero_max_abs": float(sums),
        "claim_supported": bool(ins["coef"] > 0 and ins["tstat"] > T_THRESHOLD and np.isfinite(p) and p < CW_ALPHA),
        "note": "The private balance is the identity's residual; the zero sum holds by construction.",
    }


SPLIT_YEARS = (2004, 2009)


def household_split(obs: pd.DataFrame | None = None) -> pd.DataFrame:
    """Annual household and firm balances, % of GDP (descriptive; pre-registered 2026-11-28 d).

    Households: disposable income - consumption - gross capital formation
    (IBGE table 1196, which ends in 2009). Firms: the private balance minus
    households. Nine years of data at best support no test.
    """
    panel = Panel.build(AS_OF, obs if obs is not None else load_observations())
    yd = panel.monthly("household_income_nominal")
    yd_year = (yd.groupby(yd.index.year).mean() * 12)[yd.groupby(yd.index.year).size() == 12]
    c = panel.quarterly("consumption_nominal")
    gdp = panel.quarterly("gdp_nominal")
    c_year = c.groupby(c.index.year).sum()[c.groupby(c.index.year).size() == 4]
    gdp_year = gdp.groupby(gdp.index.year).sum()[gdp.groupby(gdp.index.year).size() == 4]
    gfcf = panel.annual("household_gfcf")
    gfcf.index = gfcf.index.year
    private = balances(panel)["private"]
    private_year = private[private.index.quarter == 4]
    private_year.index = private_year.index.year
    df = pd.DataFrame({"yd": yd_year, "c": c_year, "gfcf_h": gfcf, "gdp": gdp_year, "private": private_year}).dropna()
    df = df[(df.index >= SPLIT_YEARS[0]) & (df.index <= SPLIT_YEARS[1])]
    out = pd.DataFrame(index=df.index)
    out["households"] = 100.0 * (df["yd"] - df["c"] - df["gfcf_h"]) / df["gdp"]
    out["private"] = df["private"]
    out["firms"] = out["private"] - out["households"]
    out.index.name = "year"
    return out
