"""The only way an automated job pushes to the base branch.

Local fast-forward merges made by a scheduler tick are never seen by CI (a push
with the workflow token starts no workflow), so the full gate runs here, on the
exact commit, before the push. A failing gate pushes nothing.
"""

from __future__ import annotations

import shlex
import shutil
import subprocess
import tempfile
from pathlib import Path

from . import isolation
from .artifacts import tail
from .paths import matches_any
from .policy import DevPolicy
from .workspace import gate_env, git, rev_parse

# Runtime state a scheduled job may commit without a gate run.
STATE_PATTERNS = (
    "tasks/*/DEV-*",
    "reports/dev_dashboard.md",
    "reports/dev_dashboard.html",
    "reports/dev_maintenance.md",
)
GATE_COMMAND = "make gate PY=python"


class PublishError(RuntimeError):
    pass


def source_paths(paths: list[str]) -> list[str]:
    return [
        path
        for path in paths
        if path.startswith("tasks/templates/") or not matches_any(path, STATE_PATTERNS)
    ]


def _names(repo: Path, *args: str) -> list[str]:
    return [p for p in git([*args, "-z"], repo).stdout.split("\0") if p]


def commit_state(repo: Path) -> bool:
    """Commit state files only; anything else stays in the working tree."""
    changed = sorted(
        set(
            _names(repo, "diff", "--name-only", "--no-renames", "HEAD")
            + _names(repo, "ls-files", "--others", "--exclude-standard")
        )
    )
    state = [p for p in changed if p not in source_paths(changed)]
    if not state:
        return False
    git(["reset", "-q"], repo)
    git(["add", "-A", "--", *state], repo)
    git(["commit", "-q", "-m", "chore(dev): scheduler state and dashboard"], repo)
    return True


def run_gate(repo: Path, policy: DevPolicy, commit: str, command: str) -> None:
    scratch = repo / "runs" / "dev"
    scratch.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="econ-publish-", dir=scratch))
    tree = tmp / "tree"
    try:
        git(["worktree", "add", "--detach", str(tree), commit], repo)
        argv = isolation.wrap(
            shlex.split(command),
            repo=repo,
            cwd=tree,
            writable=[tree],
            mode=policy.gates.isolation,
            scratch=tmp / "sandbox",
        )
        proc = subprocess.run(
            argv,
            cwd=tree,
            env=gate_env(repo, tree),
            capture_output=True,
            text=True,
            timeout=policy.gates.timeout_s,
            check=False,
        )
        if proc.returncode != 0:
            raise PublishError(
                f"gate failed on {commit[:12]} (exit {proc.returncode}); nothing pushed\n"
                + tail(proc.stdout + proc.stderr)
            )
    except (isolation.IsolationUnavailable, subprocess.TimeoutExpired) as exc:
        raise PublishError(f"gate could not run: {exc}; nothing pushed") from exc
    finally:
        git(["worktree", "remove", "--force", str(tree)], repo, check=False)
        shutil.rmtree(tmp, ignore_errors=True)


def publish(
    repo: Path,
    policy: DevPolicy,
    *,
    gate_command: str = GATE_COMMAND,
    follow_tags: bool = False,
) -> dict:
    repo = repo.resolve()
    remote, branch = policy.github.remote, policy.branch
    state_commit = commit_state(repo)
    git(["fetch", "-q", remote, branch], repo)
    upstream = rev_parse(repo, f"{remote}/{branch}")
    head = rev_parse(repo, "HEAD")
    if head == upstream:
        return {"pushed": None, "gated": False, "state_commit": state_commit}
    if git(["merge-base", "--is-ancestor", upstream, head], repo, check=False).returncode:
        raise PublishError(f"{remote}/{branch} moved; nothing pushed")
    changed = _names(repo, "diff", "--name-only", "--no-renames", upstream, head)
    gated = bool(source_paths(changed))
    if gated:
        run_gate(repo, policy, head, gate_command)
    flags = ["--follow-tags"] if follow_tags else []
    git(["push", "-q", *flags, remote, f"{head}:refs/heads/{branch}"], repo)
    return {"pushed": head, "gated": gated, "state_commit": state_commit}
