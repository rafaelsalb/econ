"""FTPL Phase 2 and Phase 3 analyses (specs/fiscal_ftpl.plan.md).

Historical analyses on the validation window, pre-registered in
docs/PREREGISTRATION.md (2026-11-28 c). They answer "when, if ever, was Brazil
in a fiscal-theory regime?" (Phase 3, Markov switching) and "how much of
Brazil's unexpected inflation was news about surpluses?" (Phase 2, Cochrane's
valuation decomposition). Neither is a forecast; both use data visible at the
end of 2019 only.
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass
from datetime import date

import numpy as np
import pandas as pd
from statsmodels.tsa.regime_switching.markov_regression import MarkovRegression

from .ingest import load_observations
from .models.phase2_common import primary_surplus
from .models.units import real_rate, to_quarterly
from .targets import compound, target_for
from .vintage import Panel

AS_OF = date(2019, 12, 31)
START_M = pd.Period("2004-01", "M")
CRISIS = (pd.Period("2015-01", "M"), pd.Period("2016-12", "M"))
FTPL_CRISIS_SHARE = 0.5
RHO = 0.99
RHO_ROBUST = (0.98, 0.995)
SURPLUS_SHARE_MATERIAL = 0.25
DECOMP_START = pd.Period("2004Q1", "Q")
CALM_Q = (pd.Period("2006Q1", "Q"), pd.Period("2013Q4", "Q"))
CRISIS_Q = (pd.Period("2015Q1", "Q"), pd.Period("2016Q4", "Q"))


def _panel(obs: pd.DataFrame | None) -> Panel:
    return Panel.build(AS_OF, obs if obs is not None else load_observations())


def _monthly(panel: Panel) -> pd.DataFrame:
    d = pd.concat(
        [
            panel.monthly("selic_target").rename("i"),
            panel.monthly("focus_ipca_12m").rename("e"),
            primary_surplus(panel).rename("s"),
            panel.monthly("net_debt_gdp").rename("nd"),
            panel.monthly("interest_12m_gdp").rename("int12"),
            panel.monthly("ipca_m").rename("pi"),
            (100 * np.log(panel.monthly("ibc_br")).diff()).rename("ibc_g"),
        ],
        axis=1,
    )
    d["target"] = [target_for(p.start_time.date()) for p in d.index]
    d["impl_ann"] = 100.0 * d["int12"] / d["nd"].shift(12)
    d["pi12"] = 100.0 * ((1 + d["pi"] / 100).rolling(12).apply(np.prod, raw=True) - 1)
    d["ibc12"] = d["ibc_g"].rolling(12).sum()
    return d


def fiscal_threshold(d: pd.DataFrame) -> float:
    """(r - g)/(1 + g): the surplus response that just stabilises debt (annual)."""
    est = d[d.index >= START_M]
    r = float(real_rate(est["impl_ann"], est["pi12"]).dropna().mean()) / 100.0
    g = float(est["ibc12"].dropna().mean()) / 100.0
    return (r - g) / (1.0 + g)


def _markov(y: pd.Series, X: pd.DataFrame, seed: int = 7):
    # One variance for both regimes: with a step-function policy rate a
    # regime-specific variance can collapse to zero (docs/PREREGISTRATION.md).
    model = MarkovRegression(y.to_numpy(), k_regimes=2, exog=X.to_numpy(), switching_variance=False)
    # Steady-state start probabilities fail when a regime is nearly absorbing;
    # start from equal odds instead.
    model.initialize_known(np.array([0.5, 0.5]))
    best = None
    rng = np.random.default_rng(seed)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        # Several starts: switching likelihoods are multimodal.
        for k in range(10):
            try:
                start = None if k == 0 else model.start_params * (1 + 0.2 * rng.standard_normal(len(model.start_params)))
                res = model.fit(start_params=start, disp=False, maxiter=500)
            except Exception:  # noqa: BLE001
                continue
            if best is None or res.llf > best.llf:
                best = res
    if best is None:
        raise RuntimeError("Markov-switching fit failed at every start")
    return best


@dataclass
class RegimeResult:
    probabilities: pd.DataFrame
    monetary: list[dict]
    fiscal: list[dict]
    threshold: float
    ftpl_share_all: float
    ftpl_share_crisis: float
    supported: bool


def regimes(obs: pd.DataFrame | None = None) -> RegimeResult:
    d = _monthly(_panel(obs))
    d["i_1"], d["nd_1"], d["ibc12_1"] = d["i"].shift(1), d["nd"].shift(1), d["ibc12"].shift(1)
    d["pi_gap"] = d["e"] - d["target"]
    d = d[d.index >= START_M]

    mon = d.dropna(subset=["i", "i_1", "pi_gap"])
    res_m = _markov(mon["i"], pd.DataFrame({"i_1": mon["i_1"], "pi_gap": mon["pi_gap"]}, index=mon.index))
    fis = d.dropna(subset=["s", "nd_1", "ibc12_1"])
    res_f = _markov(fis["s"], pd.DataFrame({"nd_1": fis["nd_1"], "ibc12_1": fis["ibc12_1"]}, index=fis.index))
    threshold = fiscal_threshold(_monthly(_panel(obs)))

    def regime_params(res, names):
        """statsmodels adds the constant itself: const[s], then x1[s], x2[s]."""
        out = []
        p = dict(zip(res.model.param_names, res.params))
        keys = ["const"] + [f"x{j}" for j in range(1, len(names))]
        for s in range(2):
            out.append({n: float(p[f"{k}[{s}]"]) for k, n in zip(keys, names)})
        return out

    mon_params = regime_params(res_m, ["const", "i_lag", "pi_gap"])
    for r in mon_params:
        rho = r["i_lag"]
        r["long_run"] = r["pi_gap"] / (1 - rho) if rho < 1 else float("inf")
        r["passive"] = bool(rho < 1 and r["long_run"] < 1)
    fis_params = regime_params(res_f, ["const", "gamma", "beta"])
    for r in fis_params:
        r["margin"] = r["gamma"] - threshold
        r["active"] = bool(r["margin"] < 0)

    pm = pd.DataFrame(res_m.smoothed_marginal_probabilities, index=mon.index)
    pf = pd.DataFrame(res_f.smoothed_marginal_probabilities, index=fis.index)
    passive = sum(pm[s] for s in range(2) if mon_params[s]["passive"]) if any(r["passive"] for r in mon_params) else pm[0] * 0
    active = sum(pf[s] for s in range(2) if fis_params[s]["active"]) if any(r["active"] for r in fis_params) else pf[0] * 0
    probs = pd.concat([passive.rename("p_monetary_passive"), active.rename("p_fiscal_active")], axis=1).dropna()
    probs["ftpl"] = (probs["p_monetary_passive"] > 0.5) & (probs["p_fiscal_active"] > 0.5)
    crisis = probs[(probs.index >= CRISIS[0]) & (probs.index <= CRISIS[1])]
    share_crisis = float(crisis["ftpl"].mean()) if len(crisis) else float("nan")
    return RegimeResult(
        probabilities=probs,
        monetary=mon_params,
        fiscal=fis_params,
        threshold=threshold,
        ftpl_share_all=float(probs["ftpl"].mean()),
        ftpl_share_crisis=share_crisis,
        supported=bool(share_crisis > FTPL_CRISIS_SHARE),
    )


# --- Phase 2: the valuation decomposition ------------------------------------


def quarterly_frame(obs: pd.DataFrame | None = None) -> pd.DataFrame:
    panel = _panel(obs)
    d = _monthly(panel)
    q = pd.DataFrame(index=pd.period_range(DECOMP_START, pd.Period(AS_OF, "Q"), freq="Q"))
    grouped = d.groupby(d.index.asfreq("Q"))
    complete = grouped["pi"].count() == 3
    q["pi"] = grouped["pi"].apply(compound)[complete] / 100.0
    q["rn"] = to_quarterly(grouped["impl_ann"].mean()) / 100.0
    q["s"] = (grouped["s"].mean() / 4.0) / grouped["nd"].last().shift(1)
    q["v"] = np.log(grouped["nd"].last() / 100.0)
    gdp = panel.quarterly("gdp_sa")
    q["g"] = (gdp / gdp.shift(1) - 1.0)
    return q.dropna()


@dataclass
class Decomposition:
    rho: float
    shares: dict[str, float]
    crisis_share: float
    calm_share: float
    components: pd.DataFrame


def decompose(q: pd.DataFrame, rho: float = RHO) -> Decomposition:
    cols = ["pi", "rn", "g", "s", "v"]
    x = q[cols] - q[cols].mean()
    Y, X = x.iloc[1:].to_numpy(), x.iloc[:-1].to_numpy()
    A = np.linalg.lstsq(X, Y, rcond=None)[0].T
    eps = Y - X @ A.T
    n = len(cols)
    e = {c: np.eye(n)[i] for i, c in enumerate(cols)}
    M = np.linalg.inv(np.eye(n) - rho * A)
    comp = pd.DataFrame(index=x.index[1:])
    comp["pi_shock"] = eps @ e["pi"]
    comp["surplus_news"] = -(eps @ (e["s"] @ M))
    comp["growth_news"] = -(eps @ (e["g"] @ M))
    comp["discount_news"] = eps @ ((e["rn"] - e["pi"]) @ (rho * A @ M))
    comp["bond_return"] = eps @ e["rn"]
    var = float(comp["pi_shock"].var())
    shares = {
        c: float(np.cov(comp[c], comp["pi_shock"])[0, 1] / var)
        for c in ["surplus_news", "growth_news", "discount_news", "bond_return"]
    }

    def window(lo, hi):
        w = comp[(comp.index >= lo) & (comp.index <= hi)]
        denom = float((w["pi_shock"] ** 2).sum())
        return float((w["surplus_news"] * w["pi_shock"]).sum() / denom) if denom > 0 else float("nan")

    return Decomposition(rho, shares, window(*CRISIS_Q), window(*CALM_Q), comp)


def decomposition_report(obs: pd.DataFrame | None = None) -> dict:
    q = quarterly_frame(obs)
    main = decompose(q, RHO)
    robust = {str(r): decompose(q, r).shares["surplus_news"] for r in RHO_ROBUST}
    return {
        "quarters": int(len(q)),
        "rho": RHO,
        "shares": main.shares,
        "surplus_share_robustness": robust,
        "surplus_share_crisis_2015_16": main.crisis_share,
        "surplus_share_calm_2006_13": main.calm_share,
        # The four shares sum to one only if the VAR respects the valuation
        # identity; a large gap means the decomposition cannot be read.
        "identity_gap": 1.0 - sum(main.shares.values()),
        "claim_material_share": bool(main.shares["surplus_news"] >= SURPLUS_SHARE_MATERIAL),
        "claim_rises_in_crisis": bool(main.crisis_share > main.calm_share),
        "note": "Book-value (implicit-rate) returns stand in for market returns on debt.",
    }
