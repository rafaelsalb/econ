from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest

from econ.dev.approvals import (
    ApprovalError,
    approvals_path,
    create_approval,
    load_approvals,
    mark_approval_used,
    validate_approval,
)

from dev_support import default_policy, demo_task, make_repo


def _packet(*, evidence: str = "e" * 64, waivers: list[dict] | None = None) -> dict:
    return {
        "task_id": "DEV-0001",
        "evidence_hash": evidence,
        "diff_sha256": "d" * 64,
        "commit": "c" * 40,
        "waivers": waivers or [],
    }


def _size_waiver() -> dict:
    return {
        "gate": "size",
        "current": 364,
        "limit": 320,
        "policy_cap": 400,
        "reason": "size overage: 364 changed lines > 320",
    }


def test_approval_is_append_only_and_valid_for_the_exact_evidence(tmp_path):
    repo = make_repo(tmp_path / "repo")
    task = demo_task(risk=2)
    packet = _packet()
    approval = create_approval(
        repo,
        task,
        packet,
        approver="github:alice",
        policy=default_policy(),
        run_dir=repo / "runs" / "dev" / "tasks" / task.id,
    )
    assert approval.approval_id.startswith("apr_")
    assert approval.evidence_hash == packet["evidence_hash"]
    assert approvals_path(repo).exists()
    ledger = [json.loads(line) for line in approvals_path(repo).read_text().splitlines()]
    assert ledger[-1]["approval_id"] == approval.approval_id
    assert (
        repo / "runs" / "dev" / "tasks" / task.id / "approval.json"
    ).exists()
    assert (
        validate_approval(
            approval, task=task, packet=packet, policy=default_policy(), repo=repo
        )
        == []
    )


def test_stale_evidence_hash_is_rejected(tmp_path):
    repo = make_repo(tmp_path / "repo")
    task = demo_task(risk=2)
    approval = create_approval(
        repo, task, _packet(), approver="github:alice", policy=default_policy()
    )
    problems = validate_approval(
        approval,
        task=task,
        packet=_packet(evidence="f" * 64),
        policy=default_policy(),
    )
    assert any("evidence hash" in problem for problem in problems)


def test_expired_approval_is_rejected(tmp_path):
    repo = make_repo(tmp_path / "repo")
    task = demo_task(risk=2)
    created = datetime(2026, 11, 24, 12, 0, tzinfo=timezone.utc)
    approval = create_approval(
        repo,
        task,
        _packet(),
        approver="github:alice",
        policy=default_policy(),
        ttl_hours=1,
        now=created,
    )
    problems = validate_approval(
        approval,
        task=task,
        packet=_packet(),
        policy=default_policy(),
        now=created + timedelta(hours=2),
    )
    assert any("expired" in problem for problem in problems)


def test_non_waivable_gate_is_refused(tmp_path):
    repo = make_repo(tmp_path / "repo")
    task = demo_task(risk=2)
    packet = _packet(
        waivers=[
            {
                "gate": "protected",
                "current": 1,
                "limit": 0,
                "policy_cap": None,
                "reason": "protected paths touched",
            }
        ]
    )
    with pytest.raises(ApprovalError, match="never waivable"):
        create_approval(
            repo,
            task,
            packet,
            approver="github:alice",
            policy=default_policy(),
            waive=["protected"],
            reason="because",
        )


def test_a_waiver_without_a_reason_is_refused(tmp_path):
    repo = make_repo(tmp_path / "repo")
    task = demo_task(risk=2)
    with pytest.raises(ApprovalError, match="documented --reason"):
        create_approval(
            repo,
            task,
            _packet(waivers=[_size_waiver()]),
            approver="github:alice",
            policy=default_policy(),
            waive=["size"],
            reason="",
        )


def test_the_packet_waiver_cannot_be_omitted(tmp_path):
    repo = make_repo(tmp_path / "repo")
    task = demo_task(risk=2)
    with pytest.raises(ApprovalError, match="requests a waiver"):
        create_approval(
            repo,
            task,
            _packet(waivers=[_size_waiver()]),
            approver="github:alice",
            policy=default_policy(),
            reason="364 <= policy cap 400",
        )


def test_duplicate_approval_is_refused_while_unexpired(tmp_path):
    repo = make_repo(tmp_path / "repo")
    task = demo_task(risk=2)
    create_approval(
        repo, task, _packet(), approver="github:alice", policy=default_policy()
    )
    with pytest.raises(ApprovalError, match="already exists"):
        create_approval(
            repo, task, _packet(), approver="github:alice", policy=default_policy()
        )
    assert len(load_approvals(repo)) == 1


def test_a_used_approval_is_single_use(tmp_path):
    repo = make_repo(tmp_path / "repo")
    task = demo_task(risk=2)
    approval = create_approval(
        repo, task, _packet(), approver="github:alice", policy=default_policy()
    )
    mark_approval_used(repo, approval, merged_commit="a" * 40)
    problems = validate_approval(
        approval, task=task, packet=_packet(), policy=default_policy(), repo=repo
    )
    assert any("already used" in problem for problem in problems)


def test_the_bot_cannot_approve(tmp_path):
    repo = make_repo(tmp_path / "repo")
    with pytest.raises(ApprovalError, match="cannot approve"):
        create_approval(
            repo,
            demo_task(risk=2),
            _packet(),
            approver="github:econ-dev-bot",
            policy=default_policy(),
        )
