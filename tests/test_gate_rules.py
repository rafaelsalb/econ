from __future__ import annotations

import itertools
from datetime import date

import pandas as pd
import pytest

from econ.critics import adequacy_critique, value_added
from econ.diagnostics import Defect
from econ.loop import _decide

DIAG = {"ljung_box_p": {}, "condition": {}, "rsquared": {}, "params": {}}


@pytest.mark.parametrize(
    "severity, target, rule",
    list(
        itertools.product(
            ["high", "medium", "low"], ["ipca_12m", "selic", "gdp_qq"], [None, "core", "aux"]
        )
    ),
)
def test_decision_for_every_severity_target_and_rule(severity, target, rule):
    evidence = {"target": target, **({"rule": rule} if rule else {})}
    status = _decide([Defect("D5", severity, "x", evidence)], 1, 1)["status"]
    if severity == "high" or rule == "core":
        assert status == "REJECTED"
    elif rule == "aux" or severity == "medium":
        assert status == "PASS_WITH_LIMITATIONS"
    else:
        assert status == "PASS"


def _row(target="ipca_12m", horizon=6, **values):
    row = {
        "model_id": "m", "primary": True, "satellite": False, "target": target,
        "horizon": horizon, "n": 100, "theil_u": 0.8, "mz_slope_p": 0.5,
        "focus_ratio": 1.0, "dm_focus_p": 0.5, "direction": 0.6,
    }
    return {**row, **values}


def _rules(model="m", **values):
    metrics = pd.DataFrame([_row(**values)]).assign(model_id=model)
    found = adequacy_critique(DIAG, metrics, model_id=model)
    return sorted({d.evidence.get("rule", "none") for d in found if d.code == "D5"})


def test_only_threshold_breaches_are_tagged_with_a_rule():
    assert _rules() == []
    assert _rules(theil_u=1.2) == ["core"]
    assert _rules(mz_slope_p=0.01) == ["core"]
    assert _rules(mz_slope_p=float("nan")) == ["core"]
    assert _rules(focus_ratio=1.2, dm_focus_p=0.01) == ["core"]
    assert _rules(focus_ratio=1.2, dm_focus_p=0.5) == ["none"]
    assert _rules(direction=0.3) == ["none"]
    assert _rules(n=20) == ["none"]
    assert _rules(target="selic", horizon=12, theil_u=1.2) == ["aux"]
    assert _rules(target="selic", horizon=12, focus_ratio=1.3, dm_focus_p=0.01) == ["none"]
    assert _rules(target="gdp_qq", horizon=1, theil_u=1.2) == ["none"]
    assert _rules(model="pk_sfc", target="gdp_qq", horizon=1, theil_u=1.2) == ["aux"]
    assert _rules(model="pk_sfc", target="selic", horizon=12, theil_u=1.2) == ["none"]


def _errors(model_error: float, episode_error: float | None = None):
    rows = []
    for end in pd.date_range("2010-01-31", "2018-12-31", freq="ME"):
        in_episode = date(2015, 1, 1) <= end.date() <= date(2016, 12, 31)
        for model, error in [("m", model_error), ("focus_consensus", 1.0)]:
            if model == "m" and in_episode and episode_error is not None:
                error = episode_error
            rows.append(
                {"model_id": model, "target": "ipca_12m", "horizon": 6,
                 "origin_date": end.date(), "error": error}
            )
    return pd.DataFrame(rows)


def test_value_added_needs_a_clear_win():
    assert not value_added(_errors(1.0), "m")[0]
    assert value_added(_errors(0.94), "m")[0]
    assert value_added(_errors(1.1, episode_error=0.85), "m")[0]
    assert not value_added(_errors(1.1, episode_error=0.93), "m")[0]


def test_a_small_head_to_head_win_counts_only_through_encompassing():
    ok, evidence = value_added(_errors(0.97), "m")
    # 3% is short of the 5% head-to-head bar ...
    assert evidence["focus_ratios"]["ipca_12m h=6 validation"] > 0.95
    # ... but a model that is better at every origin also adds to Focus (A5).
    assert evidence["encompassing"]["ipca_12m h=6"]["passes"]
    assert ok


def test_a_model_that_never_beats_focus_does_not_pass():
    ok, evidence = value_added(_errors(1.0), "m")
    assert not ok
    defect = Defect("D5", "high", "no value added", {"target": "ipca_12m", "rule": "core", **evidence})
    assert _decide([defect], 1, 1)["status"] == "REJECTED"
