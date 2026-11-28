"""Fiscal theory model, card v1.1.0 (specs/fiscal_ftpl.yaml).

Net debt identity with an implicit rate, a Bohn sustainability regression
(diagnostic), the New Keynesian v1.1 policy rule, an FX equation driven by
fiscal news, and an inflation equation with FX pass-through. Rungs: R2 adds
survey surplus news; R3 interacts fiscal news with a 2014-2016 regime dummy in
the FX equation (keeps R2). The restricted model has no fiscal news.

Simulation detail not fixed by the card: over the forecast the gap moves with
activity growth relative to the Hamilton trend's growth over the last 12
months, and the implicit rate stays at its last value.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from ..targets import month_of
from ..vintage import Panel
from .base import Forecast, validate_rows
from .common import gdp_rows, ipca_rows, selic_rows
from .phase2_common import (
    bridge_gdp,
    diagnostics_payload,
    level_path_from_growth,
    marked,
    primary_surplus,
)
from .school_common import (
    PolicyRule,
    activity,
    estimate_rule,
    ex_ante_real_rate,
    expectations_path,
    growth,
    hamilton_filter,
    ols_hac,
    targets,
    trailing_neutral_rate,
)
from .transforms import STLAdjustment, sa
from .units import real_rate, to_monthly

START = pd.Period("2006-01", "M")
RSTAR_WINDOW = 120
FX_CUMULATION = 6
IDENTITY_TOLERANCE = 1.0
REGIME = (pd.Period("2014-01", "M"), pd.Period("2016-12", "M"))
VARIANTS = ("R1", "R2", "R3")


def focus_annual_history(panel: Panel, series_id: str) -> pd.DataFrame:
    """Month-end Focus medians, one column per reference year."""
    g = panel.obs[panel.obs["series_id"] == series_id].copy()
    if g.empty:
        return pd.DataFrame()
    g = g[g["extra"].astype(str).str.strip().ne("")]
    g["year"] = g["extra"].astype(float).astype(int)
    g["month"] = pd.PeriodIndex(pd.to_datetime(g["ref_date"]), freq="M")
    g = g.sort_values("ref_date").groupby(["month", "year"])["value"].last()
    return g.unstack("year").sort_index()


def survey_news(panel: Panel) -> pd.Series:
    """Deficit news from the survey: -(3-month change in next year's median balance)."""
    hist = focus_annual_history(panel, "focus_primary_annual")
    out = {}
    for m in hist.index:
        year = m.year + 1
        if year in hist.columns and m - 3 in hist.index:
            now, before = hist.loc[m, year], hist.loc[m - 3, year]
            if pd.notna(now) and pd.notna(before):
                out[m] = -(float(now) - float(before))
    return pd.Series(out, name="fnf").sort_index()


def regime(p: pd.Period) -> float:
    return 1.0 if REGIME[0] <= p <= REGIME[1] else 0.0


@dataclass
class FiscalFit:
    sustainability: dict
    fiscal_margin: float
    fx: dict
    inflation: dict
    activity: dict
    rule: PolicyRule
    stl: STLAdjustment
    data: pd.DataFrame
    identity_error: float
    rstar: float
    gap: pd.Series
    trend_growth: float


def _frame(panel: Panel, variant: str) -> tuple[pd.DataFrame, STLAdjustment, pd.Series, float]:
    pi = panel.monthly("ipca_m")
    stl = sa(pi[pi.index >= pd.Period("2000-01", "M")])
    gap, trend = hamilton_filter(activity(panel))
    trend_growth = float(trend.diff().iloc[-12:].mean())
    d = pd.concat(
        [
            pi.rename("pi"),
            stl.adjusted.rename("pi_sa"),
            primary_surplus(panel).rename("s"),
            panel.monthly("net_debt_gdp").rename("nd"),
            panel.monthly("interest_12m_gdp").rename("int12"),
            growth(panel.monthly("ibc_br")).rename("ibc_g"),
            growth(panel.monthly("fx_usdbrl")).rename("dfx"),
            panel.monthly("selic_target").rename("i"),
            to_monthly(panel.monthly("focus_ipca_12m")).rename("pe"),
            ex_ante_real_rate(panel).rename("r"),
            gap.rename("gap"),
        ],
        axis=1,
    )
    if variant in {"R2", "R3"}:
        d = d.join(survey_news(panel))
    d["impl_ann"] = 100.0 * d["int12"] / d["nd"].shift(12)
    d["ibc12"] = d["ibc_g"].rolling(12).sum()
    d["pi12"] = 100.0 * ((1 + d["pi"] / 100).rolling(12).apply(np.prod, raw=True) - 1)
    d["fn"] = -(d["s"] - d["s"].shift(12))
    d["dfx6"] = d["dfx"].rolling(FX_CUMULATION).sum()
    d["regime"] = [regime(p) for p in d.index]
    return d, stl, gap, trend_growth


def _fx_columns(variant: str, restricted: bool) -> list[str]:
    if restricted:
        return ["dfx_1"]
    cols = ["dfx_1", "fn_1"]
    if variant in {"R2", "R3"}:
        cols.append("fnf_1")
    if variant == "R3":
        cols.append("regime_fn_1")
    return cols


def _inflation_columns(variant: str, restricted: bool) -> list[str]:
    cols = ["pi1_rel", "pi2_rel", "dfx6_1", "ibc_g_1"]
    if not restricted:
        cols.append("fn_1")
        if variant in {"R2", "R3"}:
            cols.append("fnf_1")
    return cols


def estimate(panel: Panel, variant: str = "R1", restricted: bool = False) -> FiscalFit:
    d, stl, gap, trend_growth = _frame(panel, variant)
    for col in ["s", "nd", "ibc_g", "dfx", "pi_sa", "fn", "dfx6", "r", "ibc12"]:
        d[f"{col}_1"] = d[col].shift(1)
    d["pi_sa_2"] = d["pi_sa"].shift(2)
    if "fnf" in d:
        d["fnf_1"] = d["fnf"].shift(1)
    d["regime_fn_1"] = d["regime"] * d["fn_1"]
    r_ann = d["r"].dropna()
    rstar = trailing_neutral_rate(r_ann, RSTAR_WINDOW)
    d["rr"] = d["r_1"] - rstar
    est = d[d.index >= START]

    sus = est.dropna(subset=["s", "nd_1", "ibc12_1"])
    sustainability = ols_hac(sus["s"], sus[["nd_1", "ibc12_1"]])
    real_impl = real_rate(est["impl_ann"], est["pi12"]).dropna()
    r_bar = float(real_impl.mean()) / 100.0
    g_bar = float(est["ibc12"].dropna().mean()) / 100.0
    margin = float(sustainability["params"]["nd_1"]) - (r_bar - g_bar) / (1.0 + g_bar)
    sustainability["params"] = sustainability["params"].copy()
    sustainability["params"]["fiscal_margin"] = margin

    fx_cols = _fx_columns(variant, restricted)
    fxd = est.dropna(subset=["dfx"] + fx_cols)
    # Before 2014 the regime dummy is all zeros and not identified (like COVID).
    fx_cols = [c for c in fx_cols if c != "regime_fn_1" or fxd[c].abs().sum() > 0]
    fx = ols_hac(fxd["dfx"], fxd[fx_cols])

    inf_cols = _inflation_columns(variant, restricted)
    infd = est.assign(
        lhs=est["pi_sa"] - est["pe"],
        pi1_rel=est["pi_sa_1"] - est["pe"],
        pi2_rel=est["pi_sa_2"] - est["pe"],
    ).dropna(subset=["lhs"] + inf_cols)
    if len(infd) < 36:
        raise ValueError(f"ftpl: {len(infd)} months for the inflation equation")
    inflation = ols_hac(infd["lhs"], infd[inf_cols])

    act = est.dropna(subset=["ibc_g", "ibc_g_1", "rr"])
    activity_fit = ols_hac(act["ibc_g"], act[["ibc_g_1", "rr"]])

    rule = estimate_rule(panel.monthly("selic_target"), panel.monthly("focus_ipca_12m"), gap, rstar, START)

    ident = est.dropna(subset=["nd", "nd_1", "impl_ann", "s", "pi", "ibc_g"])
    i_m = to_monthly(ident["impl_ann"]) / 100.0
    g_m = (1 + ident["pi"] / 100.0) * (1 + ident["ibc_g"] / 100.0) - 1
    predicted = ident["nd_1"] * (1 + i_m) / (1 + g_m) - ident["s"] / 12.0
    identity_error = float((ident["nd"] - predicted).abs().mean())

    return FiscalFit(
        sustainability=sustainability, fiscal_margin=margin, fx=fx, inflation=inflation,
        activity=activity_fit, rule=rule, stl=stl, data=d, identity_error=identity_error,
        rstar=rstar, gap=gap, trend_growth=trend_growth,
    )


def simulate(panel: Panel, fit: FiscalFit, last: pd.Period,
             selic_path: pd.Series | None = None) -> dict[str, pd.Series]:
    """Iterate from the earliest unobserved month to `last`, using data where it exists."""
    d = fit.data
    m0 = month_of(panel.origin)
    b_s = fit.sustainability["params"]
    b_x, b_p, b_a = fit.fx["params"], fit.inflation["params"], fit.activity["params"]
    expected = expectations_path(panel, last)
    origin_regime = regime(m0)

    def observed(col: str) -> dict:
        s = d[col].dropna()
        return {p: float(v) for p, v in s.items() if p <= m0}

    s, nd, dfx = observed("s"), observed("nd"), observed("dfx")
    pi_sa, ibc_g, i = observed("pi_sa"), observed("ibc_g"), observed("i")
    fnf = observed("fnf") if "fnf" in d else {}
    gap = {p: float(v) for p, v in fit.gap.items() if p <= m0}
    impl_last = float(d["impl_ann"].dropna().iloc[-1])
    first = min(max(x) for x in (s, nd, dfx, pi_sa, ibc_g, gap)) + 1
    r = {}
    for p in pd.period_range(first - 2, m0, freq="M"):
        if p in i and p in d.index and pd.notna(d.loc[p, "r"]):
            r[p] = float(d.loc[p, "r"])

    for t in pd.period_range(first, last, freq="M"):
        e_t = float(expected[t]) if t in expected.index else float(d["pe"].dropna().iloc[-1])
        pe_t = float(to_monthly(e_t))
        if t not in ibc_g:
            ibc_g[t] = float(b_a.get("const", 0.0) + b_a.get("ibc_g_1", 0.0) * ibc_g[t - 1]
                             + b_a.get("rr", 0.0) * (r.get(t - 1, e_t) - fit.rstar))
        ibc12 = sum(ibc_g.get(t - 1 - k, 0.0) for k in range(12))
        if t not in s:
            s[t] = float(b_s.get("const", 0.0) + b_s.get("nd_1", 0.0) * nd[t - 1]
                         + b_s.get("ibc12_1", 0.0) * ibc12)
        fn_prev = -(s[t - 1] - s.get(t - 13, s[t - 1]))
        fnf_prev = fnf.get(t - 1, 0.0)
        if t not in dfx:
            dfx[t] = float(b_x.get("const", 0.0) + b_x.get("dfx_1", 0.0) * dfx[t - 1]
                           + b_x.get("fn_1", 0.0) * fn_prev + b_x.get("fnf_1", 0.0) * fnf_prev
                           + b_x.get("regime_fn_1", 0.0) * origin_regime * fn_prev)
        if t not in pi_sa:
            dfx6 = sum(dfx.get(t - k, 0.0) for k in range(1, FX_CUMULATION + 1))
            pi_sa[t] = float(pe_t + b_p.get("const", 0.0)
                             + b_p.get("pi1_rel", 0.0) * (pi_sa[t - 1] - pe_t)
                             + b_p.get("pi2_rel", 0.0) * (pi_sa[t - 2] - pe_t)
                             + b_p.get("dfx6_1", 0.0) * dfx6 + b_p.get("fn_1", 0.0) * fn_prev
                             + b_p.get("fnf_1", 0.0) * fnf_prev + b_p.get("ibc_g_1", 0.0) * ibc_g[t - 1])
        if t not in gap:
            gap[t] = gap[t - 1] + ibc_g[t] - fit.trend_growth
        if t not in i and selic_path is not None and t in selic_path.index:
            i[t] = float(selic_path.loc[t])  # a scenario imposes the policy path (plan A8)
        elif t not in i:
            target = float(targets(pd.PeriodIndex([t]))[t])
            i[t] = fit.rule.step(i[t - 1], e_t, target, gap[t - 1])
        r[t] = float(real_rate(i[t], e_t))
        if t not in nd:
            g_m = (1 + pi_sa[t] / 100.0) * (1 + ibc_g[t] / 100.0) - 1
            nd[t] = float(nd[t - 1] * (1 + to_monthly(impl_last) / 100.0) / (1 + g_m) - s[t] / 12.0)

    idx = pd.period_range(m0, last, freq="M")
    return {
        "pi_sa": pd.Series({t: pi_sa[t] for t in idx}),
        "selic": pd.Series({t: i[t] for t in idx}),
        "ibc_g": pd.Series(ibc_g).sort_index(),
        "net_debt": pd.Series({t: nd[t] for t in idx}),
    }


class FiscalFTPL:
    model_id = "fiscal_ftpl"
    school = "fiscal_ftpl"
    restricted = False

    def __init__(self, variant: str = "R1"):
        if variant not in VARIANTS:
            raise ValueError(f"unknown FTPL variant {variant}")
        self.variant = variant

    def diagnostics(self, panel: Panel) -> dict:
        fit = estimate(panel, self.variant, self.restricted)
        rule = fit.rule.params
        rho = float(rule.get("i_lag", np.nan))
        sample = fit.data[fit.data.index >= START].dropna(subset=["pi_sa", "fn"])
        return diagnostics_payload(
            panel,
            variant=self.variant,
            equations={
                "sustainability": fit.sustainability,
                "rule": fit.rule.fit,
                "fx": fit.fx,
                "inflation": fit.inflation,
                "activity": fit.activity,
            },
            sample=sample,
            extra={
                "identity_error": fit.identity_error,
                "identity_ok": bool(fit.identity_error < IDENTITY_TOLERANCE),
                "fiscal_margin": fit.fiscal_margin,
                "taylor_long_run": float(rule.get("pi_gap", np.nan) / (1 - rho)) if rho < 1 else None,
                "rstar": fit.rstar,
                "restricted": self.restricted,
            },
        )

    def forecast(self, panel: Panel, selic_path: pd.Series | None = None) -> list[Forecast]:
        fit = estimate(panel, self.variant, self.restricted)
        m0 = month_of(panel.origin)
        paths = simulate(panel, fit, m0 + 14, selic_path)
        idx = pd.period_range(m0, m0 + 12, freq="M")
        pi_path = fit.stl.reseasonalise(paths["pi_sa"].loc[idx])

        last_month, last_level = panel.latest("ibc_br")
        g = paths["ibc_g"]
        g = g[(g.index > last_month) & (g.index <= m0 + 14)].to_numpy()
        ibc_level = level_path_from_growth(last_month, float(last_level), g, len(g))
        gdp_fc, _ = bridge_gdp(panel, ibc_level, panel.origin)

        rows = ipca_rows(pi_path, panel.monthly("ipca_m"), panel.origin)
        gdp = panel.quarterly("gdp_qq")
        rows += marked(
            gdp_rows(gdp_fc, panel.origin, float(gdp.iloc[-1])),
            "satellite_bridge; fiscal activity mapping",
        )
        rows += selic_rows(paths["selic"].loc[idx], panel.origin, float(panel.latest("selic_target")[1]))
        return validate_rows(rows, self.model_id)


class FiscalFTPLRestricted(FiscalFTPL):
    """The nested comparison (plan A4): no fiscal news in the FX and inflation equations."""

    model_id = "fiscal_ftpl_restricted"
    restricted = True
