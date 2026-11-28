"""Sandbox for the commands merge gates run.

Gates execute code an agent wrote. Under bubblewrap that code sees no network,
no home directory and no runtime sockets, and can write only to the paths the
gate hands it. The controller's own git operations run outside the sandbox.
"""

from __future__ import annotations

import functools
import os
import re
import shutil
import site
import subprocess
import sys
from pathlib import Path

# Present inside the sandbox only. A mount, so an environment variable cannot
# forge it.
MARKER = Path("/run/econ-gate-isolated")


class IsolationUnavailable(RuntimeError):
    pass


def inside_sandbox() -> bool:
    return MARKER.exists()


@functools.lru_cache(maxsize=1)
def available() -> bool:
    if not shutil.which("bwrap"):
        return False
    probe = ["bwrap", "--unshare-all", "--ro-bind", "/", "/", "true"]
    try:
        return subprocess.run(probe, capture_output=True, timeout=30).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def scrub_git_config(text: str) -> str:
    """Remove stored credentials from a git config the sandbox can read."""
    lines = [
        line
        for line in text.splitlines()
        if not re.match(r"\s*(extraheader|helper)\s*=", line, re.IGNORECASE)
    ]
    return re.sub(r"(https?://)[^/@\s]+@", r"\1", "\n".join(lines) + "\n")


def _readable_under_home(repo: Path, home: Path) -> list[Path]:
    """Paths the test suite needs back after the home directory is hidden."""
    candidates = [
        Path(sys.prefix),
        Path(sys.base_prefix),
        (repo / ".venv" / "bin" / "python").resolve().parent.parent,
        Path(site.getusersitepackages()),
        # test_agents resolves model variants from this cache.
        home / ".cache" / "opencode" / "models.json",
    ]
    return [p for p in candidates if p.exists() and p.is_relative_to(home) and p != home]


def wrap(
    argv: list[str],
    *,
    repo: Path,
    cwd: Path,
    writable: list[Path],
    mode: str,
    scratch: Path,
) -> list[str]:
    """Return `argv` wrapped in the sandbox, or raise when it cannot be.

    `mode="none"` (policy) or ECON_GATE_ISOLATION=none (operator) opts out.
    `scratch` is a controller-owned directory for the scrubbed git config.
    """
    if mode == "none" or os.environ.get("ECON_GATE_ISOLATION") == "none":
        return argv
    if not available():
        if inside_sandbox():
            return argv  # already confined by the outer gate
        raise IsolationUnavailable(
            "gate isolation unavailable: install bubblewrap with unprivileged user "
            "namespaces, or opt out with gates.isolation: none"
        )
    repo, cwd = repo.resolve(), cwd.resolve()
    home = Path(os.environ.get("HOME") or Path.home()).resolve()
    args = [
        "bwrap",
        "--die-with-parent",
        "--new-session",
        "--unshare-all",
        "--ro-bind", "/", "/",
        "--proc", "/proc",
        "--dev", "/dev",
        "--tmpfs", "/tmp",
        "--tmpfs", "/run",
        "--ro-bind", "/dev/null", str(MARKER),
    ]
    if str(home) != "/":
        args += ["--tmpfs", str(home)]
        for path in _readable_under_home(repo, home):
            args += ["--ro-bind", str(path), str(path)]
    args += ["--ro-bind", str(repo), str(repo)]
    for secret in (repo / ".env", repo / ".claude" / "settings.local.json"):
        if secret.is_file():
            args += ["--ro-bind", "/dev/null", str(secret)]
    config = repo / ".git" / "config"
    if config.is_file():
        scratch.mkdir(parents=True, exist_ok=True)
        cleaned = scratch / "git-config"
        cleaned.write_text(scrub_git_config(config.read_text()))
        args += ["--ro-bind", str(cleaned), str(config)]
    for path in writable:
        args += ["--bind", str(path.resolve()), str(path.resolve())]
    args += ["--chdir", str(cwd), "--setenv", "TMPDIR", "/tmp", "--"]
    return args + argv
