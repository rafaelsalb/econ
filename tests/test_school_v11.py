"""Card v1.1 models: units (A2), scored definitions (A1), nesting (A4), no leaks."""

from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd
import pytest

from econ.backtest import SCHOOL_MODELS, model_registry
from econ.models import fiscal_ftpl, monetarist, new_keynesian, pk_sfc
from econ.models.school_common import ex_ante_real_rate, hamilton_filter
from econ.models.units import real_rate, to_monthly, to_quarterly
from econ.specs import load_card
from econ.vintage import Panel

ORIGIN = date(2016, 6, 30)


@pytest.fixture(scope="module")
def panel(obs):
    return Panel.build(ORIGIN, obs)


def test_real_rates_are_built_from_annual_inputs(panel):
    r = ex_ante_real_rate(panel)
    selic, focus = panel.monthly("selic_target"), panel.monthly("focus_ipca_12m")
    m = r.index[-1]
    assert r[m] == pytest.approx(real_rate(selic[m], focus[m], "ann", "ann"))
    # The v1.0 FTPL defect: Selic minus *monthly* inflation is an order of magnitude off.
    assert abs(r[m] - (selic[m] - panel.monthly("ipca_m").iloc[-1])) > 2.0


def test_nk_uses_one_neutral_rate(panel):
    fit = new_keynesian.estimate(panel, "R1")
    assert fit.rule.rstar == pytest.approx(fit.rstar)
    rr = fit.sample["rr"].dropna()
    assert rr.iloc[-1] == pytest.approx(fit.sample["r"].shift(1).loc[rr.index[-1]] - fit.rstar)


def test_ftpl_rates_are_annual(panel):
    fit = fiscal_ftpl.estimate(panel, "R1")
    d = fit.data.dropna(subset=["impl_ann", "r"])
    assert d["impl_ann"].between(0.0, 40.0).all()
    last = d.index[-1]
    assert d.loc[last, "r"] == pytest.approx(
        real_rate(d.loc[last, "i"], (1 + d.loc[last, "pe"] / 100) ** 12 * 100 - 100)
    )


def test_pk_real_rate_is_quarterly_compounded(panel):
    q, _ = pk_sfc.demand_frame(panel, panel.monthly("ipca_m"), panel.monthly("selic_target"),
                               panel.monthly("fx_usdbrl"))
    row = q.dropna(subset=["rq", "pi_q"]).iloc[-1]
    selic = panel.monthly("selic_target")
    quarter = q.dropna(subset=["rq"]).index[-1]
    s = selic[(selic.index >= quarter.asfreq("M", how="start")) & (selic.index <= quarter.asfreq("M", how="end"))].mean()
    assert row["rq"] == pytest.approx(real_rate(to_quarterly(s), row["pi_q"], "q", "q"))


def test_pk_gdp_is_the_scored_definition(panel):
    """SA volume growth, converted from log to percent, is the gdp_qq target."""
    q, _ = pk_sfc.demand_frame(panel, panel.monthly("ipca_m"), panel.monthly("selic_target"),
                               panel.monthly("fx_usdbrl"))
    target = panel.quarterly("gdp_qq")
    both = pd.concat([100 * (np.exp(q["gY"] / 100) - 1), target], axis=1, join="inner").dropna()
    assert (both.iloc[:, 0] - both.iloc[:, 1]).abs().max() < 0.06


def test_pk_simulated_identity_closes(panel):
    d = pk_sfc.PostKeynesianSFC("R1").diagnostics(panel)
    assert d["identity_ok"] and d["identity_error"] < 1e-9


def test_hamilton_filter_is_one_sided(panel):
    y = 100 * np.log(panel.monthly("ibc_br"))
    gap_short, _ = hamilton_filter(y.iloc[:-24])
    gap_long, _ = hamilton_filter(y)
    # Re-estimating on more data changes coefficients, but the short fit never saw the extra months.
    assert gap_short.index[-1] == y.index[-25]
    assert gap_long.index[-1] == y.index[-1]


@pytest.mark.parametrize(
    "module, cls, check",
    [
        (new_keynesian, "NewKeynesianRestricted", lambda f: "gap_1" not in f.pc["params"].index),
        (monetarist, "MonetaristRestricted", lambda f: not {"dm", "gap", "credit"} & set(f.columns)),
        (fiscal_ftpl, "FiscalFTPLRestricted",
         lambda f: "fn_1" not in f.fx["params"].index and "fn_1" not in f.inflation["params"].index),
        (pk_sfc, "PostKeynesianSFCRestricted",
         lambda f: "wy_1" not in f.eq["consumption"]["params"].index
         and "dint" not in f.eq["income"]["params"].index),
    ],
)
def test_restricted_models_drop_only_the_school_variables(panel, module, cls, check):
    restricted = getattr(module, cls)
    fit = module.estimate(panel, "R1", True)
    assert check(fit)
    assert restricted.model_id == f"{restricted.__mro__[1].model_id}_restricted"
    assert len(restricted("R1").forecast(panel)) == 25


def test_every_card_names_a_registered_restricted_model():
    reg = model_registry()
    for model_id in SCHOOL_MODELS:
        card = load_card(model_id)
        assert card["nested_test"]["restricted_model"] in reg
        assert str(card["version"]) == "1.1.0"


@pytest.mark.parametrize("model_id", SCHOOL_MODELS)
@pytest.mark.parametrize("variant", ["R2", "R3"])
def test_higher_rungs_do_not_see_the_future(obs, model_id, variant):
    origin = date(2015, 6, 30)
    perturbed = obs.copy()
    future = perturbed["release_date"] > origin
    perturbed.loc[future, "value"] = perturbed.loc[future, "value"] * -3.0 + 7.0
    cls = model_registry()[model_id]
    before = cls(variant).forecast(Panel.build(origin, obs))
    after = cls(variant).forecast(Panel.build(origin, perturbed))
    assert [r.point for r in before] == pytest.approx([r.point for r in after], abs=1e-10)


def test_monetarist_prior_means_follow_the_card(panel):
    fit = monetarist.estimate(panel, "R1")
    means = fit.bvar.prior_means
    for col, mean in zip(fit.columns, means):
        assert mean == (1.0 if col in {"gap", "selic"} else 0.0)
    assert fit.bvar.lam_used in monetarist.LAMBDA_GRID or fit.bvar.lam_used < min(monetarist.LAMBDA_GRID)


def test_monthly_expectation_is_compounded(panel):
    assert to_monthly(12.682503) == pytest.approx(1.0, abs=1e-6)


def test_monetarist_drops_the_gap_without_cointegration(panel, monkeypatch):
    real = monetarist.money_demand

    def no_coint(p):
        md = real(p)
        md.cointegrated = False
        return md

    monkeypatch.setattr(monetarist, "money_demand", no_coint)
    fit = monetarist.estimate(panel, "R1")
    assert "gap" not in fit.columns
    assert "dm" in fit.columns


def test_state_space_restricted_model_fixes_the_gap_coefficient(panel):
    from econ.models import new_keynesian_ss as ss

    assert ss.estimate(panel, restricted=True).params["b4"] == 0.0
    assert ss.NewKeynesianSSRestricted.model_id == "new_keynesian_ss_restricted"
    assert load_card("new_keynesian_ss")["nested_test"]["restricted_model"] in model_registry()
