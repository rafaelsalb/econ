from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd
import pytest

from econ import config
from econ.ensemble import latest_per_model
from econ.evaluate import evaluate
from econ.ingest import load_observations
from econ.registry import read_forecasts

END = date(2019, 12, 31)


def _rows(run_id, produced_at, model="monetarist"):
    return pd.DataFrame(
        [{"model_id": model, "run_id": run_id, "produced_at": produced_at,
          "ref_date": date(2015, 1, 31)}]
    )


def _manifest(start="2010-01-01", end="2019-12-31", **kwargs):
    return {"config": {"start": start, "end": end, "model_kwargs": kwargs}}


def _select(manifests, until=END, variants=None):
    frame = pd.concat(
        [_rows("full", "2026-01-01T00:00:00"), _rows("newer", "2026-02-01T00:00:00")]
    )
    out = latest_per_model(
        frame, until=until, manifests=manifests, variants=variants or {"monetarist": "R1"}
    )
    return sorted(out["run_id"].unique())


def test_a_newer_short_run_is_not_selected():
    assert _select({"full": _manifest(), "newer": _manifest(start="2019-01-01")}) == ["full"]


def test_a_newer_non_terminal_variant_is_not_selected():
    manifests = {
        "full": _manifest(monetarist={"variant": "R1"}),
        "newer": _manifest(monetarist={"variant": "R2"}),
    }
    assert _select(manifests) == ["full"]
    assert _select(manifests, variants={"monetarist": "R2"}) == ["newer"]


def test_other_model_arguments_disqualify_a_run():
    manifests = {"full": _manifest(), "newer": _manifest(monetarist={"est_start": "2008-01-01"})}
    assert _select(manifests) == ["full"]


def test_scores_are_the_committed_scoreboard():
    committed = pd.read_csv(config.EVAL / "scoreboard.csv")
    metrics = evaluate(
        latest_per_model(read_forecasts(), until=END), load_observations(), validation_end=END
    )
    keys = ["model_id", "target", "horizon"]
    both = committed.merge(metrics, on=keys, suffixes=("_committed", ""))
    assert len(both) == len(committed) == len(metrics)
    assert np.allclose(both["rmse_committed"], both["rmse"])
