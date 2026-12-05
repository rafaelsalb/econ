"""Read-only views of a development run, built from `runs/dev/tasks/<TASK>/`.

Nothing here writes, runs a task command, or reads a worktree. A missing or
malformed artifact is reported as absent, never raised.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from .models import Limits

TASK_ID = re.compile(r"^DEV-\d+$")
STAGES = ("pre", "post", "merge")
SILENCE_SECONDS = 300
_TEST_GATES = {"acceptance", "full_tests", "red_green", "coverage_delta"}
_EVIDENCE = (
    "task.yaml", "state.json", "events.jsonl", "decision.json", "gates-pre.json",
    "gates-post.json", "gates-merge.json", "test-report.json", "cost.json",
    "steps.json", "patch.diff", "error.json",
)


def run_dir(repo: Path, task_id: str) -> Path:
    if not TASK_ID.match(task_id):
        raise ValueError(f"not a task id: {task_id!r}")
    return repo / "runs" / "dev" / "tasks" / task_id


def _text(path: Path) -> str:
    try:
        return path.read_text(errors="replace")
    except OSError:
        return ""


def _dict(path: Path) -> dict:
    try:
        value = json.loads(_text(path))
    except ValueError:
        return {}
    return value if isinstance(value, dict) else {}


def _dicts(value: object) -> list[dict]:
    return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []


def read_events(directory: Path) -> list[dict]:
    """Every parseable line of events.jsonl; a partial last line is skipped."""
    events = []
    for line in _text(directory / "events.jsonl").splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict):
            events.append(event)
    return events


def _when(value: object) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _seconds(start: datetime | None, end: datetime | None) -> float | None:
    if start is None or end is None:
        return None
    return max(0.0, round((end - start).total_seconds(), 1))


def _timeline(events: list[dict]) -> list[dict]:
    rows = []
    for event in events:
        kind = str(event.get("event", ""))
        if not kind.startswith(("task_", "round_", "agent_")):
            continue
        rows.append(
            {
                "ts": event.get("ts"),
                "event": kind,
                "role": event.get("role"),
                "round": event.get("round"),
                "duration_s": event.get("duration_s") if kind == "agent_call" else None,
            }
        )
    return rows


def _gates(directory: Path) -> list[dict]:
    has_report = (directory / "test-report.json").exists()
    rows = []
    for stage in STAGES:
        for gate in _dicts(_dict(directory / f"gates-{stage}.json").get("gates")):
            name = str(gate.get("name", "?"))
            rows.append(
                {
                    "stage": stage,
                    "name": name,
                    "ok": bool(gate.get("ok")),
                    "detail": str(gate.get("detail", "")),
                    "duration_s": gate.get("duration_s"),
                    "evidence": "test-report.json"
                    if has_report and name in _TEST_GATES
                    else f"gates-{stage}.json",
                }
            )
    return rows


def _reviews(directory: Path, decision: dict) -> list[dict]:
    paths = sorted((directory / "out").glob("review-*.json"))
    paths += [directory / "out" / f"{role}.json" for role in ("verifier", "science_guard")]
    found = [(path.name, _dict(path)) for path in paths]
    found = [(name, payload) for name, payload in found if payload]
    if not found:
        found = [("decision.json", item) for item in _dicts(decision.get("reviews"))]
    return [
        {
            "source": name,
            "role": payload.get("role"),
            "verdict": payload.get("verdict"),
            "findings": _dicts(payload.get("findings")),
        }
        for name, payload in found
    ]


def _patch(directory: Path, decision: dict) -> dict:
    files = decision.get("changed_files")
    if isinstance(files, list):
        return {"files": len(files), "lines": decision.get("diff_lines"), "source": "decision.json"}
    if not (directory / "patch.diff").exists():
        return {"files": None, "lines": None, "source": None}
    lines = _text(directory / "patch.diff").splitlines()
    return {
        "files": sum(line.startswith("diff --git ") for line in lines),
        "lines": sum(
            line.startswith(("+", "-")) and not line.startswith(("+++ ", "--- "))
            for line in lines
        ),
        "source": "patch.diff",
    }


def load_run(repo: Path, task_id: str) -> dict:
    """Everything `econ dev show` prints, as a dict with a fixed set of keys."""
    directory = run_dir(repo, task_id)
    if not directory.is_dir():
        raise FileNotFoundError(f"no run recorded for {task_id}")
    decision = _dict(directory / "decision.json")
    state = _dict(directory / "state.json")
    events = read_events(directory)
    starts = [e for e in events if e.get("event") == "task_started"]
    wall = None
    if starts and events:
        wall = _seconds(_when(starts[0].get("ts")), _when(events[-1].get("ts")))
    return {
        "task_id": task_id,
        "run_dir": str(directory),
        "status": decision.get("status") or "running",
        "risk": decision.get("risk", starts[-1].get("risk") if starts else None),
        "rounds": decision.get("rounds", state.get("round")),
        "reason": decision.get("reason"),
        "shadow": decision.get("shadow"),
        "merge_status": decision.get("merge_status"),
        "merged_commit": decision.get("merged_commit"),
        "wall_s": wall,
        "timeline": _timeline(events),
        "gates": _gates(directory),
        "reviews": _reviews(directory, decision),
        "patch": _patch(directory, decision),
        "cost": _dict(directory / "cost.json"),
        "steps": _dicts(_dict(directory / "steps.json").get("calls")),
        "evidence": [name for name in _EVIDENCE if (directory / name).exists()],
    }


def _show(value: Any) -> str:
    return "-" if value is None or value == "" else str(value)


def render_run(run: dict) -> str:
    lines = [
        f"{run['task_id']}: {run['status']}  risk {_show(run['risk'])}  "
        f"rounds {_show(run['rounds'])}  shadow {_show(run['shadow'])}",
        f"reason: {_show(run['reason'])}",
        f"merge: {_show(run['merge_status'])}  commit {_show(run['merged_commit'])}",
        f"wall time (s): {_show(run['wall_s'])}",
        "",
        "timeline:",
    ]
    for row in run["timeline"]:
        duration = f"  {row['duration_s']}s" if row["duration_s"] is not None else ""
        lines.append(
            f"  {_show(row['ts'])}  {row['event']}  {_show(row['role'])}  "
            f"round {_show(row['round'])}{duration}"
        )
    lines += ["", "gates:"]
    for gate in run["gates"]:
        lines.append(
            f"  [{gate['stage']}] {gate['name']}  {'PASS' if gate['ok'] else 'FAIL'}  "
            f"{_show(gate['duration_s'])}s  {gate['evidence']}  {gate['detail']}"
        )
    lines += ["", "reviews:"]
    for review in run["reviews"]:
        lines.append(
            f"  {_show(review['role'])}: {_show(review['verdict'])}  ({review['source']})"
        )
        for finding in review["findings"]:
            lines.append(
                f"    {_show(finding.get('severity'))} {_show(finding.get('file'))}:"
                f"{_show(finding.get('line'))} {_show(finding.get('issue'))}"
            )
    patch = run["patch"]
    lines += ["", f"patch: {_show(patch['files'])} files, {_show(patch['lines'])} lines"]
    lines.append(f"cost (usd): {_show(run['cost'].get('total_usd'))}")
    for role, entry in (run["cost"].get("roles") or {}).items():
        lines.append(f"  {role}: ${_show(entry.get('usd'))}  tokens {_show(entry.get('tokens'))}")
    lines.append("steps:")
    for call in run["steps"]:
        lines.append(
            f"  {_show(call.get('role'))} round {_show(call.get('round'))}: "
            f"{_show(call.get('steps'))}/{_show(call.get('limit'))}"
        )
    lines += ["", f"run directory: {run['run_dir']}"]
    lines.append(f"evidence: {', '.join(run['evidence']) or '-'}")
    return "\n".join(lines)


def _wall_limit(directory: Path) -> int:
    try:
        payload = yaml.safe_load(_text(directory / "task.yaml"))
        return int(payload["limits"]["wall_seconds"])
    except (yaml.YAMLError, KeyError, TypeError, ValueError):
        return Limits().wall_seconds


def flight_row(repo: Path, task_id: str, now: datetime) -> dict:
    """Where one run is at `now`: phase, elapsed time, and whether it looks stuck."""
    directory = run_dir(repo, task_id)
    events = read_events(directory)
    pending: dict[tuple, dict] = {}
    for event in events:
        key = (event.get("role"), event.get("round"))
        if event.get("event") == "task_started":
            pending.clear()
        elif event.get("event") == "agent_started":
            pending[key] = event
        elif event.get("event") in {"agent_call", "agent_finished"}:
            pending.pop(key, None)
    current = list(pending.values())[-1] if pending else None
    last = events[-1] if events else {}
    call = next((e for e in reversed(events) if e.get("event") == "agent_call"), {})
    state = _dict(directory / "state.json")
    silent = _seconds(_when(last.get("ts")), now)
    elapsed = _seconds(_when(current.get("ts")), now) if current else silent
    overrun = bool(current) and elapsed is not None and elapsed > _wall_limit(directory)
    return {
        "task_id": task_id,
        "phase": current.get("role") if current else state.get("status"),
        "role": current.get("role") if current else last.get("role"),
        "round": current.get("round") if current else state.get("round"),
        "elapsed_s": elapsed,
        "last_event": last.get("event"),
        "steps": call.get("steps"),
        "tokens": call.get("tokens"),
        "stale": overrun or (silent is not None and silent > SILENCE_SECONDS),
    }


def active_ids(repo: Path) -> list[str]:
    return sorted(
        path.stem for path in (repo / "tasks" / "active").glob("*.yaml") if TASK_ID.match(path.stem)
    )


def awaiting_merge_ids(repo: Path) -> list[str]:
    return sorted(
        path.parent.name
        for path in (repo / "runs" / "dev" / "tasks").glob("*/state.json")
        if TASK_ID.match(path.parent.name) and _dict(path).get("status") == "awaiting_merge"
    )


def in_flight(repo: Path, now: datetime) -> dict:
    """Active rows, and runs waiting for a merge (never flagged stale: they only wait)."""
    return {
        "active": [flight_row(repo, task_id, now) for task_id in active_ids(repo)],
        "awaiting_merge": [
            {**flight_row(repo, task_id, now), "stale": False}
            for task_id in awaiting_merge_ids(repo)
        ],
    }


def render_flight(rows: list[dict]) -> str:
    if not rows:
        return "no tasks in flight"
    return "\n".join(
        f"{row['task_id']}  {_show(row['phase'])}  round {_show(row['round'])}  "
        f"elapsed {_show(row['elapsed_s'])}s  last {_show(row['last_event'])}  "
        f"steps {_show(row['steps'])}  tokens {_show(row['tokens'])}"
        f"{'  STALE' if row['stale'] else ''}"
        for row in rows
    )
