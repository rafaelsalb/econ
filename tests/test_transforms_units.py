from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from econ.models import transforms, units
from econ.vintage import Panel


def _seasonal_series(n_years: int = 10, seed: int = 0) -> pd.Series:
    rng = np.random.default_rng(seed)
    idx = pd.period_range("2005-01", periods=12 * n_years, freq="M")
    profile = np.array([0.4, 0.2, 0.1, 0.0, -0.1, -0.2, -0.3, -0.2, 0.0, 0.0, 0.0, 0.1])
    return pd.Series(0.4 + profile[idx.month - 1] + rng.normal(0, 0.05, len(idx)), index=idx)


def test_dummies_cover_every_season_but_the_first():
    idx = pd.period_range("2019-01", periods=24, freq="M")
    d = transforms.seasonal_dummies(idx)
    assert list(d.columns) == [f"s{k}" for k in range(2, 13)]
    assert d.loc[pd.Period("2019-01", "M")].sum() == 0
    assert d.loc[pd.Period("2019-07", "M"), "s7"] == 1
    q = transforms.seasonal_dummies(pd.period_range("2019Q1", periods=8, freq="Q"))
    assert list(q.columns) == ["s2", "s3", "s4"]


def test_centred_dummies_sum_to_zero_over_a_year():
    idx = pd.period_range("2019-01", periods=12, freq="M")
    c = transforms.centred_seasonal_dummies(idx)
    assert np.allclose(c.sum(axis=0), 0.0)
    effects = transforms.seasonal_effects(pd.Series({"s2": 0.1, "s3": -0.3}), 4)
    assert sum(effects.values()) == pytest.approx(0.0)
    assert effects[1] == pytest.approx(0.2)


def test_stl_removes_the_calendar_pattern():
    s = _seasonal_series()
    assert transforms.seasonality_pvalue(s) < 1e-6
    adj = transforms.sa(s)
    assert transforms.seasonality_pvalue(adj.adjusted) > 0.10
    # Reseasonalising a flat adjusted path restores the January premium.
    path = pd.Series(0.4, index=pd.period_range("2015-01", periods=12, freq="M"))
    back = adj.reseasonalise(path)
    assert back.iloc[0] - back.iloc[6] == pytest.approx(0.7, abs=0.08)


def test_stl_is_real_time():
    s = _seasonal_series()
    early = transforms.sa(s.iloc[:84])
    late = transforms.sa(s)
    # Adjusting more data never reaches back into the first fit's input.
    assert early.observed.index[-1] == s.index[83]
    assert not np.allclose(early.adjusted.iloc[-12:], late.adjusted.iloc[72:84])


def test_raw_ipca_is_seasonal_and_stl_cleans_it(obs):
    pi = Panel.build(pd.Timestamp("2019-12-31").date(), obs).monthly("ipca_m")["2004":]
    assert transforms.seasonality_pvalue(pi) < 0.05
    assert transforms.seasonality_pvalue(transforms.sa(pi).adjusted) > 0.10


def test_conversions_compound():
    assert units.annualise(1.0) == pytest.approx(12.6825, abs=1e-4)
    assert units.to_monthly(units.annualise(0.5)) == pytest.approx(0.5)
    assert units.to_quarterly(units.annualise_q(2.0)) == pytest.approx(2.0)
    s = pd.Series([10.0, 12.0])
    assert isinstance(units.to_monthly(s), pd.Series)


def test_real_rate_refuses_mismatched_units():
    assert units.real_rate(10.0, 4.0) == pytest.approx((1.10 / 1.04 - 1) * 100)
    with pytest.raises(ValueError, match="mismatched units"):
        units.real_rate(10.0, 0.4, nominal_unit="ann", inflation_unit="m")
    assert units.unit_of("real_rate_ann") == "ann"
    assert units.unit_of("pi_m") == "m"
    assert units.unit_of("gap") is None
