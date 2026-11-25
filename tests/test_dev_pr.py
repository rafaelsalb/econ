from __future__ import annotations

import json
from pathlib import Path

import pytest

from econ.dev.pr import (
    codeowners_for,
    pr_labels,
    pr_title,
    publish_pr,
    reviewer_comment,
)
from econ.dev.pr_sync import checks_green, sync_pr, task_id_from_branch
from econ.dev.review import render_pr_body
from econ.dev.tasks import TaskStore
from econ.dev.workspace import Worktree

from dev_support import add_task, default_policy, demo_task, git, make_repo

PACKET = {
    "task_id": "DEV-0007",
    "risk": 3,
    "goal": "Add the merge captain.",
    "channel": "pr",
    "commit": "c" * 40,
    "diff_sha256": "d" * 64,
    "evidence_hash": "e" * 64,
    "diff": {
        "files": 2,
        "added": 12,
        "deleted": 2,
        "lines": 14,
        "changed_files": ["src/econ/dev/pipeline.py", "tests/test_dev_merge.py"],
    },
    "gates": {
        "pre": {
            "ok": True,
            "gates": [
                {"name": "acceptance", "ok": True, "detail": "pass"},
                {"name": "size", "ok": True, "detail": "12 lines"},
            ],
        },
        "post": {
            "ok": True,
            "gates": [
                {"name": "lockbox", "ok": True, "detail": "lockbox unchanged"},
                {
                    "name": "registry_append_only",
                    "ok": True,
                    "detail": "registry changes are append-only",
                },
            ],
        },
    },
    "reviews": [
        {"role": "reviewer", "verdict": "approve", "findings": []},
        {"role": "reviewer_alt", "verdict": "approve", "findings": []},
    ],
    "verifier": {"verdict": "pass", "checks": []},
    "science_guard": {"verdict": "clear", "checks": []},
    "attention_points": [
        {
            "severity": "blocker",
            "file": "src/econ/dev/pipeline.py",
            "line": 817,
            "reason": "controller/merge-authority path",
            "source": "gate",
        },
        {
            "severity": "major",
            "file": "tests/test_dev_merge.py",
            "line": 12,
            "reason": "large test-only diff",
            "source": "diff_heuristic",
        },
    ],
    "waivers": [
        {
            "gate": "size",
            "current": 364,
            "limit": 320,
            "policy_cap": 400,
            "reason": "size overage: 364 changed lines > 320",
        }
    ],
    "proposed_decision": "merge_with_waiver",
    "rollback": "revert " + "c" * 40,
    "verification_commands": ["python -m pytest tests/test_dev_merge.py -q"],
}


class FakePRClient:
    def __init__(self, rows: dict[int, dict] | None = None):
        self.rows = rows or {}
        self.calls: list[tuple] = []

    def view(self, number: int) -> dict:
        return self.rows[number]

    def find_by_head(self, head: str):
        for row in self.rows.values():
            if row.get("headRefName") == head:
                return row
        return None

    def create(self, *, title, body, base, head, labels):
        self.calls.append(("create", title, base, head, tuple(labels)))
        return {"number": 99, "url": "https://github.com/example/econ/pull/99"}

    def edit(self, number, *, title, body, base=None):
        self.calls.append(("edit", number, title, base))
        return {"url": f"https://github.com/example/econ/pull/{number}"}

    def add_labels(self, number, labels):
        self.calls.append(("labels", number, tuple(labels)))

    def request_reviewers(self, number, reviewers):
        self.calls.append(("reviewers", number, tuple(reviewers)))

    def mark_ready(self, number):
        self.calls.append(("ready", number))

    def comment(self, number, body):
        self.calls.append(("comment", number))

    def list_prs(self, state="all", limit=100):
        return list(self.rows.values())


def test_pr_body_puts_attention_points_first_and_cites_evidence():
    body = render_pr_body(PACKET)
    attention = body.index("## ⚠️ Review these first")
    evidence = body.index("## Evidence")
    assert attention < evidence
    assert "src/econ/dev/pipeline.py:817" in body
    assert "controller/merge-authority path" in body
    assert "risk 3" in body
    assert "waiver requested: size" in body
    assert "| lockbox | pass" in body
    assert "| registry_append_only | pass" in body
    assert "```bash" in body
    assert "revert " + "c" * 40 in body


def test_reviewer_findings_are_posted_as_agent_generated_evidence():
    comment = reviewer_comment(PACKET)
    assert "econ-dev:agent-generated" in comment
    assert "Blind reviewer findings" in comment
    assert "reviewer_alt" in comment
    assert "advisory" in comment


def test_labels_and_title_are_deterministic():
    labels = pr_labels(PACKET, default_policy())
    assert "dev:risk-3" in labels
    assert "needs-human-signoff" in labels
    assert "waiver:size" in labels
    assert "science-review" in labels
    assert pr_title(demo_task("DEV-0007")) == "dev(DEV-0007): Demo task DEV-0007"


def test_codeowners_matches_last_rule_and_falls_back_to_root(tmp_path):
    repo = make_repo(tmp_path / "repo")
    path = repo / ".github" / "CODEOWNERS"
    path.parent.mkdir(parents=True)
    path.write_text(
        "* @root\n"
        "/src/econ/dev/ @referee\n"
        "/tests/ @testers\n"
    )
    assert codeowners_for(["src/econ/dev/pipeline.py"], path) == ["referee"]
    assert codeowners_for(["src/econ/web.py"], path) == ["root"]
    assert codeowners_for(["tests/test_x.py"], path) == ["testers"]


def test_dry_run_writes_the_exact_pr_without_network(tmp_path):
    repo = make_repo(tmp_path / "repo")
    worktree = Worktree.create(repo, "DEV-0007", base="main")
    task = demo_task("DEV-0007", risk=2)
    result = publish_pr(
        repo,
        task,
        {**PACKET, "task_id": "DEV-0007", "risk": 2},
        default_policy(),
        worktree=worktree,
        dry_run=True,
    )
    assert result["dry_run"] is True
    assert result["baseRefName"] == "main"
    assert result["headRefName"] == worktree.branch
    assert (repo / "runs" / "dev" / "tasks" / "DEV-0007" / "pr-preview.md").exists()
    preview = json.loads(
        (repo / "runs" / "dev" / "tasks" / "DEV-0007" / "pr-preview.json").read_text()
    )
    assert preview["body"].startswith("## What changed")
    worktree.remove(delete_branch=True)


def test_dry_run_uses_the_dependency_branch_for_a_stacked_pr(tmp_path):
    repo = make_repo(tmp_path / "repo")
    dependency = demo_task("DEV-0001")
    add_task(repo, dependency)
    dependency_dir = repo / "runs" / "dev" / "tasks" / "DEV-0001"
    dependency_dir.mkdir(parents=True)
    (dependency_dir / "pr.json").write_text(
        json.dumps(
            {
                "number": 41,
                "headRefName": "dev/DEV-0001-abcdef",
                "url": "https://github.com/example/econ/pull/41",
            }
        )
    )
    worktree = Worktree.create(repo, "DEV-0002", base="main")
    task = demo_task("DEV-0002", risk=2).model_copy(
        update={"depends_on": ["DEV-0001"]}
    )
    result = publish_pr(
        repo,
        task,
        {**PACKET, "task_id": "DEV-0002"},
        default_policy(),
        worktree=worktree,
        dry_run=True,
    )
    assert result["baseRefName"] == "dev/DEV-0001-abcdef"
    assert result["body"].startswith("Depends on: #41")
    worktree.remove(delete_branch=True)


def test_publish_moves_the_task_to_awaiting_review(tmp_path):
    repo = make_repo(tmp_path / "repo")
    task = demo_task("DEV-0007", risk=2)
    add_task(repo, task)
    worktree = Worktree.create(repo, "DEV-0007", base="main")
    client = FakePRClient()
    result = publish_pr(
        repo,
        task,
        {**PACKET, "task_id": "DEV-0007", "risk": 2},
        default_policy(),
        client=client,
        worktree=worktree,
        push=False,
    )
    assert result["number"] == 99
    assert TaskStore(repo).load("DEV-0007").status == "awaiting_review"
    run_dir = repo / "runs" / "dev" / "tasks" / "DEV-0007"
    decision = json.loads((run_dir / "decision.json").read_text())
    assert decision["status"] == "awaiting_review"
    assert decision["pr_number"] == 99
    assert decision["merge_channel"] == "pr"
    assert (run_dir / "pr.json").exists()
    assert any(call[0] == "create" for call in client.calls)
    assert any(call[0] == "labels" for call in client.calls)
    assert any(call[0] == "comment" for call in client.calls)
    assert any(call[0] == "ready" for call in client.calls)
    worktree.remove(delete_branch=True)


def _sync_repo(tmp_path: Path):
    repo = make_repo(tmp_path / "repo")
    task = demo_task("DEV-0007", risk=2).model_copy(update={"status": "awaiting_review"})
    add_task(repo, task)
    run_dir = repo / "runs" / "dev" / "tasks" / "DEV-0007"
    (run_dir / "out").mkdir(parents=True)
    (run_dir / "patch.diff").write_text(
        "diff --git a/src/econ/feature.py b/src/econ/feature.py\n"
        "--- a/src/econ/feature.py\n"
        "+++ b/src/econ/feature.py\n"
        "@@ -1 +1,2 @@\n"
        "+VALUE = 2\n"
    )
    (run_dir / "decision.json").write_text(
        json.dumps({"task_id": "DEV-0007", "status": "awaiting_review"})
    )
    worktree = Worktree.create(repo, "DEV-0007", base="main")
    (worktree.path / "src" / "econ" / "feature.py").write_text("VALUE = 2\n")
    git(["add", "-A"], worktree.path)
    git(["commit", "-q", "-m", "feature"], worktree.path)
    (run_dir / "state.json").write_text(
        json.dumps(
            {
                "status": "awaiting_review",
                "worktree": str(worktree.path),
                "branch": worktree.branch,
                "base": worktree.base,
                "started_at": "2026-11-25T10:00:00+00:00",
            }
        )
    )
    return repo, worktree


def _row(branch: str, **overrides) -> dict:
    row = {
        "number": 42,
        "url": "https://github.com/example/econ/pull/42",
        "state": "MERGED",
        "isDraft": False,
        "mergedAt": "2026-11-25T12:00:00Z",
        "mergeCommit": {"oid": "a" * 40},
        "headRefName": branch,
        "baseRefName": "main",
        "baseRefOid": "b" * 40,
        "reviews": [
            {
                "state": "APPROVED",
                "author": {"login": "alice"},
                "submittedAt": "2026-11-25T11:00:00Z",
            }
        ],
        "statusCheckRollup": [{"conclusion": "SUCCESS"}],
    }
    row.update(overrides)
    return row


def test_sync_merged_pr_updates_the_ledger_and_cleans_up(tmp_path):
    repo, worktree = _sync_repo(tmp_path)
    policy = default_policy()
    client = FakePRClient({42: _row(worktree.branch)})
    result = sync_pr(repo, policy, number=42, client=client)
    assert result["processed"]
    assert result["cursor"]["pr_number"] == 42
    task = TaskStore(repo).load("DEV-0007")
    assert task.status == "done"
    run_dir = repo / "runs" / "dev" / "tasks" / "DEV-0007"
    attestation = json.loads((run_dir / "merge-attestation.json").read_text())
    assert attestation["channel"] == "pr"
    assert attestation["pr_number"] == 42
    assert attestation["merged_commit"] == "a" * 40
    assert attestation["merged_by"] == "human"
    approvals = [
        json.loads(line)
        for line in (repo / "runs" / "dev" / "approvals.jsonl").read_text().splitlines()
    ]
    assert approvals[-1]["approver"] == "github:alice"
    assert attestation["approval_id"] == approvals[-1]["approval_id"]
    assert not worktree.path.exists()
    index = [
        json.loads(line)
        for line in (repo / "runs" / "dev" / "index.jsonl").read_text().splitlines()
    ]
    assert index[-1]["pr_number"] == 42
    assert index[-1]["channel"] == "pr"
    assert (run_dir / "pr.json").exists()
    cursor = json.loads((repo / "runs" / "dev" / "pr-sync.json").read_text())
    assert cursor["processed"][-1]["pr"] == 42
    assert (repo / "runs" / "dev" / "sync.log").exists()


def test_sync_is_idempotent_by_pr_and_merge_commit(tmp_path):
    repo, worktree = _sync_repo(tmp_path)
    policy = default_policy()
    client = FakePRClient({42: _row(worktree.branch)})
    sync_pr(repo, policy, number=42, client=client)
    first_cursor = (repo / "runs" / "dev" / "pr-sync.json").read_text()
    second = sync_pr(repo, policy, number=42, client=client)
    assert second["skipped"][0]["reason"] == "already synced"
    assert (repo / "runs" / "dev" / "pr-sync.json").read_text() == first_cursor


def test_closed_unmerged_pr_returns_the_task_to_escalated(tmp_path):
    repo, worktree = _sync_repo(tmp_path)
    policy = default_policy()
    client = FakePRClient(
        {
            42: _row(
                worktree.branch,
                state="CLOSED",
                mergedAt=None,
                mergeCommit=None,
            )
        }
    )
    result = sync_pr(repo, policy, number=42, client=client)
    assert result["processed"][0]["closed"] is True
    assert TaskStore(repo).load("DEV-0007").status == "escalated"
    run_dir = repo / "runs" / "dev" / "tasks" / "DEV-0007"
    decision = json.loads((run_dir / "decision.json").read_text())
    assert "closed without merge" in decision["reason"]
    assert not (repo / "runs" / "dev" / "pr-sync.json").exists()


def test_merged_pr_without_a_human_approval_is_not_synced(tmp_path):
    repo, worktree = _sync_repo(tmp_path)
    policy = default_policy()
    client = FakePRClient({42: _row(worktree.branch, reviews=[])})
    result = sync_pr(repo, policy, number=42, client=client)
    assert "without a recorded human approval" in result["skipped"][0]["reason"]
    assert TaskStore(repo).load("DEV-0007").status == "awaiting_review"


def test_open_pr_keeps_the_task_awaiting_review(tmp_path):
    repo, worktree = _sync_repo(tmp_path)
    policy = default_policy()
    client = FakePRClient(
        {42: _row(worktree.branch, state="OPEN", mergedAt=None, mergeCommit=None)}
    )
    result = sync_pr(repo, policy, number=42, client=client)
    assert result["skipped"][0]["reason"] == "still open"
    assert TaskStore(repo).load("DEV-0007").status == "awaiting_review"
    assert not (repo / "runs" / "dev" / "pr-sync.json").exists()


def test_sync_skips_a_non_main_base_and_red_checks(tmp_path):
    repo, worktree = _sync_repo(tmp_path)
    policy = default_policy()
    wrong_base = FakePRClient(
        {42: _row(worktree.branch, baseRefName="release")}
    )
    result = sync_pr(repo, policy, number=42, client=wrong_base)
    assert "not 'main'" in result["skipped"][0]["reason"]
    red = FakePRClient(
        {
            42: _row(
                worktree.branch,
                statusCheckRollup=[{"conclusion": "FAILURE"}],
            )
        }
    )
    result = sync_pr(repo, policy, number=42, client=red)
    assert "checks are not green" in result["skipped"][0]["reason"]
    assert TaskStore(repo).load("DEV-0007").status == "awaiting_review"


def test_pull_is_skipped_on_a_dirty_tree(tmp_path):
    repo, worktree = _sync_repo(tmp_path)
    policy = default_policy()
    (repo / "untracked.txt").write_text("dirty\n")
    client = FakePRClient({42: _row(worktree.branch)})
    result = sync_pr(repo, policy, number=42, pull=True, client=client)
    assert "dirty tree" in result["code_pull"]


def test_task_branch_and_check_helpers():
    assert task_id_from_branch("dev/DEV-0007-abcdef") == "DEV-0007"
    assert task_id_from_branch("feature/nope") is None
    assert checks_green([{"conclusion": "SUCCESS"}]) is True
    assert checks_green([]) is True
    assert checks_green(None) is False
    assert checks_green([{"conclusion": "FAILURE"}]) is False


def test_sync_failure_is_logged_and_releases_the_lock(tmp_path):
    repo, worktree = _sync_repo(tmp_path)
    policy = default_policy()

    class Broken(FakePRClient):
        def view(self, number: int) -> dict:
            raise RuntimeError("api down")

    with pytest.raises(RuntimeError, match="api down"):
        sync_pr(repo, policy, number=42, client=Broken())
    log = (repo / "runs" / "dev" / "sync.log").read_text()
    assert "sync_pr_failed" in log
    # The lock was released in the finally block.
    result = sync_pr(
        repo,
        policy,
        number=42,
        client=FakePRClient({42: _row(worktree.branch)}),
    )
    assert result["processed"]
