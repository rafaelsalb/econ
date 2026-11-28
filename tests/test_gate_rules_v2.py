"""Gate rules pre-registered on 2026-11-28 before any v1.1 card ran (plan A3-A5)."""

from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd
import pytest

from econ.critics import check_refutations, nested_defects, value_added
from econ.evaluate import clark_west, encompassing_test, realtime_combination


def _diag():
    return {
        "params": {
            "pc": {"fx_0": 0.02, "fx_1": 0.03, "fx_2": -0.01, "gap": 0.05},
            "rule": {"i_lag": 0.8, "pi_gap": 0.3, "gap": 0.1},
            "a": {"x": 0.5},
            "b": {"y": 0.4},
        },
        "tstats": {"pc": {"gap": 2.0}, "rule": {}, "a": {"x": 5.0}, "b": {"y": 4.0}},
        "cov": {
            "pc": {
                "fx_0": {"fx_0": 1e-4, "fx_1": 0.0, "fx_2": 0.0},
                "fx_1": {"fx_0": 0.0, "fx_1": 1e-4, "fx_2": 0.0},
                "fx_2": {"fx_0": 0.0, "fx_1": 0.0, "fx_2": 1e-4},
            },
            "a": {"x": {"x": 0.01}},
            "b": {"y": {"y": 0.01}},
        },
    }


def _card(*tests):
    return {"refutation_tests": [{"message": "m", "severity": "high", **t} for t in tests]}


def test_sum_operator_uses_the_group_and_its_covariance():
    terms = [{"block": "pc", "key": k} for k in ("fx_0", "fx_1", "fx_2")]
    assert check_refutations(_diag(), _card({"op": "sum_gt", "terms": terms, "threshold": 0.0})) == []
    found = check_refutations(_diag(), _card({"op": "sum_gt", "terms": terms, "stat": "tstat", "threshold": 3.0}))
    # sum 0.04, se sqrt(3e-4) = 0.0173: t = 2.31 < 3
    assert found and found[0].evidence["value"] == pytest.approx(0.04 / np.sqrt(3e-4))


def test_ratio_operator_is_the_long_run_response():
    test = {"op": "ratio_gt", "terms": [{"block": "rule", "key": "pi_gap"}],
            "persistence": [{"block": "rule", "key": "i_lag"}], "threshold": 1.0}
    # 0.3 / (1 - 0.8) = 1.5 > 1: the Taylor principle holds.
    assert check_refutations(_diag(), _card(test)) == []
    assert check_refutations(_diag(), _card({**test, "op": "ratio_lt"}))
    # A unit-root smoothing term makes the ratio undefined, which fails.
    d = _diag()
    d["params"]["rule"]["i_lag"] = 1.0
    assert check_refutations(d, _card(test))


def test_between_and_signed_significance():
    assert check_refutations(_diag(), _card({"op": "between", "block": "a", "key": "x", "lower": 0, "upper": 1})) == []
    assert check_refutations(_diag(), _card({"op": "between", "block": "a", "key": "x", "lower": 0.6, "upper": 1}))
    # Positive and significant: a negative t-stat no longer passes abs_ge's way.
    d = _diag()
    d["tstats"]["pc"]["gap"] = -2.0
    assert check_refutations(d, _card({"op": "gt", "block": "pc", "key": "gap", "stat": "tstat", "threshold": 1.65}))


def test_product_operator_signs_an_indirect_effect():
    terms = [{"block": "a", "key": "x"}, {"block": "b", "key": "y"}]
    assert check_refutations(_diag(), _card({"op": "product_gt", "terms": terms, "threshold": 0.0})) == []
    found = check_refutations(_diag(), _card({"op": "product_gt", "terms": terms, "stat": "tstat", "threshold": 10.0}))
    # Sobel: se^2 = y^2 var_x + x^2 var_y = 0.16*0.01 + 0.25*0.01
    assert found[0].evidence["value"] == pytest.approx(0.2 / np.sqrt(0.0041))


def test_wald_operator_is_joint():
    terms = [{"block": "pc", "key": k} for k in ("fx_0", "fx_1")]
    found = check_refutations(_diag(), _card({"op": "wald_p_lt", "terms": terms, "threshold": 0.05}))
    assert found == []  # chi2 = 4 + 9 = 13 on 2 df, p = 0.0015


def _paths(n=120, seed=1, info=0.0):
    rng = np.random.default_rng(seed)
    news = rng.normal(0, 1, n)
    focus_err = news + rng.normal(0, 0.5, n)
    # The model sees a share `info` of the news Focus misses, plus its own noise.
    model_err = news * (1 - info) + rng.normal(0, 0.5, n)
    return focus_err, model_err


def test_clark_west_rewards_real_information_only():
    rng = np.random.default_rng(3)
    y = rng.normal(0, 1, 200)
    x = 0.8 * y + rng.normal(0, 0.6, 200)
    f_r = np.zeros(200)
    f_full = 0.8 * x / 1.0
    assert clark_west(y - f_r, y - f_full, f_r, f_full, 1)[1] < 0.01
    noise = rng.normal(0, 0.1, 200)
    assert clark_west(y - f_r, y - noise, f_r, noise, 1)[1] > 0.05


def test_encompassing_detects_information_focus_misses():
    focus_err, model_err = _paths(info=0.6)
    assert encompassing_test(focus_err, model_err, 1)[1] < 0.05
    focus_err, model_err = _paths(info=-0.5)
    assert encompassing_test(focus_err, model_err, 1)[1] > 0.10


def test_combination_weights_use_only_published_outcomes():
    origins = pd.date_range("2010-01-31", periods=40, freq="ME")
    joint = pd.DataFrame({
        "origin_date": origins.date,
        "ref_date": (origins + pd.offsets.MonthEnd(12)).date,
        "error": 0.5, "error_focus": 1.0,
    })
    combo = realtime_combination(joint, "ipca_12m")
    # Twelve months ahead plus publication: the first usable weight needs 12
    # outcomes, so it appears 25 origins in.
    assert combo["origin_date"].min() == origins[24].date()


def _errors(model_err, focus_err, horizon=6):
    rows = []
    for i, end in enumerate(pd.date_range("2010-01-31", periods=len(model_err), freq="ME")):
        rows.append({"model_id": "m", "target": "ipca_12m", "horizon": horizon, "origin_date": end.date(), "error": model_err[i]})
        rows.append({"model_id": "focus_consensus", "target": "ipca_12m", "horizon": horizon, "origin_date": end.date(), "error": focus_err[i]})
    return pd.DataFrame(rows)


def test_value_added_through_encompassing():
    focus_err, model_err = _paths(info=0.7)
    ok, evidence = value_added(_errors(model_err, focus_err), "m")
    assert ok and evidence["encompassing"]["ipca_12m h=6"]["passes"]
    focus_err, model_err = _paths(info=-0.3)
    assert not value_added(_errors(model_err, focus_err), "m")[0]


def test_nested_gate_blocks_only_when_the_card_says_so():
    nested = pd.DataFrame([{"target": "ipca_12m", "horizon": 12, "cw_p": 0.4, "rmse_ratio": 1.01}])
    spec = {"restricted_model": "m_restricted", "cells": [["ipca_12m", 12]], "alpha": 0.10}
    found = nested_defects(nested, {"nested_test": {**spec, "blocking": True}})
    assert found[0].severity == "high" and found[0].evidence["rule"] == "nested"
    assert nested_defects(nested, {"nested_test": spec})[0].severity == "medium"
    ok = nested.assign(cw_p=0.03)
    assert nested_defects(ok, {"nested_test": {**spec, "blocking": True}}) == []
