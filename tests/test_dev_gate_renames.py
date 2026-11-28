from __future__ import annotations

import shutil
from pathlib import Path


from econ.dev.artifacts import RunArtifacts
from econ.dev.gates import GateRunner
from econ.dev.review import changed_files_from_diff
from econ.dev.workspace import Worktree

from dev_support import default_policy, demo_task, git, make_repo


def _worktree_after(tmp_path: Path, base: dict[str, str], change) -> GateRunner:
    """Commit `base` on main, apply `change` in a task worktree, return its gates."""
    repo = make_repo(tmp_path / "repo")
    for relative, content in base.items():
        target = repo / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)
    if base:
        git(["add", "-A"], repo)
        git(["commit", "-q", "-m", "seed"], repo)
    worktree = Worktree.create(repo, "DEV-0001")
    change(worktree.path)
    assert worktree.commit_all("change")
    task = demo_task(allow=["docs/**", "tests/test_*.py"])
    return GateRunner(
        repo, task, worktree, RunArtifacts(repo, task.id).ensure(), default_policy()
    )


def _move(source: str, target: str):
    def change(root: Path) -> None:
        (root / target).parent.mkdir(parents=True, exist_ok=True)
        shutil.move(root / source, root / target)

    return change


LINES = "".join(f"line {i}\n" for i in range(50))


def test_moving_a_protected_file_is_still_a_protected_change(tmp_path):
    gates = _worktree_after(
        tmp_path, {"specs/card.yaml": LINES}, _move("specs/card.yaml", "docs/card.yaml")
    )

    assert gates.changed_files() == ["docs/card.yaml", "specs/card.yaml"]
    assert not gates.gate_protected().ok
    assert not gates.gate_scope().ok
    # The review packet falls back to the recorded patch without a worktree.
    patch = gates.worktree.diff(gates.base)
    assert changed_files_from_diff(patch) == ["docs/card.yaml", "specs/card.yaml"]


def test_renaming_registry_history_breaks_append_only(tmp_path):
    gates = _worktree_after(
        tmp_path,
        {"registry/runs.jsonl": LINES},
        _move("registry/runs.jsonl", "registry/old.jsonl"),
    )

    gate = gates.gate_registry_append_only()

    assert not gate.ok
    assert gate.blocking


def test_non_ascii_name_under_a_protected_path_is_seen(tmp_path):
    def change(root: Path) -> None:
        (root / "specs").mkdir()
        (root / "specs" / "inflação.yaml").write_text("a: 1\n")

    gates = _worktree_after(tmp_path, {}, change)

    assert gates.changed_files() == ["specs/inflação.yaml"]
    assert not gates.gate_protected().ok
    patch = gates.worktree.diff(gates.base)
    assert changed_files_from_diff(patch) == ["specs/inflação.yaml"]


def test_moved_passing_test_does_not_count_as_red(tmp_path):
    # Running both the old and the new path would fail with an import mismatch.
    gates = _worktree_after(
        tmp_path,
        {"tests/a/test_x.py": "def test_ok():\n    assert True\n"},
        _move("tests/a/test_x.py", "tests/b/test_x.py"),
    )

    assert not gates.gate_red_green().ok
