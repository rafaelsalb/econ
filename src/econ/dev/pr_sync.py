from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from .approvals import (
    append_approval,
    load_approvals,
    mark_approval_used,
    used_approval_ids,
)
from .artifacts import read_json, sha256_file, utcnow, write_json
from .locks import FileLock
from .models import Approval, Task, Waiver
from .policy import DevPolicy
from .pr import GitHubPRClient, PRClient
from .review import build_review_packet, load_review_packet, reviewer_split, write_review_packet
from .tasks import TaskStore
from .workspace import Worktree, current_branch, is_clean, run_command

_TASK_BRANCH = re.compile(r"^dev/(?P<task>[A-Za-z][A-Za-z0-9_-]*-\d{3,4})(?:-|$)")
_SUCCESS = {"SUCCESS", "NEUTRAL", "SKIPPED"}

# The optional self-hosted runner must advertise these labels. The workflow
# selects them explicitly; a generic `self-hosted` runner is never enough.
RUNNER_LABELS = ("self-hosted", "linux", "x64", "econ-local")


def validate_runner_labels(labels: list[str] | tuple[str, ...]) -> list[str]:
    """Reject a runner profile that would accept unrelated jobs."""
    problems: list[str] = []
    normalized = [str(label).strip() for label in labels if str(label).strip()]
    for required in RUNNER_LABELS:
        if required not in normalized:
            problems.append(f"runner is missing the {required!r} label")
    if any("*" in label for label in normalized):
        problems.append("runner labels cannot contain wildcards")
    if len(set(normalized)) != len(normalized):
        problems.append("runner labels contain duplicates")
    return problems


def runner_sync_command(pr_number: int, repo: str = "/workspace") -> str:
    """The fixed command the runner workflow executes.

    The PR number is an integer from the event payload, never interpolated
    prose; the repository path is fixed. The command does not check out or run
    PR-head code.
    """
    if not isinstance(pr_number, int) or pr_number <= 0:
        raise ValueError("pr_number must be a positive integer")
    return (
        f"cd {repo} && python3 -m econ.cli dev sync-pr {pr_number} --repo {repo}"
    )


class SyncError(RuntimeError):
    pass


def cursor_path(repo: Path, policy: DevPolicy) -> Path:
    return repo / policy.sync.cursor


def load_cursor(repo: Path, policy: DevPolicy) -> dict:
    return read_json(cursor_path(repo, policy), {}) or {}


def _processed(cursor: dict) -> set[tuple[int, str]]:
    return {
        (int(row.get("pr") or 0), str(row.get("merged_commit") or ""))
        for row in cursor.get("processed") or []
        if isinstance(row, dict)
    }


def checks_green(rollup) -> bool:
    if rollup is None:
        return False
    for check in rollup:
        if not isinstance(check, dict):
            continue
        conclusion = str(
            check.get("conclusion") or check.get("state") or ""
        ).upper()
        if conclusion not in _SUCCESS:
            return False
    return True


def task_id_from_branch(head_ref: str) -> str | None:
    match = _TASK_BRANCH.match(head_ref or "")
    return match.group("task") if match else None


def _approving_review(row: dict, bot: str) -> dict | None:
    for review in row.get("reviews") or []:
        if not isinstance(review, dict):
            continue
        if str(review.get("state") or "").upper() not in {"APPROVED", "APPROVE"}:
            continue
        author = review.get("author") or {}
        login = str(author.get("login") or "")
        if bot and login.lower() == bot.lower():
            continue
        return review
    return None


def _record_pr_approval(
    repo: Path,
    task: Task,
    packet: dict,
    row: dict,
    policy: DevPolicy,
) -> Approval | None:
    """Record the GitHub approval in the local append-only ledger."""
    evidence_hash = str(packet.get("evidence_hash") or "")
    if not evidence_hash:
        return None
    for existing in load_approvals(repo):
        if (
            existing.task_id == task.id
            and existing.evidence_hash == evidence_hash
            and existing.approval_id not in used_approval_ids(repo)
        ):
            return existing
    review = _approving_review(row, policy.github.bot)
    if review is None:
        return None
    author = review.get("author") or {}
    login = str(author.get("login") or "unknown")
    waivers = [
        Waiver(
            gate=str(waiver.get("gate")),
            reason=f"approved in PR #{row.get('number')} by {login}",
            current=waiver.get("current"),
            limit=waiver.get("limit"),
            policy_cap=waiver.get("policy_cap"),
        )
        for waiver in packet.get("waivers") or []
    ]
    submitted = str(review.get("submittedAt") or row.get("mergedAt") or utcnow())
    approval = Approval(
        approval_id="apr_"
        + hashlib.sha256(
            f"{task.id}:{evidence_hash}:{login}:{row.get('number')}".encode()
        ).hexdigest()[:16],
        task_id=task.id,
        approver=f"github:{login}",
        created_at=submitted,
        expires_at=submitted,
        evidence_hash=evidence_hash,
        commit=packet.get("commit"),
        diff_sha256=str(packet.get("diff_sha256") or ""),
        decision="merge_with_waiver" if waivers else "merge",
        waivers=waivers,
        reason=f"GitHub approval on PR #{row.get('number')}",
    )
    append_approval(repo, approval)
    write_json(
        repo / "runs" / "dev" / "tasks" / task.id / "approval.json",
        approval.model_dump(mode="json"),
    )
    return approval


def _remove_worktree(repo: Path, task: Task) -> str | None:
    run_dir = repo / "runs" / "dev" / "tasks" / task.id
    state = read_json(run_dir / "state.json", {}) or {}
    path = state.get("worktree")
    if not path:
        return None
    if Path(path).exists():
        Worktree(
            repo=repo,
            path=Path(path),
            branch=str(state.get("branch") or ""),
            base=str(state.get("base") or ""),
            task_id=task.id,
        ).remove(delete_branch=True)
        return str(path)
    return None


def _append_log(repo: Path, policy: DevPolicy, payload: dict) -> None:
    path = repo / policy.sync.log
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as fh:
        fh.write(json.dumps(payload, default=str) + "\n")


def _pull_if_clean(repo: Path, policy: DevPolicy, enabled: bool) -> str:
    if not enabled:
        return "code_pull: disabled"
    if current_branch(repo) != policy.branch:
        return "code_pull: skipped (not on the base branch)"
    if not is_clean(repo):
        return "code_pull: skipped (dirty tree)"
    proc = run_command(
        ["git", "pull", "--ff-only", policy.github.remote, policy.branch],
        repo,
        timeout=120,
    )
    return "code_pull: ok" if proc.returncode == 0 else "code_pull: failed"


def sync_pr(
    repo: Path,
    policy: DevPolicy,
    *,
    number: int | None = None,
    all_prs: bool = False,
    pull: bool = False,
    client: PRClient | None = None,
) -> dict:
    """Reconcile merged, closed, and open PRs into local task/run state.

    Ledger-only by default. The cursor is written after a successful pass, and
    a `(pr, merge_commit)` pair is processed once. The local controller is not a
    second writer for a PR-routed task: until this function runs, the task stays
    in `awaiting_review`.
    """
    repo = repo.resolve()
    if number is None and not all_prs:
        raise SyncError("provide a PR number or --all")
    lock = FileLock(
        repo / "runs" / "dev" / ".sync.lock",
        stale_seconds=policy.sync.lock_seconds,
    )
    if not lock.acquire():
        raise SyncError("another sync-pr process holds the lock")
    client = client or GitHubPRClient(repo, slug=policy.github.repo or None)
    cursor = load_cursor(repo, policy)
    seen = _processed(cursor)
    processed: list[dict] = []
    skipped: list[dict] = []
    try:
        rows = (
            [client.view(number)]
            if number is not None
            else client.list_prs("all", limit=100)
        )
        for row in rows:
            pr_number = int(row.get("number") or 0)
            head = str(row.get("headRefName") or "")
            task_id = task_id_from_branch(head)
            if task_id is None:
                skipped.append({"pr": pr_number, "reason": "not a dev task branch"})
                continue
            store = TaskStore(repo)
            try:
                task = store.load(task_id)
            except FileNotFoundError:
                skipped.append(
                    {"pr": pr_number, "task": task_id, "reason": "task not found"}
                )
                continue
            state = str(row.get("state") or "").upper()
            merged_at = row.get("mergedAt")
            merge_commit = (row.get("mergeCommit") or {}).get("oid") if isinstance(
                row.get("mergeCommit"), dict
            ) else row.get("mergeCommit")
            if merged_at:
                if not merge_commit:
                    skipped.append(
                        {
                            "pr": pr_number,
                            "task": task_id,
                            "reason": "merged PR has no merge commit",
                        }
                    )
                    continue
                base = str(row.get("baseRefName") or "")
                if base != policy.branch:
                    skipped.append(
                        {
                            "pr": pr_number,
                            "task": task_id,
                            "reason": f"base is {base!r}, not {policy.branch!r}",
                        }
                    )
                    continue
                if not checks_green(row.get("statusCheckRollup")):
                    skipped.append(
                        {
                            "pr": pr_number,
                            "task": task_id,
                            "reason": "required checks are not green",
                        }
                    )
                    continue
                key = (pr_number, str(merge_commit or ""))
                if key in seen:
                    skipped.append(
                        {"pr": pr_number, "task": task_id, "reason": "already synced"}
                    )
                    continue
                run_dir = repo / "runs" / "dev" / "tasks" / task_id
                existing_attestation = read_json(
                    run_dir / "merge-attestation.json", {}
                ) or {}
                if existing_attestation.get("merged_commit") == merge_commit:
                    skipped.append(
                        {
                            "pr": pr_number,
                            "task": task_id,
                            "reason": "already synced by merge commit",
                        }
                    )
                    continue
                if existing_attestation.get("merged_commit"):
                    skipped.append(
                        {
                            "pr": pr_number,
                            "task": task_id,
                            "reason": "task already has a different merge attestation",
                        }
                    )
                    continue
                packet = load_review_packet(run_dir)
                if packet is None:
                    packet = write_review_packet(
                        run_dir,
                        build_review_packet(task, run_dir, policy=policy),
                    )
                approval = _record_pr_approval(
                    repo, task, packet, row, policy
                )
                if task.risk >= 2 and approval is None:
                    skipped.append(
                        {
                            "pr": pr_number,
                            "task": task_id,
                            "reason": "merged without a recorded human approval",
                        }
                    )
                    continue
                from .pipeline import (
                    _gate_report_sha256,
                    _full_suite_label,
                    _write_done_state,
                    build_attestation,
                )
                from .gates import GateReport, GateResult

                gate_raw = read_json(run_dir / "gates-merge.json", {}) or {}
                report = GateReport(stage=str(gate_raw.get("stage") or "full"))
                gate_report_sha = None
                full_suite = "not recorded"
                if gate_raw:
                    gate_report_sha = sha256_file(run_dir / "gates-merge.json")
                    report.gates = [
                        GateResult(
                            name=str(gate.get("name")),
                            ok=bool(gate.get("ok")),
                            detail=str(gate.get("detail") or ""),
                            blocking=bool(gate.get("blocking", True)),
                            human_required=bool(gate.get("human_required")),
                            evidence=gate.get("evidence") or {},
                        )
                        for gate in gate_raw.get("gates") or []
                    ]
                    full_suite = _full_suite_label(report)
                attestation = build_attestation(
                    task=task,
                    merged_commit=str(merge_commit or ""),
                    base=str(row.get("baseRefOid") or row.get("baseRefName") or ""),
                    channel="pr",
                    full_suite=full_suite,
                    gate_report_sha256=gate_report_sha,
                    evidence_hash=packet.get("evidence_hash"),
                    approval_id=approval.approval_id if approval else None,
                    pr_number=pr_number,
                    pr_url=str(row.get("url") or ""),
                    merged_by="human",
                ).model_copy(update={"merged_at": str(merged_at)})
                if approval is not None:
                    mark_approval_used(
                        repo, approval, merged_commit=str(merge_commit or "")
                    )
                from .artifacts import RunArtifacts

                artifacts = RunArtifacts(repo, task_id).ensure()
                decision = read_json(run_dir / "decision.json", {}) or {}
                decision["reason"] = decision.get("reason") or "merged via pull request"
                write_json(run_dir / "decision.json", decision)
                extra = {
                    "reviewer_split": reviewer_split(
                        packet.get("reviews") or []
                    ),
                    "merged_at": attestation.merged_at,
                    "waivers": [waiver.get("gate") for waiver in packet.get("waivers") or []],
                }
                _write_done_state(
                    repo,
                    task,
                    artifacts,
                    merged_commit=str(merge_commit or ""),
                    attestation=attestation,
                    extra=extra,
                )
                write_json(run_dir / "pr.json", row)
                removed = _remove_worktree(repo, task)
                processed.append(
                    {
                        "pr": pr_number,
                        "task": task_id,
                        "merged_commit": merge_commit,
                        "merged_at": merged_at,
                        "worktree_removed": removed,
                    }
                )
                continue
            if state == "CLOSED":
                from .pipeline import _record_merge_escalation
                from .artifacts import RunArtifacts

                artifacts = RunArtifacts(repo, task_id).ensure()
                _record_merge_escalation(
                    repo,
                    task,
                    artifacts,
                    f"PR #{pr_number} was closed without merge",
                )
                processed.append(
                    {"pr": pr_number, "task": task_id, "closed": True}
                )
                continue
            # Open PR: the task is waiting for a human, not for the local
            # controller. The PR/merge queue is the single writer.
            if task.status != "awaiting_review":
                store.save(task, status="awaiting_review")
            write_json(
                repo / "runs" / "dev" / "tasks" / task_id / "pr.json", row
            )
            skipped.append(
                {"pr": pr_number, "task": task_id, "reason": "still open"}
            )
        merged_rows = [row for row in processed if row.get("merged_commit")]
        if merged_rows:
            latest = max(merged_rows, key=lambda row: str(row.get("merged_at") or ""))
            previous = list(cursor.get("processed") or [])
            previous.extend(
                {"pr": row["pr"], "task": row["task"], "merged_commit": row["merged_commit"]}
                for row in merged_rows
            )
            cursor = {
                "cursor": {
                    "merged_at": latest.get("merged_at") or utcnow(),
                    "pr_number": latest.get("pr"),
                },
                "last_run": utcnow(),
                "processed": previous[-200:],
            }
            write_json(cursor_path(repo, policy), cursor)
        code_pull = _pull_if_clean(repo, policy, pull)
        result = {
            "processed": processed,
            "skipped": skipped,
            "cursor": cursor.get("cursor"),
            "code_pull": code_pull,
        }
        _append_log(
            repo,
            policy,
            {"ts": utcnow(), "event": "sync_pr", **result},
        )
        return result
    except Exception as exc:  # noqa: BLE001
        _append_log(
            repo,
            policy,
            {
                "ts": utcnow(),
                "event": "sync_pr_failed",
                "error": f"{type(exc).__name__}: {exc}",
            },
        )
        raise
    finally:
        lock.release()


def cursor_lag_seconds(cursor: dict, *, now: datetime | None = None) -> float | None:
    merged_at = (cursor.get("cursor") or {}).get("merged_at")
    if not merged_at:
        return None
    try:
        then = datetime.fromisoformat(str(merged_at).replace("Z", "+00:00"))
    except ValueError:
        return None
    if then.tzinfo is None:
        then = then.replace(tzinfo=timezone.utc)
    current = now or datetime.now(timezone.utc)
    return max(0.0, (current - then).total_seconds())
