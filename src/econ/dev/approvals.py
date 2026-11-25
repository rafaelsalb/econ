from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .artifacts import write_json
from .models import Approval, Task, Waiver
from .policy import DevPolicy, NON_WAIVABLE_GATES


class ApprovalError(RuntimeError):
    pass


def _now(value: datetime | None = None) -> datetime:
    return value or datetime.now(timezone.utc)


def parse_timestamp(text: str) -> datetime:
    parsed = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def approvals_path(repo: Path) -> Path:
    return repo / "runs" / "dev" / "approvals.jsonl"


def used_path(repo: Path) -> Path:
    return repo / "runs" / "dev" / "approvals-used.jsonl"


def _read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    rows: list[dict] = []
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return rows


def load_approvals(repo: Path) -> list[Approval]:
    approvals: list[Approval] = []
    for row in _read_jsonl(approvals_path(repo)):
        try:
            approvals.append(Approval.model_validate(row))
        except Exception:  # noqa: BLE001
            continue
    return approvals


def used_approval_ids(repo: Path) -> set[str]:
    return {
        str(row.get("approval_id"))
        for row in _read_jsonl(used_path(repo))
        if row.get("approval_id")
    }


def mark_approval_used(
    repo: Path, approval: Approval, *, merged_commit: str, used_at: datetime | None = None
) -> None:
    path = used_path(repo)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as fh:
        fh.write(
            json.dumps(
                {
                    "approval_id": approval.approval_id,
                    "task_id": approval.task_id,
                    "evidence_hash": approval.evidence_hash,
                    "merged_commit": merged_commit,
                    "used_at": _now(used_at).isoformat(timespec="seconds"),
                }
            )
            + "\n"
        )


def append_approval(repo: Path, approval: Approval) -> Path:
    path = approvals_path(repo)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as fh:
        fh.write(json.dumps(approval.model_dump(mode="json")) + "\n")
    return path


def read_run_approval(run_dir: Path) -> Approval | None:
    path = Path(run_dir) / "approval.json"
    if not path.exists():
        return None
    try:
        return Approval.model_validate(json.loads(path.read_text()))
    except Exception:  # noqa: BLE001
        return None


def _requested_waivers(packet: dict) -> dict[str, dict]:
    return {
        str(waiver.get("gate")): waiver
        for waiver in packet.get("waivers") or []
        if waiver.get("gate")
    }


def create_approval(
    repo: Path,
    task: Task,
    packet: dict,
    *,
    approver: str,
    policy: DevPolicy,
    ttl_hours: int | None = None,
    waive: list[str] | tuple[str, ...] = (),
    reason: str = "",
    decision: str | None = None,
    run_dir: Path | None = None,
    now: datetime | None = None,
) -> Approval:
    """Record a scoped human approval for one evidence hash.

    The approval is append-only and single-use. It cannot name a non-waivable
    gate, and it cannot omit a waiver the packet requests.
    """
    approver = approver.strip()
    if not approver:
        raise ApprovalError("an approval needs a human identity (--approver)")
    bot = policy.github.bot.lower()
    if approver.lower() == bot or approver.lower().startswith("github:" + bot):
        raise ApprovalError("the dev bot cannot approve its own work")
    requested = _requested_waivers(packet)
    gates = list(dict.fromkeys(waive))
    for gate in gates:
        if gate in NON_WAIVABLE_GATES:
            raise ApprovalError(f"gate {gate!r} is never waivable")
        if not policy.waivable(gate):
            raise ApprovalError(f"gate {gate!r} is not in auto_merge.waivable_gates")
        if gate not in requested:
            raise ApprovalError(f"gate {gate!r} is not requested by the review packet")
    missing = sorted(set(requested) - set(gates))
    if missing:
        raise ApprovalError(
            "the packet requests a waiver for: " + ", ".join(missing)
        )
    if gates and not reason.strip():
        raise ApprovalError("a waiver needs a documented --reason")
    waivers = [
        Waiver(
            gate=gate,
            reason=reason.strip(),
            current=requested[gate].get("current"),
            limit=requested[gate].get("limit"),
            policy_cap=requested[gate].get("policy_cap"),
        )
        for gate in gates
    ]
    created = _now(now)
    ttl = int(ttl_hours or policy.auto_merge.approval_ttl_hours)
    if ttl <= 0:
        raise ApprovalError("approval ttl must be positive")
    approval_id = "apr_" + hashlib.sha256(
        (
            f"{task.id}:{packet['evidence_hash']}:{created.isoformat()}:"
            f"{approver}:{decision or ''}"
        ).encode()
    ).hexdigest()[:16]
    approval = Approval(
        approval_id=approval_id,
        task_id=task.id,
        approver=approver,
        created_at=created.isoformat(timespec="seconds"),
        expires_at=(created + timedelta(hours=ttl)).isoformat(timespec="seconds"),
        evidence_hash=str(packet["evidence_hash"]),
        commit=packet.get("commit"),
        diff_sha256=str(packet["diff_sha256"]),
        decision=decision
        or ("merge_with_waiver" if waivers else "merge"),
        waivers=waivers,
        reason=reason.strip(),
    )
    if approval.decision not in {"merge", "merge_with_waiver", "reject", "requeue"}:
        raise ApprovalError(f"invalid approval decision: {approval.decision!r}")
    for existing in load_approvals(repo):
        if (
            existing.task_id == task.id
            and existing.evidence_hash == approval.evidence_hash
            and parse_timestamp(existing.expires_at) > created
            and existing.approval_id not in used_approval_ids(repo)
        ):
            raise ApprovalError(
                "an unexpired approval already exists for this evidence hash: "
                + existing.approval_id
            )
    append_approval(repo, approval)
    if run_dir is not None:
        write_json(Path(run_dir) / "approval.json", approval.model_dump(mode="json"))
    return approval


def validate_approval(
    approval: Approval,
    *,
    task: Task,
    packet: dict,
    policy: DevPolicy,
    repo: Path | None = None,
    now: datetime | None = None,
) -> list[str]:
    problems: list[str] = []
    if approval.task_id != task.id:
        problems.append(
            f"approval is for {approval.task_id}, not {task.id}"
        )
    if approval.evidence_hash != packet.get("evidence_hash"):
        problems.append(
            "approval evidence hash does not match the current packet; "
            "re-run `econ dev review` and approve the new hash"
        )
    if approval.diff_sha256 != packet.get("diff_sha256"):
        problems.append("approval diff hash does not match the review packet")
    if approval.decision not in {"merge", "merge_with_waiver"}:
        problems.append(f"approval decision is {approval.decision!r}, not a merge")
    if parse_timestamp(approval.expires_at) <= _now(now):
        problems.append(
            f"approval expired at {approval.expires_at}; re-approve the evidence"
        )
    if repo is not None and approval.approval_id in used_approval_ids(repo):
        problems.append("approval was already used for a merge")
    requested = _requested_waivers(packet)
    approved = {waiver.gate: waiver for waiver in approval.waivers}
    for gate, waiver in approved.items():
        if gate in NON_WAIVABLE_GATES or not policy.waivable(gate):
            problems.append(f"approval waives non-waivable gate {gate!r}")
        if gate not in requested:
            problems.append(f"approval waives {gate!r}, which the packet did not request")
        if not waiver.reason.strip():
            problems.append(f"waiver for {gate!r} has no documented reason")
    for gate in sorted(set(requested) - set(approved)):
        problems.append(f"packet requests a waiver for {gate!r}; approval does not grant it")
    return problems


def latest_approval(repo: Path, task_id: str) -> Approval | None:
    matches = [item for item in load_approvals(repo) if item.task_id == task_id]
    return matches[-1] if matches else None
