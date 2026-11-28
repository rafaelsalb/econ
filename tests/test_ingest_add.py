from __future__ import annotations

import shutil
from datetime import date

import pandas as pd
import pytest

from econ import config, ingest


@pytest.fixture
def curated(tmp_path, monkeypatch):
    target = tmp_path / "curated"
    shutil.copytree(config.CURATED, target)
    monkeypatch.setattr(config, "CURATED", target)
    monkeypatch.setattr(config, "OBSERVATIONS", target / "observations.parquet")
    monkeypatch.setattr(config, "RAW", tmp_path / "raw")
    # A copy without one catalog series, so there is something to add.
    obs = ingest.load_observations()
    obs[obs["series_id"] != "min_wage"].to_parquet(target / "observations.parquet", index=False)
    return target


def _fake(spec, end):
    return pd.DataFrame(
        {"ref_date": [date(2019, 1, 1), date(2019, 2, 1)], "value": [1.0, 2.0]}
    )


def test_add_series_keeps_existing_rows(curated):
    before = ingest.load_observations()
    assert ingest.missing_series() == ["min_wage"]
    sid = "min_wage"
    after = ingest.add_series([sid], fetcher=_fake)
    kept = after[after["series_id"] != sid].reset_index(drop=True)
    pd.testing.assert_frame_equal(
        kept[before.columns], before.sort_values(["series_id", "ref_date", "extra"]).reset_index(drop=True),
        check_dtype=False,
    )
    new = after[after["series_id"] == sid]
    assert len(new) == 2
    lag = ingest.load_catalog()[sid].release_lag_days
    assert (pd.to_datetime(new["release_date"]) - pd.to_datetime(new["period_end"])).dt.days.eq(lag).all()


def test_add_series_refuses_curated_series(curated):
    with pytest.raises(ValueError, match="already curated"):
        ingest.add_series(["ipca_m"], fetcher=_fake)


def test_official_sa_series_are_flagged():
    specs = ingest.load_catalog()
    rows = pd.DataFrame({"ref_date": [date(2019, 1, 1)], "value": [100.0]})
    assert specs["gdp_sa"].sa == "official"
    assert ingest.curate("gdp_sa", specs["gdp_sa"], rows, date(2026, 1, 1))["sa_flag"].all()
    assert not ingest.curate("ipca_m", specs["ipca_m"], rows, date(2026, 1, 1))["sa_flag"].any()
