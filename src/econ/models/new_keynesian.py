"""New Keynesian QPM, card v1.1.0 (specs/new_keynesian.yaml).

Free-price Phillips curve on STL-adjusted data, administered prices from the
Focus administered-price path, a Hamilton-filter gap, an IS curve and a
forward-looking rule that share one neutral real rate. Rungs: R2 adds external
demand to the IS curve; R3 makes the neutral rate a filtered state (keeps R2).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from ..config import ESTIMATION_START
from ..targets import month_of
from ..vintage import Panel
from .base import Forecast, validate_rows
from .common import fit_ar, forecast_ar, gdp_rows, ipca_rows, nowcast_level, selic_rows
from .phase2_common import bridge_gdp, diagnostics_payload, marked
from .school_common import (
    PolicyRule,
    activity,
    covid_flag,
    drop_covid,
    estimate_rule,
    ex_ante_real_rate,
    expectations_path,
    focus_monthly_path,
    free_weight,
    growth,
    hamilton_filter,
    lags,
    ols_hac,
    targets,
    trailing_neutral_rate,
)
from .statespace import local_level
from .transforms import STLAdjustment, sa
from .units import real_rate, to_monthly

START = pd.Period("2006-01", "M")
RSTAR_WINDOW = 120
FX_LAGS = 6
COM_LAGS = 3
VARIANTS = ("R1", "R2", "R3")


@dataclass
class NKFit:
    pc: dict
    is_: dict
    rule: PolicyRule
    stl: STLAdjustment
    gap: pd.Series
    ext: pd.Series | None
    rstar: float
    rstar_converged: bool | None
    weight: float
    sample: pd.DataFrame


def _rstar(r_ann: pd.Series, variant: str) -> tuple[pd.Series, float, bool | None]:
    """The neutral rate in sample (a series) and at the origin (a number)."""
    if variant == "R3":
        fit = local_level(r_ann)
        return fit.filtered, fit.last, fit.converged
    value = trailing_neutral_rate(r_ann, RSTAR_WINDOW)
    return pd.Series(value, index=r_ann.index), value, None


def _external(panel: Panel) -> pd.Series:
    """Cycle of log USD commodity prices (IC-Br in BRL over USD/BRL)."""
    df = pd.concat(
        [panel.monthly("commodities_brl").rename("c"), panel.monthly("fx_usdbrl").rename("fx")],
        axis=1,
        join="inner",
    ).dropna()
    cycle, _ = hamilton_filter(100.0 * np.log(df["c"] / df["fx"]))
    return cycle.rename("ext")


def estimate(panel: Panel, variant: str = "R1", restricted: bool = False) -> NKFit:
    free = panel.monthly("ipca_free_m")
    stl = sa(free[free.index >= pd.Period(ESTIMATION_START, "M")])
    gap, _ = hamilton_filter(activity(panel))
    r_ann = ex_ante_real_rate(panel)
    rstar_series, rstar, converged = _rstar(r_ann, variant)
    focus = panel.monthly("focus_ipca_12m")
    ext = _external(panel) if variant in {"R2", "R3"} else None

    d = pd.concat(
        [
            stl.adjusted.rename("pf"),
            to_monthly(focus).rename("pe"),
            gap.rename("gap"),
            r_ann.rename("r"),
            rstar_series.rename("rstar"),
        ],
        axis=1,
    )
    d = d.join(lags(growth(panel.monthly("fx_usdbrl")), "dfx", FX_LAGS))
    d = d.join(lags(growth(panel.monthly("commodities_brl")), "dcom", COM_LAGS))
    if ext is not None:
        d = d.join(ext.shift(1).rename("ext_1"))
    d["pf_1"], d["pf_2"] = d["pf"].shift(1), d["pf"].shift(2)
    d["gap_1"], d["gap_2"] = d["gap"].shift(1), d["gap"].shift(2)
    d["rr"] = d["r"].shift(1) - d["rstar"]
    d["covid"] = [covid_flag(p) for p in d.index]
    d = d[d.index >= START]

    # Phillips curve on adjusted free-price inflation, neutrality imposed.
    pc_cols = ["pi1_rel", "pi2_rel", "gap_1"] + [f"dfx_{j}" for j in range(1, FX_LAGS + 1)]
    pc_cols += [f"dcom_{j}" for j in range(1, COM_LAGS + 1)] + ["covid"]
    if restricted:
        pc_cols.remove("gap_1")
    pc_df = d.assign(lhs=d["pf"] - d["pe"], pi1_rel=d["pf_1"] - d["pe"], pi2_rel=d["pf_2"] - d["pe"])
    pc_df = pc_df.dropna(subset=["lhs"] + [c for c in pc_cols if c != "covid"])
    pc_cols = drop_covid(pc_cols, pc_df)
    if len(pc_df) < 48:
        raise ValueError(f"NK: {len(pc_df)} months for the Phillips curve")
    pc = ols_hac(pc_df["lhs"], pc_df[pc_cols])
    pc["params"] = pc["params"].copy()
    pc["params"]["pi_e"] = 1.0 - pc["params"]["pi1_rel"] - pc["params"]["pi2_rel"]

    is_cols = ["gap_1", "gap_2", "rr"] + (["ext_1"] if ext is not None else []) + ["covid"]
    is_df = d.dropna(subset=["gap"] + [c for c in is_cols if c != "covid"])
    is_cols = drop_covid(is_cols, is_df)
    is_ = ols_hac(is_df["gap"], is_df[is_cols], constant=False)

    rule = estimate_rule(panel.monthly("selic_target"), focus, gap, rstar_series, START)
    rule = PolicyRule(fit=rule.fit, rstar=rstar)

    weight = free_weight(panel.monthly("ipca_m"), free, panel.monthly("ipca_admin_m"))
    return NKFit(
        pc=pc, is_=is_, rule=rule, stl=stl, gap=gap, ext=ext, rstar=rstar,
        rstar_converged=converged, weight=weight, sample=pc_df,
    )


def _known(series: pd.Series, p: pd.Period) -> float:
    return float(series.loc[p]) if p in series.index else 0.0


def simulate(panel: Panel, fit: NKFit, last: pd.Period,
             selic_path: pd.Series | None = None) -> dict[str, pd.Series]:
    m0 = month_of(panel.origin)
    pc, is_ = fit.pc["params"], fit.is_["params"]
    expected = expectations_path(panel, last)
    pe = to_monthly(expected)
    dfx = growth(panel.monthly("fx_usdbrl")).dropna()
    dcom = growth(panel.monthly("commodities_brl")).dropna()
    selic = panel.monthly("selic_target")
    r_hist = ex_ante_real_rate(panel)
    origin_covid = panel.origin >= pd.Period("2020-03", "M").start_time.date()

    pf = {p: float(v) for p, v in fit.stl.adjusted.items() if p <= m0 - 1}
    gap = {p: float(v) for p, v in fit.gap.items() if p <= m0 - 1}
    if m0 - 1 not in gap or m0 - 2 not in pf:
        raise ValueError("NK: gap or free inflation missing before the origin")
    ext_last = float(fit.ext.iloc[-1]) if fit.ext is not None else 0.0
    i = {m0: float(selic.loc[m0])}
    r = {m0 - 1: float(r_hist.loc[m0 - 1])}

    for t in pd.period_range(m0, last, freq="M"):
        covid = covid_flag(t) if origin_covid else 0.0
        gap[t] = float(
            is_.get("gap_1", 0.0) * gap[t - 1]
            + is_.get("gap_2", 0.0) * gap[t - 2]
            + is_.get("rr", 0.0) * (r[t - 1] - fit.rstar)
            + is_.get("ext_1", 0.0) * ext_last
            + is_.get("covid", 0.0) * covid
        )
        cost = sum(pc.get(f"dfx_{j}", 0.0) * _known(dfx, t - j) for j in range(1, FX_LAGS + 1))
        cost += sum(pc.get(f"dcom_{j}", 0.0) * _known(dcom, t - j) for j in range(1, COM_LAGS + 1))
        pf[t] = float(
            pe[t]
            + pc.get("const", 0.0)
            + pc.get("pi1_rel", 0.0) * (pf[t - 1] - pe[t])
            + pc.get("pi2_rel", 0.0) * (pf[t - 2] - pe[t])
            + pc.get("gap_1", 0.0) * gap[t - 1]
            + cost
            + pc.get("covid", 0.0) * covid
        )
        if t > m0 and selic_path is not None and t in selic_path.index:
            i[t] = float(selic_path.loc[t])  # a scenario imposes the policy path (plan A8)
        elif t > m0:
            target = float(targets(pd.PeriodIndex([t]))[t])
            i[t] = fit.rule.step(i[t - 1], float(expected[t]), target, gap[t - 1])
        r[t] = float(real_rate(i[t], float(expected[t])))

    idx = pd.period_range(m0, last, freq="M")
    free_nsa = fit.stl.reseasonalise(pd.Series({t: pf[t] for t in idx}))
    admin = focus_monthly_path(panel, "focus_ipca_admin_annual", panel.monthly("ipca_admin_m"), last)
    headline = fit.weight * free_nsa + (1.0 - fit.weight) * admin.loc[idx]
    return {
        "headline": headline,
        "free_sa": pd.Series({t: pf[t] for t in idx}),
        "gap": pd.Series({t: gap[t] for t in idx}),
        "selic": pd.Series({t: i[t] for t in idx}),
        "expected": expected,
    }


def _gdp_satellite(panel: Panel) -> dict[int, float]:
    """The shared IBC-Br bridge on an AR(p) activity path (identical to ibc_bridge's mapping)."""
    m0 = month_of(panel.origin)
    ibc = nowcast_level(panel.monthly("ibc_br"), m0 - 1)
    g = growth(ibc).dropna().to_numpy()
    p, beta = fit_ar(g, 3)
    ahead = forecast_ar(g, p, beta, 15)
    levels = {m0 - 1: float(ibc.loc[m0 - 1])}
    for j, v in enumerate(ahead):
        levels[m0 + j] = levels[m0 + j - 1] * np.exp(v / 100.0)
    gdp_fc, _ = bridge_gdp(panel, pd.Series(levels).sort_index(), panel.origin)
    return gdp_fc


class NewKeynesian:
    model_id = "new_keynesian"
    school = "new_keynesian"
    restricted = False

    def __init__(self, variant: str = "R1"):
        if variant not in VARIANTS:
            raise ValueError(f"unknown NK variant {variant}")
        self.variant = variant
        self.fit: NKFit | None = None

    def estimate(self, panel: Panel) -> NKFit:
        self.fit = estimate(panel, self.variant, self.restricted)
        return self.fit

    def diagnostics(self, panel: Panel) -> dict:
        fit = self.estimate(panel)
        rule = fit.rule.params
        rho = float(rule.get("i_lag", np.nan))
        return diagnostics_payload(
            panel,
            variant=self.variant,
            equations={"pc": fit.pc, "is": fit.is_, "rule": fit.rule.fit},
            sample=fit.sample,
            extra={
                "rstar": fit.rstar,
                "rstar_converged": fit.rstar_converged,
                "free_weight": fit.weight,
                "taylor_long_run": float(rule.get("pi_gap", np.nan) / (1 - rho)) if rho < 1 else None,
                "gap": {"last": float(fit.gap.iloc[-1]), "sd": float(fit.gap.std())},
                "restricted": self.restricted,
            },
        )

    def forecast(self, panel: Panel, selic_path: pd.Series | None = None) -> list[Forecast]:
        fit = self.estimate(panel)
        m0 = month_of(panel.origin)
        paths = simulate(panel, fit, m0 + 14, selic_path)
        idx = pd.period_range(m0, m0 + 12, freq="M")
        rows = ipca_rows(paths["headline"].loc[idx], panel.monthly("ipca_m"), panel.origin)
        gdp = panel.quarterly("gdp_qq")
        rows += marked(
            gdp_rows(_gdp_satellite(panel), panel.origin, float(gdp.iloc[-1])),
            "satellite_bridge; shared with ibc_bridge",
        )
        rows += selic_rows(paths["selic"], panel.origin, float(panel.monthly("selic_target").iloc[-1]))
        return validate_rows(rows, self.model_id)


class NewKeynesianRestricted(NewKeynesian):
    """The nested comparison (plan A4): the same model without the gap in the Phillips curve."""

    model_id = "new_keynesian_restricted"
    restricted = True
