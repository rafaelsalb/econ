from __future__ import annotations

import argparse
import json
from datetime import date

import pytest

from econ import cli, config, seal
from econ.backtest import run_backtest
from econ.loop import run_generic_loop, run_loop


@pytest.fixture
def sealed(tmp_path, monkeypatch):
    """A sealed lockbox with every output redirected away from the tracked tree."""
    for name in ("REGISTRY", "EVAL", "RUNS", "SPECS_OUT"):
        if hasattr(config, name):
            monkeypatch.setattr(config, name, tmp_path / name.lower())
    config.REGISTRY.mkdir()
    (config.REGISTRY / "lockbox.json").write_text("{}")
    return tmp_path


LATE = date(2020, 12, 31)


def test_saved_backtest_refuses_a_lockbox_window(sealed):
    with pytest.raises(seal.LockboxSealed):
        run_backtest(["random_walk"], date(2019, 1, 1), LATE)
    assert not (config.REGISTRY / "forecasts").exists()


@pytest.mark.parametrize("loop", [run_loop, run_generic_loop])
def test_loop_refuses_a_lockbox_window(sealed, loop):
    model = "new_keynesian" if loop is run_loop else "monetarist"
    with pytest.raises(seal.LockboxSealed):
        loop(model, start=date(2019, 1, 1), end=LATE)


def test_score_refuses_the_lockbox(sealed):
    args = argparse.Namespace(lockbox=True, run_id=None, unseal_reason=None)
    with pytest.raises(seal.LockboxSealed):
        cli.cmd_score(args)
    assert not config.EVAL.exists()


def test_override_needs_a_reason_and_records_it(sealed):
    seal.require_open_window(LATE, action="backtest", reason="audit of run X")
    log = config.REGISTRY / "lockbox_overrides.jsonl"
    entry = json.loads(log.read_text())
    assert entry["reason"] == "audit of run X" and entry["action"] == "backtest"
    with pytest.raises(seal.LockboxSealed):
        seal.require_open_window(LATE, action="backtest", reason="  ")


def test_validation_window_and_unsaved_runs_are_unaffected(sealed):
    seal.require_open_window(date(2019, 12, 31), action="backtest")
    assert not (config.REGISTRY / "lockbox_overrides.jsonl").exists()
    run_backtest(["random_walk"], date(2019, 1, 1), LATE, save=False)
