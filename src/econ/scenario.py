"""Conditional and scenario forecasts (improvement plan A8).

Schools differ most in "what if" answers. Two products:

* `policy_response`: at one origin, the difference between a school's
  forecast under the Selic path it expects and under that path shifted by a
  constant. This is the model's conditional response to policy.
* `episode_scores`: over a validation episode, each school forecasts with the
  Selic path that was actually realised imposed, and the accuracy is compared
  with its own unconditional forecast. A school whose transmission mechanism is
  right should gain from knowing the policy path.

The realised path is future information by design: these are conditional
evaluations, never forecasts, and nothing is written to the registry. Only
validation-era episodes are used; the lockbox (2020-2026) has been read and is
not scored here.
"""

from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd

from . import config
from .backtest import SCHOOL_MODELS, model_registry
from .evaluate import attach_realized
from .targets import month_of, selic_monthly_series
from .utils import monthly_origins
from .vintage import Panel

EPISODES = {
    # The 2014-10 to 2015-07 hikes (11.0% to 14.25%) and the hold to 2016-10.
    "tightening_2015_16": ("2014-10-01", "2016-06-30"),
}
SCORED = [("ipca_12m", 6), ("ipca_12m", 12), ("gdp_qq", 1), ("gdp_qq", 4)]


def _variant(model_id: str) -> str:
    from .forward import _terminal_variant

    return _terminal_variant(model_id)


def _rows(rows, mode: str, model_id: str, origin: date) -> list[dict]:
    return [
        {"model_id": model_id, "mode": mode, "target": r.target, "horizon": int(r.horizon),
         "origin_date": origin, "ref_date": r.ref_date, "point": float(r.point)}
        for r in rows
    ]


def baseline_selic(model, panel: Panel) -> pd.Series:
    rows = model.forecast(panel)
    m0 = month_of(panel.origin)
    path = {m0 + r.horizon: r.point for r in rows if r.target == "selic"}
    s = pd.Series(path).sort_index()
    full = pd.period_range(m0, m0 + 14, freq="M")
    return s.reindex(full).interpolate().ffill()


def policy_response(model_id: str, origin: date, shift: float = 1.0, obs=None) -> pd.DataFrame:
    """Forecast under (expected Selic path + shift) minus forecast under the expected path."""
    from .ingest import load_observations

    obs = obs if obs is not None else load_observations()
    panel = Panel.build(origin, obs)
    model = model_registry()[model_id](variant=_variant(model_id))
    base_path = baseline_selic(model, panel)
    m0 = month_of(origin)
    shifted = base_path.copy()
    shifted[shifted.index > m0] += shift
    base = {(r.target, r.horizon): r.point for r in model.forecast(panel, selic_path=base_path)}
    alt = {(r.target, r.horizon): r.point for r in model.forecast(panel, selic_path=shifted)}
    return pd.DataFrame(
        [{"model_id": model_id, "target": t, "horizon": h, "response": alt[(t, h)] - base[(t, h)]}
         for (t, h) in base if t in {"ipca_12m", "gdp_qq"}]
    )


def episode_scores(episode: str = "tightening_2015_16", obs=None) -> pd.DataFrame:
    """Conditional (realised Selic imposed) versus unconditional accuracy per school."""
    from .ingest import load_observations

    obs = obs if obs is not None else load_observations()
    lo, hi = (date.fromisoformat(d) for d in EPISODES[episode])
    realised = selic_monthly_series(obs)
    rows: list[dict] = []
    for model_id in SCHOOL_MODELS:
        model = model_registry()[model_id](variant=_variant(model_id))
        for origin in monthly_origins(lo, hi):
            panel = Panel.build(origin, obs)
            m0 = month_of(origin)
            path = realised[(realised.index > m0) & (realised.index <= m0 + 14)]
            rows += _rows(model.forecast(panel), "unconditional", model_id, origin)
            rows += _rows(model.forecast(panel, selic_path=path), "conditional", model_id, origin)
    fc = pd.DataFrame(rows)
    fc = attach_realized(fc, obs).dropna(subset=["realized"])
    fc = fc[pd.to_datetime(fc["ref_date"]).dt.date <= date.fromisoformat(config.VALIDATION_END)]
    out = []
    for (model_id, target, horizon), g in fc.groupby(["model_id", "target", "horizon"]):
        if (target, int(horizon)) not in SCORED:
            continue
        rmse = g.groupby("mode")["error"].apply(lambda e: float(np.sqrt(np.mean(e**2))))
        out.append({
            "episode": episode, "model_id": model_id, "target": target, "horizon": int(horizon),
            "n": int(len(g) // 2), "rmse_unconditional": rmse.get("unconditional"),
            "rmse_conditional": rmse.get("conditional"),
            "conditional_ratio": rmse.get("conditional") / rmse.get("unconditional"),
        })
    return pd.DataFrame(out)
