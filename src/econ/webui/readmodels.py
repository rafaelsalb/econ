"""Read-only data for the console overview.

Nothing here writes, creates a directory, or runs pipeline code, so a GET cannot
change the repository. Later console slices import these helpers.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import yaml

from econ.dev.locks import FileLock, PauseSwitch
from econ.dev.models import Task, validate_task
from econ.dev.policy import DevPolicy, load_policy

OUTCOME_LIMIT = 15


def _json_dict(path: Path) -> dict:
    """A JSON object from ``path``; ``{}`` when missing, unreadable, or not an object."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def read_budget(repo: Path, daily_usd: float) -> dict:
    """Today's spend. An earlier-dated budget file reads as zero and is never rewritten."""
    today = date.today().isoformat()
    data = _json_dict(repo / "runs" / "dev" / "budget.json")
    current = data.get("date") == today
    try:
        spent = float(data.get("spent_usd", 0)) if current else 0.0
    except (TypeError, ValueError):
        spent = 0.0
    return {
        "date": today,
        "spent": spent,
        "daily": daily_usd,
        "remaining": max(0.0, daily_usd - spent),
        "stale": bool(data) and not current,
    }


def read_lock(repo: Path) -> dict | None:
    """The daemon lock, judged as FileLock judges it. Stale locks are reported, never removed."""
    path = repo / "runs" / "dev" / ".daemon.lock"
    if not path.exists():
        return None
    lock = FileLock(path, stale_seconds=6 * 3600)
    info = lock.read()
    try:
        stale = not isinstance(info, dict) or lock.is_stale()
    except (TypeError, ValueError, OverflowError):  # non-numeric pid or ts
        stale = True
    return {
        "holder": info.get("pid") if isinstance(info, dict) else None,
        "stale": stale,
        "payload": path.read_text(encoding="utf-8", errors="replace").strip(),
    }


def read_index(repo: Path) -> list[dict]:
    """Outcome rows from index.jsonl; blank, truncated, and non-object lines are skipped."""
    path = repo / "runs" / "dev" / "index.jsonl"
    if not path.exists():
        return []
    rows: list[dict] = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def read_canaries(repo: Path) -> dict:
    """Pass and total counts from the latest canary run."""
    rows = _json_dict(repo / "runs" / "dev" / "canaries" / "latest.json").get("results")
    rows = [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []
    return {"total": len(rows), "passed": sum(1 for row in rows if row.get("ok"))}


def validate_task_files(repo: Path, policy: DevPolicy) -> tuple[list[Task], list[str]]:
    """Parse ``tasks/ready/*.yaml``: the valid tasks, plus one message per bad file."""
    tasks: list[Task] = []
    problems: list[str] = []
    for path in sorted((repo / "tasks" / "ready").glob("*.yaml")):
        try:
            task = Task.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
            found = validate_task(task, policy)
        except (OSError, yaml.YAMLError, ValueError) as exc:
            problems.append(f"{path.name}: {exc}")
        else:
            if found:
                problems.append(f"{path.name}: {'; '.join(found)}")
            elif task.status != "ready":  # TaskStore.load_path enforces the same rule
                problems.append(f"{path.name}: status {task.status!r} does not belong in tasks/ready/")
            else:
                tasks.append(task)
    return tasks, problems


def ready_queue(repo: Path, policy: DevPolicy) -> tuple[list[Task], list[str]]:
    """Valid ready tasks in scheduler order (-priority, risk, created, id), plus problems."""
    tasks, problems = validate_task_files(repo, policy)
    return sorted(tasks, key=lambda t: (-t.priority, t.risk, t.created, t.id)), problems


def overview(repo: Path | None) -> dict:
    """Everything the ``/`` cards show. A missing file is an empty card, not an error."""
    if repo is None:
        return {"repo": None}
    notes: list[str] = []
    try:
        policy = load_policy(repo)
    except (OSError, ValueError, yaml.YAMLError) as exc:
        policy = DevPolicy()
        notes.append(f"config/dev_policy.yaml: {exc}")
    queue, problems = ready_queue(repo, policy)
    pause = PauseSwitch(repo)
    paused = pause.paused()
    reason = pause.path.read_text(encoding="utf-8", errors="replace").strip() if paused else ""
    return {
        "repo": str(repo),
        "pause": {"paused": paused, "reason": reason},
        "lock": read_lock(repo),
        "budget": read_budget(repo, policy.budget.daily_usd),
        "queue": queue,
        "problems": notes + problems,
        "canaries": read_canaries(repo),
        "outcomes": read_index(repo)[::-1][:OUTCOME_LIMIT],
    }
