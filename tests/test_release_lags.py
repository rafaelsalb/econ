from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
import pytest

from econ.backtest import model_registry
from econ.config import load_catalog
from econ.ingest import apply_release_lags, load_observations
from econ.utils import monthly_origins
from econ.vintage import Panel


@pytest.fixture(scope="module")
def obs():
    return load_observations()


def test_release_dates_follow_the_catalog(obs):
    pd.testing.assert_frame_equal(apply_release_lags(obs, load_catalog()), obs)


def test_activity_visible_at_a_month_end_is_two_months_old(obs):
    panel = Panel.build(date(2015, 6, 30), obs)
    assert panel.monthly("ibc_br").index[-1] == pd.Period("2015-04", "M")


def test_second_quarter_gdp_is_not_visible_before_september(obs):
    panel = Panel.build(date(2018, 8, 31), obs)
    assert panel.quarterly("gdp_qq").index[-1] == pd.Period("2018Q1", "Q")


@pytest.mark.parametrize("model_id", sorted(model_registry()))
def test_every_model_forecasts_with_the_ragged_edge(model_id, obs):
    model = model_registry()[model_id]()
    for origin in monthly_origins(date(2015, 1, 1), date(2015, 12, 31)):
        assert model.forecast(Panel.build(origin, obs)), origin
