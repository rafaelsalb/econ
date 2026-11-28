from __future__ import annotations

from dataclasses import replace
from datetime import date

import pandas as pd
import pytest

from econ.ingest import load_observations
from econ.models import fiscal_ftpl, pk_sfc
from econ.models.phase2_common import debt_step, primary_surplus
from econ.vintage import Panel

ORIGIN = date(2015, 12, 31)


@pytest.fixture(scope="module")
def panel():
    return Panel.build(ORIGIN, load_observations())


def test_the_fiscal_equations_see_a_surplus_as_positive(panel):
    surplus = primary_surplus(panel)
    assert surplus.loc["2011-12"] > 0
    assert surplus.loc["2015-10"] < 0
    ftpl = fiscal_ftpl.estimate(panel).data
    assert ftpl.loc["2011-12", "s"] > 0
    q, _ = pk_sfc.demand_frame(panel, panel.monthly("ipca_m"), panel.monthly("selic_target"),
                               panel.monthly("fx_usdbrl"))
    assert q.loc["2011Q4", "surplus"] > 0


def _last(panel):
    return pd.Period(ORIGIN, "M") + 14


def test_a_deficit_raises_ftpl_debt(panel):
    fit = fiscal_ftpl.estimate(panel)
    params = fit.sustainability["params"].copy()
    params["const"] -= 2.0  # the same economy with a two-point larger deficit
    looser = replace(fit, sustainability={**fit.sustainability, "params": params})
    base = fiscal_ftpl.simulate(panel, fit, _last(panel))["net_debt"]
    assert fiscal_ftpl.simulate(panel, looser, _last(panel))["net_debt"].iloc[-1] > base.iloc[-1]


def test_a_deficit_raises_sfc_debt(panel, monkeypatch):
    fit = pk_sfc.estimate(panel)
    horizon = pd.Period(ORIGIN, "Q") + 4
    base = pk_sfc.simulate(panel, fit, horizon)["debt"]
    monkeypatch.setattr(pk_sfc, "primary_surplus", lambda p: primary_surplus(p) - 2.0)
    looser = pk_sfc.simulate(panel, fit, horizon)["debt"]
    assert looser.iloc[-1] > base.iloc[-1]


@pytest.mark.parametrize("periods", [12, 4])
def test_a_year_of_steps_compounds_to_the_annual_rate(periods):
    debt = 60.0
    for _ in range(periods):
        debt = debt_step(debt, 14.25, 0.0, 0.0, periods)
    assert debt == pytest.approx(60.0 * 1.1425, rel=1e-12)


def test_ftpl_debt_stays_plausible_over_the_horizon(panel):
    debt = fiscal_ftpl.simulate(panel, fiscal_ftpl.estimate(panel), _last(panel))["net_debt"]
    # v1.1 tracks net debt, about 36% of GDP at the origin; allow 25-60% over 15 months.
    assert debt.between(25.0, 60.0).all(), (debt.min(), debt.max())
