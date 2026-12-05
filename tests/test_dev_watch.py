from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta, timezone

from econ.dev import cli, view

from dev_support import make_repo

START = datetime(2026, 11, 24, 10, 0, tzinfo=timezone.utc)


def _run(repo, task_id, events, *, state="active", wall=600):
    run = repo / "runs" / "dev" / "tasks" / task_id
    run.mkdir(parents=True, exist_ok=True)
    (run / "events.jsonl").write_text(
        "".join(
            json.dumps({"ts": (START + timedelta(seconds=s)).isoformat(), "event": kind, **data}) + "\n"
            for s, kind, data in events
        )
    )
    (run / "state.json").write_text(json.dumps({"status": state, "round": 1}))
    (run / "task.yaml").write_text(f"limits:\n  wall_seconds: {wall}\n")


def _activate(repo, task_id):
    path = repo / "tasks" / "active" / f"{task_id}.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("id: x\n")


RUNNING = [
    (0, "task_started", {}),
    (1, "agent_started", {"role": "lead", "round": 1}),
    (30, "agent_call", {"role": "lead", "round": 1, "steps": 12, "tokens": 135}),
    (40, "agent_started", {"role": "implementer", "round": 1}),
]


def test_flight_row_reports_the_current_call_and_staleness(tmp_path):
    repo = make_repo(tmp_path / "repo")
    _run(repo, "DEV-0001", RUNNING)
    row = view.flight_row(repo, "DEV-0001", START + timedelta(seconds=100))
    assert (row["role"], row["elapsed_s"], row["steps"], row["tokens"]) == ("implementer", 60.0, 12, 135)
    assert row["stale"] is False
    assert view.flight_row(repo, "DEV-0001", START + timedelta(seconds=341))["stale"] is True
    _run(repo, "DEV-0002", RUNNING, wall=60)
    assert view.flight_row(repo, "DEV-0002", START + timedelta(seconds=101))["stale"] is True


def test_watch_once_prints_one_json_object(tmp_path, monkeypatch, capsys):
    repo = make_repo(tmp_path / "repo")
    _run(repo, "DEV-0001", RUNNING)
    _activate(repo, "DEV-0001")
    monkeypatch.setattr(cli, "_repo", lambda: repo)
    cli.dispatch(argparse.Namespace(dev_action="watch", task=None, once=True, interval=2.0, json=True))
    [line] = capsys.readouterr().out.splitlines()
    [row] = json.loads(line)["tasks"]
    assert row["task_id"] == "DEV-0001" and row["last_event"] == "agent_started"


def test_status_lists_in_flight_and_awaiting_merge(tmp_path, monkeypatch, capsys):
    repo = make_repo(tmp_path / "repo")
    _run(repo, "DEV-0001", RUNNING)
    _activate(repo, "DEV-0001")
    _run(repo, "DEV-0002", [(0, "awaiting_merge", {})], state="awaiting_merge")
    monkeypatch.setattr(cli, "_repo", lambda: repo)
    monkeypatch.setattr(
        cli,
        "DevScheduler",
        lambda *a: type("S", (), {"status": lambda self: {
            "paused": False, "ready": [], "blocked": [], "active": ["DEV-0001"],
            "stale_active": [], "lock": None, "budget": {},
        }})(),
    )
    cli.dispatch(argparse.Namespace(dev_action="status", json=False))
    out = capsys.readouterr().out
    assert "DEV-0001  implementer" in out
    assert "awaiting_merge: DEV-0002" in out
