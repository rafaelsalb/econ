from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from econ.critics import adequacy_critique
from econ.models.common import scaled_condition
from econ.models.phase2_common import ols_hac


def _design(seed=0):
    rng = np.random.default_rng(seed)
    return pd.DataFrame(rng.normal(5, 1, size=(200, 3)), columns=list("abc"))


def test_units_do_not_change_the_measure():
    X = _design()
    y = X.sum(axis=1)
    scaled = X.assign(a=X["a"] * 1_000_000 + 4_000_000)
    assert ols_hac(y, scaled)["condition"] == pytest.approx(ols_hac(y, X)["condition"])
    assert scaled_condition(scaled) < 10


def test_a_collinear_design_is_still_flagged():
    X = _design()
    X["c"] = X["a"] + X["b"] + 1e-4 * _design(1)["a"]
    assert scaled_condition(X) > 30


def _d4(condition):
    diag = {"ljung_box_p": {}, "condition": {"eq": condition}, "rsquared": {}, "params": {}}
    empty = pd.DataFrame(columns=["model_id", "primary"])
    return [d.severity for d in adequacy_critique(diag, empty) if d.code == "D4"]


@pytest.mark.parametrize(
    "condition, severities",
    [(5.0, []), (20.0, ["low"]), (31.0, ["medium"]), (1e9, ["medium"]), (float("inf"), ["medium"])],
)
def test_collinearity_severity_never_reaches_high(condition, severities):
    assert _d4(condition) == severities
