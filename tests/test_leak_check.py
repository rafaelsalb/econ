from __future__ import annotations

from datetime import date

import pandas as pd
import pytest

from econ import checks
from econ.ingest import load_observations
from econ.vintage import Panel

ORIGINS = [date(2015, 6, 30)]


@pytest.fixture(scope="module")
def obs():
    return load_observations()


def test_current_access_path_passes(obs):
    result = checks.leak_check(obs, ORIGINS)
    assert result["ok"], result["detail"]


def test_exposing_one_future_row_fails(obs, monkeypatch):
    def broken(cls, origin, frame=None):
        visible = frame[frame["release_date"] <= origin]
        future = frame[
            (frame["series_id"] == "ipca_m") & (frame["release_date"] > origin)
        ].sort_values("release_date").head(1)
        return cls(origin=origin, obs=pd.concat([visible, future]))

    monkeypatch.setattr(Panel, "build", classmethod(broken))
    assert not checks.leak_check(obs, ORIGINS)["ok"]


def test_release_date_inconsistent_with_the_catalog_fails(obs):
    early = obs.copy()
    row = early.index[early["series_id"] == "ibc_br"][-1]
    early.loc[row, "release_date"] = early.loc[row, "period_end"]
    assert not checks.leak_check(early, ORIGINS)["ok"]
