from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone

from econ.dev.canary import write_canary_report
from econ.dev.report import (
    dashboard_markdown,
    metrics,
    review_metrics,
    write_dashboard,
)
from econ.dev.release import bump_version, read_version, release

from dev_support import git, make_repo


def _append(repo, rows):
    path = repo / "runs" / "dev" / "index.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as fh:
        for row in rows:
            fh.write(json.dumps(row) + "\n")


def test_metrics_and_dashboard(tmp_path):
    repo = make_repo(tmp_path / "repo")
    _append(
        repo,
        [
            {"task_id": "DEV-0001", "status": "done", "risk": 1, "rounds": 1, "merged_commit": "a"},
            {"task_id": "DEV-0002", "status": "done", "risk": 2, "rounds": 2, "merged_commit": "b"},
            {"task_id": "DEV-0003", "status": "escalated", "risk": 3, "rounds": 0},
            {"task_id": "DEV-0004", "status": "failed", "risk": 1, "rounds": 1},
        ],
    )
    m = metrics(repo)
    assert m["total"] == 4
    assert m["merged"] == 2
    assert m["escalated"] == 1
    assert m["failed"] == 1
    assert m["first_pass_rate"] == 0.5
    md = dashboard_markdown(repo)
    assert "# Development dashboard" in md
    assert "DEV-0003" in md
    info = write_dashboard(repo)
    assert (repo / "reports" / "dev_dashboard.md").exists()
    assert (repo / "reports" / "dev_dashboard.html").exists()
    assert info["metrics"]["total"] == 4


def test_metrics_report_step_limited_runs(tmp_path):
    repo = make_repo(tmp_path / "repo")
    _append(
        repo,
        [
            {
                "task_id": "DEV-0001",
                "status": "done",
                "risk": 1,
                "rounds": 1,
                "step_limit_reached": True,
                "max_step_utilization": 0.91,
            },
            {
                "task_id": "DEV-0002",
                "status": "done",
                "risk": 1,
                "rounds": 1,
                "step_limit_reached": False,
                "max_step_utilization": 0.4,
            },
        ],
    )
    m = metrics(repo)
    assert m["step_limited"] == 1
    assert m["max_step_utilization"] == 0.91
    md = dashboard_markdown(repo)
    assert "Step-limited runs | 1" in md
    assert "Highest step utilization | 91%" in md


def test_canary_results_are_persisted_in_the_dashboard(tmp_path):
    repo = make_repo(tmp_path / "repo")
    write_canary_report(
        repo,
        [
            {"task_id": "CANARY-001", "ok": True, "status": "done", "rounds": 1},
            {"task_id": "CANARY-002", "ok": False, "status": "failed", "rounds": 0, "reason": "boom"},
        ],
    )
    assert (repo / "reports" / "dev_canaries.md").exists()
    m = metrics(repo)
    assert m["canaries"]["passed"] == 1
    assert m["canaries"]["failed"] == 1
    md = dashboard_markdown(repo)
    assert "Held-out canaries" in md
    assert "CANARY-002" in md


def _approval(
    approval_id: str,
    task_id: str,
    *,
    decision: str = "merge",
    waiver: bool = False,
) -> dict:
    return {
        "approval_id": approval_id,
        "task_id": task_id,
        "approver": "github:alice",
        "created_at": "2026-11-25T10:00:00+00:00",
        "expires_at": "2026-11-26T10:00:00+00:00",
        "evidence_hash": "e" * 64,
        "diff_sha256": "d" * 64,
        "decision": decision,
        "waivers": (
            [{"gate": "size", "reason": "policy cap 400"}]
            if waiver
            else []
        ),
        "reason": "",
    }


def test_review_metrics_track_queue_latency_waivers_and_cursor(tmp_path):
    repo = make_repo(tmp_path / "repo")
    _append(
        repo,
        [
            {
                "task_id": "DEV-0001",
                "status": "done",
                "risk": 2,
                "merged_commit": "a",
                "channel": "pr",
                "reviewer_split": True,
                "rolled_back": False,
            },
            {
                "task_id": "DEV-0002",
                "status": "done",
                "risk": 1,
                "merged_commit": "b",
                "channel": "local",
                "reviewer_split": False,
                "rolled_back": True,
            },
        ],
    )
    run_dir = repo / "runs" / "dev" / "tasks" / "DEV-0001"
    run_dir.mkdir(parents=True)
    (run_dir / "state.json").write_text(
        json.dumps({"started_at": "2026-11-25T10:00:00+00:00"})
    )
    (run_dir / "merge-attestation.json").write_text(
        json.dumps(
            {
                "task_id": "DEV-0001",
                "merged_commit": "a",
                "base": "b",
                "channel": "pr",
                "pr_number": 42,
                "pr_url": "https://github.com/example/econ/pull/42",
                "approval_id": "apr_a",
                "evidence_hash": "e" * 64,
                "gate_report_sha256": "f" * 64,
                "full_suite": "1 passed",
                "merged_at": "2026-11-25T12:00:00+00:00",
                "merged_by": "human",
                "rollback": "revert a",
            }
        )
    )
    (run_dir / "pr.json").write_text(
        json.dumps(
            {
                "number": 42,
                "reviews": [
                    {
                        "state": "APPROVED",
                        "submittedAt": "2026-11-25T11:00:00+00:00",
                        "author": {"login": "alice"},
                    }
                ],
            }
        )
    )
    approvals = repo / "runs" / "dev" / "approvals.jsonl"
    approvals.write_text(
        json.dumps(_approval("apr_a", "DEV-0001", decision="merge_with_waiver", waiver=True))
        + "\n"
        + json.dumps(_approval("apr_b", "DEV-0002"))
        + "\n"
    )
    (repo / "runs" / "dev" / "pr-sync.json").write_text(
        json.dumps({"cursor": {"merged_at": "2026-11-25T11:00:00+00:00", "pr_number": 42}})
    )
    queue = repo / "tasks" / "awaiting_review"
    queue.mkdir(parents=True)
    (queue / "DEV-0009.yaml").write_text("id: DEV-0009\n")
    now = datetime(2026, 11, 25, 12, 0, tzinfo=timezone.utc)
    m = review_metrics(repo, now=now)
    assert m["queue_length"] == 1
    assert m["pr_merges"] == 1
    assert m["waiver_rate"] == 0.5
    assert m["reviewer_disagreement_rate"] == 0.5
    assert m["avg_time_to_merge_hours"] == 2.0
    assert m["avg_time_to_first_review_hours"] == 1.0
    assert m["sync_cursor_lag_seconds"] == 3600.0
    assert m["sync_cursor_stale"] is False
    assert m["rollbacks"] == 1
    assert m["rollback_rate"] == 0.5
    older = datetime(2026, 11, 25, 14, 0, tzinfo=timezone.utc)
    assert review_metrics(repo, now=older)["sync_cursor_stale"] is True
    markdown = dashboard_markdown(repo)
    assert "## Merge review" in markdown
    assert "Awaiting review (queue) | 1" in markdown


def test_reviewer_calibration_compares_agent_and_human_decisions(tmp_path):
    repo = make_repo(tmp_path / "repo")
    approvals = repo / "runs" / "dev" / "approvals.jsonl"
    approvals.parent.mkdir(parents=True)
    approvals.write_text(
        json.dumps(_approval("apr_a", "DEV-0001")) + "\n"
        + json.dumps(_approval("apr_b", "DEV-0002", decision="merge")) + "\n"
    )
    agree_dir = repo / "runs" / "dev" / "tasks" / "DEV-0001"
    agree_dir.mkdir(parents=True)
    (agree_dir / "review-packet.json").write_text(
        json.dumps(
            {
                "task_id": "DEV-0001",
                "reviews": [{"role": "reviewer", "verdict": "approve"}],
            }
        )
    )
    (agree_dir / "decision.json").write_text(json.dumps({"approval_id": "apr_a"}))
    disagree_dir = repo / "runs" / "dev" / "tasks" / "DEV-0002"
    disagree_dir.mkdir(parents=True)
    (disagree_dir / "review-packet.json").write_text(
        json.dumps(
            {
                "task_id": "DEV-0002",
                "reviews": [
                    {"role": "reviewer", "verdict": "changes_requested"}
                ],
            }
        )
    )
    (disagree_dir / "decision.json").write_text(json.dumps({"approval_id": "apr_b"}))
    calibration = review_metrics(repo)["reviewer_calibration"]
    assert calibration["samples"] == 2
    assert calibration["agreement_rate"] == 0.5


def test_release_dry_run_and_real(tmp_path):
    repo = make_repo(tmp_path / "repo")
    assert read_version(repo) == "0.1.0"
    assert bump_version("0.1.0", "patch") == "0.1.1"
    assert bump_version("0.1.0", "minor") == "0.2.0"
    assert bump_version("0.1.0", "major") == "1.0.0"

    dry = release(repo, bump="minor", dry_run=True, check=False)
    assert dry["new_version"] == "0.2.0"
    assert read_version(repo) == "0.1.0"

    info = release(repo, bump="minor", check=False)
    assert info["new_version"] == "0.2.0"
    assert read_version(repo) == "0.2.0"
    assert (repo / "CHANGELOG.md").exists()
    tags = git(["tag", "-l"], repo).split()
    assert "v0.2.0" in tags
    status = subprocess.run(
        ["git", "status", "--porcelain"], cwd=repo, capture_output=True, text=True
    ).stdout
    assert status.strip() == ""


def test_dashboard_shows_work_in_flight_without_changing_total(tmp_path):
    repo = make_repo(tmp_path / "repo")
    _append(repo, [{"task_id": "DEV-0001", "status": "done", "risk": 1, "rounds": 1}])
    active = repo / "tasks" / "active" / "DEV-0002.yaml"
    active.parent.mkdir(parents=True, exist_ok=True)
    active.write_text("id: DEV-0002\n")
    run = repo / "runs" / "dev" / "tasks" / "DEV-0002"
    run.mkdir(parents=True)
    (run / "events.jsonl").write_text(
        json.dumps({"ts": "2026-11-24T10:00:00+00:00", "event": "task_started"}) + "\n"
    )
    m = metrics(repo, now=datetime(2026, 11, 24, 11, 0, tzinfo=timezone.utc))
    assert (m["total"], m["in_flight"], m["awaiting_merge"], m["stale"]) == (1, 1, 0, 1)
    assert "## In flight" in dashboard_markdown(repo)
    assert "DEV-0002 | active" in dashboard_markdown(repo)
