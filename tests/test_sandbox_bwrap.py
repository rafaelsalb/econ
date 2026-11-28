from __future__ import annotations

import json
import shutil

import pytest

from econ import sandbox


@pytest.fixture
def workspace(tmp_path):
    ws = sandbox.Workspace.__new__(sandbox.Workspace)
    for name in ("inbox", "outbox"):
        object.__setattr__(ws, name, tmp_path / name)
        (tmp_path / name).mkdir()
    return ws


def _binds(cmd: list[str]) -> list[tuple[str, str, str]]:
    return [
        (flag, cmd[i + 1], cmd[i + 2])
        for i, flag in enumerate(cmd)
        if flag in {"--bind", "--ro-bind", "--ro-bind-try"}
    ]


def test_inbox_is_read_only_and_etc_is_not_bound_whole(workspace):
    cmd = sandbox.bwrap_command("bwrap", workspace, ["true"])
    binds = _binds(cmd)
    assert ("--ro-bind", str(workspace.inbox), "/workspace/in") in binds
    assert ("--bind", str(workspace.outbox), "/workspace/out") in binds
    assert [b for b in binds if b[0] == "--bind"] == [
        ("--bind", str(workspace.outbox), "/workspace/out")
    ]
    assert "/etc" not in [source for _, source, _ in binds]


def test_audit_mounts_come_from_the_command(workspace):
    cmd = sandbox.bwrap_command("bwrap", workspace, ["true"])
    mounts = sandbox.bwrap_mounts(cmd)
    assert f"{workspace.inbox}:/workspace/in:ro" in mounts
    assert f"{workspace.outbox}:/workspace/out:rw" in mounts
    assert len(mounts) == len(_binds(cmd))


@pytest.mark.skipif(not shutil.which("bwrap"), reason="bubblewrap not installed")
def test_python_runs_and_cannot_write_the_inbox(workspace):
    import subprocess

    (workspace.inbox / "a.txt").write_text("in")
    script = (
        "import json\n"
        "try:\n    open('in/a.txt','w'); ok=False\n"
        "except OSError:\n    ok=True\n"
        "json.dump(ok, open('out/r.json','w'))\n"
    )
    cmd = sandbox.bwrap_command(
        shutil.which("bwrap"), workspace, ["/usr/bin/python3", "-c", script]
    )
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr
    assert json.loads((workspace.outbox / "r.json").read_text()) is True
    assert (workspace.inbox / "a.txt").read_text() == "in"
