from __future__ import annotations

from datetime import date

import pandas as pd
import pytest

from econ import config, ensemble
from econ.ensemble import expanding_weights
from econ.ingest import load_observations


def _forecasts():
    rows = []
    for end in pd.date_range("2012-01-31", "2015-12-31", freq="ME"):
        for model, point in [("monetarist", 0.4), ("pk_sfc", 0.9)]:
            rows.append(
                {"model_id": model, "school": model, "target": "ipca_m", "horizon": 0,
                 "origin_date": end.date(), "ref_date": end.date(), "point": point,
                 "anchor": 0.0, "notes": ""}
            )
    return pd.DataFrame(rows)


@pytest.fixture(scope="module")
def obs():
    return load_observations()


ORIGIN = date(2014, 6, 30)


def _at(weights, origin=ORIGIN):
    return weights[f"school:ipca_m:0:{origin}"]


def test_later_outcomes_do_not_change_the_weights_at_an_origin(obs):
    changed = obs.copy()
    later = (changed["series_id"] == "ipca_m") & (changed["release_date"] > ORIGIN)
    changed.loc[later, "value"] = changed.loc[later, "value"] + 50.0
    before, after = expanding_weights(_forecasts(), obs), expanding_weights(_forecasts(), changed)
    assert _at(before) == _at(after)
    assert _at(before, date(2015, 12, 31)) != _at(after, date(2015, 12, 31))


def test_weights_are_equal_until_outcomes_are_known(obs):
    weights = expanding_weights(_forecasts(), obs)
    assert f"school:ipca_m:0:{date(2012, 6, 29)}" not in weights


def test_reports_name_the_method_and_keep_frozen_weights(tmp_path, monkeypatch):
    for name in ("EVAL", "REPORTS"):
        monkeypatch.setattr(config, name, tmp_path / name.lower())
    config.EVAL.mkdir()
    frozen = config.EVAL / "ensemble_weights.json"
    frozen.write_text('{"frozen": true}')
    info = ensemble.build_ensembles_and_report()
    assert frozen.read_text() == '{"frozen": true}'
    methods = dict(zip(info["scoreboard"]["model_id"], info["scoreboard"]["method"]))
    assert methods["ensemble_school_equal"] == "equal"
    assert methods["ensemble_school_perf"] == "expanding-window"
    assert "expanding-window" in (config.REPORTS / "ensemble_report.md").read_text()
