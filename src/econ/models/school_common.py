"""Building blocks shared by the v1.1 school cards.

Each function sees only what the `Panel` exposes at the origin. Rates follow
the unit convention in `units` (`_ann`, `_m`, `_q`).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
import statsmodels.api as sm

from ..targets import compound, month_of, target_for
from ..vintage import Panel
from .common import focus_annual, nowcast_level
from .units import real_rate, to_monthly

COVID_START = pd.Period("2020-03", "M")
COVID_END = pd.Period("2020-12", "M")


def covid_flag(p: pd.Period) -> float:
    return 1.0 if COVID_START <= p <= COVID_END else 0.0


def ols_hac(y: pd.Series, X: pd.DataFrame, constant: bool = True, maxlags: int = 12) -> dict:
    """OLS with Newey-West errors, in the payload shape the diagnostics expect."""
    from .common import scaled_condition

    design = sm.add_constant(X, has_constant="add") if constant else X
    res = sm.OLS(y, design).fit(cov_type="HAC", cov_kwds={"maxlags": maxlags}, use_t=True)
    return {
        "params": res.params,
        "tstats": res.tvalues,
        "cov": res.cov_params(),
        "resid": pd.Series(res.resid.to_numpy(), index=y.index),
        "rsquared": float(res.rsquared),
        "condition": scaled_condition(X),
        "nobs": int(res.nobs),
    }


def drop_covid(columns: list[str], df: pd.DataFrame) -> list[str]:
    """Keep the COVID dummy only when the sample identifies it."""
    if "covid" in columns and df["covid"].nunique(dropna=True) < 2:
        return [c for c in columns if c != "covid"]
    return columns


# --- Activity ---------------------------------------------------------------


def hamilton_filter(log_level: pd.Series, h: int = 24, p: int = 12) -> tuple[pd.Series, pd.Series]:
    """Hamilton (2018) regression filter on a monthly series (times 100 if log).

    y_t on a constant and y_{t-h}, ..., y_{t-h-p+1}; the residual is the cycle,
    the fitted value the trend. One-sided: the regression uses only the
    sample it is given.
    """
    y = log_level.dropna().astype(float)
    X = pd.concat({f"l{h + k}": y.shift(h + k) for k in range(p)}, axis=1)
    df = pd.concat([y.rename("y"), X], axis=1).dropna()
    if len(df) < 36:
        raise ValueError(f"Hamilton filter: {len(df)} usable observations")
    design = sm.add_constant(df.drop(columns="y"))
    beta, *_ = np.linalg.lstsq(design.to_numpy(), df["y"].to_numpy(), rcond=None)
    trend = pd.Series(design.to_numpy() @ beta, index=df.index)
    return (df["y"] - trend).rename("gap"), trend.rename("trend")


def activity(panel: Panel) -> pd.Series:
    """Log IBC-Br times 100, nowcast to the month before the origin."""
    m0 = month_of(panel.origin)
    return 100.0 * np.log(nowcast_level(panel.monthly("ibc_br"), m0 - 1))


def hamilton_gap(panel: Panel) -> tuple[pd.Series, pd.Series]:
    return hamilton_filter(activity(panel))


# --- Expectations and targets -----------------------------------------------


def long_anchor(panel: Panel) -> float:
    """The Focus annual median for the year after next, else the latest year."""
    m0 = month_of(panel.origin)
    ann = focus_annual(panel, "focus_ipca_annual")
    for year in (m0.year + 2, m0.year + 1, m0.year):
        if year in ann:
            return float(ann[year])
    return float(panel.monthly("focus_ipca_12m").iloc[-1])


def expectations_path(panel: Panel, last: pd.Period, months: int = 24) -> pd.Series:
    """Expected 12-month inflation (% per year) for m0 .. last.

    Moves linearly from the origin's Focus 12m median to the long anchor over
    `months` months, then stays there.
    """
    m0 = month_of(panel.origin)
    start = float(panel.monthly("focus_ipca_12m").iloc[-1])
    anchor = long_anchor(panel)
    idx = pd.period_range(m0, last, freq="M")
    vals = [start + (anchor - start) * min((p - m0).n, months) / months for p in idx]
    return pd.Series(vals, index=idx)


def targets(index: pd.PeriodIndex) -> pd.Series:
    return pd.Series([target_for(p.start_time.date()) for p in index], index=index)


def focus_monthly_path(
    panel: Panel, series_id: str, realised: pd.Series, last: pd.Period
) -> pd.Series:
    """Monthly rates (% m/m) for m0 .. last consistent with Focus annual medians.

    The current-year median, given the year-to-date outcome, spread over the
    remaining months; later years spread evenly; years without a median repeat
    the last rate.
    """
    m0 = month_of(panel.origin)
    ann = focus_annual(panel, series_id)
    y = m0.year
    ytd_months = [p for p in pd.period_range(pd.Period(f"{y}-01", "M"), m0 - 1, freq="M") if p in realised.index]
    rates: dict[int, float] = {}
    if y in ann:
        ytd = compound(realised.loc[ytd_months]) if ytd_months else 0.0
        remaining = 13 - m0.month
        rates[y] = (((1 + ann[y] / 100) / (1 + ytd / 100)) ** (1 / remaining) - 1) * 100
    for year in range(y + 1, last.year + 1):
        if year in ann:
            rates[year] = float(to_monthly(ann[year]))
    out = {}
    prev = rates.get(y)
    if prev is None:
        prev = float(realised.iloc[-12:].mean())
    for p in pd.period_range(m0, last, freq="M"):
        prev = rates.get(p.year, prev)
        out[p] = prev
    return pd.Series(out)


def free_weight(headline: pd.Series, free: pd.Series, admin: pd.Series,
                window: int = 24, bounds: tuple[float, float] = (0.5, 0.95)) -> float:
    """Least-squares weight of free prices in headline IPCA over recent months."""
    df = pd.concat([headline, free, admin], axis=1, join="inner").dropna().iloc[-window:]
    x = (df.iloc[:, 1] - df.iloc[:, 2]).to_numpy()
    y = (df.iloc[:, 0] - df.iloc[:, 2]).to_numpy()
    denom = float(x @ x)
    w = float(x @ y / denom) if denom > 0 else 0.75
    return float(min(max(w, bounds[0]), bounds[1]))


# --- Real rate, neutral rate and the policy rule -----------------------------


def ex_ante_real_rate(panel: Panel) -> pd.Series:
    """Fisher real Selic on the Focus 12m median, % per year (`r_ann`)."""
    df = pd.concat(
        [panel.monthly("selic_target").rename("i"), panel.monthly("focus_ipca_12m").rename("e")],
        axis=1,
        join="inner",
    ).dropna()
    return real_rate(df["i"], df["e"], "ann", "ann").rename("r_ann")


def trailing_neutral_rate(r_ann: pd.Series, window: int = 120) -> float:
    return float(r_ann.iloc[-window:].mean())


@dataclass
class PolicyRule:
    fit: dict
    rstar: float

    @property
    def params(self) -> pd.Series:
        return self.fit["params"]

    def step(self, i_prev: float, expected: float, target: float, gap_prev: float) -> float:
        b = self.params
        neutral = self.rstar + target
        return float(
            neutral
            + b.get("i_lag", 0.0) * (i_prev - neutral)
            + b.get("pi_gap", 0.0) * (expected - target)
            + b.get("gap_1", 0.0) * gap_prev
        )


def estimate_rule(selic: pd.Series, focus12: pd.Series, gap: pd.Series,
                  rstar: float | pd.Series, start: pd.Period) -> PolicyRule:
    """Forward-looking partial-adjustment rule with the neutral rate imposed.

    `rstar` is a number, or a series when the neutral rate varies in sample;
    the returned rule forecasts with the last value.
    """
    df = pd.concat([selic.rename("i"), focus12.rename("e"), gap.rename("gap")], axis=1).dropna()
    df["target"] = targets(df.index)
    if isinstance(rstar, pd.Series):
        df["rstar"] = rstar.reindex(df.index)
        df = df.dropna(subset=["rstar"])
        rstar_now = float(rstar.iloc[-1])
    else:
        df["rstar"] = float(rstar)
        rstar_now = float(rstar)
    df["neutral"] = df["rstar"] + df["target"]
    df["lhs"] = df["i"] - df["neutral"]
    df["i_lag"] = df["i"].shift(1) - df["neutral"]
    df["pi_gap"] = df["e"] - df["target"]
    df["gap_1"] = df["gap"].shift(1)
    df = df[df.index >= start].dropna(subset=["lhs", "i_lag", "pi_gap", "gap_1"])
    fit = ols_hac(df["lhs"], df[["i_lag", "pi_gap", "gap_1"]], constant=False)
    return PolicyRule(fit=fit, rstar=rstar_now)


def lags(series: pd.Series, name: str, n: int, first: int = 1) -> pd.DataFrame:
    return pd.concat({f"{name}_{j}": series.shift(j) for j in range(first, first + n)}, axis=1)


def growth(level: pd.Series) -> pd.Series:
    return 100.0 * np.log(level).diff()
