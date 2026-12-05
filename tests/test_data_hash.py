from __future__ import annotations

import shutil
from datetime import date

import pytest

from econ import config, registry
from econ.backtest import run_backtest


def test_tracked_data_matches_its_manifest():
    # Call the hash check directly: `run_checks()` would also refit every model
    # for the leak test. test_end_to_end asserts that `run_checks` includes it.
    assert registry.verify_data_hash() == registry.data_hash()


@pytest.fixture
def tampered(tmp_path, monkeypatch):
    curated = tmp_path / "curated"
    shutil.copytree(config.CURATED, curated)
    with (curated / "observations.parquet").open("ab") as fh:
        fh.write(b"\0")
    monkeypatch.setattr(config, "CURATED", curated)
    monkeypatch.setattr(config, "OBSERVATIONS", curated / "observations.parquet")
    monkeypatch.setattr(config, "REGISTRY", tmp_path / "registry")
    monkeypatch.setattr(config, "RUNS", tmp_path / "runs")


def test_modified_parquet_fails_the_hash(tampered):
    with pytest.raises(registry.DataHashMismatch):
        registry.verify_data_hash()


def test_modified_parquet_blocks_a_saved_run(tampered):
    with pytest.raises(registry.DataHashMismatch):
        run_backtest(["random_walk"], date(2015, 1, 1), date(2015, 12, 31))
    assert not config.REGISTRY.exists()
