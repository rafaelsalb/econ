from __future__ import annotations

import json
from pathlib import Path

import pytest

from econ.dev.approvals import create_approval, load_approvals
from econ.dev.locks import FileLock
from econ.dev.pipeline import MergeError, merge_task
from econ.dev.review import build_review_packet, write_review_packet
from econ.dev.tasks import TaskStore
from econ.dev.workspace import Worktree

from dev_support import add_task, default_policy, demo_task, git, make_repo, run_task


def _prepared(tmp_path: Path, *, risk: int = 1):
    repo = make_repo(tmp_path / "repo")
    add_task(repo, demo_task(risk=risk))
    policy = default_policy()
    outcome = run_task(repo, "DEV-0001", policy=policy, merge=False)
    assert outcome.status == "awaiting_merge", outcome.decision
    return repo, policy


def _approve(repo: Path, policy):
    task = TaskStore(repo).load("DEV-0001")
    run_dir = repo / "runs" / "dev" / "tasks" / "DEV-0001"
    state = json.loads((run_dir / "state.json").read_text())
    worktree = Worktree(
        repo=repo,
        path=Path(state["worktree"]),
        branch=state["branch"],
        base=state["base"],
        task_id=task.id,
    )
    packet = write_review_packet(
        run_dir,
        build_review_packet(task, run_dir, worktree=worktree, policy=policy),
    )
    approval = create_approval(
        repo,
        task,
        packet,
        approver="github:alice",
        policy=policy,
        run_dir=run_dir,
    )
    return task, run_dir, state, packet, approval


def test_merge_captain_attests_merges_and_cleans_up(tmp_path):
    repo, policy = _prepared(tmp_path)
    _, run_dir, state, packet, approval = _approve(repo, policy)
    result = merge_task(repo, "DEV-0001", policy=policy)

    assert result["status"] == "done", result
    assert result["channel"] == "local"
    assert result["approval_id"] == approval.approval_id
    assert result["evidence_hash"] == packet["evidence_hash"]
    assert result["merged_commit"]
    assert result["rollback"] == "revert " + result["merged_commit"]

    task = TaskStore(repo).load("DEV-0001")
    assert task.status == "done"
    attestation = json.loads((run_dir / "merge-attestation.json").read_text())
    assert attestation["merged_commit"] == result["merged_commit"]
    assert attestation["gate_report_sha256"]
    assert attestation["merged_by"] == "human"
    assert not Path(state["worktree"]).exists()
    index = [
        json.loads(line)
        for line in (repo / "runs" / "dev" / "index.jsonl").read_text().splitlines()
    ]
    assert index[-1]["task_id"] == "DEV-0001"
    assert index[-1]["status"] == "done"
    assert index[-1]["merged_commit"] == result["merged_commit"]
    assert index[-1]["channel"] == "local"
    # The approval is single-use.
    from econ.dev.approvals import used_approval_ids

    assert approval.approval_id in used_approval_ids(repo)
    # A retry is idempotent: it returns the existing attestation, not a new
    # merge and not an error.
    again = merge_task(repo, "DEV-0001", policy=policy)
    assert again["merged_commit"] == result["merged_commit"]
    assert again["status"] == "done"


def test_approval_for_a_different_evidence_hash_is_refused(tmp_path):
    repo, policy = _prepared(tmp_path)
    _, run_dir, _, _, approval = _approve(repo, policy)
    tampered = approval.model_dump(mode="json")
    tampered["evidence_hash"] = "f" * 64
    (run_dir / "approval.json").write_text(json.dumps(tampered))
    with pytest.raises(MergeError, match="evidence hash"):
        merge_task(repo, "DEV-0001", policy=policy)
    assert TaskStore(repo).load("DEV-0001").status == "active"


def test_content_change_after_approval_makes_it_stale(tmp_path):
    repo, policy = _prepared(tmp_path)
    _, _, state, _, _ = _approve(repo, policy)
    worktree = Path(state["worktree"])
    target = worktree / "src" / "econ" / "feature.py"
    target.write_text(target.read_text() + "\n# changed after approval\n")
    git(["add", "-A"], worktree)
    git(["commit", "-q", "-m", "post-approval change"], worktree)
    with pytest.raises(MergeError, match="evidence hash"):
        merge_task(repo, "DEV-0001", policy=policy)


def test_gate_rerun_failure_escalates_without_merging(tmp_path):
    repo, policy = _prepared(tmp_path)
    _, run_dir, state, _, _ = _approve(repo, policy)
    # An untracked file is not part of the reviewed diff, but it does break the
    # merge-time full suite. The captain must stop before `main` moves.
    (Path(state["worktree"]) / "tests" / "test_broken.py").write_text(
        "def test_broken():\n    assert False\n"
    )
    result = merge_task(repo, "DEV-0001", policy=policy)
    assert result["status"] == "escalated"
    assert "merge gate failed" in result["reason"]
    assert "full_tests" in result["reason"]
    assert TaskStore(repo).load("DEV-0001").status == "escalated"
    assert Path(state["worktree"]).exists()
    assert not (repo / "src" / "econ" / "feature.py").exists()


def test_a_clean_rebase_preserves_the_approval_and_diff_hash(tmp_path):
    repo, policy = _prepared(tmp_path)
    _, _, _, packet, _ = _approve(repo, policy)
    # Upstream work lands on a different file. The task diff is unchanged, so
    # the evidence hash and the approval stay valid.
    (repo / "docs").mkdir(exist_ok=True)
    (repo / "docs" / "upstream.md").write_text("upstream\n")
    git(["add", "-A"], repo)
    git(["commit", "-q", "-m", "unrelated upstream change"], repo)
    upstream = git(["rev-parse", "HEAD"], repo).strip()
    result = merge_task(repo, "DEV-0001", policy=policy)
    assert result["status"] == "done", result
    assert result["evidence_hash"] == packet["evidence_hash"]
    assert result["base"] == upstream
    assert (repo / "src" / "econ" / "feature.py").exists()
    assert (repo / "docs" / "upstream.md").exists()


def test_rebase_conflict_escalates_and_invalidates_the_approval(tmp_path):
    repo, policy = _prepared(tmp_path)
    _, run_dir, state, _, _ = _approve(repo, policy)
    (repo / "src" / "econ" / "feature.py").write_text(
        "def add(a: int, b: int) -> int:\n    return 0\n"
    )
    git(["add", "-A"], repo)
    git(["commit", "-q", "-m", "conflicting main change"], repo)
    result = merge_task(repo, "DEV-0001", policy=policy)
    assert result["status"] == "escalated"
    assert "rebase conflict" in result["reason"]
    assert TaskStore(repo).load("DEV-0001").status == "escalated"
    assert not (repo / "src" / "econ" / "feature.py").read_text().count("return a + b")


def test_merge_queue_lock_is_serialized(tmp_path):
    repo, policy = _prepared(tmp_path)
    _approve(repo, policy)
    lock = FileLock(repo / "runs" / "dev" / ".merge.lock")
    assert lock.acquire()
    try:
        with pytest.raises(MergeError, match="locked"):
            merge_task(repo, "DEV-0001", policy=policy)
    finally:
        lock.release()
    # The task did not move while the queue was locked.
    assert TaskStore(repo).load("DEV-0001").status == "active"


def test_missing_approval_is_refused(tmp_path):
    repo, policy = _prepared(tmp_path)
    with pytest.raises(MergeError, match="no approval"):
        merge_task(repo, "DEV-0001", policy=policy)
    assert len(load_approvals(repo)) == 0
