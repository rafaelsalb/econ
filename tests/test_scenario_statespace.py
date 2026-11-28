"""Scenario harness (plan A8) and the shared state-space toolkit (plan A9)."""

from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd
import pytest

from econ.backtest import SCHOOL_MODELS, model_registry
from econ.models.common import MinnesotaBVAR
from econ.models.statespace import StateSpaceError, local_level
from econ.targets import month_of
from econ.vintage import Panel

ORIGIN = date(2015, 6, 30)


@pytest.fixture(scope="module")
def panel(obs):
    return Panel.build(ORIGIN, obs)


@pytest.mark.parametrize("model_id", SCHOOL_MODELS)
def test_an_imposed_selic_path_is_honoured_and_moves_the_forecast(panel, model_id):
    model = model_registry()[model_id](variant="R1")
    m0 = month_of(ORIGIN)
    path = pd.Series(20.0, index=pd.period_range(m0 + 1, m0 + 14, freq="M"))
    rows = model.forecast(panel, selic_path=path)
    selic = {r.horizon: r.point for r in rows if r.target == "selic"}
    assert selic[12] == pytest.approx(20.0)
    base = {(r.target, r.horizon): r.point for r in model.forecast(panel)}
    alt = {(r.target, r.horizon): r.point for r in rows}
    moved = [k for k in base if k[0] in {"ipca_12m", "gdp_qq"} and abs(base[k] - alt[k]) > 1e-9]
    assert moved, f"{model_id}: a 20% Selic changed no inflation or GDP forecast"


def test_no_path_means_no_change(panel):
    for model_id in SCHOOL_MODELS:
        model = model_registry()[model_id](variant="R1")
        a = [r.point for r in model.forecast(panel)]
        b = [r.point for r in model.forecast(panel, selic_path=None)]
        assert a == b


def test_bvar_conditioning_by_substitution():
    rng = np.random.default_rng(0)
    y = np.cumsum(rng.normal(size=(120, 2)), axis=0) * 0.1
    bvar = MinnesotaBVAR(p=1).fit(y)
    free = bvar.forecast(5)
    fixed = bvar.forecast(5, {1: np.array([9.0, np.nan, 9.0, 9.0, 9.0])})
    assert fixed[0, 1] == 9.0 and fixed[1, 1] != 9.0
    assert np.allclose(free[0, 0], fixed[0, 0])  # the first step precedes the imposed value


def test_local_level_recovers_a_slow_level():
    rng = np.random.default_rng(1)
    level = np.cumsum(rng.normal(0, 0.05, 200)) + 4.0
    y = pd.Series(level + rng.normal(0, 0.5, 200), index=pd.period_range("2000-01", periods=200, freq="M"))
    fit = local_level(y)
    assert abs(fit.last - level[-1]) < 3 * fit.filtered_sd.iloc[-1] + 0.2
    # One-sided: the filtered value at t ignores later data.
    early = local_level(y.iloc[:150])
    assert early.filtered.index[-1] == y.index[149]


def test_local_level_refuses_short_samples():
    with pytest.raises(StateSpaceError):
        local_level(pd.Series(np.ones(10), index=pd.period_range("2000-01", periods=10, freq="M")))


def test_state_space_qpm_gradient_reaches_every_parameter(obs):
    """Complex-step derivatives must see the structural parameters: real-only
    matrices zeroed the score and Hessian, so every t statistic was NaN."""
    from econ.models import new_keynesian_ss as ss

    panel = Panel.build(date(2019, 12, 31), obs)
    d, x, _ = ss._data(panel)
    model = ss.QPM(d, x)
    grad = model.score(model.start_params)
    assert np.all(np.abs(grad[:10]) > 0)
    fit = ss.estimate(panel)
    moved = [k for k, s in zip(ss.PARAMS, ss.START_VALUES) if abs(fit.params[k] - s) > 1e-4]
    assert {"a1", "b4", "rho", "bp"} <= set(moved)
    assert np.isfinite(fit.tstats["b4"]) and np.isfinite(fit.tstats["f"])
