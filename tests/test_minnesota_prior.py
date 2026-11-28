from __future__ import annotations

import numpy as np
import pytest

from econ.models.common import MinnesotaBVAR


def _var(n_obs=150, seed=4):
    rng = np.random.default_rng(seed)
    A = np.array([[0.5, 0.2], [-0.1, 0.4]])
    Y = np.zeros((n_obs, 2))
    for t in range(1, n_obs):
        Y[t] = np.array([0.3, 1.0]) + A @ Y[t - 1] + rng.normal(0, [0.5, 2.0])
    return Y


@pytest.mark.parametrize("column", [0, 1])
@pytest.mark.parametrize("factor", [0.01, 100.0, 1e6])
def test_rescaling_a_series_only_rescales_its_forecasts(column, factor):
    Y = _var()
    scale = np.ones(2)
    scale[column] = factor
    base = MinnesotaBVAR().fit(Y).forecast(12)
    scaled = MinnesotaBVAR().fit(Y * scale).forecast(12)
    np.testing.assert_allclose(scaled / scale, base, rtol=1e-7)


def _ols(Y, p=2):
    X, y = MinnesotaBVAR(p=p)._design(Y)
    return np.linalg.lstsq(X, y, rcond=None)[0].T


def test_a_very_loose_prior_reproduces_ols():
    Y = _var()
    np.testing.assert_allclose(MinnesotaBVAR(lam=1e6).fit(Y).B, _ols(Y), rtol=1e-6)


def test_a_very_tight_prior_returns_the_prior_mean():
    model = MinnesotaBVAR(lam=1e-7, delta=0.5).fit(_var())
    expected = np.array([[0.5, 0, 0, 0], [0, 0.5, 0, 0]])
    np.testing.assert_allclose(model.B[:, 1:], expected, atol=1e-6)


def test_an_unstable_system_is_recorded():
    t = np.arange(120.0)
    explosive = np.column_stack([1.05**t, 1.04**t])
    model = MinnesotaBVAR(lam=1e6, delta=1.1).fit(explosive)
    assert not model.stable
    assert MinnesotaBVAR().fit(_var()).stable
