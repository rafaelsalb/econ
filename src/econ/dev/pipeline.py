from __future__ import annotations

import hashlib
import json
import re
import time
import traceback
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import yaml

from .approvals import (
    latest_approval,
    mark_approval_used,
    read_run_approval,
    validate_approval,
)
from .artifacts import RunArtifacts, utcnow
from .budget import BudgetLedger
from .deps import blocking_reason, index as task_index
from .gates import GateReport, GateRunner
from .locks import FileLock
from .models import Approval, MergeAttestation, Task, validate_task
from .policy import DevPolicy
from .review import (
    build_review_packet,
    route_channel,
    write_review_packet,
)
from .runner import AgentResult, AgentRunner
from .tasks import TaskStore
from .workspace import (
    GitError,
    Worktree,
    merge_ff,
    rev_parse,
    worktree_status,
    worktrees_root,
)


class AgentProtocolError(RuntimeError):
    pass


class MergeError(RuntimeError):
    """The merge captain refused a merge before touching `main`."""


def step_limit_message(role: str, steps: int, limit: int) -> str:
    return (
        f"{role} hit its {limit}-step limit after {steps} steps and did not "
        "produce a JSON artifact; increase the budget or tighten the prompt"
    )


@dataclass
class Outcome:
    task_id: str
    status: str
    decision: dict
    run_dir: Path
    worktree: Path | None = None
    branch: str | None = None
    commit: str | None = None
    reviews: list[dict] = field(default_factory=list)
    rounds: int = 0
    cost_usd: float = 0.0

    def as_dict(self) -> dict:
        return {
            "task_id": self.task_id,
            "status": self.status,
            "decision": self.decision,
            "run_dir": str(self.run_dir),
            "worktree": str(self.worktree) if self.worktree else None,
            "branch": self.branch,
            "commit": self.commit,
            "reviews": self.reviews,
            "rounds": self.rounds,
            "cost_usd": self.cost_usd,
        }


def _gate_findings(report: GateReport) -> list[dict]:
    out = []
    for gate in report.blocking_failures:
        issue = f"gate {gate.name}: {gate.detail}"
        suggestion = "fix the failing gate and resubmit"
        if gate.name == "size":
            over_lines = int(gate.evidence.get("over_lines") or 0)
            over_files = int(gate.evidence.get("over_files") or 0)
            over = " and ".join(
                part
                for part in (
                    f"{over_lines} changed line(s)" if over_lines else "",
                    f"{over_files} file(s)" if over_files else "",
                )
                if part
            ) or "the contract budget"
            suggestion = (
                f"remove at least {over} from the branch diff; delete or "
                "compact code and tests rather than weakening assertions. If "
                "the goal cannot fit, split the task instead of raising the cap."
            )
        out.append(
            {
                "severity": "blocker",
                "file": "",
                "line": 0,
                "issue": issue,
                "suggestion": suggestion,
                "gate": gate.name,
            }
        )
    return out


def _only_contract_size_failure(findings: list[dict]) -> bool:
    return bool(findings) and all(
        item.get("gate") == "size" for item in findings
    )


def _is_budget_exhaustion(reason: str) -> bool:
    """True when the run failed after its review/repair budget, not on policy.

    Human-gate stops (dependency sign-off, protected path, coverage drop,
    science-guard block) and "implementer produced no changes" are the system
    working; they must not grow the canary suite.
    """
    return reason.startswith(
        (
            "review requested changes",
            "verifier rejected the patch",
            "pre gates did not pass",
            "post gates did not pass",
        )
    )


def _review_findings(payload: dict) -> list[dict]:
    findings = payload.get("findings") or []
    return [f for f in findings if isinstance(f, dict)]


def _require_fields(role: str, payload: dict, fields: set[str]) -> None:
    if not isinstance(payload, dict):
        raise AgentProtocolError(f"{role} artifact is not a JSON object")
    missing = sorted(fields - set(payload))
    if missing:
        raise AgentProtocolError(
            f"{role} artifact is missing required fields: {', '.join(missing)}"
        )
    if payload.get("role") != role:
        raise AgentProtocolError(
            f"{role} artifact has role={payload.get('role')!r}"
        )


def _full_suite_label(report: GateReport) -> str:
    gate = report.find("full_tests")
    if gate is None:
        return "not recorded"
    if not gate.ok:
        return "fail"
    text = str((gate.evidence or {}).get("stdout_tail") or "")
    match = re.search(r"(\d+) passed", text)
    if match:
        return f"{match.group(1)} passed"
    return "pass"


def _gate_report_sha256(report: GateReport) -> str:
    payload = json.dumps(report.as_dict(), sort_keys=True, default=str)
    return hashlib.sha256(payload.encode()).hexdigest()


def build_attestation(
    *,
    task: Task,
    merged_commit: str,
    base: str,
    channel: str,
    full_suite: str,
    gate_report_sha256: str,
    evidence_hash: str | None = None,
    approval_id: str | None = None,
    pr_number: int | None = None,
    pr_url: str | None = None,
    merged_by: str = "econ-dev-bot",
) -> MergeAttestation:
    return MergeAttestation(
        task_id=task.id,
        merged_commit=merged_commit,
        base=base,
        channel=channel,  # type: ignore[arg-type]
        pr_number=pr_number,
        pr_url=pr_url,
        approval_id=approval_id,
        evidence_hash=evidence_hash,
        gate_report_sha256=gate_report_sha256,
        full_suite=full_suite,
        merged_at=utcnow(),
        merged_by=merged_by,
        rollback=f"revert {merged_commit}",
    )


def _write_done_state(
    repo: Path,
    task: Task,
    artifacts: RunArtifacts,
    *,
    merged_commit: str,
    attestation: MergeAttestation,
    extra: dict | None = None,
) -> None:
    decision = artifacts.read_json("decision.json", {}) or {}
    decision.update(
        {
            "status": "done",
            "reason": decision.get("reason") or "merged",
            "merged_commit": merged_commit,
            "merge_status": "merged",
            "merge_channel": attestation.channel,
            "pr_number": attestation.pr_number,
            "pr_url": attestation.pr_url,
            "approval_id": attestation.approval_id,
            "evidence_hash": attestation.evidence_hash,
            "merged_at": attestation.merged_at,
            "merged_by": attestation.merged_by,
            **(extra or {}),
        }
    )
    artifacts.write_json("decision.json", decision)
    artifacts.write_json("merge-attestation.json", attestation.model_dump(mode="json"))
    artifacts.update_state(
        status="done", merged_commit=merged_commit, finished_at=attestation.merged_at
    )
    artifacts.append_event(
        "merged",
        commit=merged_commit,
        channel=attestation.channel,
        pr=attestation.pr_number,
    )
    state = artifacts.load_state()
    artifacts.append_index(
        {
            "ts": attestation.merged_at,
            "task_id": task.id,
            "status": "done",
            "risk": task.risk,
            "shadow": False,
            "rounds": int(state.get("round") or decision.get("rounds") or 0),
            "cost_usd": float(artifacts.cost().get("total_usd", 0.0)),
            "reason": decision.get("reason", ""),
            "merged_commit": merged_commit,
            "channel": attestation.channel,
            "pr_number": attestation.pr_number,
            "merged_at": attestation.merged_at,
            "started_at": state.get("started_at"),
            "waivers": [waiver.gate for waiver in _approval_waivers(repo, task.id, attestation.approval_id)],
            "reviewer_split": bool(decision.get("reviewer_split")),
            "rolled_back": False,
            "run_dir": str(artifacts.run_dir),
        }
    )
    notes = (task.notes + "\n" if task.notes else "") + (
        f"{date.today().isoformat()}: done: merged {merged_commit} via "
        f"{attestation.channel}"
    )
    store = TaskStore(repo)
    store.save(task.model_copy(update={"notes": notes}), status="done")
    outcome = artifacts.read_json("outcome.json", {}) or {}
    outcome.update(
        {
            "task_id": task.id,
            "status": "done",
            "decision": decision,
            "run_dir": str(artifacts.run_dir),
            "worktree": None,
            "commit": merged_commit,
        }
    )
    artifacts.write_json("outcome.json", outcome)


def _approval_waivers(repo: Path, task_id: str, approval_id: str | None) -> list:
    if not approval_id:
        return []
    from .approvals import load_approvals

    for approval in load_approvals(repo):
        if approval.approval_id == approval_id and approval.task_id == task_id:
            return approval.waivers
    return []


def _record_merge_escalation(
    repo: Path,
    task: Task,
    artifacts: RunArtifacts,
    reason: str,
    *,
    findings: list[dict] | None = None,
) -> dict:
    decision = artifacts.read_json("decision.json", {}) or {}
    decision.update(
        {
            "task_id": task.id,
            "status": "escalated",
            "reason": reason,
            "human_required": True,
            "merge_status": "blocked",
        }
    )
    if findings:
        decision["findings"] = findings
    artifacts.write_json("decision.json", decision)
    artifacts.update_state(status="escalated", finished_at=utcnow())
    artifacts.append_event("merge_escalated", reason=reason)
    state = artifacts.load_state()
    artifacts.append_index(
        {
            "ts": utcnow(),
            "task_id": task.id,
            "status": "escalated",
            "risk": task.risk,
            "shadow": False,
            "rounds": int(state.get("round") or 0),
            "cost_usd": float(artifacts.cost().get("total_usd", 0.0)),
            "reason": reason,
            "merged_commit": None,
            "run_dir": str(artifacts.run_dir),
        }
    )
    store = TaskStore(repo)
    notes = (task.notes + "\n" if task.notes else "") + (
        f"{date.today().isoformat()}: escalated: {reason}"
    )
    store.save(task.model_copy(update={"notes": notes}), status="escalated")
    outcome = artifacts.read_json("outcome.json", {}) or {}
    outcome.update(
        {
            "task_id": task.id,
            "status": "escalated",
            "decision": decision,
            "run_dir": str(artifacts.run_dir),
        }
    )
    artifacts.write_json("outcome.json", outcome)
    return decision


def merge_task(
    repo: Path,
    task_id: str,
    *,
    policy: DevPolicy | None = None,
) -> dict:
    """Local merge captain: verify approval, rebase, re-gate, merge, attest.

    This is the deterministic last mile. It never edits source; it can only
    fast-forward `main` to a branch whose evidence hash a human approved.
    """
    from .policy import load_policy

    repo = repo.resolve()
    policy = policy or load_policy(repo)
    store = TaskStore(repo)
    task = store.load(task_id)
    artifacts = RunArtifacts(repo, task.id).ensure()
    if task.status == "done":
        attestation = artifacts.read_json("merge-attestation.json", None)
        if attestation:
            return {
                **attestation,
                "status": "done",
                "run_dir": str(artifacts.run_dir),
            }
        raise MergeError(f"{task.id}: task is done but has no merge attestation")
    state = artifacts.load_state()
    path = state.get("worktree")
    if not path or not Path(path).exists():
        raise MergeError(f"{task.id}: no pending worktree to merge")
    worktree = Worktree(
        repo=repo,
        path=Path(path),
        branch=str(state["branch"]),
        base=str(state["base"]),
        task_id=task.id,
    )
    packet = write_review_packet(
        artifacts.run_dir,
        build_review_packet(task, artifacts.run_dir, worktree=worktree, policy=policy),
    )
    approval = read_run_approval(artifacts.run_dir) or latest_approval(repo, task.id)
    if approval is None:
        raise MergeError(
            f"{task.id}: no approval for evidence {packet['evidence_hash']}; "
            "run `econ dev approve` first"
        )
    problems = validate_approval(approval, task=task, packet=packet, policy=policy, repo=repo)
    if problems:
        raise MergeError("approval invalid: " + "; ".join(problems))
    channel = route_channel(task, packet, policy)
    if channel == "pr":
        raise MergeError(
            f"{task.id}: policy routes this task through the PR channel; "
            "use `econ dev pr` and the merge queue"
        )
    lock = FileLock(repo / "runs" / "dev" / ".merge.lock", stale_seconds=3600)
    if not lock.acquire():
        raise MergeError("merge queue is locked by another process")
    try:
        ok, error = worktree.rebase_onto(policy.branch)
        if not ok:
            return _record_merge_escalation(
                repo,
                task,
                artifacts,
                "rebase conflict: " + error,
            )
        report = GateRunner(repo, task, worktree, artifacts, policy).run_full()
        artifacts.write_json("gates-merge.json", report.as_dict())
        approved_gates = {waiver.gate for waiver in approval.waivers}
        failing = [
            gate
            for gate in report.gates
            if (not gate.ok or gate.human_required)
            and gate.name not in approved_gates
        ]
        if failing:
            names = ", ".join(gate.name for gate in failing)
            return _record_merge_escalation(
                repo,
                task,
                artifacts,
                "merge gate failed: " + names,
                findings=_gate_findings(report),
            )
        refreshed = build_review_packet(
            task,
            artifacts.run_dir,
            worktree=worktree,
            policy=policy,
            post_report=report.as_dict(),
        )
        write_review_packet(artifacts.run_dir, refreshed)
        if refreshed["evidence_hash"] != approval.evidence_hash:
            return _record_merge_escalation(
                repo,
                task,
                artifacts,
                "approval is stale: the evidence hash changed after the re-run",
            )
        base = rev_parse(repo, policy.branch)
        merged = merge_ff(repo, worktree.branch, policy.branch)
        attestation = build_attestation(
            task=task,
            merged_commit=merged,
            base=base,
            channel="local",
            full_suite=_full_suite_label(report),
            gate_report_sha256=_gate_report_sha256(report),
            evidence_hash=approval.evidence_hash,
            approval_id=approval.approval_id,
            merged_by="human",
        )
        mark_approval_used(repo, approval, merged_commit=merged)
        decision = artifacts.read_json("decision.json", {}) or {}
        decision["reviewer_split"] = _has_reviewer_split(decision, artifacts)
        artifacts.write_json("decision.json", decision)
        _write_done_state(
            repo, task, artifacts, merged_commit=merged, attestation=attestation
        )
        worktree.remove(delete_branch=True)
        return {
            **attestation.model_dump(mode="json"),
            "status": "done",
            "run_dir": str(artifacts.run_dir),
        }
    except GitError as exc:
        return _record_merge_escalation(
            repo, task, artifacts, f"merge failed: {exc}"
        )
    finally:
        lock.release()


def _has_reviewer_split(decision: dict, artifacts: RunArtifacts) -> bool:
    reviews = decision.get("reviews") or []
    if not reviews:
        from .review import reviewer_payloads

        reviews = reviewer_payloads(artifacts.run_dir, decision)
    verdicts = {str(review.get("verdict")) for review in reviews}
    return "approve" in verdicts and "changes_requested" in verdicts


class DevPipeline:
    def __init__(
        self,
        repo: Path,
        policy: DevPolicy | None = None,
        runner: AgentRunner | None = None,
        *,
        shadow: bool = False,
        auto_merge: bool = True,
        base: str | None = None,
        executor: str = "local",
        budget: BudgetLedger | None = None,
    ):
        from .policy import load_policy
        from .runner import runner_for

        self.repo = repo.resolve()
        self.policy = policy or load_policy(self.repo)
        self.runner = runner or runner_for(self.repo, "auto")
        self.shadow = shadow
        self.auto_merge = auto_merge
        self.base = base or self.policy.branch
        self.executor = executor
        self.budget = budget
        self.store = TaskStore(self.repo)
        specs = getattr(self.runner, "specs", None) or {}
        if not isinstance(specs, dict):
            specs = {spec.name: spec for spec in specs}
        self.step_caps = {name: int(spec.steps) for name, spec in specs.items()}

    # -- public API --------------------------------------------------------
    def run_task(self, task_ref: str | Path, *, merge: bool | None = None) -> Outcome:
        task = self._load(task_ref)
        problems = validate_task(task, self.policy)
        if problems:
            raise ValueError(f"{task.id}: " + "; ".join(problems))
        if task.status != "ready":
            raise ValueError(f"{task.id}: task must be ready, is {task.status}")

        reason = blocking_reason(task, task_index(self.store.all()))
        if reason is not None:
            raise ValueError(
                f"{task.id}: {reason}; dependencies must be done before a run"
            )

        task = task.model_copy(update={"status": "active"})
        self.store.save(task)
        artifacts = RunArtifacts(self.repo, task.id).ensure()
        self.store.freeze(task, artifacts.run_dir)
        artifacts.append_event(
            "task_started",
            risk=task.risk,
            shadow=self.shadow,
            auto_merge=self.auto_merge,
            risk_3_auto=self.policy.auto_merge.allows_risk_3,
            executor=self.executor,
        )

        if task.risk > self.policy.auto_merge.max_risk or (
            task.risk == 3 and not self.policy.auto_merge.allows_risk_3
        ):
            reason = (
                "risk 3 changes the scientific contract and requires human sign-off"
                if task.risk == 3
                else f"risk {task.risk} exceeds auto-merge max "
                f"{self.policy.auto_merge.max_risk}"
            )
            return self._finish(
                task,
                artifacts,
                "escalated",
                {"reason": reason, "human_required": True},
            )

        try:
            outcome = self._execute(task, artifacts)
        except Exception as exc:  # noqa: BLE001
            trace = traceback.format_exc()
            artifacts.append_event(
                "task_error", error=f"{type(exc).__name__}: {exc}", traceback=trace
            )
            artifacts.write_json(
                "error.json",
                {
                    "type": type(exc).__name__,
                    "message": str(exc),
                    "traceback": trace,
                    "state": artifacts.load_state(),
                },
            )
            outcome = self._finish(
                task,
                artifacts,
                "failed",
                {"reason": f"{type(exc).__name__}: {exc}"},
            )
            self._maybe_propose_canary(task, artifacts, outcome)
            return outcome

        if outcome.status == "approved" and not self.shadow:
            if not self.auto_merge:
                outcome = self._escalate(
                    task,
                    artifacts,
                    outcome,
                    "automatic merging is disabled for this run",
                )
            else:
                decision = self._merge_decision(outcome, task)
                outcome.decision["merge_policy"] = decision
                if decision["allowed"]:
                    outcome = self._merge(task, artifacts, outcome, merge=merge)
                else:
                    outcome = self._escalate(
                        task, artifacts, outcome, decision["reason"]
                    )
        elif outcome.status == "approved" and self.shadow:
            outcome = self._finish(
                task,
                artifacts,
                "shadow",
                {**outcome.decision, "reason": "shadow mode: no merge", "shadow": True},
                outcome=outcome,
            )
        self._maybe_propose_canary(task, artifacts, outcome)
        return outcome

    def finalize_merge(self, task_id: str) -> Outcome:
        """Merge a task left in `awaiting_merge` by a parallel worker."""
        task = self.store.load(task_id)
        artifacts = RunArtifacts(self.repo, task.id).ensure()
        state = artifacts.load_state()
        path = state.get("worktree")
        if not path or not Path(path).exists():
            raise RuntimeError(f"{task_id}: no pending worktree to merge")
        worktree = Worktree(
            repo=self.repo,
            path=Path(path),
            branch=state["branch"],
            base=state["base"],
            task_id=task.id,
        )
        decision = artifacts.read_json("decision.json", {}) or {}
        outcome = Outcome(
            task_id=task.id,
            status="approved",
            decision=decision,
            run_dir=artifacts.run_dir,
            worktree=worktree.path,
            branch=worktree.branch,
            commit=worktree.commit_sha(),
            reviews=decision.get("reviews") or [],
            rounds=int(state.get("round", 1)),
            cost_usd=float(artifacts.cost().get("total_usd", 0)),
        )
        decision = self._merge_decision(outcome, task)
        if not decision["allowed"]:
            return self._escalate(task, artifacts, outcome, decision["reason"])
        return self._merge(task, artifacts, outcome, merge=True)

    # -- setup / packets ---------------------------------------------------
    def _maybe_propose_canary(
        self, task: Task, artifacts: RunArtifacts, outcome: Outcome
    ) -> None:
        """Grow the canary suite from real failures.

        A failed run, or an escalation after the round budget was exhausted,
        generates a proposed canary contract for a human to curate and
        promote. Policy escalations inside the budget (dependency sign-off,
        verifier verdicts on round one) are the system working and generate
        nothing. A contract-size overrun is a calibration failure: it is
        skipped because copying the same cap into a canary would reproduce
        the escalation. Canary generation must never break the run it records.
        """
        from .canary import propose_canary_from_task

        if self.shadow or task.source.kind == "canary":
            return
        if outcome.status not in {"failed", "escalated"}:
            return
        # A contract-size overrun is a calibration failure, not a model
        # failure. Copying the same cap into a canary would reproduce the
        # escalation instead of testing behavior.
        findings = outcome.decision.get("findings") or []
        if outcome.status == "escalated" and _only_contract_size_failure(findings):
            return
        reason = str(outcome.decision.get("reason", ""))
        if outcome.status != "failed" and not _is_budget_exhaustion(reason):
            return
        state_round = int(artifacts.load_state().get("round") or 0)
        try:
            path = propose_canary_from_task(
                self.repo,
                task,
                status=outcome.status,
                reason=reason,
                rounds=max(state_round, int(outcome.rounds or 0)),
            )
        except Exception as exc:  # noqa: BLE001
            artifacts.append_event("canary_proposal_failed", error=str(exc))
            return
        if path is not None:
            outcome.decision["canary_proposed"] = str(path)
            artifacts.append_event("canary_proposed", path=str(path))

    def _load(self, task_ref: str | Path) -> Task:
        if isinstance(task_ref, Path) or str(task_ref).endswith(".yaml"):
            return self.store.load_path(Path(task_ref))
        return self.store.load(str(task_ref))

    def _write_task(self, worktree: Worktree, task: Task) -> None:
        dev = worktree.path / ".dev"
        dev.mkdir(parents=True, exist_ok=True)
        (dev / "task.yaml").write_text(
            yaml.safe_dump(
                task.model_dump(mode="json", exclude_none=True), sort_keys=False
            )
        )

    def _write_packet(
        self, worktree: Worktree, task: Task, text: str, *, round_no: int = 1
    ) -> None:
        dev = worktree.path / ".dev"
        dev.mkdir(parents=True, exist_ok=True)
        (dev / "packet.md").write_text(text)
        (dev / "round").write_text(str(round_no))
        out = dev / "out"
        out.mkdir(parents=True, exist_ok=True)
        for path in out.glob("*"):
            if path.is_file():
                path.unlink()

    def _prepare_review(
        self,
        worktree: Worktree,
        task: Task,
        artifacts: RunArtifacts,
        *,
        diff: str | None = None,
    ) -> None:
        review = worktree.path / ".dev" / "review"
        review.mkdir(parents=True, exist_ok=True)
        (review / "diff.patch").write_text(
            diff if diff is not None else worktree.diff(worktree.base)
        )
        (review / "test-report.json").write_text(
            json.dumps(artifacts.read_json("test-report.json", {}), indent=2)
        )
        (review / "task.yaml").write_text(
            yaml.safe_dump(
                task.model_dump(mode="json", exclude_none=True), sort_keys=False
            )
        )
        out = worktree.path / ".dev" / "out"
        out.mkdir(parents=True, exist_ok=True)
        for path in out.glob("*"):
            if path.is_file():
                path.unlink()

    def _prepare_verification(
        self,
        worktree: Worktree,
        task: Task,
        artifacts: RunArtifacts,
        commit: str,
    ) -> Worktree:
        diff = worktree.diff(worktree.base)
        verify = Worktree.create(
            self.repo,
            f"{task.id}-verify",
            base=commit,
        )
        self._write_task(verify, task)
        self._prepare_review(verify, task, artifacts, diff=diff)
        return verify

    # -- agents ------------------------------------------------------------
    def _agent(
        self,
        role: str,
        worktree: Worktree,
        task: Task,
        artifacts: RunArtifacts,
        prompt: str,
        *,
        round_no: int = 1,
        model_override: str | None = None,
    ) -> dict:
        artifacts.append_event("agent_started", role=role, round=round_no)
        spent = float(artifacts.cost().get("total_usd", 0.0))
        remaining = max(0.0, float(task.limits.max_usd) - spent)
        if remaining <= 0:
            raise RuntimeError(
                f"per-task budget exhausted before {role}: "
                f"${spent:.2f} >= ${task.limits.max_usd:.2f}"
            )
        result = self.runner.run(
            role,
            worktree.path,
            prompt,
            timeout=min(task.limits.wall_seconds, self.policy.executor.timeout_s),
            model_override=model_override,
            max_budget_usd=remaining,
        )
        self._record_agent(role, round_no, result, artifacts, task)
        if result.error:
            raise AgentProtocolError(f"{role} failed: {result.error}")
        if result.exit_code != 0 or result.timed_out:
            raise AgentProtocolError(
                f"{role} failed (exit {result.exit_code}, timeout={result.timed_out}): "
                f"{result.stderr[-1200:] or result.stdout[-1200:]}"
            )
        payload = artifacts.archive_role(worktree.path, role)
        if payload is None:
            payload = artifacts.read_json(f"out/{role}.json")
        if payload is None:
            payload = result.json_output()
            if payload is not None:
                artifacts.write_json(f"out/{role}.json", payload)
        if payload is None:
            cap = self.step_caps.get(role)
            if cap is not None and result.steps >= cap:
                raise AgentProtocolError(step_limit_message(role, result.steps, cap))
            raise AgentProtocolError(f"{role} did not produce a JSON artifact")
        artifacts.append_event("agent_finished", role=role, round=round_no)
        return payload

    def _record_agent(
        self,
        role: str,
        round_no: int,
        result: AgentResult,
        artifacts: RunArtifacts,
        task: Task,
    ) -> None:
        artifacts.write_text(f"logs/{role}-r{round_no}.stdout.log", result.stdout)
        artifacts.write_text(f"logs/{role}-r{round_no}.stderr.log", result.stderr)
        if result.request:
            artifacts.write_json(
                f"logs/{role}-r{round_no}.request.json", result.request
            )
        if result.denials:
            artifacts.write_json(
                f"logs/{role}-r{round_no}.denials.json",
                {"denials": result.denials},
            )
        artifacts.add_cost(role, result.cost_usd, result.tokens)
        step = artifacts.add_steps(
            role, round_no, result.steps, self.step_caps.get(role)
        )
        if self.budget is not None:
            self.budget.add(result.cost_usd)
            if self.budget.spent > self.budget.daily_usd:
                raise RuntimeError("daily development budget exhausted")
        total = float(artifacts.cost().get("total_usd", 0.0))
        if total > task.limits.max_usd:
            raise RuntimeError(
                f"per-task budget exhausted: ${total:.2f} > ${task.limits.max_usd:.2f}"
            )
        artifacts.append_event(
            "agent_call",
            role=role,
            round=round_no,
            exit_code=result.exit_code,
            duration_s=result.duration_s,
            cost_usd=result.cost_usd,
            tokens=result.tokens,
            steps=result.steps,
            error=result.error,
            permission_denials=len(result.denials),
            step_limit=step["limit"],
            step_utilization=step["utilization"],
            step_limit_reached=step["limit_reached"],
        )
        if step["limit_reached"]:
            artifacts.append_event(
                "agent_step_limit",
                role=role,
                round=round_no,
                steps=result.steps,
                limit=step["limit"],
            )

    def _budget_section(self, worktree: Worktree, task: Task) -> str:
        """Hard branch-diff budget, visible in the packet the agent reads.

        DEV-0003 failed because a required review fix grew the diff from 314
        to 364 lines against a 320-line cap, and neither the implementer nor
        the reviewer was told how much headroom was left.
        """
        added, deleted = worktree.diff_numstat(worktree.base)
        lines = added + deleted
        changed = len(worktree.changed_files(worktree.base))
        limit_lines = min(
            task.limits.max_diff_lines, self.policy.gates.max_diff_lines
        )
        limit_files = min(
            task.limits.max_changed_files, self.policy.gates.max_changed_files
        )
        remaining_lines = max(0, limit_lines - lines)
        remaining_files = max(0, limit_files - changed)
        return (
            "Diff budget (hard caps for the whole branch diff from base):\n"
            f"- changed lines (added + deleted, tests and templates count): "
            f"{lines} / {limit_lines} ({remaining_lines} left)\n"
            f"- changed files: {changed} / {limit_files} "
            f"({remaining_files} left)\n"
            "A fix that adds lines must keep the total under the cap. Delete "
            "or compact existing code and tests; never weaken or skip an "
            "assertion. If the goal cannot fit, say so instead of exceeding it."
        )

    def _run_implementer(
        self,
        worktree: Worktree,
        task: Task,
        artifacts: RunArtifacts,
        round_no: int,
        findings: list[dict],
    ) -> dict:
        findings_path = worktree.path / ".dev" / "findings.json"
        findings_path.write_text(json.dumps(findings, indent=2))
        packet = (
            f"# Implementation round {round_no}\n\n"
            f"Task: {task.id} — {task.title}\n\n"
            f"Goal:\n{task.goal}\n\n"
            "Acceptance commands:\n"
            + "\n".join(f"- `{cmd}`" for cmd in task.acceptance)
            + "\n\nScope allow: "
            + ", ".join(task.scope.allow)
            + "\nScope deny: "
            + (", ".join(task.scope.deny) or "(none)")
            + "\n\n"
            + self._budget_section(worktree, task)
            + "\n\n"
            "Read `.dev/task.yaml`, `.dev/packet.md`, and `.dev/findings.json`. "
            "Apply the smallest patch that fits the budget. Do not touch "
            "protected paths."
        )
        self._write_packet(worktree, task, packet, round_no=round_no)
        (worktree.path / ".dev" / "findings.json").write_text(
            json.dumps(findings, indent=2)
        )
        payload = self._agent(
            "implementer", worktree, task, artifacts, packet, round_no=round_no
        )
        _require_fields(
            "implementer",
            payload,
            {"role", "summary", "files", "tests_added", "commands", "known_limitations"},
        )
        return payload

    def _run_reviewer(
        self,
        worktree: Worktree,
        task: Task,
        artifacts: RunArtifacts,
        round_no: int,
        *,
        alt: bool = False,
    ) -> dict:
        role = "reviewer_alt" if alt else "reviewer"
        self._prepare_review(worktree, task, artifacts)
        packet = (
            f"# Blind review, round {round_no}\n\n"
            f"Task: {task.id} — {task.title}\n\n"
            "You did not write this patch. Review the diff against the task "
            "acceptance criteria and the test evidence. Return typed findings. "
            "Do not edit source.\n\n"
            + self._budget_section(worktree, task)
            + "\n\nA blocker or major finding that needs new code must fit "
            "the remaining budget. If it cannot, state the size cost and "
            "suggest a smaller fix or splitting the task; do not downgrade a "
            "real finding."
        )
        self._write_packet(worktree, task, packet, round_no=round_no)
        self._prepare_review(worktree, task, artifacts)
        payload = self._agent(role, worktree, task, artifacts, packet, round_no=round_no)
        _require_fields("reviewer", payload, {"role", "verdict", "findings"})
        verdict = payload.get("verdict")
        if verdict not in {"approve", "changes_requested"}:
            raise AgentProtocolError(f"{role} returned invalid verdict: {verdict!r}")
        return payload

    def _run_verifier(
        self,
        worktree: Worktree,
        task: Task,
        artifacts: RunArtifacts,
        round_no: int,
    ) -> dict:
        verify = self._prepare_verification(
            worktree, task, artifacts, worktree.commit_sha()
        )
        packet = (
            f"# Independent verification, round {round_no}\n\n"
            f"Task: {task.id} — {task.title}\n\n"
            "The patch is already applied to this clean worktree. Run the "
            "acceptance commands and try to falsify the change. Do not edit "
            "source or tests."
        )
        self._write_packet(verify, task, packet, round_no=round_no)
        try:
            payload = self._agent(
                "verifier", verify, task, artifacts, packet, round_no=round_no
            )
        finally:
            verify.remove(delete_branch=True)
        _require_fields("verifier", payload, {"role", "verdict", "checks"})
        verdict = payload.get("verdict")
        if verdict not in {"pass", "fail"}:
            raise AgentProtocolError(f"verifier returned invalid verdict: {verdict!r}")
        return payload

    def _science_guard_blocks(self, task: Task) -> bool:
        """Whether a guard verdict is a hard stop.

        For a risk-3 task under the explicit experiment override, the guard's
        findings are recorded but do not stop the run. Risk 0-2 and risk 3 with
        the safety switches restored keep the original hard block.
        """
        return not (task.risk == 3 and self.policy.auto_merge.allows_risk_3)

    def _run_science_guard(
        self,
        worktree: Worktree,
        task: Task,
        artifacts: RunArtifacts,
        round_no: int,
    ) -> dict:
        if task.risk == 3 and self.policy.auto_merge.allows_risk_3:
            boundary = (
                "Risk-3 auto-merge is enabled for this run. A protected path is "
                "expected and is advisory. Block only a changed lockbox, "
                "modified registry history, a deleted lockbox, or a weakened "
                "validation/evaluation rule."
            )
        else:
            boundary = (
                "A protected path or any weakening of the validation/lockbox/"
                "registry rules is a block."
            )
        packet = (
            f"# Scientific integrity review, round {round_no}\n\n"
            f"Task: {task.id} — {task.title}\n\n"
            f"Check protected paths and the scientific contract. {boundary}"
        )
        self._write_packet(worktree, task, packet, round_no=round_no)
        payload = self._agent(
            "science_guard", worktree, task, artifacts, packet, round_no=round_no
        )
        _require_fields(
            "science_guard", payload, {"role", "verdict", "checks", "findings"}
        )
        if payload.get("verdict") not in {"clear", "block"}:
            raise AgentProtocolError("science guard returned invalid verdict")
        return payload

    def _run_reproducer(
        self,
        worktree: Worktree,
        task: Task,
        artifacts: RunArtifacts,
    ) -> dict:
        packet = (
            "# Bug reproduction\n\n"
            f"Task: {task.id} — {task.title}\n\n"
            "Write the minimal failing test that reproduces the reported bug. "
            "Do not fix it. Report the test file, the failing command, and the "
            "observed failure."
        )
        self._write_packet(worktree, task, packet, round_no=0)
        payload = self._agent(
            "reproducer", worktree, task, artifacts, packet, round_no=0
        )
        _require_fields(
            "reproducer",
            payload,
            {"role", "reproduced", "test_file", "failing_command", "observed_failure"},
        )
        return payload

    # -- main loop ---------------------------------------------------------
    def _execute(self, task: Task, artifacts: RunArtifacts) -> Outcome:
        started = time.time()
        worktree = Worktree.create(self.repo, task.id, base=self.base)
        artifacts.update_state(
            worktree=str(worktree.path),
            branch=worktree.branch,
            base=worktree.base,
            status="active",
            started_at=utcnow(),
        )
        artifacts.append_event(
            "worktree_created", path=str(worktree.path), branch=worktree.branch
        )
        self._write_task(worktree, task)
        self._write_packet(
            worktree,
            task,
            f"# Task {task.id}\n\n{task.goal}\n\nAcceptance:\n"
            + "\n".join(f"- `{c}`" for c in task.acceptance),
        )

        try:
            if task.risk >= 2:
                lead = self._agent(
                    "lead",
                    worktree,
                    task,
                    artifacts,
                    "Produce a short plan for this task. Do not edit code.",
                )
                _require_fields("lead", lead, {"role", "plan", "escalate"})
                if lead.get("escalate"):
                    outcome = Outcome(
                        task_id=task.id,
                        status="escalated",
                        decision={
                            "reason": lead.get("reason") or "lead escalated the task",
                            "risk": task.risk,
                        },
                        run_dir=artifacts.run_dir,
                        worktree=worktree.path,
                        branch=worktree.branch,
                    )
                    return self._escalate(
                        task, artifacts, outcome, outcome.decision["reason"]
                    )

                architect = self._agent(
                    "architect",
                    worktree,
                    task,
                    artifacts,
                    "Produce the design and test plan. Do not edit code.",
                )
                _require_fields(
                    "architect", architect, {"role", "design", "files", "test_plan"}
                )
                artifacts.write_json("out/architect.json", architect)

            if task.risk < 2 and task.source.kind == "bug":
                # Prove the bug before fixing it: no failing test, no patch.
                repro = self._run_reproducer(worktree, task, artifacts)
                artifacts.write_json("out/reproducer.json", repro)
                if not repro.get("reproduced"):
                    reason = (
                        "bug not reproduced before the fix: "
                        + str(repro.get("observed_failure") or "no failing test")
                    )
                    return self._escalate(
                        task,
                        artifacts,
                        Outcome(
                            task_id=task.id,
                            status="escalated",
                            decision={"reason": reason},
                            run_dir=artifacts.run_dir,
                            worktree=worktree.path,
                            branch=worktree.branch,
                        ),
                        reason,
                    )

            findings: list[dict] = []
            reviews: list[dict] = []
            verifier: dict | None = None
            gate_report: GateReport | None = None
            commit: str | None = None
            last_failure = ""
            max_reviews = min(
                task.limits.max_review_rounds,
                self.policy.budget.max_review_rounds,
            )
            # A pre-gate failure is a mechanical repair, not a review. Give it
            # its own bounded attempts so it cannot consume the second review.
            max_attempts = max_reviews + self.policy.budget.max_repair_rounds
            review_rounds = 0
            round_no = 0

            def stop(reason: str, *, findings: list[dict] | None = None) -> Outcome:
                decision: dict = {"reason": reason}
                if findings:
                    decision["findings"] = findings
                return self._escalate(
                    task,
                    artifacts,
                    Outcome(
                        task_id=task.id,
                        status="escalated",
                        decision=decision,
                        run_dir=artifacts.run_dir,
                        worktree=worktree.path,
                        branch=worktree.branch,
                        commit=commit,
                        reviews=list(reviews),
                        rounds=round_no,
                        cost_usd=float(
                            artifacts.cost().get("total_usd", 0.0)
                        ),
                    ),
                    reason,
                )

            for round_no in range(1, max_attempts + 1):
                artifacts.append_event("round_started", round=round_no)
                artifacts.update_state(
                    round=round_no, review_rounds=review_rounds
                )
                self._run_implementer(worktree, task, artifacts, round_no, findings)
                commit = worktree.commit_all(
                    f"dev({task.id}): round {round_no} implementation"
                )
                if not commit:
                    findings = [
                        {
                            "severity": "blocker",
                            "issue": "implementer produced no changes",
                            "suggestion": "make the smallest change that satisfies the task",
                        }
                    ]
                    reason = "implementer produced no changes"
                    if last_failure:
                        reason += f"; previous failure: {last_failure}"
                    if round_no >= max_attempts:
                        return stop(reason)
                    continue

                artifacts.write_text(
                    "patch.diff", worktree.diff(worktree.base)
                )
                artifacts.update_state(round=round_no, commit=commit)
                gate_report = GateRunner(
                    self.repo, task, worktree, artifacts, self.policy
                ).run_pre()
                artifacts.write_json("gates-pre.json", gate_report.as_dict())
                if gate_report.human_required:
                    reason = "gate requires human review: " + ", ".join(
                        g.name for g in gate_report.human_required
                    )
                    return stop(reason)
                if gate_report.blocking_failures:
                    findings = _gate_findings(gate_report)
                    last_failure = "pre gates failed: " + ", ".join(
                        g.name for g in gate_report.blocking_failures
                    )
                    artifacts.write_json("findings.json", findings)
                    if round_no >= max_attempts:
                        names = ", ".join(
                            g.name for g in gate_report.blocking_failures
                        )
                        return stop(
                            f"pre gates did not pass after {round_no} "
                            f"attempt(s) ({review_rounds}/{max_reviews} review "
                            f"round(s) used): {names}",
                            findings=findings,
                        )
                    continue

                required_reviews = self.policy.auto_merge.reviewers.get(task.risk, 1)
                review_rounds += 1
                reviews = []
                blocked = False
                for index in range(required_reviews):
                    review = self._run_reviewer(
                        worktree, task, artifacts, round_no, alt=index > 0
                    )
                    reviews.append(review)
                    artifacts.write_json(
                        f"out/review-{round_no}-{index + 1}.json", review
                    )
                    if review.get("verdict") != "approve":
                        findings = _review_findings(review)
                        artifacts.write_json("findings.json", findings)
                        last_failure = "review requested changes"
                        blocked = True
                        break
                if blocked:
                    if (
                        review_rounds >= max_reviews
                        or round_no >= max_attempts
                    ):
                        return stop(
                            f"review requested changes after {review_rounds} "
                            f"review round(s) and {round_no} attempt(s)",
                            findings=findings,
                        )
                    continue

                verifier = self._run_verifier(worktree, task, artifacts, round_no)
                artifacts.write_json("out/verifier.json", verifier)
                if verifier.get("verdict") != "pass":
                    findings = _review_findings(verifier)
                    artifacts.write_json("findings.json", findings)
                    last_failure = "verifier rejected the patch"
                    if (
                        review_rounds >= max_reviews
                        or round_no >= max_attempts
                    ):
                        return stop(
                            f"verifier rejected the patch after "
                            f"{review_rounds} review round(s) and "
                            f"{round_no} attempt(s)",
                            findings=findings,
                        )
                    continue

                gate_report = GateRunner(
                    self.repo, task, worktree, artifacts, self.policy
                ).run_post()
                artifacts.write_json("gates-post.json", gate_report.as_dict())
                if gate_report.human_required:
                    reason = "post gate requires human review: " + ", ".join(
                        g.name for g in gate_report.human_required
                    )
                    return stop(reason, findings=_gate_findings(gate_report))
                if gate_report.blocking_failures:
                    findings = _gate_findings(gate_report)
                    last_failure = "post gates failed: " + ", ".join(
                        g.name for g in gate_report.blocking_failures
                    )
                    artifacts.write_json("findings.json", findings)
                    if round_no >= max_attempts:
                        names = ", ".join(
                            g.name for g in gate_report.blocking_failures
                        )
                        return stop(
                            f"post gates did not pass after {round_no} "
                            f"attempt(s) ({review_rounds}/{max_reviews} review "
                            f"round(s) used): {names}",
                            findings=findings,
                        )
                    continue

                if task.risk >= 2:
                    guard = self._run_science_guard(
                        worktree, task, artifacts, round_no
                    )
                    artifacts.write_json("out/science_guard.json", guard)
                    if guard.get("verdict") != "clear":
                        if self._science_guard_blocks(task):
                            return stop(
                                "science guard blocked the patch",
                                findings=_review_findings(guard),
                            )
                        artifacts.append_event(
                            "science_guard_advisory",
                            round=round_no,
                            verdict=guard.get("verdict"),
                            note=(
                                "risk 3 auto-merge: guard findings were "
                                "recorded but do not block"
                            ),
                        )

                artifacts.append_event(
                    "round_approved",
                    round=round_no,
                    review_rounds=review_rounds,
                    commit=commit,
                )
                decision = {
                    "status": "approved",
                    "risk": task.risk,
                    "rounds": round_no,
                    "review_rounds": review_rounds,
                    "commit": commit,
                    "branch": worktree.branch,
                    "changed_files": worktree.changed_files(worktree.base),
                    "diff_lines": sum(worktree.diff_numstat(worktree.base)),
                    "reviews": reviews,
                    "verifier": verifier,
                    "science_guard": artifacts.read_json("out/science_guard.json"),
                    "gates": gate_report.as_dict(),
                    "pre_gates": artifacts.read_json("gates-pre.json", {}),
                    "cost_usd": artifacts.cost().get("total_usd", 0.0),
                    "duration_s": round(time.time() - started, 1),
                }
                return Outcome(
                    task_id=task.id,
                    status="approved",
                    decision=decision,
                    run_dir=artifacts.run_dir,
                    worktree=worktree.path,
                    branch=worktree.branch,
                    commit=commit,
                    reviews=reviews,
                    rounds=round_no,
                    cost_usd=float(decision["cost_usd"]),
                )
            raise RuntimeError(
                "pipeline exhausted attempts without a terminal state"
            )
        except Exception:
            artifacts.append_event("worktree_kept_for_debug", path=str(worktree.path))
            raise

    # -- decision / merge --------------------------------------------------
    def _merge_decision(
        self,
        outcome: Outcome,
        task: Task,
        *,
        approval: Approval | None = None,
        packet: dict | None = None,
    ) -> dict:
        decision = outcome.decision
        if task.risk > self.policy.auto_merge.max_risk:
            return {
                "allowed": False,
                "reason": f"risk {task.risk} exceeds auto-merge max "
                f"{self.policy.auto_merge.max_risk}",
            }
        if task.risk == 3 and not self.policy.auto_merge.allows_risk_3:
            return {"allowed": False, "reason": "risk 3 requires human sign-off"}
        if task.risk == 3 and self.policy.auto_merge.risk_3_merge == "pr":
            return {
                "allowed": False,
                "reason": "risk 3 merge requires a GitHub PR and human approval",
            }
        if decision.get("human_required"):
            return {"allowed": False, "reason": "a gate requires human review"}
        changed = len(decision.get("changed_files") or [])
        lines = int(decision.get("diff_lines") or 0)
        if task.risk == 2:
            if changed > self.policy.auto_merge.risk_2_max_changed_files:
                return {
                    "allowed": False,
                    "reason": f"risk 2 changed {changed} files; limit is "
                    f"{self.policy.auto_merge.risk_2_max_changed_files}",
                }
            if lines > self.policy.auto_merge.risk_2_max_diff_lines:
                return {
                    "allowed": False,
                    "reason": f"risk 2 changed {lines} lines; limit is "
                    f"{self.policy.auto_merge.risk_2_max_diff_lines}",
                }
        required = self.policy.auto_merge.reviewers.get(task.risk, 1)
        approvals = sum(
            1 for review in outcome.reviews if review.get("verdict") == "approve"
        )
        if approvals < required:
            return {
                "allowed": False,
                "reason": f"{approvals} approve review(s); {required} required",
            }
        approved_gates: set[str] = set()
        if approval is not None and packet is not None:
            problems = validate_approval(
                approval, task=task, packet=packet, policy=self.policy
            )
            if problems:
                return {
                    "allowed": False,
                    "reason": "approval invalid: " + "; ".join(problems),
                }
            approved_gates = {waiver.gate for waiver in approval.waivers}
        for gate_key in ("pre_gates", "gates"):
            gate_info = decision.get(gate_key) or {}
            if not gate_info:
                return {
                    "allowed": False,
                    "reason": f"missing {gate_key} evidence",
                }
            failing = {
                str(gate.get("name"))
                for gate in gate_info.get("gates") or []
                if not gate.get("ok") or gate.get("human_required")
            }
            if failing and not failing <= approved_gates:
                remaining = ", ".join(sorted(failing - approved_gates))
                return {
                    "allowed": False,
                    "reason": f"{gate_key} do not allow auto-merge: {remaining}",
                }
        return {"allowed": True, "reason": "policy allows auto-merge"}

    def _merge(
        self,
        task: Task,
        artifacts: RunArtifacts,
        outcome: Outcome,
        *,
        merge: bool | None,
    ) -> Outcome:
        if merge is False:
            artifacts.update_state(status="awaiting_merge")
            artifacts.write_json("decision.json", outcome.decision)
            artifacts.append_event("awaiting_merge", commit=outcome.commit)
            outcome.status = "awaiting_merge"
            return outcome

        lock = FileLock(self.repo / "runs" / "dev" / ".merge.lock", stale_seconds=3600)
        if not lock.acquire():
            return self._escalate(
                task, artifacts, outcome, "merge queue is locked by another process"
            )
        try:
            worktree = Worktree(
                repo=self.repo,
                path=Path(outcome.worktree),
                branch=outcome.branch or "",
                base=outcome.decision.get("base", self.base),
                task_id=task.id,
            )
            ok, error = worktree.rebase_onto(self.policy.branch)
            if not ok:
                return self._escalate(
                    task,
                    artifacts,
                    outcome,
                    "rebase conflict: " + error,
                )
            report = GateRunner(
                self.repo, task, worktree, artifacts, self.policy
            ).run_full()
            artifacts.write_json("gates-merge.json", report.as_dict())
            if report.blocking_failures or report.human_required:
                reasons = ", ".join(
                    g.name for g in report.blocking_failures + report.human_required
                )
                return self._escalate(
                    task,
                    artifacts,
                    outcome,
                    "merge gate failed: " + reasons,
                )
            packet = write_review_packet(
                artifacts.run_dir,
                build_review_packet(
                    task,
                    artifacts.run_dir,
                    worktree=worktree,
                    policy=self.policy,
                    post_report=report.as_dict(),
                ),
            )
            base = rev_parse(self.repo, self.policy.branch)
            merged = merge_ff(self.repo, worktree.branch, self.policy.branch)
            attestation = build_attestation(
                task=task,
                merged_commit=merged,
                base=base,
                channel="local",
                full_suite=_full_suite_label(report),
                gate_report_sha256=_gate_report_sha256(report),
                evidence_hash=packet["evidence_hash"],
                merged_by="econ-dev-bot",
            )
            artifacts.write_json(
                "merge-attestation.json", attestation.model_dump(mode="json")
            )
            artifacts.append_event(
                "merged", branch=worktree.branch, commit=merged
            )
            outcome.decision["merged_commit"] = merged
            outcome.decision["merge_status"] = "merged"
            outcome.decision["merge_channel"] = "local"
            outcome.decision["evidence_hash"] = packet["evidence_hash"]
            outcome.decision["reviewer_split"] = _has_reviewer_split(
                outcome.decision, artifacts
            )
            worktree.remove(delete_branch=True)
            outcome.worktree = None
            return self._finish(task, artifacts, "done", outcome.decision, outcome=outcome)
        except GitError as exc:
            return self._escalate(task, artifacts, outcome, f"merge failed: {exc}")
        finally:
            lock.release()

    # -- terminal states ---------------------------------------------------
    def _escalate(
        self,
        task: Task,
        artifacts: RunArtifacts,
        outcome: Outcome,
        reason: str,
    ) -> Outcome:
        outcome.decision["status"] = "escalated"
        outcome.decision["reason"] = reason
        outcome.decision["human_required"] = True
        return self._finish(
            task, artifacts, "escalated", outcome.decision, outcome=outcome
        )

    def _finish(
        self,
        task: Task,
        artifacts: RunArtifacts,
        status: str,
        decision: dict,
        *,
        outcome: Outcome | None = None,
    ) -> Outcome:
        decision = {
            **decision,
            "task_id": task.id,
            "status": status,
            "risk": task.risk,
            "shadow": self.shadow,
            "finished_at": utcnow(),
            "run_dir": str(artifacts.run_dir),
        }
        if outcome is not None:
            decision.setdefault("rounds", outcome.rounds)
            if outcome.commit:
                decision.setdefault("commit", outcome.commit)
            if outcome.reviews:
                decision.setdefault("reviews", outcome.reviews)
        artifacts.write_json("decision.json", decision)
        artifacts.append_event("task_finished", status=status, decision=decision)
        steps = artifacts.steps()
        artifacts.append_index(
            {
                "ts": utcnow(),
                "task_id": task.id,
                "status": status,
                "risk": task.risk,
                "shadow": self.shadow,
                "rounds": outcome.rounds if outcome else 0,
                "cost_usd": outcome.cost_usd if outcome else 0.0,
                "step_limit_reached": bool(steps.get("limit_reached")),
                "max_step_utilization": float(steps.get("max_utilization", 0.0)),
                "reason": decision.get("reason", ""),
                "merged_commit": decision.get("merged_commit"),
                "channel": decision.get("merge_channel"),
                "pr_number": decision.get("pr_number"),
                "merged_at": decision.get("merged_at"),
                "started_at": artifacts.load_state().get("started_at"),
                "waivers": [
                    str(waiver.get("gate"))
                    for waiver in decision.get("waivers") or []
                    if isinstance(waiver, dict)
                ],
                "reviewer_split": bool(decision.get("reviewer_split")),
                "rolled_back": False,
                "run_dir": str(artifacts.run_dir),
            }
        )
        if artifacts.state_path.exists():
            artifacts.update_state(
                status=status, finished_at=decision["finished_at"]
            )
        updated = task.model_copy(
            update={
                "status": status,
                "notes": (task.notes + "\n" if task.notes else "")
                + f"{date.today().isoformat()}: {status}: {decision.get('reason', '')}",
            }
        )
        self.store.save(updated, status=status)
        if outcome is None:
            outcome = Outcome(
                task_id=task.id,
                status=status,
                decision=decision,
                run_dir=artifacts.run_dir,
            )
        else:
            outcome.status = status
            outcome.decision = decision
        artifacts.write_json("outcome.json", outcome.as_dict())
        return outcome

    # -- introspection -----------------------------------------------------
    def status(self) -> dict:
        return {
            "repo": str(self.repo),
            "branch": self.base,
            "policy": {
                "max_auto_risk": self.policy.auto_merge.max_risk,
                "protected": self.policy.protected,
            },
            "tasks": {
                "ready": [t.id for t in self.store.ready()],
            },
            "worktrees": [
                worktree_status(p)
                for p in sorted(worktrees_root(self.repo).glob("*"))
                if p.is_dir()
            ],
        }
