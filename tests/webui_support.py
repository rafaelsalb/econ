"""Temp-repo fixture for console read-model tests.

Repositories are built under pytest's ``tmp_path``. Nothing here reads the
checkout's ``tasks/`` or ``runs/dev/``. Later console slices extend this module.
"""

from __future__ import annotations

import json
from pathlib import Path

import yaml

STATUS_DIRS = ("proposed", "ready", "active", "done", "escalated", "failed")


def make_repo(root: Path, policy: dict | None = None) -> Path:
    """``tasks/<status>/`` plus an optional ``config/dev_policy.yaml``. ``runs/`` stays absent."""
    for name in STATUS_DIRS:
        (root / "tasks" / name).mkdir(parents=True, exist_ok=True)
    if policy is not None:
        (root / "config").mkdir(exist_ok=True)
        (root / "config" / "dev_policy.yaml").write_text(yaml.safe_dump(policy))
    return root


def write_task(root: Path, task_id: str, *, status: str = "ready", raw: str | None = None, **fields) -> Path:
    """Write ``tasks/<status>/<id>.yaml``: a valid risk-1 task with ``fields`` overridden, or ``raw``."""
    payload = {
        "id": task_id, "title": f"Task {task_id}", "status": status, "risk": 1, "priority": 50,
        "created": "2026-11-01", "goal": "Goal.", "acceptance": ["python -m pytest -q"],
        "scope": {"allow": [f"docs/{task_id}.md"]}, **fields,
    }
    path = root / "tasks" / status / f"{task_id}.yaml"
    path.write_text(raw if raw is not None else yaml.safe_dump(payload))
    return path


def write_file(root: Path, rel: str, data) -> Path:
    """Write ``root/rel``; dicts and lists become JSON, strings are written verbatim."""
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data if isinstance(data, str) else json.dumps(data))
    return path


def snapshot(root: Path) -> dict[str, bytes | None]:
    """Every path under ``root`` with its bytes (``None`` for directories)."""
    return {
        str(p.relative_to(root)): p.read_bytes() if p.is_file() else None
        for p in sorted(root.rglob("*"))
    }
