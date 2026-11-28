"""Density forecasts (plan A6): real-time quantiles and proper scores."""

from __future__ import annotations

import numpy as np
import pandas as pd

from econ import density


def _frame(scale_model: float, n: int = 120, seed: int = 0):
    rng = np.random.default_rng(seed)
    origins = pd.date_range("2008-01-31", periods=n, freq="ME")
    rows = []
    truth = rng.normal(5, 1, n)
    for i, o in enumerate(origins):
        ref = (o + pd.offsets.MonthEnd(6)).date()
        for model, scale in [("m", scale_model), ("focus_consensus", 1.0)]:
            point = truth[i] + rng.normal(0, scale)
            rows.append({"model_id": model, "target": "ipca_12m", "horizon": 6,
                         "origin_date": o.date(), "ref_date": ref, "point": point,
                         "realized": truth[i], "error": point - truth[i]})
    return pd.DataFrame(rows)


def _quantiles(df):
    """attach_quantiles without the realised join (the frame already has it)."""
    orig = density.attach_realized
    density.attach_realized = lambda fc, obs: fc
    try:
        return density.attach_quantiles(df, None)
    finally:
        density.attach_realized = orig


def test_quantiles_use_only_published_errors():
    dq = _quantiles(_frame(1.0))
    m = dq[dq["model_id"] == "m"].sort_values("origin_date")
    first = m.dropna(subset=["q50"]).iloc[0]
    # 24 public errors at a 6-month horizon need 24 + 7 origins.
    assert first["origin_date"] >= m["origin_date"].iloc[30]
    assert (m.dropna(subset=["q05"])[list(density.LEVELS)].diff(axis=1).iloc[:, 1:] >= 0).all().all()


def test_a_sharper_calibrated_model_scores_better():
    dq = _quantiles(_frame(0.5))
    scores = density.density_scores(dq)
    m = scores[scores["model_id"] == "m"].iloc[0]
    assert m["crps_focus_ratio"] < 0.8
    assert 0.75 < m["cover90"] <= 1.0
    assert 0.3 < m["cover50"] < 0.7
