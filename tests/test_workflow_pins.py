from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

WORKFLOWS = sorted((Path(__file__).resolve().parents[1] / ".github" / "workflows").glob("*.yml"))


def _steps(path: Path) -> list[dict]:
    workflow = yaml.safe_load(path.read_text())
    return [s for job in workflow["jobs"].values() for s in job.get("steps", [])]


@pytest.mark.parametrize("path", WORKFLOWS, ids=lambda p: p.name)
def test_actions_are_pinned_to_a_commit(path):
    for step in _steps(path):
        uses = step.get("uses")
        if uses and not uses.startswith("./"):
            assert re.search(r"@[0-9a-f]{40}$", uses), uses


@pytest.mark.parametrize("path", WORKFLOWS, ids=lambda p: p.name)
def test_installed_clis_are_pinned_to_a_version(path):
    for step in _steps(path):
        for line in step.get("run", "").splitlines():
            words = line.split()
            if words[:1] != ["npm"] or not {"install", "i"} & set(words):
                continue
            packages = [w for w in words[2:] if not w.startswith("-")]
            assert packages, line
            for package in packages:
                assert re.search(r".@\d+\.\d+\.\d+$", package), package
