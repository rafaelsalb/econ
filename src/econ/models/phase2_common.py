from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd
import statsmodels.api as sm

from ..targets import month_of, quarter_of
from .base import Forecast
from .bridge import bridge_forecast, fit_bridge, splice
from .common import lb_p, scaled_condition


def primary_surplus(panel) -> pd.Series:
    """Consolidated primary balance, 12 months, % of GDP, surplus positive.

    SGS 5793 is a borrowing requirement (positive is a deficit). This is the one
    place the sign is turned; every fiscal equation uses the surplus.
    """
    return (-panel.monthly("primary_balance_12m")).rename("primary_surplus_12m")


def debt_step(
    debt: float,
    annual_rate_pct: float,
    nominal_growth_pct: float,
    surplus_12m: float,
    periods_per_year: int,
) -> float:
    """One period of the debt/GDP identity.

    The annual policy rate is converted by compounding; growth is per period;
    the 12-month primary surplus is spread evenly over the year.
    """
    rate = (1 + annual_rate_pct / 100) ** (1 / periods_per_year) - 1
    growth = nominal_growth_pct / 100
    return debt * (1 + rate) / (1 + growth) - surplus_12m / periods_per_year


def monthly_frame(panel, series_ids: list[str]) -> pd.DataFrame:
    cols = {sid: panel.monthly(sid) for sid in series_ids}
    return pd.DataFrame(cols).sort_index().dropna()


def ols_hac(y: pd.Series, X: pd.DataFrame, maxlags: int = 12) -> dict:
    design = sm.add_constant(X)
    res = sm.OLS(y, design).fit(
        cov_type="HAC", cov_kwds={"maxlags": maxlags}, use_t=True
    )
    return {
        "params": res.params,
        "tstats": res.tvalues,
        "cov": res.cov_params(),
        "resid": pd.Series(res.resid.to_numpy(), index=y.index),
        "rsquared": float(res.rsquared),
        "condition": scaled_condition(X),
    }


def diagnostics_payload(
    panel,
    *,
    variant: str,
    equations: dict[str, dict],
    sample: pd.DataFrame,
    extra: dict | None = None,
) -> dict:
    return {
        "origin": str(panel.origin),
        "variant": variant,
        "nobs": {name: int(len(eq["resid"])) for name, eq in equations.items()},
        "sample_start": str(sample.index.min()),
        "sample_end": str(sample.index.max()),
        "sample_n": int(len(sample)),
        "rsquared": {name: eq["rsquared"] for name, eq in equations.items()},
        "condition": {name: eq["condition"] for name, eq in equations.items()},
        "ljung_box_p": {name: lb_p(eq["resid"]) for name, eq in equations.items()},
        "resid_sd": {name: float(eq["resid"].std()) for name, eq in equations.items()},
        "params": {name: {k: float(v) for k, v in eq["params"].items()} for name, eq in equations.items()},
        "tstats": {name: {k: float(v) for k, v in eq["tstats"].items()} for name, eq in equations.items()},
        "cov": {
            name: {
                a: {b: float(eq["cov"].loc[a, b]) for b in eq["cov"].columns}
                for a in eq["cov"].index
            }
            for name, eq in equations.items()
            if eq.get("cov") is not None
        },
        "leak_ok": panel.is_as_of(),
        "max_release": str(panel.obs["release_date"].max()),
        **(extra or {}),
    }


def bridge_gdp(
    panel,
    ibc_level: pd.Series,
    origin: date,
    est_start: str = "2005-01-01",
) -> tuple[dict[int, float], dict]:
    hist = panel.monthly("ibc_br")
    beta, nobs = fit_bridge(
        hist, panel.quarterly("gdp_qq"), est_start=est_start, min_obs=16, label="bridge"
    )
    path = splice(hist[hist.index <= month_of(origin) - 1], ibc_level)
    return bridge_forecast(beta, path, quarter_of(origin)), {
        "params": {"const": float(beta[0]), "ibc": float(beta[1]), "ibc_lag": float(beta[2])},
        "nobs": nobs,
    }


def level_path_from_growth(
    last_month: pd.Period,
    last_level: float,
    growth: np.ndarray,
    steps: int,
) -> pd.Series:
    levels = {last_month: float(last_level)}
    for j, g in enumerate(growth[: steps + 1]):
        t = last_month + 1 + j
        levels[t] = levels[t - 1] * np.exp(float(g) / 100.0)
    return pd.Series(levels).sort_index()


def marked(rows: list[Forecast], note: str) -> list[Forecast]:
    for row in rows:
        row.notes = note
    return rows
