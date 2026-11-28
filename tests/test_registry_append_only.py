from __future__ import annotations

from datetime import date

import pandas as pd
import pytest

from econ import config, registry
from econ.backtest import run_backtest

WINDOW = (date(2015, 1, 1), date(2015, 12, 31))


@pytest.fixture
def scratch(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "REGISTRY", tmp_path / "registry")
    monkeypatch.setattr(config, "RUNS", tmp_path / "runs")


def _part(run_id: str):
    return config.REGISTRY / "forecasts" / f"run_id={run_id}" / "part.parquet"


def test_forced_rerun_leaves_the_earlier_run_untouched(scratch):
    first, _ = run_backtest(["random_walk"], *WINDOW)
    before = _part(first.run_id).read_bytes()

    second, frame = run_backtest(["random_walk"], *WINDOW, force=True)

    assert second.run_id == f"{first.run_id}-a2"
    assert set(frame["run_id"]) == {second.run_id}
    assert _part(first.run_id).read_bytes() == before
    # An unforced call reuses the newest attempt.
    assert run_backtest(["random_walk"], *WINDOW)[0].run_id == second.run_id


def test_writing_to_an_existing_run_is_refused(scratch):
    ctx, frame = run_backtest(["random_walk"], *WINDOW)
    with pytest.raises(FileExistsError):
        registry.append_run(ctx, frame.to_dict("records"), [])


def test_interrupted_write_leaves_no_partial_run(scratch, monkeypatch):
    def boom(self, path, *args, **kwargs):
        open(path, "wb").write(b"half")
        raise KeyboardInterrupt

    monkeypatch.setattr(pd.DataFrame, "to_parquet", boom)
    with pytest.raises(KeyboardInterrupt):
        run_backtest(["random_walk"], *WINDOW)
    forecasts = config.REGISTRY / "forecasts"
    assert not forecasts.exists() or not list(forecasts.iterdir())
    assert not (config.REGISTRY / "runs.jsonl").exists()
