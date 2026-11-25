from __future__ import annotations

from pathlib import Path

from econ.dev.gates import GateRunner
from econ.dev.models import Scope
from econ.dev.pipeline import DevPipeline, Outcome
from econ.dev.policy import DevPolicy
from econ.dev.runner import FakeRunner
from econ.dev.workspace import worktrees_root

from dev_support import add_task, default_policy, demo_task, make_repo, run_task


class FakeWorktree:
    """Minimal worktree surface for the path-based gates."""

    base = "base"

    def __init__(self, files: list[str]):
        self.files = files

    def changed_files(self, base: str | None = None) -> list[str]:
        return list(self.files)

    def diff(self, base: str | None = None, *, binary: bool = True) -> str:
        return ""


def _experiment_policy() -> DevPolicy:
    policy = default_policy()
    policy.auto_merge.max_risk = 3
    policy.auto_merge.risk_3 = "auto"
    policy.auto_merge.reviewers[3] = 2
    return policy


def _risk_three_task():
    task = demo_task().model_copy(
        update={
            "risk": 3,
            "demo": None,
            "scope": Scope(allow=["specs/new_keynesian.yaml"]),
        }
    )
    return task


def _approved_outcome(repo: Path) -> Outcome:
    reviews = [{"verdict": "approve"}, {"verdict": "approve"}]
    return Outcome(
        task_id="DEV-0001",
        status="approved",
        decision={
            "changed_files": [],
            "diff_lines": 0,
            "reviews": reviews,
            "pre_gates": {"ok": True, "human_required": []},
            "gates": {"ok": True, "human_required": []},
        },
        run_dir=repo / "runs" / "dev" / "tasks" / "DEV-0001",
        reviews=reviews,
    )


def test_risk_three_requires_both_switches():
    policy = DevPolicy()
    assert policy.auto_merge.allows_risk_3 is False

    policy.auto_merge.max_risk = 3
    assert policy.auto_merge.allows_risk_3 is False

    policy.auto_merge.risk_3 = "auto"
    assert policy.auto_merge.allows_risk_3 is True

    policy.auto_merge.max_risk = 2
    assert policy.auto_merge.allows_risk_3 is False


def test_merge_decision_allows_risk_three_only_when_enabled(tmp_path):
    repo = make_repo(tmp_path / "repo")
    policy = _experiment_policy()
    pipeline = DevPipeline(repo, policy, runner=FakeRunner(repo))
    task = _risk_three_task()
    outcome = _approved_outcome(repo)

    # The experiment lets the pipeline run risk 3, not merge it locally.
    assert pipeline._merge_decision(outcome, task)["allowed"] is False
    assert "GitHub PR" in pipeline._merge_decision(outcome, task)["reason"]

    policy.auto_merge.risk_3_merge = "local"
    assert pipeline._merge_decision(outcome, task)["allowed"] is True

    policy.auto_merge.risk_3 = "human"
    assert pipeline._merge_decision(outcome, task)["allowed"] is False

    policy.auto_merge.risk_3 = "auto"
    policy.auto_merge.max_risk = 2
    assert pipeline._merge_decision(outcome, task)["allowed"] is False


def test_protected_and_critical_are_advisory_for_risk_three(tmp_path):
    repo = make_repo(tmp_path / "repo")
    policy = _experiment_policy()
    task = _risk_three_task()

    protected = GateRunner(
        repo, task, FakeWorktree(["specs/new_keynesian.yaml"]), None, policy
    ).gate_protected()
    assert protected.ok is True
    assert protected.blocking is False
    assert protected.human_required is False
    assert protected.evidence["risk_3_auto"] is True

    critical = GateRunner(
        repo, task, FakeWorktree(["src/econ/dev/pipeline.py"]), None, policy
    ).gate_critical()
    assert critical.ok is True
    assert critical.blocking is False
    assert critical.human_required is False

    # A risk-2 task keeps the original human gate even with the same policy.
    risk_two = demo_task(risk=2)
    protected_two = GateRunner(
        repo, risk_two, FakeWorktree(["specs/new_keynesian.yaml"]), None, policy
    ).gate_protected()
    assert protected_two.ok is False
    assert protected_two.human_required is True


def test_dependency_change_still_requires_human_for_risk_three(tmp_path):
    repo = make_repo(tmp_path / "repo")
    policy = _experiment_policy()
    gate = GateRunner(
        repo, _risk_three_task(), FakeWorktree(["pyproject.toml"]), None, policy
    ).gate_dependencies()
    assert gate.blocking is False
    assert gate.human_required is True


def test_science_guard_block_is_advisory_for_risk_three(tmp_path):
    repo = make_repo(tmp_path / "repo")
    policy = _experiment_policy()
    pipeline = DevPipeline(repo, policy, runner=FakeRunner(repo))

    assert pipeline._science_guard_blocks(_risk_three_task()) is False
    assert pipeline._science_guard_blocks(demo_task(risk=2)) is True

    policy.auto_merge.risk_3 = "human"
    assert pipeline._science_guard_blocks(_risk_three_task()) is True


def test_risk_three_enters_the_worktree_when_enabled(tmp_path):
    repo = make_repo(tmp_path / "repo")
    add_task(repo, _risk_three_task())
    outcome = run_task(repo, "DEV-0001", policy=_experiment_policy())

    # The old short-circuit is gone: the task reached the pipeline and failed
    # on the demo contract's empty patch instead of being escalated up front.
    assert outcome.status == "escalated"
    assert "scientific contract" not in outcome.decision["reason"]
    assert worktrees_root(repo).exists()
    events = (repo / "runs" / "dev" / "tasks" / "DEV-0001" / "events.jsonl").read_text()
    assert '"risk_3_auto": true' in events
