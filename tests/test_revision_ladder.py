"""The card-driven ladder loop (docs/PREREGISTRATION.md, 2026-11-28 b)."""

from __future__ import annotations

import json
from datetime import date

import pandas as pd
import pytest

from econ import config, loop
from econ.diagnostics import Defect

LADDER = [
    {"rung": "R1", "targets": []},
    {"rung": "R2", "change": "external demand", "targets": ["is_real_rate_sign"]},
    {"rung": "R3", "change": "time-varying r*", "targets": ["taylor_principle", "aux:selic"]},
]


def _high(test: str, **extra) -> Defect:
    return Defect("D7", "high", test, {"test": test, **extra})


@pytest.fixture
def stubbed(tmp_path, monkeypatch):
    """The loop with estimation and scoring replaced; nothing tracked is written."""
    ran: list[str] = []
    queue: list[list[Defect]] = []

    class Ctx:
        run_id = "stub"

    def fake_backtest(models, start, end, model_kwargs, **kwargs):
        ran.append(model_kwargs["school"]["variant"])
        return Ctx(), pd.DataFrame({"run_id": ["stub"]})

    class FakeModel:
        def __init__(self, variant):
            self.variant = variant

    metrics = pd.DataFrame([{"model_id": "school", "target": "ipca_12m", "horizon": 12,
                             "theil_u": 0.9, "mz_slope_p": 0.5}])
    monkeypatch.setattr(loop, "run_backtest", fake_backtest)
    monkeypatch.setattr(loop, "evaluate", lambda fc, obs, **k: metrics)
    monkeypatch.setattr(loop, "load_observations", lambda: None)
    monkeypatch.setattr(loop, "_school_defects", lambda *a: (queue.pop(0), {}))
    monkeypatch.setattr("econ.backtest.model_registry", lambda: {"school": FakeModel})
    monkeypatch.setattr(config, "RUNS", tmp_path / "runs")
    specs = tmp_path / "specs"
    specs.mkdir()
    monkeypatch.setattr(config, "SPECS", specs)
    card = {"model_id": "school", "revision_policy": {"max_rounds": 3, "ladder": LADDER}}
    monkeypatch.setattr(loop, "load_card", lambda model_id: card)
    monkeypatch.setattr(loop, "validate_card", lambda card: [])
    monkeypatch.setattr(loop, "hash_card", lambda model_id: "h")
    return ran, queue, card


def _run(**kwargs):
    return loop.run_card_loop("school", date(2019, 1, 1), date(2019, 12, 31), **kwargs)


def test_the_rung_whose_targets_name_the_defect_runs(stubbed, tmp_path):
    ran, queue, _ = stubbed
    queue += [[_high("taylor_principle")], []]
    result = _run()
    assert ran == ["R1", "R3"]  # R2 does not target the Taylor principle
    revision = json.loads((config.RUNS / "loop" / "school" / "round-1" / "revision.json").read_text())
    assert revision["applied"] == "R3" and revision["hypothesis"] == "time-varying r*"
    assert result["terminal"]["status"] == "PASS"


def test_no_rung_targets_the_defect(stubbed):
    ran, queue, _ = stubbed
    queue += [[_high("pc_gap_significance")]]
    result = _run()
    assert ran == ["R1"]
    assert result["terminal"]["status"] == "REJECTED"
    assert "no admissible revision" in result["terminal"]["reason"]


def test_a_rung_never_runs_twice(stubbed):
    ran, queue, _ = stubbed
    queue += [[_high("is_real_rate_sign")], [_high("is_real_rate_sign")]]
    result = _run()
    assert ran == ["R1", "R2"]
    assert result["terminal"]["status"] == "REJECTED"


def test_max_rounds_is_respected(stubbed):
    ran, queue, _ = stubbed
    queue += [[_high("is_real_rate_sign")], [_high("taylor_principle")]]
    result = _run(max_rounds=2)
    assert ran == ["R1", "R2"]
    assert result["terminal"]["status"] == "REJECTED"


def test_an_auxiliary_defect_reaches_its_rung(stubbed):
    ran, queue, _ = stubbed
    aux = Defect("D5", "medium", "selic", {"target": "selic", "horizon": 12, "rule": "aux"})
    queue += [[aux], [aux]]
    result = _run()
    assert ran == ["R1", "R3"]
    assert result["terminal"]["status"] == "PASS_WITH_LIMITATIONS"


def test_a_pre_registered_unestimable_block(stubbed):
    _, queue, _ = stubbed
    queue += [[_high("money_cointegration", terminal="UNESTIMABLE")]]
    assert _run()["terminal"]["status"] == "UNESTIMABLE"


def test_next_rung_uses_tags():
    core = Defect("D5", "high", "x", {"target": "ipca_12m", "rule": "core", "test": "value_added"})
    assert loop.defect_tags(core) == {"D5", "value_added", "core", "core:ipca_12m"}
    ladder = LADDER + [{"rung": "R4", "change": "c", "targets": ["value_added"]}]
    assert loop.next_rung([core], ladder, ["R1"]) == "R4"
    assert loop.next_rung([core], ladder, ["R1", "R4"]) is None


def test_a_cumulative_ladder_never_steps_back(stubbed):
    """R3 keeps R2, so after R3 has run, R2 is no longer a new hypothesis."""
    ran, queue, _ = stubbed
    queue += [[_high("taylor_principle")], [_high("is_real_rate_sign")]]
    result = _run()
    assert ran == ["R1", "R3"]
    assert result["terminal"]["status"] == "REJECTED"
    assert "no admissible revision" in result["terminal"]["reason"]


def test_a_non_cumulative_ladder_may_go_back(stubbed):
    ran, queue, card = stubbed
    card["revision_policy"]["cumulative"] = False
    queue += [[_high("taylor_principle")], [_high("is_real_rate_sign")], []]
    _run()
    assert ran == ["R1", "R3", "R2"]
