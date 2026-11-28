from __future__ import annotations

from pathlib import Path

from econ.dev.artifacts import RunArtifacts
from econ.dev.gates import GateRunner
from econ.dev.workspace import Worktree

from dev_support import default_policy, demo_task, git, make_repo


def _gates(tmp_path: Path, files: dict[str, str], *, base=None, risk=1, **gates):
    repo = make_repo(tmp_path / "repo")
    for relative, content in (base or {}).items():
        (repo / relative).parent.mkdir(parents=True, exist_ok=True)
        (repo / relative).write_text(content)
    if base:
        git(["add", "-A"], repo)
        git(["commit", "-q", "-m", "seed"], repo)
    worktree = Worktree.create(repo, "DEV-0001")
    for relative, content in files.items():
        target = worktree.path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)
    assert worktree.commit_all("change")
    policy = default_policy()
    for key, value in gates.items():
        setattr(policy.gates, key, value)
    task = demo_task(risk=risk, allow=sorted(files))
    return GateRunner(repo, task, worktree, RunArtifacts(repo, task.id).ensure(), policy)


FEATURE = "def add(a, b):\n    return a + b\n"


def test_syntax_error_in_a_new_test_is_not_red(tmp_path):
    gates = _gates(tmp_path, {"tests/test_a.py": "def test_a(:\n"})
    assert not gates.gate_red_green().ok


def test_import_only_test_of_a_new_symbol_is_not_red(tmp_path):
    gates = _gates(
        tmp_path,
        {
            "src/econ/feature.py": FEATURE,
            "tests/test_a.py": "from econ.feature import add\n\ndef test_a():\n    assert True\n",
        },
    )
    assert not gates.gate_red_green().ok


def test_import_inside_the_test_body_is_not_red_either(tmp_path):
    gates = _gates(
        tmp_path,
        {
            "src/econ/feature.py": FEATURE,
            "tests/test_a.py": "def test_a():\n    from econ.feature import add\n",
        },
    )
    assert not gates.gate_red_green().ok


def test_calling_a_new_function_is_red(tmp_path):
    gates = _gates(
        tmp_path,
        {
            "src/econ/feature.py": FEATURE,
            "tests/test_a.py": "from econ.feature import add\n\ndef test_a():\n    assert add(1, 2) == 3\n",
        },
    )
    gate = gates.gate_red_green()
    assert gate.ok, gate.evidence


def test_new_names_in_an_existing_module(tmp_path):
    base = {"src/econ/feature.py": FEATURE}
    patched = FEATURE + "\nLIMIT = 3\n\nclass Box:\n    def get(self):\n        return LIMIT\n"
    vacuous = "from econ.feature import LIMIT, Box\n\ndef test_a():\n    Box()\n"
    real = "from econ.feature import Box\n\ndef test_a():\n    assert Box().get() == 3\n"
    assert not _gates(
        tmp_path / "v", {"src/econ/feature.py": patched, "tests/test_a.py": vacuous}, base=base
    ).gate_red_green().ok
    assert _gates(
        tmp_path / "r", {"src/econ/feature.py": patched, "tests/test_a.py": real}, base=base
    ).gate_red_green().ok


def test_missing_coverage_report_needs_a_human(tmp_path):
    gates = _gates(
        tmp_path,
        {"src/econ/feature.py": FEATURE},
        risk=2,
        coverage_test_command="python -c pass",
    )
    gate = gates.gate_coverage_delta()
    assert not gate.ok
    assert gate.human_required
    assert not gate.blocking
