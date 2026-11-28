from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from econ.dev import publish

from dev_support import default_policy, git, make_repo

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"


def _repo_with_remote(tmp_path: Path) -> tuple[Path, Path]:
    repo = make_repo(tmp_path / "repo")
    remote = tmp_path / "remote.git"
    git(["init", "-q", "--bare", str(remote)], tmp_path)
    git(["remote", "add", "origin", str(remote)], repo)
    git(["push", "-q", "origin", "main"], repo)
    return repo, remote


def _head(remote: Path) -> str:
    return git(["rev-parse", "main"], remote).strip()


def _local_merge(repo: Path, relative: str, text: str) -> str:
    (repo / relative).parent.mkdir(parents=True, exist_ok=True)
    (repo / relative).write_text(text)
    git(["add", relative], repo)
    git(["commit", "-q", "-m", "merge"], repo)
    return git(["rev-parse", "HEAD"], repo).strip()


def test_source_commit_that_fails_the_gate_is_not_pushed(tmp_path):
    repo, remote = _repo_with_remote(tmp_path)
    before = _head(remote)
    _local_merge(repo, "src/econ/bad.py", "x = (\n")
    with pytest.raises(publish.PublishError, match="gate"):
        publish.publish(repo, default_policy(), gate_command="python -m compileall -q src")
    assert _head(remote) == before


def test_gate_runs_on_the_exact_commit_and_then_pushes(tmp_path):
    repo, remote = _repo_with_remote(tmp_path)
    sha = _local_merge(repo, "src/econ/ok.py", "x = 1\n")
    # An uncommitted fix must not be able to rescue the committed tree.
    (repo / "src/econ/ok.py").write_text("x = (\n")
    info = publish.publish(
        repo, default_policy(), gate_command="python -m compileall -q src"
    )
    assert info == {"pushed": sha, "gated": True, "state_commit": False}
    assert _head(remote) == sha


def test_state_commit_holds_only_state_paths(tmp_path):
    repo, remote = _repo_with_remote(tmp_path)
    (repo / "tasks" / "done").mkdir(parents=True)
    (repo / "tasks" / "done" / "DEV-0001.yaml").write_text("id: DEV-0001\n")
    (repo / "src" / "econ" / "stray.py").write_text("x = 1\n")
    info = publish.publish(repo, default_policy(), gate_command="false")
    assert info["state_commit"] and not info["gated"]
    files = git(["show", "--name-only", "--format=", "HEAD"], repo).split()
    assert files == ["tasks/done/DEV-0001.yaml"]
    assert _head(remote) == info["pushed"]


def test_task_template_counts_as_source(tmp_path):
    assert publish.source_paths(["tasks/templates/task.yaml", "tasks/done/DEV-0001.yaml"]) == [
        "tasks/templates/task.yaml"
    ]


def _steps(name: str) -> list[dict]:
    workflow = yaml.safe_load((WORKFLOWS / name).read_text())
    return [step for job in workflow["jobs"].values() for step in job["steps"]]


@pytest.mark.parametrize("path", sorted(WORKFLOWS.glob("*.yml")), ids=lambda p: p.name)
def test_no_workflow_pushes_directly(path):
    for step in _steps(path.name):
        assert "git push" not in step.get("run", "")


def test_daemon_budget_survives_between_runs():
    cached = {
        step["uses"].split("@")[0]: step
        for step in _steps("dev-daemon.yml")
        if "actions/cache/" in step.get("uses", "")
    }
    assert set(cached) == {"actions/cache/restore", "actions/cache/save"}
    for step in cached.values():
        assert step["with"]["path"] == "runs/dev/budget.json"
    assert cached["actions/cache/save"]["if"] == "always()"
    assert cached["actions/cache/restore"]["with"]["restore-keys"].startswith("dev-budget-")
