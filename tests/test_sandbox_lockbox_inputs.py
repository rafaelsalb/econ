from __future__ import annotations

import re

import pytest

from econ import config, sandbox
from econ.sandbox import project_workspace

REPO_FILES = [
    "registry/runs.jsonl",
    "eval/scoreboard.csv",
    "reports/final_report.md",
    "docs/STATUS.md",
    "docs/METHOD.md",
    "docs/PLAN.md",
    "specs/model.yaml",
    "runs/loop/defects.json",
    "src/econ/loop.py",
    "src/econ/evaluate.py",
]
LOCKBOX_FILES = REPO_FILES[:5]


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """A throwaway repository, so the real lockbox is never read or opened."""
    root = tmp_path / "repo"
    for rel in REPO_FILES:
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(rel)
    monkeypatch.setattr(config, "ROOT", root)
    monkeypatch.setattr(sandbox, "SANDBOX_ROOT", tmp_path / "sandbox")
    return root


@pytest.mark.parametrize("source", LOCKBOX_FILES)
def test_refuses_lockbox_file_and_names_it(repo, source):
    with pytest.raises(ValueError, match=re.escape(f"'{source}'")):
        project_workspace("t", "critic", inputs={"x": source})
    assert not (sandbox.SANDBOX_ROOT / "t").exists()


@pytest.mark.parametrize(
    ("source", "named"),
    [
        ("registry", "registry"),
        ("eval", "eval"),
        ("reports", "reports"),
        ("docs", r"docs/(STATUS|METHOD)\.md"),
        (".", r"(registry|eval|reports)(/[^']*)?|docs/(STATUS|METHOD)\.md"),
    ],
)
def test_refuses_directory_containing_lockbox(repo, source, named):
    with pytest.raises(ValueError, match=f"'(?:{named})'"):
        project_workspace("t", "critic", inputs={"dir": source})
    assert not (sandbox.SANDBOX_ROOT / "t").exists()


def test_one_lockbox_input_refuses_the_whole_request(repo):
    with pytest.raises(ValueError, match=re.escape("'eval/scoreboard.csv'")):
        project_workspace(
            "t",
            "critic",
            inputs={"spec.yaml": "specs/model.yaml", "x": "eval/scoreboard.csv"},
        )
    assert not (sandbox.SANDBOX_ROOT / "t").exists()


def test_refuses_top_level_symlink_resolving_into_lockbox(repo):
    (repo / "docs" / "notes.md").symlink_to(repo / "registry" / "runs.jsonl")
    with pytest.raises(ValueError, match=re.escape("'registry/runs.jsonl'")):
        project_workspace("t", "critic", inputs={"x": "docs/notes.md"})


def test_refuses_nested_symlink_to_lockbox_file(repo):
    (repo / "src" / "econ" / "status.md").symlink_to(repo / "docs" / "STATUS.md")
    with pytest.raises(ValueError, match=re.escape("'docs/STATUS.md'")):
        project_workspace("t", "critic", inputs={"econ": "src/econ"})
    assert not (sandbox.SANDBOX_ROOT / "t").exists()


def test_refuses_nested_symlinked_directory_into_lockbox(repo):
    (repo / "src" / "results").symlink_to(repo / "eval")
    with pytest.raises(ValueError, match=re.escape("'eval'")):
        project_workspace("t", "critic", inputs={"src": "src"})
    assert not (sandbox.SANDBOX_ROOT / "t").exists()


def test_advisory_loop_inputs_still_work(repo):
    ws = project_workspace(
        "t",
        "critic",
        inputs={
            "spec.yaml": "specs/model.yaml",
            "defects.json": "runs/loop/defects.json",
            "src/loop.py": "src/econ/loop.py",
            "src/evaluate.py": "src/econ/evaluate.py",
            "plan.md": "docs/PLAN.md",
            "loop": "runs/loop",
        },
        packet="packet",
    )
    assert (ws.inbox / "spec.yaml").read_text() == "specs/model.yaml"
    assert (ws.inbox / "defects.json").exists()
    assert (ws.inbox / "src" / "loop.py").exists()
    assert (ws.inbox / "src" / "evaluate.py").exists()
    assert (ws.inbox / "plan.md").exists()
    assert (ws.inbox / "loop" / "defects.json").exists()
    assert (ws.inbox / "packet.md").read_text() == "packet"
