"""Phase 2/3 work: Monetarist HBVAR, FTPL regimes and decomposition, PK balances."""

from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd
import pytest

from econ import fiscal_analysis, sectoral
from econ.models.common import MinnesotaBVAR
from econ.models.monetarist import MonetaristHBVAR
from econ.vintage import Panel


def test_sum_of_coefficients_dummies_pull_toward_unit_roots():
    rng = np.random.default_rng(2)
    y = np.cumsum(rng.normal(size=(80, 2)), axis=0) + 10
    plain = MinnesotaBVAR(p=1, lam=0.2, prior_means=[0.0, 0.0]).fit(y)
    dlrs = MinnesotaBVAR(p=1, lam=0.2, prior_means=[0.0, 0.0], sum_coef=0.1).fit(y)
    own = lambda b: b.B[0, 1] + b.B[1, 2]  # noqa: E731
    assert abs(own(dlrs) - 2.0) < abs(own(plain) - 2.0)
    Xd, Yd = dlrs._dummies(y, 0.2)
    assert Xd.shape == (2, 3) and np.allclose(Xd[:, 0], 0.0)


def test_predictive_simulation_is_seeded():
    rng = np.random.default_rng(0)
    bvar = MinnesotaBVAR(p=1).fit(rng.normal(size=(100, 2)))
    a, b = bvar.simulate(5, 20, seed=3), bvar.simulate(5, 20, seed=3)
    assert a.shape == (20, 5, 2) and np.array_equal(a, b)


def test_hbvar_files_ordered_quantiles(obs):
    rows = MonetaristHBVAR().forecast(Panel.build(date(2016, 6, 30), obs))
    for row in rows:
        if row.target in {"ipca_12m", "ipca_m"}:
            q = list(row.quantiles.values())
            assert q == sorted(q)


def test_sector_balances_sum_to_zero_and_use_the_right_signs(obs):
    b = sectoral.balances(Panel.build(date(2019, 12, 31), obs))
    assert np.allclose(b.sum(axis=1), 0.0)
    # 2015: a large public deficit and a current-account deficit.
    assert b.loc["2015Q4", "government"] < -5 and b.loc["2015Q4", "rest_of_world"] > 0


def test_sectoral_outcomes_stop_before_the_lockbox(obs):
    assert sectoral._outcomes(obs).index.max() <= pd.Period("2019Q4", "Q")


def test_ftpl_quarterly_frame_is_in_fractions(obs):
    q = fiscal_analysis.quarterly_frame(obs)
    assert q.index.max() <= pd.Period("2019Q4", "Q")
    assert q["pi"].abs().max() < 0.2 and q["rn"].between(0, 0.1).all()


def test_decomposition_shares_sum_to_one_when_the_identity_holds():
    """Synthetic data built to satisfy rho*v' = v + rn - pi - g - s exactly."""
    rng = np.random.default_rng(5)
    n, rho = 400, 0.99
    pi, g, rn, s = (np.zeros(n) for _ in range(4))
    v = np.zeros(n)
    for t in range(1, n):
        pi[t] = 0.5 * pi[t - 1] + rng.normal(0, 0.01)
        g[t] = 0.3 * g[t - 1] + rng.normal(0, 0.01)
        rn[t] = 0.8 * rn[t - 1] + 0.2 * pi[t - 1] + rng.normal(0, 0.002)
        s[t] = 0.02 * v[t - 1] + rng.normal(0, 0.01)
        v[t] = (v[t - 1] + rn[t] - pi[t] - g[t] - s[t]) / rho
    q = pd.DataFrame({"pi": pi, "rn": rn, "g": g, "s": s, "v": v},
                     index=pd.period_range("1900Q1", periods=n, freq="Q"))
    shares = fiscal_analysis.decompose(q, rho).shares
    assert sum(shares.values()) == pytest.approx(1.0, abs=0.25)


def test_regime_classification_follows_the_preregistered_rule(obs):
    r = fiscal_analysis.regimes(obs)
    for reg in r.monetary:
        assert reg["passive"] == (reg["i_lag"] < 1 and reg["long_run"] < 1)
    for reg in r.fiscal:
        assert reg["active"] == (reg["gamma"] - r.threshold < 0)
    assert r.probabilities.index.max() <= pd.Period("2019-12", "M")


def test_divisia_weights_interest_bearing_money_less(obs):
    from econ.models.monetarist import divisia

    panel = Panel.build(date(2019, 12, 31), obs)
    d = divisia(panel)
    assert d["growth"].notna().all() and d.index.max() <= pd.Period("2019-12", "M")
    # Simple-sum growth weights components by quantity; Divisia by user cost, so they differ.
    m2 = panel.monthly("m2")
    simple = 100 * np.log(m2).diff().reindex(d.index)
    assert not np.allclose(d["growth"], simple, atol=1e-3)


def test_household_and_firm_balances_add_up_to_private(obs):
    split = sectoral.household_split(obs)
    assert np.allclose(split["households"] + split["firms"], split["private"])
    assert split.index.min() >= 2004 and split.index.max() <= 2009
