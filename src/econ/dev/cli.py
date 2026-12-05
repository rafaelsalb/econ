from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from .. import config
from . import view
from .approvals import ApprovalError, create_approval
from .artifacts import RunArtifacts, write_json
from .canary import run_canaries, run_smoke, validate_canaries
from .deps import blocked_tasks, pending_dependency_problems
from .locks import PauseSwitch
from .maintenance import run_maintenance
from .models import Task, limit_warnings, validate_task
from .pipeline import DevPipeline, MergeError, merge_task
from .policy import load_policy, policy_path
from .pr import PRError, publish_pr
from .pr_sync import SyncError, sync_pr
from .release import release, read_version
from .report import dashboard_markdown, daily_digest, metrics, write_dashboard
from .review import (
    build_review_packet,
    render_packet_markdown,
    write_review_packet,
)
from .runner import runner_for
from .scheduler import DevScheduler
from .sync import GitHubSyncError, sync_pull, sync_push
from .tasks import TaskStore, new_task_payload, promote_task
from .workspace import Worktree, current_branch, is_clean


def _json(payload) -> None:
    print(json.dumps(payload, indent=2, default=str))


def _repo() -> Path:
    return config.ROOT


def _store() -> TaskStore:
    store = TaskStore(_repo())
    store.ensure()
    return store


def add_parser(subparsers: argparse._SubParsersAction) -> None:
    p = subparsers.add_parser(
        "dev", help="multi-agent development pipeline and scheduler"
    )
    sp = p.add_subparsers(dest="dev_action", required=True)

    agents = sp.add_parser("agents", help="render and validate the development roster")
    agents.add_argument("action", choices=["render", "check", "list", "validate"])

    validate = sp.add_parser("validate", help="validate task contracts")
    validate.add_argument("task", nargs="?", help="task id or YAML path")
    validate.add_argument("--all", action="store_true", help="validate every task")
    validate.add_argument("--canaries", action="store_true", help="also validate canaries")

    listing = sp.add_parser("list", help="list task contracts")
    listing.add_argument("--json", action="store_true")

    run = sp.add_parser("run", help="run one task through the full pipeline")
    run.add_argument("--task", required=True)
    run.add_argument("--shadow", action="store_true", help="run without merging")
    run.add_argument("--no-auto-merge", action="store_true")
    run.add_argument("--fake", action="store_true", help="use the deterministic fake runner")
    run.add_argument(
        "--runner",
        choices=["auto", "opencode", "claude"],
        default="auto",
        help="agent runtime; auto follows config/dev_agents.yaml",
    )
    run.add_argument("--executor", choices=["local", "docker"], default="local")
    run.add_argument("--base", default=None)
    run.add_argument("--json", action="store_true")

    daemon = sp.add_parser("daemon", help="run the autonomous scheduler")
    daemon.add_argument("--once", action="store_true")
    daemon.add_argument("--max-parallel", type=int, default=1)
    daemon.add_argument("--max-tasks", type=int, default=None)
    daemon.add_argument("--daily-budget", type=float, default=None)
    daemon.add_argument("--sleep", type=int, default=60)
    daemon.add_argument("--fake", action="store_true")
    daemon.add_argument(
        "--runner",
        choices=["auto", "opencode", "claude"],
        default="auto",
        help="agent runtime; auto follows config/dev_agents.yaml",
    )
    daemon.add_argument("--shadow", action="store_true")
    daemon.add_argument("--no-auto-merge", action="store_true")
    daemon.add_argument("--executor", choices=["local", "docker"], default="local")
    daemon.add_argument("--sync", action="store_true", help="import dev:ready issues each tick")

    status = sp.add_parser("status", help="show scheduler and queue status")
    status.add_argument("--json", action="store_true")

    show = sp.add_parser("show", help="explain one run from its artifacts (read-only)")
    show.add_argument("task", help="task id")
    show.add_argument("--json", action="store_true")

    watch = sp.add_parser("watch", help="follow in-flight runs (read-only)")
    watch.add_argument("task", nargs="?", help="task id; default: every active task")
    watch.add_argument("--once", action="store_true")
    watch.add_argument("--interval", type=float, default=2.0)
    watch.add_argument("--json", action="store_true", help="one JSON object per tick")

    pause = sp.add_parser("pause", help="pause the scheduler")
    pause.add_argument("--reason", default="")
    resume = sp.add_parser("resume", help="resume the scheduler")

    report = sp.add_parser("report", help="write the development dashboard")
    report.add_argument("--write", action="store_true")
    report.add_argument("--json", action="store_true")
    report.add_argument("--digest", action="store_true")
    report.add_argument("--days", type=int, default=1)

    sync = sp.add_parser("sync", help="sync task contracts with GitHub issues")
    sync.add_argument("--pull", action="store_true")
    sync.add_argument("--push", action="store_true")
    sync.add_argument("--promote", action="store_true")
    sync.add_argument("--no-promote", action="store_true")
    sync.add_argument("--label", default=None)

    canary = sp.add_parser("canary", help="validate or run the held-out canaries")
    canary.add_argument("--validate", action="store_true")
    canary.add_argument("--run", action="store_true")
    canary.add_argument("--only", default=None)
    canary.add_argument("--keep", action="store_true")
    canary.add_argument("--fake", action="store_true", default=True)
    canary.add_argument(
        "--promote",
        default=None,
        metavar="ID",
        help="human step: promote a generated canary into the suite",
    )

    smoke = sp.add_parser("smoke", help="end-to-end fake-agent pipeline smoke test")
    smoke.add_argument("--keep", action="store_true")

    rel = sp.add_parser("release", help="deterministic version bump, changelog and tag")
    rel.add_argument("--bump", choices=["patch", "minor", "major"], default="patch")
    rel.add_argument("--dry-run", action="store_true")
    rel.add_argument("--message", default=None)
    rel.add_argument("--skip-check", action="store_true")
    rel.add_argument("--allow-dirty", action="store_true")

    doctor = sp.add_parser("doctor", help="check the local development environment")

    new = sp.add_parser("new", help="create a proposed task contract")
    new.add_argument("--title", required=True)
    new.add_argument("--goal", required=True)
    new.add_argument("--acceptance", action="append", required=True)
    new.add_argument("--allow", action="append", required=True)
    new.add_argument("--risk", type=int, choices=[0, 1, 2, 3], default=1)
    new.add_argument("--priority", type=int, default=50)
    new.add_argument(
        "--depends-on",
        action="append",
        default=[],
        metavar="ID",
        help="task id that must be done before this one can run (repeatable)",
    )
    new.add_argument("--json", action="store_true")

    promote = sp.add_parser(
        "promote", help="validate a proposed contract and move it to tasks/ready"
    )
    promote.add_argument("task", help="task id or YAML path")
    promote.add_argument("--json", action="store_true")

    maintenance = sp.add_parser(
        "maintenance", help="run the deterministic maintenance gate and digest"
    )
    maintenance.add_argument("--create-issue", action="store_true")
    maintenance.add_argument("--skip-tests", action="store_true")
    maintenance.add_argument("--json", action="store_true")

    review = sp.add_parser(
        "review", help="build the deterministic merge-review packet"
    )
    review.add_argument("task", help="task id")
    review.add_argument("--json", action="store_true")
    review.add_argument("--format", choices=["json", "markdown"], default=None)

    approve = sp.add_parser(
        "approve", help="record a scoped human approval for a review packet"
    )
    approve.add_argument("task", help="task id")
    approve.add_argument("--evidence", required=True, help="evidence hash")
    approve.add_argument(
        "--waive",
        action="append",
        default=[],
        metavar="GATE",
        help="waive a requested gate (repeatable)",
    )
    approve.add_argument("--reason", default="", help="approval and waiver reason")
    approve.add_argument(
        "--decision",
        choices=["merge", "merge_with_waiver", "reject", "requeue"],
        default=None,
    )
    approve.add_argument(
        "--approver",
        default=None,
        help="human identity; defaults to ECON_APPROVER or git user.email",
    )
    approve.add_argument("--ttl-hours", type=int, default=None)
    approve.add_argument("--json", action="store_true")

    merge = sp.add_parser(
        "merge", help="run the local merge captain for an approved task"
    )
    merge.add_argument("task", help="task id")
    merge.add_argument("--json", action="store_true")

    pr = sp.add_parser("pr", help="push the branch and open/update a GitHub PR")
    pr.add_argument("task", help="task id")
    pr.add_argument("--dry-run", action="store_true", help="render the PR locally")
    pr.add_argument("--base", default=None)
    pr.add_argument("--json", action="store_true")

    syncpr = sp.add_parser(
        "sync-pr", help="reconcile merged/closed/open PRs into local state"
    )
    syncpr.add_argument("pr_number", nargs="?", type=int, help="PR number")
    syncpr.add_argument("--all", action="store_true")
    syncpr.add_argument("--repo", default=None, help="repository root")
    syncpr.add_argument("--pull", action="store_true")
    syncpr.add_argument("--json", action="store_true")

    publish_p = sp.add_parser(
        "publish",
        help="commit state files and push, gating any source change first",
    )
    publish_p.add_argument("--follow-tags", action="store_true")

    p.set_defaults(func=dispatch)


def dispatch(args: argparse.Namespace) -> None:
    action = getattr(args, "dev_action", None)
    if action == "agents":
        _agents(args)
    elif action == "validate":
        _validate(args)
    elif action == "list":
        _list(args)
    elif action == "run":
        _run(args)
    elif action == "daemon":
        _daemon(args)
    elif action == "status":
        _status(args)
    elif action == "show":
        _show(args)
    elif action == "watch":
        _watch(args)
    elif action == "pause":
        _pause(args)
    elif action == "resume":
        _resume(args)
    elif action == "report":
        _report(args)
    elif action == "sync":
        _sync(args)
    elif action == "canary":
        _canary(args)
    elif action == "smoke":
        _smoke(args)
    elif action == "release":
        _release(args)
    elif action == "doctor":
        _doctor(args)
    elif action == "new":
        _new(args)
    elif action == "promote":
        _promote(args)
    elif action == "maintenance":
        _maintenance(args)
    elif action == "review":
        _review(args)
    elif action == "approve":
        _approve(args)
    elif action == "merge":
        _merge(args)
    elif action == "pr":
        _pr(args)
    elif action == "publish":
        _publish(args)
    elif action == "sync-pr":
        _sync_pr(args)
    else:
        raise SystemExit(f"unknown dev action: {action}")


def _agents(args: argparse.Namespace) -> None:
    from ..agents import (
        check_dev_all,
        dev_agents,
        load_dev_config,
        step_budget_problems,
        validate_dev_variants,
        validate_runtime_config,
        write_dev_all,
    )

    if args.action == "render":
        for path in write_dev_all():
            print(path)
    elif args.action == "check":
        from .policy import load_policy, reviewer_model_problems

        policy = load_policy(_repo())
        config = load_dev_config()
        problems = check_dev_all()
        problems += reviewer_model_problems(config, policy)
        problems += validate_runtime_config(config)
        problems += step_budget_problems(
            dev_agents(config), policy.budget.max_agent_steps
        )
        print("dev agents up to date" if not problems else "\n".join(problems))
        if problems:
            raise SystemExit(1)
    elif args.action == "list":
        for spec in dev_agents(load_dev_config()):
            model = (
                f"{spec.claude_model}#{spec.claude_effort or 'default'}"
                if spec.runtime == "claude"
                else spec.selector
            )
            print(
                f"{spec.agent_id:26s} {spec.mode:9s} {spec.runtime:8s} "
                f"{model:44s} hidden={spec.hidden} steps={spec.steps}"
            )
    elif args.action == "validate":
        problems = validate_dev_variants()
        print("dev model variants valid" if not problems else "\n".join(problems))
        if problems and all("catalog cache unavailable" not in p for p in problems):
            raise SystemExit(1)


def _validate(args: argparse.Namespace) -> None:
    policy = load_policy(_repo())
    store = _store()
    problems: list[str] = []
    warnings: list[str] = []
    if args.task:
        try:
            task = (
                store.load_path(Path(args.task))
                if args.task.endswith(".yaml")
                else store.load(args.task)
            )
            problems.extend(validate_task(task, policy))
            warnings.extend(limit_warnings(task, policy))
            known = {item.id for item in store.all()} | {task.id}
            warnings.extend(
                f"{task.id}: dependency {dep} does not exist"
                for dep in task.depends_on
                if dep not in known
            )
        except Exception as exc:  # noqa: BLE001
            problems.append(str(exc))
    else:
        problems = store.validate_all(policy)
        warnings.extend(store.dependency_warnings())
        if not problems:
            for task in store.all():
                # Historical task records are not actionable; warn on
                # contracts that can still be edited or run.
                if task.status in {"proposed", "ready", "active"}:
                    warnings.extend(limit_warnings(task, policy))
    if args.canaries:
        problems.extend(validate_canaries(_repo(), policy))
    if problems:
        for problem in problems:
            print(f"FAIL {problem}")
        raise SystemExit(1)
    for warning in warnings:
        print(f"WARN {warning}")
    print("tasks valid")


def _list(args: argparse.Namespace) -> None:
    tasks = _store().all()
    if args.json:
        _json([task.model_dump(mode="json", exclude_none=True) for task in tasks])
        return
    if not tasks:
        print("no tasks")
        return
    print(f"{'ID':12s} {'STATUS':10s} {'RISK':4s} {'PRI':3s} TITLE")
    blocked = {row["task_id"]: row["reason"] for row in blocked_tasks(tasks)}
    for task in sorted(tasks, key=lambda t: (t.status, t.id)):
        suffix = ""
        if task.depends_on:
            suffix += f"  deps={','.join(task.depends_on)}"
        if task.id in blocked:
            suffix += f"  [blocked: {blocked[task.id]}]"
        print(
            f"{task.id:12s} {task.status:10s} {task.risk:<4d} "
            f"{task.priority:<3d} {task.title}{suffix}"
        )


def _run(args: argparse.Namespace) -> None:
    policy = load_policy(_repo())
    if args.fake:
        runner = runner_for(_repo(), "fake")
    elif args.executor == "docker":
        forced = None if args.runner == "auto" else args.runner
        runner = runner_for(_repo(), "docker", forced=forced)
    else:
        runner = runner_for(_repo(), args.runner)
    pipeline = DevPipeline(
        _repo(),
        policy,
        runner=runner,
        shadow=args.shadow,
        auto_merge=not args.no_auto_merge,
        base=args.base,
        executor=args.executor,
    )
    outcome = pipeline.run_task(args.task)
    if args.json:
        _json(outcome.as_dict())
    else:
        print(
            f"task={outcome.task_id} status={outcome.status} "
            f"rounds={outcome.rounds} commit={outcome.commit} "
            f"run={outcome.run_dir}"
        )
        print(outcome.decision.get("reason", ""))
    if outcome.status in {"failed"}:
        raise SystemExit(1)


def _daemon(args: argparse.Namespace) -> None:
    scheduler = DevScheduler(
        _repo(),
        load_policy(_repo()),
        runner_kind="fake" if args.fake else args.runner,
        executor=args.executor,
        shadow=args.shadow,
        auto_merge=not args.no_auto_merge,
        max_parallel=args.max_parallel,
        daily_usd=args.daily_budget,
        sync_github=args.sync,
    )
    outcomes = scheduler.loop(
        interval_s=args.sleep, once=args.once, max_tasks=args.max_tasks
    )
    _json([outcome.as_dict() for outcome in outcomes])


def _status(args: argparse.Namespace) -> None:
    status = DevScheduler(_repo(), load_policy(_repo())).status()
    flight = view.in_flight(_repo(), datetime.now(timezone.utc))
    status["in_flight"] = flight["active"]
    status["awaiting_merge"] = [row["task_id"] for row in flight["awaiting_merge"]]
    if args.json:
        _json(status)
        return
    print(f"paused: {status['paused']}")
    print(f"ready: {', '.join(status['ready']) or '(none)'}")
    blocked = "; ".join(
        f"{row['task_id']} ({row['reason']})" for row in status["blocked"]
    ) or "(none)"
    print(f"blocked: {blocked}")
    print(f"active: {', '.join(status['active']) or '(none)'}")
    print(f"stale active: {', '.join(status['stale_active']) or '(none)'}")
    print(
        f"awaiting_review: {', '.join(status.get('awaiting_review') or []) or '(none)'}"
    )
    for row in status["in_flight"]:
        print(f"  {view.render_flight([row])}")
    print(f"awaiting_merge: {', '.join(status['awaiting_merge']) or '(none)'}")
    print(f"lock: {status['lock']}")
    print(f"budget: {status['budget']}")


def _show(args: argparse.Namespace) -> None:
    try:
        run = view.load_run(_repo(), args.task)
    except (ValueError, FileNotFoundError) as exc:
        raise SystemExit(str(exc)) from None
    if args.json:
        _json(run)
        return
    print(view.render_run(run))


def _watch(args: argparse.Namespace) -> None:
    if args.task and not view.TASK_ID.match(args.task):
        raise SystemExit(f"not a task id: {args.task!r}")
    try:
        while True:
            now = datetime.now(timezone.utc)
            ids = [args.task] if args.task else view.active_ids(_repo())
            rows = [view.flight_row(_repo(), task_id, now) for task_id in ids]
            if args.json:
                tick = {"ts": now.isoformat(timespec="seconds"), "tasks": rows}
                print(json.dumps(tick, default=str), flush=True)
            else:
                print(view.render_flight(rows), flush=True)
            if args.once:
                return
            time.sleep(max(args.interval, 0.1))
    except KeyboardInterrupt:
        return


def _pause(args: argparse.Namespace) -> None:
    path = PauseSwitch(_repo()).pause(args.reason)
    print(f"paused: {path}")


def _resume(args: argparse.Namespace) -> None:
    print("resumed" if PauseSwitch(_repo()).resume() else "not paused")


def _report(args: argparse.Namespace) -> None:
    if args.digest:
        print(daily_digest(_repo(), days=args.days))
        return
    if args.write:
        info = write_dashboard(_repo())
        if args.json:
            _json(info)
        else:
            print(info["markdown"])
            print(f"wrote {info['html']}")
        return
    if args.json:
        _json(metrics(_repo()))
    else:
        print(dashboard_markdown(_repo()))


def _sync(args: argparse.Namespace) -> None:
    policy = load_policy(_repo())
    store = _store()
    do_pull = args.pull or not args.push
    promote = None
    if args.promote:
        promote = True
    elif args.no_promote:
        promote = False
    try:
        out = {}
        if do_pull:
            out["pull"] = sync_pull(
                _repo(), policy, store, label=args.label, promote=promote
            )
        if args.push:
            out["push"] = sync_push(_repo(), policy, store)
    except GitHubSyncError as exc:
        raise SystemExit(str(exc)) from exc
    _json(out)


def _canary(args: argparse.Namespace) -> None:
    if args.promote:
        from .canary import promote_canary

        try:
            canary, path = promote_canary(_repo(), args.promote, load_policy(_repo()))
        except ValueError as exc:
            raise SystemExit(f"promote failed: {exc}") from exc
        print(f"promoted {canary.id} into the suite: {path}")
        return
    if args.run:
        results = run_canaries(
            _repo(), only=args.only, keep=args.keep, fake=args.fake
        )
        _json(results)
        if not all(result.get("ok") for result in results):
            raise SystemExit(1)
        return
    policy = load_policy(_repo())
    problems = validate_canaries(_repo(), policy)
    if problems:
        for problem in problems:
            print(f"FAIL {problem}")
        raise SystemExit(1)
    print("canaries valid")


def _smoke(args: argparse.Namespace) -> None:
    result = run_smoke(_repo(), keep=args.keep)
    _json(result)
    if not result.get("ok"):
        raise SystemExit(1)


def _release(args: argparse.Namespace) -> None:
    try:
        info = release(
            _repo(),
            bump=args.bump,
            dry_run=args.dry_run,
            message=args.message,
            check=not args.skip_check,
            allow_dirty=args.allow_dirty,
        )
    except Exception as exc:  # noqa: BLE001
        raise SystemExit(str(exc)) from exc
    _json(info)


def _publish(args: argparse.Namespace) -> None:
    from .publish import PublishError, publish

    repo = _repo()
    try:
        info = publish(repo, load_policy(repo), follow_tags=args.follow_tags)
    except PublishError as exc:
        raise SystemExit(str(exc)) from exc
    _json(info)


def _doctor(args: argparse.Namespace) -> None:
    repo = _repo()
    checks: list[tuple[str, bool, str]] = []
    checks.append(("git repository", (repo / ".git").exists(), str(repo)))
    checks.append(("policy file", policy_path(repo).exists(), str(policy_path(repo))))
    try:
        policy = load_policy(repo)
        checks.append(("policy loads", True, f"{len(policy.protected)} protected paths"))
    except Exception as exc:  # noqa: BLE001
        policy = None
        checks.append(("policy loads", False, str(exc)))
    try:
        branch = current_branch(repo)
        checks.append(("branch", branch == "main", branch))
    except Exception as exc:  # noqa: BLE001
        checks.append(("branch", False, str(exc)))
    checks.append(
        (
            "worktree",
            True,
            "clean" if is_clean(repo) else "dirty (expected during active development)",
        )
    )
    checks.append(("venv", (repo / ".venv" / "bin" / "python").exists(), ".venv/bin/python"))
    from ..agents import dev_agents, load_dev_config

    try:
        specs = dev_agents(load_dev_config(), root=repo)
        runtimes = sorted({spec.runtime for spec in specs})
    except Exception as exc:  # noqa: BLE001
        runtimes = []
        checks.append(("agent config", False, str(exc)))
    if not runtimes:
        checks.append(("agent config", False, "no agent runtimes resolved"))
    for runtime in runtimes:
        binary = shutil.which(runtime)
        if binary is None:
            checks.append((runtime, False, "missing binary"))
            continue
        detail = binary
        if runtime == "claude":
            try:
                version = subprocess.run(
                    [binary, "--version"],
                    capture_output=True,
                    text=True,
                    timeout=15,
                    check=False,
                )
            except Exception as exc:  # noqa: BLE001
                checks.append((runtime, False, f"{type(exc).__name__}: {exc}"))
                continue
            detail = (version.stdout or version.stderr).strip()[:120] or binary
            auth_ok = bool(
                os.environ.get("ANTHROPIC_API_KEY")
                or os.environ.get("CLAUDE_CODE_OAUTH_TOKEN")
                or (Path.home() / ".claude" / ".credentials.json").exists()
            )
            if not auth_ok:
                checks.append(
                    (
                        "claude auth",
                        False,
                        "no API key/token and no ~/.claude/.credentials.json",
                    )
                )
            else:
                checks.append(("claude auth", True, "credential source present"))
        checks.append((runtime, True, detail))
    docker = shutil.which("docker") is not None
    checks.append(("docker", docker, "available; container executor optional" if docker else "missing; local executor still works"))
    try:
        problems = _store().validate_all(policy)
        checks.append(("tasks", not problems, "; ".join(problems[:3]) or "all valid"))
    except Exception as exc:  # noqa: BLE001
        checks.append(("tasks", False, str(exc)))
    from ..agents import check_dev_all, validate_dev_variants

    try:
        problems = check_dev_all()
        checks.append(("dev agents", not problems, "; ".join(problems[:3]) or "rendered"))
    except Exception as exc:  # noqa: BLE001
        checks.append(("dev agents", False, str(exc)))
    try:
        problems = validate_dev_variants()
        cache_warning = any("catalog cache unavailable" in p for p in problems)
        checks.append(("dev variants", not problems or cache_warning, "; ".join(problems) or "valid"))
    except Exception as exc:  # noqa: BLE001
        checks.append(("dev variants", False, str(exc)))

    failed = [name for name, ok, _ in checks if not ok]
    for name, ok, detail in checks:
        print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}")
    if failed:
        raise SystemExit(1)


def _promote(args: argparse.Namespace) -> None:
    store = _store()
    policy = load_policy(_repo())
    try:
        task, path = promote_task(store, args.task, policy)
    except Exception as exc:  # noqa: BLE001
        raise SystemExit(f"promote failed: {exc}") from exc
    warnings = pending_dependency_problems(task, store.all())
    if args.json:
        _json(
            {
                "task_id": task.id,
                "status": task.status,
                "path": str(path),
                "depends_on": list(task.depends_on),
                "pending_dependencies": warnings,
                "next": [
                    f"econ dev run --task {task.id} --shadow",
                    f"econ dev run --task {task.id}",
                ],
            }
        )
        return
    for warning in warnings:
        print(f"WARN {warning}")
    print(f"task={task.id} status={task.status} path={path}")
    print(f"safe dry run: econ dev run --task {task.id} --shadow")
    print(f"real run:    econ dev run --task {task.id}")


def _maintenance(args: argparse.Namespace) -> None:
    info = run_maintenance(
        _repo(),
        create_issue=args.create_issue,
        skip_tests=args.skip_tests,
    )
    if args.json:
        _json(info)
    else:
        print(f"maintenance ok={info['ok']}")
        for check in info["checks"]:
            print(f"  exit={check['exit_code']} {check['command']}")
        print(f"report: {info['report']}")
    if not info["ok"]:
        raise SystemExit(1)


def _pending_worktree(repo: Path, task: Task) -> Worktree | None:
    artifacts = RunArtifacts(repo, task.id)
    state = artifacts.load_state()
    path = state.get("worktree")
    if not path or not Path(path).exists():
        return None
    return Worktree(
        repo=repo,
        path=Path(path),
        branch=str(state.get("branch") or ""),
        base=str(state.get("base") or ""),
        task_id=task.id,
    )


def _review_packet(repo: Path, task: Task, *, channel: str | None = None) -> dict:
    policy = load_policy(repo)
    artifacts = RunArtifacts(repo, task.id)
    if not artifacts.decision_path.exists() and not (
        artifacts.run_dir / "patch.diff"
    ).exists():
        raise SystemExit(
            f"{task.id}: no run artifacts to review; run the task first"
        )
    artifacts.ensure()
    packet = build_review_packet(
        task,
        artifacts.run_dir,
        worktree=_pending_worktree(repo, task),
        policy=policy,
        channel=channel,
    )
    return write_review_packet(artifacts.run_dir, packet)


def _review(args: argparse.Namespace) -> None:
    repo = _repo()
    task = _store().load(args.task)
    packet = _review_packet(repo, task)
    run_dir = repo / "runs" / "dev" / "tasks" / task.id
    decision = json.loads((run_dir / "decision.json").read_text()) if (
        run_dir / "decision.json"
    ).exists() else {}
    decision.update(
        {
            "merge_channel": packet["channel"],
            "attention_points": packet["attention_points"],
            "evidence_hash": packet["evidence_hash"],
            "proposed_decision": packet["proposed_decision"],
            "review_packet": str(run_dir / "review-packet.json"),
        }
    )
    write_json(run_dir / "decision.json", decision)
    if args.json or args.format == "json":
        _json(packet)
        return
    if args.format == "markdown":
        print(render_packet_markdown(packet))
        return
    print(
        f"task={packet['task_id']} risk={packet['risk']} "
        f"channel={packet['channel']} decision={packet['proposed_decision']}"
    )
    print(f"evidence={packet['evidence_hash']}")
    print(
        "attention="
        + str(sum(1 for point in packet["attention_points"] if point["severity"] == "blocker"))
        + " blocker(s), "
        + str(len(packet["attention_points"]))
        + " total"
    )
    print(f"packet={run_dir / 'review-packet.json'}")
    print(f"markdown={run_dir / 'review-packet.md'}")


def _approver(args: argparse.Namespace) -> str:
    if args.approver:
        return str(args.approver)
    if os.environ.get("ECON_APPROVER"):
        return str(os.environ["ECON_APPROVER"])
    proc = subprocess.run(
        ["git", "config", "user.email"],
        cwd=_repo(),
        capture_output=True,
        text=True,
        check=False,
    )
    email = proc.stdout.strip()
    if email:
        return f"local:{email}"
    raise SystemExit(
        "an approval needs a human identity: pass --approver or set ECON_APPROVER"
    )


def _approve(args: argparse.Namespace) -> None:
    repo = _repo()
    task = _store().load(args.task)
    run_dir = repo / "runs" / "dev" / "tasks" / task.id
    packet = (
        json.loads((run_dir / "review-packet.json").read_text())
        if (run_dir / "review-packet.json").exists()
        else _review_packet(repo, task)
    )
    if args.evidence != packet.get("evidence_hash"):
        raise SystemExit(
            "stale evidence hash: the review packet is "
            f"{packet.get('evidence_hash')}; re-run `econ dev review {task.id}`"
        )
    try:
        approval = create_approval(
            repo,
            task,
            packet,
            approver=_approver(args),
            policy=load_policy(repo),
            ttl_hours=args.ttl_hours,
            waive=args.waive,
            reason=args.reason,
            decision=args.decision,
            run_dir=run_dir,
        )
    except ApprovalError as exc:
        raise SystemExit(str(exc)) from exc
    if args.json:
        _json(approval.model_dump(mode="json"))
        return
    print(f"approval={approval.approval_id} task={approval.task_id}")
    print(f"evidence={approval.evidence_hash}")
    print(f"expires={approval.expires_at} approver={approval.approver}")
    if approval.waivers:
        print(
            "waivers="
            + ", ".join(
                f"{waiver.gate} ({waiver.reason})" for waiver in approval.waivers
            )
        )
    print(f"ledger={repo / 'runs' / 'dev' / 'approvals.jsonl'}")


def _merge(args: argparse.Namespace) -> None:
    try:
        attestation = merge_task(_repo(), args.task)
    except MergeError as exc:
        raise SystemExit(str(exc)) from exc
    if args.json:
        _json(attestation)
        return
    print(
        f"task={attestation['task_id']} status={attestation.get('status')} "
        f"merged={attestation.get('merged_commit')} "
        f"channel={attestation.get('channel')}"
    )
    if attestation.get("status") != "done":
        raise SystemExit(1)


def _pr(args: argparse.Namespace) -> None:
    repo = _repo()
    task = _store().load(args.task)
    packet = _review_packet(repo, task)
    try:
        result = publish_pr(
            repo,
            task,
            packet,
            load_policy(repo),
            dry_run=args.dry_run,
            base=args.base,
            worktree=_pending_worktree(repo, task),
        )
    except PRError as exc:
        raise SystemExit(str(exc)) from exc
    if args.json:
        _json(result)
        return
    print(
        f"task={result['task_id']} pr={result.get('number')} "
        f"base={result['baseRefName']} head={result['headRefName']} "
        f"dry_run={result['dry_run']}"
    )
    print("labels=" + ", ".join(result["labels"]))
    if result.get("url"):
        print(f"url={result['url']}")


def _sync_pr(args: argparse.Namespace) -> None:
    repo = Path(args.repo).resolve() if args.repo else _repo()
    try:
        result = sync_pr(
            repo,
            load_policy(repo),
            number=args.pr_number,
            all_prs=args.all,
            pull=args.pull,
        )
    except SyncError as exc:
        raise SystemExit(str(exc)) from exc
    if args.json:
        _json(result)
        return
    print(
        f"processed={len(result['processed'])} skipped={len(result['skipped'])} "
        f"cursor={result.get('cursor')}"
    )
    for row in result["processed"]:
        print(
            f"  PR #{row['pr']} {row.get('task')} merged={row.get('merged_commit')}"
        )
    print(result["code_pull"])


def _new(args: argparse.Namespace) -> None:
    store = _store()
    task_id = store.next_id("DEV")
    payload = new_task_payload(
        task_id=task_id,
        title=args.title,
        goal=args.goal,
        acceptance=args.acceptance,
        allow=args.allow,
        risk=args.risk,
        priority=args.priority,
        depends_on=args.depends_on,
        status="proposed",
    )
    task = Task.model_validate(payload)
    policy = load_policy(_repo())
    problems = validate_task(task, policy)
    if problems:
        for problem in problems:
            print(f"FAIL {problem}")
        raise SystemExit(1)
    store.save(task)
    path = store.path_for(task)
    if args.json:
        _json(task.model_dump(mode="json", exclude_none=True))
    else:
        print(path)
