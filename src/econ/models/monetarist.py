"""Monetarist model, card v1.1.0 (specs/monetarist.yaml).

A money-demand relation that must pass a cointegration test, a P-star gap at
potential output, and a BVAR in which money and the gap enter the inflation
equation. Rungs: R2 uses 12-month money growth; R3 adds 12-month credit growth
(keeps R2). The restricted model drops money, the gap and credit.
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from statsmodels.tsa.vector_ar.vecm import coint_johansen

from ..targets import month_of
from ..vintage import Panel
from .base import Forecast, validate_rows
from .common import MinnesotaBVAR, calendar_forecast, gdp_rows, ipca_rows, selic_rows
from .phase2_common import bridge_gdp, diagnostics_payload, level_path_from_growth, marked
from .school_common import activity, growth, hamilton_filter, ols_hac
from .transforms import STLAdjustment, sa
from .units import annualise

START = pd.Period("2004-01", "M")
NEW_SAVINGS_RULE = pd.Timestamp("2012-05-04")
LAMBDA_GRID = [0.05, 0.1, 0.2, 0.3, 0.5, 1.0]
DOLS_K = 2
MIN_MONTHS = 36
VARIANTS = ("R1", "R2", "R3")


def own_rate(panel: Panel) -> pd.Series:
    """Savings-deposit yield for deposits made on the 1st, annualised (% per year)."""
    old = panel.daily("savings_yield_old")
    rows = old[old.index.day == 1]
    try:
        new = panel.daily("savings_yield_new")
        new = new[new.index.day == 1]
        rows = pd.concat([rows[rows.index < NEW_SAVINGS_RULE], new[new.index >= NEW_SAVINGS_RULE]])
    except KeyError:
        pass
    monthly = pd.Series(rows.to_numpy(), index=rows.index.to_period("M"))
    monthly = monthly[~monthly.index.duplicated(keep="last")].sort_index()
    return annualise(monthly).rename("own_ann")


@dataclass
class MoneyDemand:
    fit: dict | None
    trace_margin: float
    elasticity_no_trend: float
    cointegrated: bool
    data: pd.DataFrame


def money_demand(panel: Panel) -> MoneyDemand:
    m2 = panel.monthly("m2")
    pi = panel.monthly("ipca_m")
    df = pd.concat(
        [m2.rename("m2"), pi.rename("pi"), panel.monthly("ibc_br").rename("ibc"),
         panel.monthly("selic_target").rename("selic"), own_rate(panel)],
        axis=1,
    ).dropna()
    df = df[df.index >= START]
    if len(df) < 60:
        raise ValueError("monetarist: insufficient history for money demand")
    df["p"] = np.log((1 + df["pi"] / 100).cumprod())
    df["m_real"] = np.log(df["m2"]) - df["p"]
    df["y"] = np.log(df["ibc"])
    df["oc"] = df["selic"] - df["own_ann"]
    df["trend"] = np.arange(len(df), dtype=float)

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        jo = coint_johansen(df[["m_real", "y", "oc"]].to_numpy(), det_order=1, k_ar_diff=2)
    margin = float(jo.lr1[0] - jo.cvt[0, 1])

    def dols(with_trend: bool) -> dict:
        X = df[["y", "oc"] + (["trend"] if with_trend else [])].copy()
        for col in ("y", "oc"):
            d = df[col].diff()
            for j in range(-DOLS_K, DOLS_K + 1):
                X[f"d{col}_{j}"] = d.shift(-j)
        sample = pd.concat([df["m_real"], X], axis=1).dropna()
        return ols_hac(sample["m_real"], sample.drop(columns="m_real"))

    fit = dols(True)
    no_trend = dols(False)
    return MoneyDemand(
        fit=fit,
        trace_margin=margin,
        elasticity_no_trend=float(no_trend["params"]["y"]),
        cointegrated=margin > 0,
        data=df,
    )


def pstar_gap(md: MoneyDemand, panel: Panel) -> pd.Series:
    """p* - p: real money minus its long-run demand at potential output."""
    df = md.data
    if not md.cointegrated:
        return pd.Series(0.0, index=df.index, name="gap")
    _, trend = hamilton_filter(activity(panel))
    y_star = (trend / 100.0).reindex(df.index)
    b = md.fit["params"]
    equilibrium = b["const"] + b["y"] * y_star + b["oc"] * df["oc"] + b["trend"] * df["trend"]
    # In percent, like the other BVAR variables.
    return (100.0 * (df["m_real"] - equilibrium)).rename("gap")


@dataclass
class MonetaristFit:
    bvar: MinnesotaBVAR
    Y: pd.DataFrame
    stl: STLAdjustment
    md: MoneyDemand | None
    columns: list[str] = field(default_factory=list)


def _system(panel: Panel, variant: str, restricted: bool) -> tuple[pd.DataFrame, STLAdjustment, MoneyDemand | None]:
    pi = panel.monthly("ipca_m")
    stl = sa(pi[pi.index >= START])
    cols = {"pi_sa": stl.adjusted}
    md = None
    if not restricted:
        m2 = panel.monthly("m2")
        if variant == "R1":
            dm = growth(m2)
            cols["dm"] = sa(dm[dm.index >= START].dropna()).adjusted
        else:
            cols["dm"] = 100.0 * np.log(m2 / m2.shift(12))
        md = money_demand(panel)
        # Without cointegration there is no P-star gap: the variable is left
        # out rather than entered as zeros (a zero series with prior mean 1 on
        # its own lag is a spurious unit root).
        if md.cointegrated:
            cols["gap"] = pstar_gap(md, panel)
        if variant == "R3":
            credit = panel.monthly("credit_total")
            cols["credit"] = 100.0 * np.log(credit / credit.shift(12))
    cols["ibc_g"] = growth(panel.monthly("ibc_br"))
    cols["selic"] = panel.monthly("selic_target")
    cols["fx_g"] = growth(panel.monthly("fx_usdbrl"))
    Y = pd.DataFrame(cols).dropna()
    Y = Y[Y.index >= START]
    # The gap needs the Hamilton trend (from 2006), so 2010 origins have about
    # four years; the Minnesota prior regularises a sample that short.
    if len(Y) < MIN_MONTHS:
        raise ValueError(f"monetarist BVAR: {len(Y)} months")
    return Y, stl, md


LEVELS = {"gap", "selic"}


def estimate(panel: Panel, variant: str = "R1", restricted: bool = False) -> MonetaristFit:
    Y, stl, md = _system(panel, variant, restricted)
    means = [1.0 if c in LEVELS else 0.0 for c in Y.columns]
    bvar = MinnesotaBVAR(p=2, prior_means=means, lam_grid=LAMBDA_GRID).fit(Y.to_numpy())
    return MonetaristFit(bvar=bvar, Y=Y, stl=stl, md=md, columns=list(Y.columns))


class Monetarist:
    model_id = "monetarist"
    school = "monetarist"
    restricted = False

    def __init__(self, variant: str = "R1"):
        if variant not in VARIANTS:
            raise ValueError(f"unknown monetarist variant {variant}")
        self.variant = variant

    def _fit(self, panel: Panel) -> MonetaristFit:
        return estimate(panel, self.variant, self.restricted)

    def diagnostics(self, panel: Panel) -> dict:
        fit = self._fit(panel)
        md = fit.md
        mdfit = dict(md.fit)
        mdfit["params"] = md.fit["params"].copy()
        mdfit["params"]["trace_margin"] = md.trace_margin
        mdfit["tstats"] = md.fit["tstats"].copy()

        bvar = fit.bvar
        eq = fit.columns.index("pi_sa")
        names, means, tstats = [], [], []
        for lag in (1, 2):
            for j, col in enumerate(fit.columns):
                mean, t = bvar.coefficient(eq, j, lag)
                names.append(f"{col}_{lag}")
                means.append(mean)
                tstats.append(t)
        X = bvar._design(bvar.Y)[0]
        resid = bvar.Y[bvar.p :, eq] - X @ bvar.B[eq]
        y = bvar.Y[bvar.p :, eq]
        pi_eq = {
            "params": pd.Series(means, index=names),
            "tstats": pd.Series(tstats, index=names),
            "cov": None,
            "resid": pd.Series(resid, index=fit.Y.index[bvar.p :]),
            "rsquared": float(1 - resid.var() / y.var()) if y.var() > 0 else float("nan"),
            "condition": float("nan"),
        }
        return diagnostics_payload(
            panel,
            variant=self.variant,
            equations={"money_demand": mdfit, "bvar_pi": pi_eq},
            sample=fit.Y,
            extra={
                "cointegrated": md.cointegrated,
                "income_elasticity_no_trend": md.elasticity_no_trend,
                "bvar_stable": bvar.stable,
                "bvar_lambda": float(bvar.lam_used),
                "gap_last": float(fit.Y["gap"].iloc[-1]) if "gap" in fit.Y else None,
            },
        )

    def forecast(self, panel: Panel, selic_path: pd.Series | None = None) -> list[Forecast]:
        fit = self._fit(panel)
        m0 = month_of(panel.origin)
        fixed = None
        if selic_path is not None:
            # Observed Selic up to the origin, then the scenario path (plan A8).
            known = panel.monthly("selic_target")
            path = pd.concat([known[known.index > fit.Y.index[-1]], selic_path[selic_path.index > m0]])
            fixed = {fit.columns.index("selic"): path}
        fc = calendar_forecast(fit.bvar, fit.Y.index[-1], m0 + 14, fixed)
        fc.columns = fit.columns
        idx = pd.period_range(m0, m0 + 12, freq="M")
        pi_path = fit.stl.reseasonalise(fc.loc[idx, "pi_sa"])

        last_month, last_level = panel.latest("ibc_br")
        g = fc.loc[last_month + 1 :, "ibc_g"].to_numpy()
        ibc_level = level_path_from_growth(last_month, float(last_level), g, len(g))
        gdp_fc, _ = bridge_gdp(panel, ibc_level, panel.origin)

        rows = ipca_rows(pi_path, panel.monthly("ipca_m"), panel.origin)
        gdp = panel.quarterly("gdp_qq")
        rows += marked(
            gdp_rows(gdp_fc, panel.origin, float(gdp.iloc[-1])),
            "satellite_bridge; monetarist activity mapping",
        )
        rows += selic_rows(fc.loc[idx, "selic"], panel.origin, float(panel.latest("selic_target")[1]))
        return validate_rows(rows, self.model_id)


class MonetaristRestricted(Monetarist):
    """The nested comparison (plan A4): the same BVAR without money, the gap or credit."""

    model_id = "monetarist_restricted"
    restricted = True


# --- Phase 2: card monetarist_hbvar 2.0.0 ------------------------------------

HB_DRAWS = 300
HB_SUM_COEF = 10.0
QUANTILE_LEVELS = {"q05": 0.05, "q10": 0.10, "q25": 0.25, "q50": 0.50, "q75": 0.75, "q90": 0.90, "q95": 0.95}


def estimate_hb(panel: Panel, restricted: bool = False) -> MonetaristFit:
    """The v1.1 R3 system with sum-of-coefficients dummies (mu = 10 lambda)."""
    Y, stl, md = _system(panel, "R3", restricted)
    means = [1.0 if c in LEVELS else 0.0 for c in Y.columns]
    bvar = MinnesotaBVAR(p=2, prior_means=means, lam_grid=LAMBDA_GRID, sum_coef=HB_SUM_COEF).fit(Y.to_numpy())
    return MonetaristFit(bvar=bvar, Y=Y, stl=stl, md=md, columns=list(Y.columns))


class MonetaristHBVAR(Monetarist):
    """Monetarist Phase 2: long-run prior discipline and posterior predictive densities."""

    model_id = "monetarist_hbvar"

    def __init__(self, variant: str = "R1"):
        if variant != "R1":
            raise ValueError(f"unknown monetarist_hbvar variant {variant}")
        self.variant = variant

    def _fit(self, panel: Panel) -> MonetaristFit:
        return estimate_hb(panel, self.restricted)

    def forecast(self, panel: Panel, selic_path: pd.Series | None = None) -> list[Forecast]:
        return self._with_quantiles(panel, super().forecast(panel, selic_path))

    def _with_quantiles(self, panel: Panel, rows: list[Forecast]) -> list[Forecast]:
        """Quantiles of IPCA (monthly and 12-month) and the Selic from predictive draws."""
        from ..targets import compound

        fit = self._fit(panel)
        m0 = month_of(panel.origin)
        last = fit.Y.index[-1]
        steps = (m0 + 14 - last).n
        sims = fit.bvar.simulate(steps, HB_DRAWS, seed=7)
        index = pd.period_range(last + 1, m0 + 14, freq="M")
        i_pi, i_s = fit.columns.index("pi_sa"), fit.columns.index("selic")
        known = panel.monthly("ipca_m")
        factors = np.array([fit.stl.factor(t) for t in index])
        paths_pi = sims[:, :, i_pi] + factors
        levels = list(QUANTILE_LEVELS.values())
        q = {}
        for h in range(13):
            t = m0 + h
            j = index.get_loc(t)
            q[("ipca_m", h)] = np.quantile(paths_pi[:, j], levels)
            q[("selic", h)] = np.quantile(sims[:, j, i_s], levels)
        for h in (3, 6, 12):
            t = m0 + h
            vals = []
            for d in range(HB_DRAWS):
                path = pd.Series(paths_pi[d], index=index)
                full = pd.concat([known[known.index < index[0]], path])
                vals.append(compound(full.loc[t - 11 : t]))
            q[("ipca_12m", h)] = np.quantile(vals, levels)
        for row in rows:
            key = (row.target, row.horizon)
            if key in q:
                row.quantiles = dict(zip(QUANTILE_LEVELS, map(float, q[key])))
        return rows


class MonetaristHBVARRestricted(MonetaristHBVAR):
    model_id = "monetarist_hbvar_restricted"
    restricted = True


# --- Phase 2: card monetarist_divisia 2.0.0 ----------------------------------

DIVISIA_PREMIUM = 1.0


def _own_rate_securities(panel: Panel) -> pd.Series:
    """CDB rate where published; afterwards the Selic times its last 12-month CDB/Selic ratio."""
    cdb = panel.monthly("cdb_rate").dropna()
    selic = panel.monthly("selic_target")
    ratio = float((cdb / selic).dropna().iloc[-12:].mean())
    out = selic * ratio
    out.loc[cdb.index.intersection(out.index)] = cdb.loc[cdb.index.intersection(out.index)]
    return out.rename("r_ps")


def divisia(panel: Panel) -> pd.DataFrame:
    """Törnqvist Divisia index of M2 (Barnett, 1980): level and monthly growth (%)."""
    m1, ps, m2 = panel.monthly("m1"), panel.monthly("private_securities"), panel.monthly("m2")
    d = pd.concat([m1.rename("m1"), (m2 - m1 - ps).rename("sav"), ps.rename("ps")], axis=1)
    d = d.join(own_rate(panel).rename("r_sav")).join(_own_rate_securities(panel))
    d = d.join(panel.monthly("selic_target").rename("selic")).dropna()
    d["r_m1"] = 0.0
    bench = d[["selic", "r_sav", "r_ps"]].max(axis=1) + DIVISIA_PREMIUM
    users = {}
    for comp in ("m1", "sav", "ps"):
        users[comp] = (bench - d[f"r_{comp}"]) / (1 + bench / 100.0) * d[comp]
    total = sum(users.values())
    growth = 0.0
    for comp in ("m1", "sav", "ps"):
        share = users[comp] / total
        growth = growth + 0.5 * (share + share.shift(1)) * 100.0 * np.log(d[comp]).diff()
    out = pd.DataFrame({"growth": growth})
    out["level"] = 100.0 * np.exp(out["growth"].fillna(0.0).cumsum() / 100.0)
    return out.dropna()


class MonetaristDivisia(Monetarist):
    """Monetarist Phase 2: Divisia money in place of simple-sum M2 (no P-star block)."""

    model_id = "monetarist_divisia"

    def __init__(self, variant: str = "R1"):
        if variant != "R1":
            raise ValueError(f"unknown monetarist_divisia variant {variant}")
        self.variant = variant

    def _fit(self, panel: Panel) -> MonetaristFit:
        pi = panel.monthly("ipca_m")
        stl = sa(pi[pi.index >= START])
        cols = {"pi_sa": stl.adjusted}
        if not self.restricted:
            level = divisia(panel)["level"]
            cols["div12"] = 100.0 * np.log(level / level.shift(12))
        cols["ibc_g"] = growth(panel.monthly("ibc_br"))
        cols["selic"] = panel.monthly("selic_target")
        cols["fx_g"] = growth(panel.monthly("fx_usdbrl"))
        Y = pd.DataFrame(cols).dropna()
        Y = Y[Y.index >= START]
        if len(Y) < MIN_MONTHS:
            raise ValueError(f"monetarist_divisia: {len(Y)} months")
        means = [1.0 if c in LEVELS else 0.0 for c in Y.columns]
        bvar = MinnesotaBVAR(p=2, prior_means=means, lam_grid=LAMBDA_GRID).fit(Y.to_numpy())
        return MonetaristFit(bvar=bvar, Y=Y, stl=stl, md=None, columns=list(Y.columns))

    def diagnostics(self, panel: Panel) -> dict:
        fit = self._fit(panel)
        bvar = fit.bvar
        eq = fit.columns.index("pi_sa")
        names, means, tstats = [], [], []
        for lag in (1, 2):
            for j, col in enumerate(fit.columns):
                mean, t = bvar.coefficient(eq, j, lag)
                names.append(f"{col}_{lag}")
                means.append(mean)
                tstats.append(t)
        X = bvar._design(bvar.Y)[0]
        resid = bvar.Y[bvar.p :, eq] - X @ bvar.B[eq]
        y = bvar.Y[bvar.p :, eq]
        pi_eq = {
            "params": pd.Series(means, index=names),
            "tstats": pd.Series(tstats, index=names),
            "cov": None,
            "resid": pd.Series(resid, index=fit.Y.index[bvar.p :]),
            "rsquared": float(1 - resid.var() / y.var()) if y.var() > 0 else float("nan"),
            "condition": float("nan"),
        }
        return diagnostics_payload(
            panel, variant=self.variant, equations={"bvar_pi": pi_eq}, sample=fit.Y,
            extra={"bvar_stable": bvar.stable, "bvar_lambda": float(bvar.lam_used), "restricted": self.restricted},
        )


class MonetaristDivisiaRestricted(MonetaristDivisia):
    model_id = "monetarist_divisia_restricted"
    restricted = True
