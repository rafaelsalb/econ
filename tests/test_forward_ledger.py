"""The forward ledger (plan A7): append-only, hash-chained, never inside the lockbox."""

from __future__ import annotations

import json
import shutil
from datetime import date

import pandas as pd
import pytest

from econ import config, forward

ORIGIN = date(2026, 10, 30)  # a past month-end with fresh daily data in the snapshot


@pytest.fixture
def ledger(tmp_path, monkeypatch):
    registry = tmp_path / "registry"
    registry.mkdir()
    monkeypatch.setattr(config, "REGISTRY", registry)
    # Pretend the lockbox ended earlier so a past origin can be filed in a test.
    monkeypatch.setattr(config, "LOCKBOX_END", "2026-09-30")
    # Two quick models are enough to exercise the ledger.
    monkeypatch.setattr(forward, "forward_models", lambda: {"random_walk": {}, "focus_consensus": {}})
    return registry


def test_filing_writes_a_chained_entry(ledger):
    entry = forward.file(ORIGIN, today=date(2026, 11, 1))
    assert entry["origin"] == "2026-10-30" and not entry["late"]
    assert entry["prev_hash"] is None and entry["n_forecasts"] > 0
    assert forward.verify()["ok"]
    df = forward.read()
    assert set(df["model_id"]) == {"random_walk", "focus_consensus"}
    assert (df["origin_date"] == ORIGIN).all()


def test_an_origin_is_filed_once(ledger):
    forward.file(ORIGIN, today=date(2026, 11, 1))
    with pytest.raises(forward.ForwardError, match="already filed"):
        forward.file(ORIGIN, today=date(2026, 11, 1))


def test_late_filing_needs_a_reason(ledger):
    with pytest.raises(forward.ForwardError, match="late reason"):
        forward.file(ORIGIN, today=date(2026, 11, 20))
    entry = forward.file(ORIGIN, today=date(2026, 11, 20), late_reason="first filing after setup")
    assert entry["late"] and entry["late_reason"] == "first filing after setup"


def test_future_lockbox_and_mid_month_origins_are_refused(ledger, monkeypatch):
    with pytest.raises(forward.ForwardError, match="future"):
        forward.file(date(2026, 11, 30), today=date(2026, 11, 28))
    with pytest.raises(forward.ForwardError, match="month-end"):
        forward.file(date(2026, 10, 15), today=date(2026, 10, 16))
    monkeypatch.setattr(config, "LOCKBOX_END", "2026-10-31")
    with pytest.raises(forward.ForwardError, match="lockbox"):
        forward.file(ORIGIN, today=date(2026, 11, 1))


def test_tampering_breaks_the_chain(ledger):
    forward.file(ORIGIN, today=date(2026, 11, 1))
    part = forward.forward_dir() / f"origin={ORIGIN}" / "part.parquet"
    df = pd.read_parquet(part)
    df.loc[0, "point"] += 1.0
    df.to_parquet(part, index=False)
    assert not forward.verify()["ok"]


def test_rewriting_an_entry_breaks_the_chain(ledger):
    forward.file(ORIGIN, today=date(2026, 11, 1))
    path = forward.ledger_path()
    entry = json.loads(path.read_text())
    entry["filed_at"] = "2026-10-30T09:00:00"
    path.write_text(json.dumps(entry) + "\n")
    assert any("hash" in p for p in forward.verify()["problems"])


def test_stale_data_is_refused(ledger, monkeypatch):
    obs = forward.load_observations()
    stale = obs[~((obs["series_id"] == "selic_target") & (obs["ref_date"] > date(2026, 10, 1)))]
    monkeypatch.setattr(forward, "load_observations", lambda: stale)
    with pytest.raises(forward.ForwardError, match="refresh"):
        forward.file(ORIGIN, today=date(2026, 11, 1))


def test_default_origin_is_the_latest_that_has_passed():
    assert forward.default_origin(date(2026, 11, 28)) == date(2026, 10, 30)
    assert forward.default_origin(date(2026, 11, 30)) == date(2026, 11, 30)


def test_every_school_files_its_terminal_rung_and_restricted_twin():
    models = forward.forward_models()
    for school in ("new_keynesian", "monetarist", "fiscal_ftpl", "pk_sfc"):
        assert models[school]["variant"] == models[f"{school}_restricted"]["variant"]
    assert "focus_consensus" in models
