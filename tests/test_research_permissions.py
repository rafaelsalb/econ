from __future__ import annotations

import importlib

import yaml

from econ.agents import RENDER_DIR


def _shell_grants() -> dict[str, list[str]]:
    """Shell allow-rules per research agent, read from the rendered files OpenCode loads."""
    grants = {}
    for path in sorted(RENDER_DIR.glob("econ-*.md")):
        front = yaml.safe_load(path.read_text().split("---\n", 2)[1])
        grants[path.name] = [
            p["resource"]
            for p in front["permissions"]
            if p["action"] == "shell" and p["effect"] == "allow"
        ]
    return grants


def test_critic_adequacy_has_no_shell_grant():
    assert _shell_grants()["econ-critic_adequacy.md"] == []


def test_econ_shell_grants_import():
    unimportable = []
    for agent, grants in _shell_grants().items():
        for grant in grants:
            if not grant.startswith("python -m econ."):
                continue
            # "python -m econ.models.*" grants the package, so drop the glob.
            module = grant.removeprefix("python -m ").split()[0].rstrip("*.")
            try:
                importlib.import_module(module)
            except ImportError as exc:
                unimportable.append(f"{agent}: {grant!r} -> {exc}")
    assert unimportable == []
