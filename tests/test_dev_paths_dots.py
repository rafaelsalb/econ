from __future__ import annotations

from econ.dev.paths import matches_any
from econ.dev.workspace import dirty_paths

from dev_support import git, make_repo


def test_leading_dots_are_part_of_the_path():
    assert not matches_any(".claude/settings.json", ["claude/**"])
    assert not matches_any("github/workflows/ci.yml", [".github/workflows/**"])
    assert matches_any(".claude/settings.json", [".claude/**"])
    assert matches_any(".github/workflows/ci.yml", [".github/workflows/**"])
    assert matches_any(".mcp.json", [".mcp.json"])


def test_literal_dot_slash_segments_are_ignored():
    assert matches_any("./src/x.py", ["src/**"])
    assert matches_any("././src/x.py", ["./src/**"])


def test_a_staged_rename_reports_both_ends(tmp_path):
    repo = make_repo(tmp_path / "repo")
    git(["mv", "AGENTS.md", "tests/moved.md"], repo)
    assert sorted(dirty_paths(repo)) == ["AGENTS.md", "tests/moved.md"]
