from __future__ import annotations

import argparse
import json

import pytest

from econ.dev import cli, view

from dev_support import make_repo


def _write(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(payload if isinstance(payload, str) else json.dumps(payload))


def _event(second: int, kind: str, **data) -> dict:
    return {"ts": f"2026-11-24T10:00:{second:02d}+00:00", "event": kind, **data}


def _run(repo, task_id="DEV-0001", *, decision=True, tail=""):
    run = repo / "runs" / "dev" / "tasks" / task_id
    events = [
        _event(0, "task_started", risk=2),
        _event(1, "agent_started", role="implementer", round=1),
        _event(9, "agent_call", role="implementer", round=1, duration_s=8.0, tokens=135),
        _event(20, "round_finished", round=2),
    ]
    _write(run / "events.jsonl", "".join(json.dumps(e) + "\n" for e in events) + tail)
    _write(run / "state.json", {"status": "escalated", "round": 2})
    _write(run / "cost.json", {"total_usd": 0.5, "roles": {"implementer": {"usd": 0.5, "tokens": 0}}})
    _write(run / "steps.json", {"calls": [{"role": "implementer", "round": 1, "steps": 3, "limit": 40}]})
    _write(run / "gates-pre.json", {"gates": [
        {"name": "size", "ok": False, "detail": "diff has 500 lines, cap 400", "duration_s": 0.1},
        {"name": "full_tests", "ok": True, "detail": "ok", "duration_s": 2.0},
    ]})
    _write(run / "test-report.json", {})
    _write(run / "out" / "review-1-1.json", {
        "role": "reviewer", "verdict": "changes_requested",
        "findings": [{"severity": "major", "file": "a.py", "line": 3, "issue": "off by one"}],
    })
    _write(run / "patch.diff", "diff --git a/a.py b/a.py\n--- a/a.py\n+++ b/a.py\n-x\n+y\n+z\n")
    if decision:
        _write(run / "decision.json", {
            "status": "escalated", "risk": 2, "rounds": 2, "reason": "size", "shadow": False,
        })
    return run


def _snapshot(repo):
    return {p: p.stat().st_mtime_ns for p in repo.rglob("*") if ".git" not in p.parts}


def test_show_explains_an_escalated_run_without_writing(tmp_path, monkeypatch, capsys):
    repo = make_repo(tmp_path / "repo")
    _run(repo)
    monkeypatch.setattr(cli, "_repo", lambda: repo)
    before = _snapshot(repo)
    cli.dispatch(argparse.Namespace(dev_action="show", task="DEV-0001", json=False))
    out = capsys.readouterr().out
    assert "DEV-0001: escalated  risk 2  rounds 2" in out
    assert "[pre] size  FAIL  0.1s  gates-pre.json  diff has 500 lines, cap 400" in out
    assert "[pre] full_tests  PASS  2.0s  test-report.json" in out
    assert "major a.py:3 off by one" in out
    assert "patch: 1 files, 3 lines" in out
    assert "implementer round 1: 3/40" in out
    assert _snapshot(repo) == before

    cli.dispatch(argparse.Namespace(dev_action="show", task="DEV-0001", json=True))
    data = json.loads(capsys.readouterr().out)
    assert data["wall_s"] == 20.0
    assert data["timeline"][2]["duration_s"] == 8.0
    assert data["reviews"][0]["verdict"] == "changes_requested"


def test_a_running_task_with_damaged_artifacts_is_reported(tmp_path):
    repo = make_repo(tmp_path / "repo")
    run = _run(repo, decision=False, tail='{"ts": "2026-11-24T10:0')
    (run / "gates-pre.json").unlink()
    (run / "cost.json").write_text("{not json")
    data = view.load_run(repo, "DEV-0001")
    assert data["status"] == "running"
    assert data["gates"] == [] and data["cost"] == {}
    assert len(data["timeline"]) == 4
    assert "DEV-0001: running" in view.render_run(data)


def test_unknown_or_unsafe_ids_exit_cleanly(tmp_path, monkeypatch):
    repo = make_repo(tmp_path / "repo")
    monkeypatch.setattr(cli, "_repo", lambda: repo)
    for task in ("DEV-0099", "../../etc"):
        with pytest.raises(SystemExit):
            cli.dispatch(argparse.Namespace(dev_action="show", task=task, json=False))
