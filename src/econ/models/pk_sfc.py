"""Post-Keynesian SFC model, card v1.1.0 (specs/pk_sfc.yaml).

Quarterly demand block on officially adjusted volumes, with disposable income,
money wealth and interest on public debt; monthly cost-push inflation block.
Rungs: R2 adds the household credit cycle to consumption; R3 adds an
endogenous markup to inflation (keeps R2). The restricted model removes the
stock feedbacks (wealth in consumption, interest income in disposable income).

Simulation details not fixed by the card: the minimum-wage rule never cuts the
real wage (negative GDP growth counts as zero, as under the law); credit
changes are zero after the last observation; FX and the Selic are flat at their
last observed level; quarters already observed keep their data.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from ..targets import compound, month_of, quarter_of
from ..vintage import Panel
from .base import Forecast, validate_rows
from .common import gdp_rows, ipca_rows, selic_rows
from .phase2_common import debt_step, diagnostics_payload, primary_surplus
from .school_common import growth, lags, ols_hac
from .transforms import STLAdjustment, sa
from .units import real_rate, to_monthly, to_quarterly

START_Q = pd.Period("2004Q1", "Q")
START_M = pd.Period("2004-01", "M")
IDENTITY_TOLERANCE = 0.001
COM_LAGS = 6
FX_LAGS = 3
VARIANTS = ("R1", "R2", "R3")
COMPONENTS = ("C", "I", "G", "X", "M")
VOLUME = {"C": "consumption_sa", "I": "investment_sa", "G": "govt_consumption_sa",
          "X": "exports_sa", "M": "imports_sa"}
NOMINAL = {"C": "consumption_nominal", "I": "investment_nominal", "G": "govt_consumption_nominal",
           "X": "exports_nominal", "M": "imports_nominal"}


# --- Monthly cost-push inflation -------------------------------------------


def _wage(min_wage: pd.Series) -> pd.Series:
    """Monthly equivalent of 12-month minimum-wage growth (% per month)."""
    return to_monthly(100.0 * (min_wage / min_wage.shift(12) - 1.0))


def _cost_index(panel_mw: pd.Series, com: pd.Series, omega: float) -> pd.Series:
    return omega * np.log(panel_mw) + (1.0 - omega) * np.log(com)


@dataclass
class InflationFit:
    fit: dict
    stl: STLAdjustment
    omega: float | None


def _inflation_frame(panel: Panel) -> tuple[pd.DataFrame, STLAdjustment]:
    pi = panel.monthly("ipca_m")
    stl = sa(pi[pi.index >= pd.Period("2000-01", "M")])
    mw = panel.monthly("min_wage")
    d = pd.concat([stl.adjusted.rename("pi"), _wage(mw).rename("wage")], axis=1)
    d = d.join(lags(growth(panel.monthly("commodities_brl")), "dcom", COM_LAGS))
    d = d.join(lags(growth(panel.monthly("fx_usdbrl")), "dfx", FX_LAGS))
    d["pi_1"], d["pi_2"] = d["pi"].shift(1), d["pi"].shift(2)
    d["wage_1"] = d["wage"].shift(1)
    return d, stl


INFLATION_TERMS = (["pi_1", "pi_2", "wage_1"] + [f"dcom_{j}" for j in range(1, COM_LAGS + 1)]
                   + [f"dfx_{j}" for j in range(1, FX_LAGS + 1)])


def estimate_inflation(panel: Panel, variant: str) -> InflationFit:
    d, stl = _inflation_frame(panel)
    est = d[d.index >= START_M].dropna(subset=["pi"] + INFLATION_TERMS)
    fit = ols_hac(est["pi"], est[INFLATION_TERMS])
    if variant != "R3":
        return InflationFit(fit=fit, stl=stl, omega=None)
    b = fit["params"]
    w = float(b["wage_1"])
    k = float(sum(b[f"dcom_{j}"] for j in range(1, COM_LAGS + 1)))
    omega = w / (w + k) if w > 0 and k > 0 else 0.5
    omega = float(min(max(omega, 0.0), 1.0))
    level = np.log((1 + panel.monthly("ipca_m") / 100).cumprod())
    ec = 100.0 * (level - _cost_index(panel.monthly("min_wage"), panel.monthly("commodities_brl"), omega))
    est = est.join(ec.shift(1).rename("ec_1")).dropna(subset=["ec_1"])
    fit = ols_hac(est["pi"], est[INFLATION_TERMS + ["ec_1"]])
    return InflationFit(fit=fit, stl=stl, omega=omega)


def _annual_gdp_growth(gdp_sa: pd.Series, year: int) -> float:
    """Real growth of the annual average SA volume; last four quarters if the year is incomplete."""
    levels = gdp_sa.groupby(gdp_sa.index.year)
    counts = levels.count()
    if year in counts.index and counts[year] == 4 and year - 1 in counts.index:
        return float(100.0 * (levels.mean()[year] / levels.mean()[year - 1] - 1.0))
    tail = gdp_sa.iloc[-8:]
    return float(100.0 * (tail.iloc[-4:].mean() / tail.iloc[:4].mean() - 1.0))


def simulate_inflation(panel: Panel, fit: InflationFit, last: pd.Period) -> pd.Series:
    """Unadjusted monthly IPCA for the months after the last observation through `last`."""
    b = fit.fit["params"]
    pi_obs = panel.monthly("ipca_m")
    pi_sa = {p: float(v) for p, v in fit.stl.adjusted.items()}
    mw = {p: float(v) for p, v in panel.monthly("min_wage").items()}
    dcom = growth(panel.monthly("commodities_brl")).dropna()
    dfx = growth(panel.monthly("fx_usdbrl")).dropna()
    com = panel.monthly("commodities_brl")
    gdp_sa = panel.quarterly("gdp_sa")
    nsa = {p: float(v) for p, v in pi_obs.items()}
    level = float(np.log((1 + pi_obs / 100).cumprod()).iloc[-1])
    com_last = float(np.log(com.iloc[-1]))
    first = pi_obs.index[-1] + 1
    for t in pd.period_range(first, last, freq="M"):
        if t not in mw:
            if t.month == 1:
                prev_year = pd.period_range(pd.Period(f"{t.year - 1}-01", "M"), t - 1, freq="M")
                infl = compound(pd.Series([nsa[p] for p in prev_year]))
                real = max(_annual_gdp_growth(gdp_sa, t.year - 2), 0.0)
                mw[t] = mw[t - 1] * (1 + infl / 100.0) * (1 + real / 100.0)
            else:
                mw[t] = mw[t - 1]
        wage_1 = float(to_monthly(100.0 * (mw[t - 1] / mw[t - 13] - 1.0)))
        cost = sum(b.get(f"dcom_{j}", 0.0) * (float(dcom.loc[t - j]) if t - j in dcom.index else 0.0)
                   for j in range(1, COM_LAGS + 1))
        cost += sum(b.get(f"dfx_{j}", 0.0) * (float(dfx.loc[t - j]) if t - j in dfx.index else 0.0)
                    for j in range(1, FX_LAGS + 1))
        ec = 0.0
        if fit.omega is not None:
            ec = 100.0 * (level - (fit.omega * np.log(mw[t - 1]) + (1 - fit.omega) * com_last))
        pi_sa[t] = float(b.get("const", 0.0) + b.get("pi_1", 0.0) * pi_sa[t - 1]
                         + b.get("pi_2", 0.0) * pi_sa[t - 2] + b.get("wage_1", 0.0) * wage_1
                         + cost + b.get("ec_1", 0.0) * ec)
        nsa[t] = pi_sa[t] + fit.stl.factor(t)
        level += np.log1p(nsa[t] / 100.0)
    idx = pd.period_range(first, last, freq="M")
    return pd.Series({t: nsa[t] for t in idx})


# --- Quarterly demand block ------------------------------------------------


def _quarter_mean(monthly: pd.Series, complete: bool = True) -> pd.Series:
    g = monthly.groupby(monthly.index.asfreq("Q"))
    out = g.mean()
    return out[g.count() == 3] if complete else out


def _quarter_last(monthly: pd.Series) -> pd.Series:
    g = monthly.groupby(monthly.index.asfreq("Q"))
    return g.last()[g.count() == 3]


def demand_frame(panel: Panel, ipca_m: pd.Series, selic_m: pd.Series, fx_m: pd.Series) -> tuple[pd.DataFrame, dict]:
    """Quarterly variables; monthly inputs may be extended past the origin."""
    q = pd.DataFrame({k: growth(panel.quarterly(VOLUME[k])) for k in COMPONENTS})
    q.columns = [f"g{k}" for k in COMPONENTS]
    q["gY"] = growth(panel.quarterly("gdp_sa"))
    nominal = pd.DataFrame({k: panel.quarterly(NOMINAL[k]) for k in COMPONENTS})
    gdp_nom = panel.quarterly("gdp_nominal")
    shares = nominal.rolling(4).sum().div(gdp_nom.rolling(4).sum(), axis=0).shift(1)
    for k in COMPONENTS:
        q[f"s{k}"] = shares[k]
    q["inv"] = q["gY"] - (q["sC"] * q["gC"] + q["sI"] * q["gI"] + q["sG"] * q["gG"]
                          + q["sX"] * q["gX"] - q["sM"] * q["gM"])

    pi_q = ipca_m.groupby(ipca_m.index.asfreq("Q")).apply(compound)
    pi_q = pi_q[ipca_m.groupby(ipca_m.index.asfreq("Q")).count() == 3]
    price = (1 + ipca_m / 100).cumprod()
    p_avg, p_end = _quarter_mean(price), _quarter_last(price)
    yd_nom = _quarter_last(panel.monthly("household_income_nominal")) * 3.0
    yd_real = np.log(yd_nom / p_avg).dropna()
    v_real = np.log(_quarter_last(panel.monthly("m2")) / p_end).dropna()
    yd_adj = sa(yd_real[yd_real.index >= pd.Period("2003Q1", "Q")])
    v_adj = sa(v_real[v_real.index >= pd.Period("2003Q1", "Q")])
    q = q.join(pi_q.rename("pi_q"), how="outer")
    q["gYD"] = 100.0 * yd_adj.adjusted.diff()
    q["gV"] = 100.0 * v_adj.adjusted.diff()
    q["wy"] = v_adj.adjusted - (yd_adj.adjusted + np.log(4.0))
    q["int"] = _quarter_last(panel.monthly("interest_12m_gdp"))
    q["dint"] = q["int"].diff()
    selic_q = _quarter_mean(selic_m)
    q["rq"] = real_rate(to_quarterly(selic_q), q["pi_q"], "q", "q")
    q["drer"] = growth(_quarter_mean(fx_m)) - q["pi_q"]
    q["gDD"] = (q["sC"] * q["gC"] + q["sI"] * q["gI"] + q["sG"] * q["gG"]) / (q["sC"] + q["sI"] + q["sG"])
    q["debt"] = _quarter_last(panel.monthly("debt_gdp"))
    q["surplus"] = _quarter_mean(primary_surplus(panel))
    credit = _quarter_last(panel.monthly("credit_total"))
    q["dcy"] = 100.0 * credit.diff() / (4.0 * yd_nom)
    q["cy_ratio"] = nominal["C"].rolling(4).sum() / (yd_nom.rolling(4).sum())
    for col in ["gYD", "gY", "gI", "gG", "gX", "gV", "wy", "rq", "drer", "inv", "dcy"]:
        q[f"{col}_1"] = q[col].shift(1)
    q["gap_yc"] = q["gYD"] - q["gC"]
    return q, {"yd": yd_adj, "v": v_adj}


@dataclass
class SFCFit:
    eq: dict[str, dict]
    inflation: InflationFit
    data: pd.DataFrame
    mpc: float
    cy_ratio: float


def _consumption_cols(variant: str, restricted: bool) -> list[str]:
    cols = ["gYD", "gYD_1"] + ([] if restricted else ["wy_1"])
    if variant in {"R2", "R3"}:
        cols.append("dcy_1")
    return cols


def estimate(panel: Panel, variant: str = "R1", restricted: bool = False) -> SFCFit:
    infl = estimate_inflation(panel, variant)
    q, _ = demand_frame(panel, panel.monthly("ipca_m"), panel.monthly("selic_target"),
                        panel.monthly("fx_usdbrl"))
    est = q[q.index >= START_Q]

    def fit(name: str, lhs: str, cols: list[str]) -> dict:
        df = est.dropna(subset=[lhs] + cols)
        if len(df) < 16:
            raise ValueError(f"sfc: {len(df)} quarters for {name}")
        return ols_hac(df[lhs], df[cols], maxlags=4)

    eq = {
        "consumption": fit("consumption", "gC", _consumption_cols(variant, restricted)),
        "income": fit("income", "gYD", ["gY"] + ([] if restricted else ["dint"])),
        "investment": fit("investment", "gI", ["gI_1", "gY_1", "rq_1"]),
        "government": fit("government", "gG", ["gG_1"]),
        "exports": fit("exports", "gX", ["gX_1", "drer_1"]),
        "imports": fit("imports", "gM", ["gDD", "drer_1"]),
        "wealth": fit("wealth", "gV", ["gap_yc", "gV_1"]),
        "inventories": fit("inventories", "inv", ["inv_1"]),
    }
    # Names the card's tests use.
    eq["investment"]["params"] = eq["investment"]["params"].rename({"gY_1": "gy_1", "gI_1": "gi_1"})
    eq["investment"]["tstats"] = eq["investment"]["tstats"].rename({"gY_1": "gy_1", "gI_1": "gi_1"})
    cy = float(est["cy_ratio"].dropna().mean())
    c = eq["consumption"]["params"]
    mpc = float((c["gYD"] + c["gYD_1"]) * cy)
    eq["consumption"]["params"] = c.copy()
    eq["consumption"]["params"]["mpc"] = mpc
    return SFCFit(eq=eq, inflation=infl, data=est, mpc=mpc, cy_ratio=cy)


def _extend(monthly: pd.Series, last: pd.Period, path: pd.Series | None = None) -> pd.Series:
    """Observed months, then `path`, else the last value, through `last`."""
    out = monthly.copy()
    for t in pd.period_range(out.index[-1] + 1, last, freq="M"):
        out.loc[t] = float(path.loc[t]) if path is not None and t in path.index else float(out.iloc[-1])
    return out.sort_index()


def simulate(panel: Panel, fit: SFCFit, last_q: pd.Period,
             selic_path: pd.Series | None = None) -> dict:
    last_m = last_q.asfreq("M", how="end")
    pi_fc = simulate_inflation(panel, fit.inflation, last_m)
    ipca = _extend(panel.monthly("ipca_m"), last_m, pi_fc)
    # The Selic is exogenous: flat at the origin, or a scenario path (plan A8).
    selic = _extend(panel.monthly("selic_target"), last_m, selic_path)
    fx = _extend(panel.monthly("fx_usdbrl"), last_m)
    q, _ = demand_frame(panel, ipca, selic, fx)

    required = ["gY", "gC", "gI", "gG", "gX", "gM", "gYD", "gV", "wy", "int", "debt", "inv"]
    observed = q.dropna(subset=required)
    start = observed.index[-1]
    e = {k: v["params"] for k, v in fit.eq.items()}
    st = {col: {start: float(observed.loc[start, col])} for col in required}
    st["dcy"] = {start: float(q.loc[start, "dcy"]) if pd.notna(q.loc[start, "dcy"]) else 0.0}
    shares = {k: float(observed.loc[start, f"s{k}"]) for k in COMPONENTS}
    surplus = float(q["surplus"].dropna().iloc[-1])
    int_last, debt_last = st["int"][start], st["debt"][start]
    identity_errors = []
    selic_last = float(panel.monthly("selic_target").iloc[-1])

    for t in pd.period_range(start + 1, last_q, freq="Q"):
        pi_q = float(q.loc[t, "pi_q"])
        rq_1 = float(q.loc[t - 1, "rq"])
        drer_1 = float(q.loc[t - 1, "drer"])
        gI = e["investment"].get("const", 0.0) + e["investment"].get("gi_1", 0.0) * st["gI"][t - 1] \
            + e["investment"].get("gy_1", 0.0) * st["gY"][t - 1] + e["investment"].get("rq_1", 0.0) * rq_1
        gG = e["government"].get("const", 0.0) + e["government"].get("gG_1", 0.0) * st["gG"][t - 1]
        gX = e["exports"].get("const", 0.0) + e["exports"].get("gX_1", 0.0) * st["gX"][t - 1] \
            + e["exports"].get("drer_1", 0.0) * drer_1
        inv = e["inventories"].get("const", 0.0) + e["inventories"].get("inv_1", 0.0) * st["inv"][t - 1]
        rate = float(selic[selic.index.asfreq("Q") == t].mean()) if selic_path is not None else selic_last
        debt = debt_step(st["debt"][t - 1], rate, st["gY"][t - 1] + pi_q, surplus, 4)
        int_t = int_last * debt / debt_last if debt_last else int_last
        dint = int_t - st["int"][t - 1]

        c, y, m = e["consumption"], e["income"], e["imports"]
        sC, sI, sG, sX, sM = (shares[k] for k in COMPONENTS)
        dd = sC + sI + sG
        # Unknowns: gY, gYD, gC, gM (simultaneous through the identity).
        A = np.array([
            [1.0, 0.0, -sC, sM],
            [-y.get("gY", 0.0), 1.0, 0.0, 0.0],
            [0.0, -c.get("gYD", 0.0), 1.0, 0.0],
            [0.0, 0.0, -m.get("gDD", 0.0) * sC / dd, 1.0],
        ])
        rhs = np.array([
            sI * gI + sG * gG + sX * gX + inv,
            y.get("const", 0.0) + y.get("dint", 0.0) * dint,
            c.get("const", 0.0) + c.get("gYD_1", 0.0) * st["gYD"][t - 1]
            + c.get("wy_1", 0.0) * st["wy"][t - 1] + c.get("dcy_1", 0.0) * st["dcy"][t - 1],
            m.get("const", 0.0) + m.get("gDD", 0.0) * (sI * gI + sG * gG) / dd + m.get("drer_1", 0.0) * drer_1,
        ])
        gY, gYD, gC, gM = np.linalg.solve(A, rhs)
        total = sC * gC + sI * gI + sG * gG + sX * gX - sM * gM + inv
        identity_errors.append(abs(gY - total) / 100.0)
        gV = e["wealth"].get("const", 0.0) + e["wealth"].get("gap_yc", 0.0) * (gYD - gC) \
            + e["wealth"].get("gV_1", 0.0) * st["gV"][t - 1]
        for name, val in [("gY", gY), ("gC", gC), ("gI", gI), ("gG", gG), ("gX", gX), ("gM", gM),
                          ("gYD", gYD), ("gV", gV), ("inv", inv), ("debt", debt), ("int", int_t)]:
            st[name][t] = float(val)
        st["wy"][t] = st["wy"][t - 1] + (gV - gYD) / 100.0
        st["dcy"][t] = 0.0
    return {
        "gY": pd.Series(st["gY"]).sort_index(),
        "debt": pd.Series(st["debt"]).sort_index(),
        "ipca": ipca,
        "identity_error": float(max(identity_errors)) if identity_errors else 0.0,
        "start": start,
    }


class PostKeynesianSFC:
    model_id = "pk_sfc"
    school = "pk_sfc"
    restricted = False

    def __init__(self, variant: str = "R1"):
        if variant not in VARIANTS:
            raise ValueError(f"unknown SFC variant {variant}")
        self.variant = variant

    def diagnostics(self, panel: Panel) -> dict:
        fit = estimate(panel, self.variant, self.restricted)
        sim = simulate(panel, fit, quarter_of(panel.origin) + 4)
        eqs = dict(fit.eq)
        eqs["inflation"] = fit.inflation.fit
        hist = fit.data.dropna(subset=["gY", "inv"])
        return diagnostics_payload(
            panel,
            variant=self.variant,
            equations=eqs,
            sample=fit.data.dropna(subset=["gC", "gYD", "gYD_1"]),
            extra={
                "identity_error": sim["identity_error"],
                "identity_ok": bool(sim["identity_error"] < IDENTITY_TOLERANCE),
                "historical_inventory_contribution_sd": float(hist["inv"].std()),
                "mpc": fit.mpc,
                "consumption_income_ratio": fit.cy_ratio,
                "markup_weight": fit.inflation.omega,
                "restricted": self.restricted,
            },
        )

    def forecast(self, panel: Panel, selic_path: pd.Series | None = None) -> list[Forecast]:
        fit = estimate(panel, self.variant, self.restricted)
        q0 = quarter_of(panel.origin)
        m0 = month_of(panel.origin)
        sim = simulate(panel, fit, q0 + 4, selic_path)
        g = sim["gY"]
        gdp_fc = {h: float(100.0 * (np.exp(g[q0 + h] / 100.0) - 1.0)) for h in range(5)}
        idx = pd.period_range(m0, m0 + 12, freq="M")
        rows = ipca_rows(sim["ipca"].loc[idx], panel.monthly("ipca_m"), panel.origin)
        gdp = panel.quarterly("gdp_qq")
        grows = gdp_rows(gdp_fc, panel.origin, float(gdp.iloc[-1]))
        for row in grows:
            row.notes = "sfc_identity"
        rows += grows
        selic = float(panel.latest("selic_target")[1])
        spath = pd.Series(selic, index=idx)
        if selic_path is not None:
            spath.update(selic_path[selic_path.index.isin(idx[1:])])
        srows = selic_rows(spath, panel.origin, selic)
        for row in srows:
            row.notes = "satellite_exogenous_selic"
        rows += srows
        return validate_rows(rows, self.model_id)


class PostKeynesianSFCRestricted(PostKeynesianSFC):
    """The nested comparison (plan A4): no wealth or interest-income feedbacks."""

    model_id = "pk_sfc_restricted"
    restricted = True
