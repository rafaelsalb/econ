from __future__ import annotations

import os
from pathlib import Path

import pytest

from econ.dev import isolation
from econ.dev.artifacts import RunArtifacts
from econ.dev.gates import GateRunner
from econ.dev.workspace import Worktree

from dev_support import default_policy, demo_task, make_repo

SECRET = "sentinel-secret-value"


def _runner(tmp_path: Path, **policy_changes):
    repo = make_repo(tmp_path / "repo")
    policy = default_policy()
    for key, value in policy_changes.items():
        setattr(policy.gates, key, value)
    worktree = Worktree.create(repo, "DEV-0001", base="main")
    artifacts = RunArtifacts(repo, "DEV-0001").ensure()
    return repo, worktree, GateRunner(repo, demo_task(), worktree, artifacts, policy)


def _script(worktree: Worktree, body: str) -> str:
    (worktree.path / "probe.py").write_text(body)
    return "python probe.py"


def test_gate_command_cannot_see_parent_secrets(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", SECRET)
    monkeypatch.setenv("GH_TOKEN", SECRET)
    _, worktree, runner = _runner(tmp_path)
    result = runner._command(_script(worktree, "import os\nprint(dict(os.environ))\n"))
    assert result.exit_code == 0, result.stderr
    assert SECRET not in result.stdout


def test_gate_command_cannot_modify_main_checkout(tmp_path):
    repo, worktree, runner = _runner(tmp_path)
    target = repo / "AGENTS.md"
    before = target.read_text()
    command = _script(
        worktree, f"open({str(target)!r}, 'w').write('tampered')\n"
    )
    result = runner._command(command)
    assert result.exit_code != 0
    assert target.read_text() == before


def test_gate_command_can_write_its_worktree_and_has_no_network(tmp_path):
    _, worktree, runner = _runner(tmp_path)
    body = (
        "import socket\n"
        "open('out.txt', 'w').write('ok')\n"
        "try:\n"
        "    socket.create_connection(('1.1.1.1', 443), timeout=2)\n"
        "except OSError:\n"
        "    print('offline')\n"
    )
    result = runner._command(_script(worktree, body))
    assert result.exit_code == 0, result.stderr
    assert "offline" in result.stdout
    assert (worktree.path / "out.txt").read_text() == "ok"


def test_gate_fails_closed_without_isolation(tmp_path, monkeypatch):
    monkeypatch.setattr(isolation, "available", lambda: False)
    monkeypatch.setattr(isolation, "inside_sandbox", lambda: False)
    monkeypatch.delenv("ECON_GATE_ISOLATION", raising=False)
    _, _, runner = _runner(tmp_path)
    gate = runner._gate_from_command("probe", "python -c pass")
    assert not gate.ok
    assert "isolation" in gate.detail


def test_operator_can_opt_out_explicitly(tmp_path, monkeypatch):
    monkeypatch.setattr(isolation, "available", lambda: False)
    monkeypatch.setattr(isolation, "inside_sandbox", lambda: False)
    monkeypatch.setenv("GH_TOKEN", SECRET)
    _, worktree, runner = _runner(tmp_path, isolation="none")
    result = runner._command(
        _script(worktree, "import os\nprint(os.environ.get('GH_TOKEN'))\n")
    )
    assert result.exit_code == 0, result.stderr
    # Opting out of the sandbox never re-admits credentials.
    assert result.stdout.strip() == "None"


def test_git_credentials_are_stripped_from_the_visible_config():
    text = (
        '[http "https://github.com/"]\n'
        "\textraheader = AUTHORIZATION: basic abc\n"
        '[remote "origin"]\n'
        "\turl = https://x-access-token:tok@github.com/o/r.git\n"
    )
    cleaned = isolation.scrub_git_config(text)
    assert "abc" not in cleaned
    assert "tok@" not in cleaned
    assert "https://github.com/o/r.git" in cleaned
