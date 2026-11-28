from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd
import pytest

from econ.ingest import load_observations
from econ.models.benchmarks import BVARBenchmark
from econ.models.common import MinnesotaBVAR
from econ.models.monetarist import Monetarist
from econ.targets import month_of
from econ.utils import monthly_origins
from econ.vintage import Panel

ORIGIN = date(2015, 6, 30)


@pytest.fixture(scope="module")
def obs():
    return load_observations()


def _late(obs: pd.DataFrame, series: str, origin: date) -> pd.DataFrame:
    """The same data with `series` published one month later at `origin`."""
    last = month_of(origin) - 1
    ref = pd.PeriodIndex(pd.to_datetime(obs["ref_date"]), freq="M")
    return obs[~((obs["series_id"] == series) & (ref >= last))]


def _tag_steps(monkeypatch, panel_last: list[pd.Period]):
    """Make every BVAR forecast report the calendar month it stands for."""
    real_fit = MinnesotaBVAR.fit

    def fit(self, Y):
        return real_fit(self, Y)

    def forecast(self, steps):
        # ordinal of the month each step forecasts, scaled into a rate
        first = panel_last[0] + 1
        values = np.array([(first + k).ordinal / 1000 for k in range(steps)])
        return np.tile(values[:, None], (1, self.Y.shape[1]))

    monkeypatch.setattr(MinnesotaBVAR, "fit", fit)
    monkeypatch.setattr(MinnesotaBVAR, "forecast", forecast)


def _assert_calendar(rows, origin: date, targets=("ipca_m", "selic")):
    m0 = month_of(origin)
    seen = 0
    for row in rows:
        if row.target in targets:
            assert row.point == pytest.approx((m0 + row.horizon).ordinal / 1000), (
                row.target,
                row.horizon,
            )
            seen += 1
    assert seen


def test_monetarist_with_late_money_data_stays_on_the_calendar(obs, monkeypatch):
    panel = Panel.build(ORIGIN, _late(obs, "m2", ORIGIN))
    assert panel.monthly("m2").index[-1] == month_of(ORIGIN) - 2
    _tag_steps(monkeypatch, [month_of(ORIGIN) - 2])
    # v1.1 reseasonalises inflation, so the Selic carries the calendar check.
    _assert_calendar(Monetarist().forecast(panel), ORIGIN, targets=("selic",))


def test_bvar_benchmark_with_late_activity_data_stays_on_the_calendar(obs, monkeypatch):
    panel = Panel.build(ORIGIN, _late(obs, "ibc_br", ORIGIN))
    last = panel.monthly("ibc_br").index[-1]
    monthly = {"seen": False}
    real = MinnesotaBVAR.forecast

    def forecast(self, steps):
        if monthly["seen"]:
            return real(self, steps)  # the quarterly BVAR
        monthly["seen"] = True
        values = np.array([(last + 1 + k).ordinal / 1000 for k in range(steps)])
        return np.tile(values[:, None], (1, self.Y.shape[1]))

    monkeypatch.setattr(MinnesotaBVAR, "forecast", forecast)
    _assert_calendar(BVARBenchmark().forecast(panel), ORIGIN)


def test_ipca_horizon_zero_is_the_origin_month_at_every_validation_origin(obs, monkeypatch):
    last = [month_of(ORIGIN)]
    _tag_steps(monkeypatch, last)
    model = Monetarist()
    from econ.models import monetarist

    real_estimate = monetarist.estimate
    fits = []

    def estimate(*args, **kwargs):
        fit = real_estimate(*args, **kwargs)
        last[0] = fit.Y.index[-1]
        fits.append(fit)
        return fit

    monkeypatch.setattr(monetarist, "estimate", estimate)
    for origin in monthly_origins(date(2010, 1, 1), date(2019, 12, 31)):
        rows = model.forecast(Panel.build(origin, obs))
        zero = next(r for r in rows if r.target == "ipca_m" and r.horizon == 0)
        # v1.1 adds the origin month's projected seasonal factor back.
        seasonal = fits[-1].stl.factor(month_of(origin))
        assert zero.point == pytest.approx(month_of(origin).ordinal / 1000 + seasonal), origin
