from __future__ import annotations

import numpy as np
import pytest

from econ.evaluate import dm_test, mz_test, overlap_steps

N = 120


def _ma(rng, q: int) -> np.ndarray:
    return np.convolve(rng.standard_normal(N + q), np.ones(q + 1) / np.sqrt(q + 1), "valid")


@pytest.mark.parametrize("q", [0, 2, 5, 14])
def test_rejection_rates_near_nominal_under_the_null(q):
    rng = np.random.default_rng(11)
    reps = 600
    dm = mz = 0
    for _ in range(reps):
        dm += dm_test(_ma(rng, q), _ma(rng, q), q + 1)[1] < 0.05
        fc = _ma(rng, q)
        mz += mz_test(fc + _ma(rng, q), fc, q + 1)["mz_slope_p"] < 0.05
    # Nominal 5%. The old lag choice rejected about 20-25% at the longest overlap.
    assert dm / reps < 0.13
    assert mz / reps < 0.14


@pytest.mark.parametrize(
    "target, horizon, steps",
    [
        ("ipca_m", 0, 1),
        ("ipca_m", 12, 13),
        ("ipca_12m", 3, 4),
        ("ipca_12m", 6, 7),
        ("ipca_12m", 12, 13),
        ("selic", 3, 4),
        ("selic", 12, 13),
        ("gdp_qq", 0, 3),
        ("gdp_qq", 1, 6),
        ("gdp_qq", 4, 15),
    ],
)
def test_overlap_in_origin_steps(target, horizon, steps):
    assert overlap_steps(target, horizon) == steps


def test_no_p_value_when_overlap_is_large_for_the_sample():
    rng = np.random.default_rng(3)
    a, b = rng.standard_normal(40), rng.standard_normal(40)
    stat, p = dm_test(a, b, 13)  # about three independent blocks
    assert np.isnan(p) and np.isnan(stat)
    out = mz_test(a, b, 13)
    assert np.isnan(out["mz_slope_p"]) and np.isfinite(out["mz_slope"])
