from __future__ import annotations

import json
from datetime import date

import pandas as pd
import pytest

from econ import config, loop


@pytest.fixture
def stubbed(tmp_path, monkeypatch):
    """The NK loop with estimation and scoring replaced; nothing tracked is written."""
    ran: list[str] = []

    class Ctx:
        run_id = "stub"

    def fake_backtest(models, start, end, model_kwargs, **kwargs):
        ran.append(model_kwargs["new_keynesian"]["variant"])
        return Ctx(), pd.DataFrame({"run_id": ["stub"]})

    class FakeModel:
        def __init__(self, variant):
            pass

        def forecast(self, panel):
            return []

    metrics = pd.DataFrame(
        columns=["model_id", "primary", "satellite", "target", "horizon", "theil_u", "mz_slope_p"]
    )
    monkeypatch.setattr(loop, "run_backtest", fake_backtest)
    monkeypatch.setattr(loop, "evaluate", lambda fc, obs, **k: metrics)
    monkeypatch.setattr(loop, "load_observations", lambda: None)
    monkeypatch.setattr(loop.Panel, "build", classmethod(lambda cls, o, obs=None: None))
    monkeypatch.setattr(loop, "fit_diagnostics", lambda panel, variant: {"params": {}})
    monkeypatch.setattr(loop, "stability", lambda a, b: {})
    monkeypatch.setattr(loop, "irf_signs", lambda params: {})
    monkeypatch.setattr(loop, "NewKeynesian", FakeModel)
    monkeypatch.setattr(loop, "forecast_sanity", lambda rows: {})
    monkeypatch.setattr(loop, "fidelity_critique", lambda *a, **k: [])
    monkeypatch.setattr(loop, "adequacy_critique", lambda *a, **k: [])
    monkeypatch.setattr(loop, "_value_added_defects", lambda *a: [])
    monkeypatch.setattr(config, "RUNS", tmp_path / "runs")
    specs = tmp_path / "specs"
    specs.mkdir()
    monkeypatch.setattr(config, "SPECS", specs)
    monkeypatch.setattr(loop, "load_card", lambda model_id: {"model_id": model_id})
    monkeypatch.setattr(loop, "validate_card", lambda card: [])
    monkeypatch.setattr(loop, "hash_card", lambda model_id: "h")
    return ran


def _decisions(monkeypatch, *nexts):
    queue = list(nexts)

    def decide(defects, round_no, max_rounds):
        nxt = queue.pop(0)
        status = "REVISE" if nxt else "REJECTED"
        return {"status": status, "reason": "r", "next": nxt}

    monkeypatch.setattr(loop, "_decide", decide)


def _revision(tmp_path, round_no):
    path = config.RUNS / "loop" / "new_keynesian" / f"round-{round_no}" / "revision.json"
    return json.loads(path.read_text())


def _run(**kwargs):
    return loop.run_loop("new_keynesian", date(2019, 1, 1), date(2019, 12, 31), **kwargs)


def test_the_variant_named_by_next_is_the_one_that_runs(stubbed, monkeypatch, tmp_path):
    _decisions(monkeypatch, "R3", None)
    result = _run()
    assert stubbed == ["R1", "R3"]
    assert _revision(tmp_path, 1)["applied"] == "R3"
    assert result["history"][1]["variant"] == "R3"


def test_a_variant_is_never_run_twice(stubbed, monkeypatch, tmp_path):
    _decisions(monkeypatch, "R3", "R3")
    result = _run()
    assert stubbed == ["R1", "R3"]
    assert result["terminal"]["status"] == "REJECTED"
    assert "already ran" in result["terminal"]["reason"]
    assert not (config.RUNS / "loop" / "new_keynesian" / "round-2" / "revision.json").exists()


def test_max_rounds_is_respected(stubbed, monkeypatch):
    _decisions(monkeypatch, "R2", "R3")
    result = _run(max_rounds=2)
    assert stubbed == ["R1", "R2"]
    assert result["terminal"]["status"] == "REJECTED"
