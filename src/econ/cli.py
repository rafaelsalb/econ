from __future__ import annotations

import argparse
import json
import os
import stat
import sys
from datetime import date
from pathlib import Path

import pandas as pd

from . import config
from .backtest import model_registry, run_backtest
from .checks import print_checks
from .evaluate import evaluate, episode_metrics, summary_by_model, write_outputs
from .ingest import load_observations
from .loop import run_card_loop
from .registry import read_forecasts
from .seal import require_open_window
from .specs import hash_card, load_card, validate_card
from .vintage import Panel


UNSEAL_HELP = "record why a sealed lockbox window is being touched"


def _load_key(path: str | None, env_var: str) -> None:
    if not path:
        return
    key_path = Path(path).expanduser()
    if not key_path.exists():
        raise SystemExit(f"api key file not found: {key_path}")
    mode = key_path.stat().st_mode
    if mode & (stat.S_IRGRP | stat.S_IROTH):
        print(
            f"warning: {key_path} is group/world readable; chmod 600 is recommended",
            file=sys.stderr,
        )
    key = key_path.read_text().strip()
    if not key:
        raise SystemExit(f"api key file is empty: {key_path}")
    os.environ[env_var] = key


def _load_api_key(path: str | None) -> None:
    """Load an OpenCode key from a file without printing it."""
    _load_key(path, "OPENCODE_API_KEY")


def _load_anthropic_key(path: str | None) -> None:
    """Load an Anthropic key from a file without printing it."""
    _load_key(path, "ANTHROPIC_API_KEY")


def cmd_rebuild_releases(args) -> None:
    from .ingest import rebuild_releases

    print(f"data hash: {rebuild_releases()['sha256']}")


def cmd_ingest(args) -> None:
    from .ingest import add_series, append_new, build, missing_series, write_manifest

    if args.append_new:
        obs = append_new()
    elif args.add_missing:
        missing = missing_series()
        if not missing:
            print("every catalog series is already curated")
            return
        obs = add_series(missing)
    else:
        obs = build()
    manifest = write_manifest(obs)
    print(f"rows={len(obs)} hash={manifest['sha256']}")


def cmd_forward(args) -> None:
    from . import forward

    if args.action == "file":
        origin = date.fromisoformat(args.origin) if args.origin else None
        entry = forward.file(origin, late_reason=args.late_reason)
        print(f"filed {entry['origin']}: {entry['n_forecasts']} forecasts, "
              f"{len(entry['failures'])} failures, entry {entry['entry_hash'][:12]}")
    elif args.action == "verify":
        res = forward.verify()
        print(json.dumps(res, indent=2))
        if not res["ok"]:
            raise SystemExit(1)
    elif args.action == "score":
        metrics = forward.score()
        if metrics.empty:
            print("no filed forecast has a published outcome yet")
            return
        config.EVAL.mkdir(parents=True, exist_ok=True)
        metrics.to_csv(config.EVAL / "forward_scoreboard.csv", index=False)
        print(f"wrote {config.EVAL / 'forward_scoreboard.csv'} ({len(metrics)} rows)")
    else:
        print(json.dumps(forward.status(), indent=2))


def cmd_backtest(args) -> None:
    models = list(model_registry()) if args.models == "all" else args.models.split(",")
    ctx, df = run_backtest(
        models,
        date.fromisoformat(args.start),
        date.fromisoformat(args.end),
        seed=args.seed,
        force=args.force,
        unseal_reason=args.unseal_reason,
    )
    print(f"run_id={ctx.run_id} rows={len(df)}")
    print(df.groupby(["model_id", "target"]).size().to_string())


def cmd_score(args) -> None:
    from .ensemble import latest_per_model

    validation_end = date.fromisoformat(
        config.LOCKBOX_END if args.lockbox else config.VALIDATION_END
    )
    require_open_window(validation_end, action="score", reason=args.unseal_reason)
    fc = read_forecasts()
    if args.run_id:
        fc = fc[fc["run_id"] == args.run_id]
    else:
        fc = latest_per_model(fc, until=validation_end)
    for model_id, run_id in sorted(set(zip(fc["model_id"], fc["run_id"]))):
        print(f"scoring {model_id} from run {run_id}")
    obs = load_observations()
    metrics = evaluate(fc, obs, validation_end=validation_end)
    episodes = episode_metrics(fc, obs, validation_end=validation_end)
    write_outputs(metrics, episodes)
    print(summary_by_model(metrics).to_string(index=False))
    print(f"\nwrote {config.EVAL / 'scoreboard.md'}")


def cmd_density(args) -> None:
    """Real-time quantiles and density scores for the official validation runs (plan A6)."""
    from .density import attach_quantiles, density_scores
    from .ensemble import latest_per_model

    end = date.fromisoformat(config.VALIDATION_END)
    fc = latest_per_model(read_forecasts(), until=end)
    obs = load_observations()
    dq = attach_quantiles(fc, obs)
    dq = dq[pd.to_datetime(dq["ref_date"]).dt.date <= end]
    scores = density_scores(dq).assign(method="past_errors")
    # Models that file their own predictive quantiles are scored on them too.
    own = fc.dropna(subset=["q05", "q95"])
    if not own.empty:
        from .evaluate import attach_realized

        oq = attach_realized(own, obs)
        oq = oq[pd.to_datetime(oq["ref_date"]).dt.date <= end]
        focus = dq[dq["model_id"] == "focus_consensus"]
        model_scores = density_scores(pd.concat([oq, focus], ignore_index=True))
        model_scores = model_scores[model_scores["model_id"] != "focus_consensus"].assign(method="model")
        scores = pd.concat([scores, model_scores], ignore_index=True)
    config.EVAL.mkdir(parents=True, exist_ok=True)
    scores.to_csv(config.EVAL / "density_scoreboard.csv", index=False)
    primary = scores[
        ((scores["target"] == "ipca_12m") & scores["horizon"].isin([6, 12]))
        | ((scores["target"] == "gdp_qq") & scores["horizon"].isin([1, 4]))
        | ((scores["target"] == "selic") & (scores["horizon"] == 12))
    ]
    print(primary.to_string(index=False))
    print(f"\nwrote {config.EVAL / 'density_scoreboard.csv'}")


def cmd_scenario(args) -> None:
    """Conditional scenarios (plan A8): policy responses and episode scores."""
    from . import scenario
    from .backtest import SCHOOL_MODELS

    if args.origin:
        origin = date.fromisoformat(args.origin)
        out = pd.concat([scenario.policy_response(m, origin, args.shift) for m in SCHOOL_MODELS])
        print(out.pivot_table(index=["target", "horizon"], columns="model_id", values="response").round(3))
        return
    scores = scenario.episode_scores(args.episode)
    config.EVAL.mkdir(parents=True, exist_ok=True)
    scores.to_csv(config.EVAL / "scenario_scores.csv", index=False)
    print(scores.to_string(index=False))
    print(f"\nwrote {config.EVAL / 'scenario_scores.csv'}")


def cmd_phase2(args) -> None:
    """Pre-registered Phase 2/3 analyses: FTPL regimes and decomposition, PK balances."""
    from . import fiscal_analysis, sectoral

    obs = load_observations()
    reg = fiscal_analysis.regimes(obs)
    out = {
        "ftpl_regimes": {
            "monetary_regimes": reg.monetary,
            "fiscal_regimes": reg.fiscal,
            "fiscal_threshold": reg.threshold,
            "ftpl_share_2004_2019": reg.ftpl_share_all,
            "ftpl_share_2015_16": reg.ftpl_share_crisis,
            "claim_crisis_was_ftpl": reg.supported,
        },
        "ftpl_decomposition": fiscal_analysis.decomposition_report(obs),
        "pk_sectoral_balances": sectoral.report(obs),
        "pk_household_firm_split": {
            "note": "Descriptive only: IBGE household capital formation ends in 2009.",
            "years": sectoral.household_split(obs).round(3).reset_index().to_dict(orient="records"),
        },
    }
    config.EVAL.mkdir(parents=True, exist_ok=True)
    path = config.EVAL / "phase2_analyses.json"
    path.write_text(json.dumps(out, indent=2, default=float))
    reg.probabilities.to_csv(config.EVAL / "ftpl_regime_probabilities.csv")
    print(json.dumps(out, indent=2, default=float))
    print(f"\nwrote {path}")


def cmd_panel(args) -> None:
    obs = load_observations()
    panel = Panel.build(date.fromisoformat(args.origin), obs)
    print(f"origin={panel.origin} visible_rows={len(panel.obs)}")
    for sid in [
        "ipca_m",
        "ibc_br",
        "selic_target",
        "fx_usdbrl",
        "focus_ipca_12m",
        "gdp_qq",
    ]:
        print(f"  {sid:18s} latest={panel.latest(sid)}")


def cmd_web(args) -> None:
    import uvicorn

    from .web import app

    uvicorn.run(app, host=args.host, port=args.port)


def cmd_console(args) -> None:
    import uvicorn

    from .webui.app import app

    uvicorn.run(app, host=args.host, port=args.port)


def cmd_loop(args) -> None:
    _load_api_key(getattr(args, "api_key_file", None))
    _load_anthropic_key(getattr(args, "anthropic_key_file", None))
    res = run_card_loop(
        model_id=args.model,
        start=date.fromisoformat(args.start),
        end=date.fromisoformat(args.end),
        max_rounds=args.max_rounds,
        agents=args.agents,
        unseal_reason=args.unseal_reason,
    )
    t = res["terminal"]
    print(f"terminal={t['status']} round={t['round']} variant={t['variant']} run={t['run_id']}")
    for h in res["history"]:
        print(f"  round {h['round']} {h['variant']}: {h['status']} ({h['n_high']} high, {h['n_medium']} medium)")


def cmd_agents(args) -> None:
    from .agents import (
        agents as list_agents,
        check_all,
        load_config,
        validate_runtime_config,
        validate_variants,
        write_all,
    )

    if args.action == "render":
        for path in write_all():
            print(path)
        return
    if args.action == "check":
        problems = check_all()
        problems += validate_runtime_config(load_config())
        print("agents up to date" if not problems else "\n".join(problems))
        raise SystemExit(0 if not problems else 1)
    if args.action == "list":
        for spec in list_agents(load_config()):
            model = (
                f"{spec.claude_model}#{spec.claude_effort or 'default'}"
                if spec.runtime == "claude"
                else spec.selector
            )
            print(
                f"{spec.agent_id:24s} {spec.runtime:8s} {model:48s} "
                f"sandbox={spec.sandbox:8s} steps={spec.steps}"
            )
        return
    if args.action == "validate":
        problems = validate_variants() + validate_runtime_config(load_config())
        print("model variants valid" if not problems else "\n".join(problems))
        raise SystemExit(0 if not problems else 1)


def cmd_sandbox(args) -> None:
    from pathlib import Path

    from .sandbox import (
        build_image,
        docker_available,
        project_workspace,
        run_agent,
        run_in_sandbox,
        setup_networks,
    )

    if args.action == "build":
        result = build_image()
        print(result.stdout[-4000:])
        print(result.stderr[-4000:], file=__import__("sys").stderr)
        raise SystemExit(result.returncode)
    if args.action == "setup":
        result = setup_networks()
        print(result.stdout)
        print(result.stderr, file=__import__("sys").stderr)
        raise SystemExit(result.returncode)
    if args.action == "smoke":
        ws = project_workspace("smoke", "smoke", packet="sandbox smoke")
        argv = [
            "python",
            "-c",
            "import pandas, numpy, statsmodels, pyarrow; print('sandbox ok')",
        ]
        res = run_in_sandbox(ws, argv, network="none", timeout_s=180)
        print(f"docker={docker_available()} exit={res.exit_code} audit={res.audit_path}")
        print(res.stdout())
        print(res.stderr(), file=__import__("sys").stderr)
        raise SystemExit(0 if res.exit_code == 0 else 1)
    if args.action == "run":
        _load_api_key(args.api_key_file)
        _load_anthropic_key(getattr(args, "anthropic_key_file", None))
        inputs = {}
        for item in args.input or []:
            dest, src = item.split("=", 1)
            inputs[dest] = src
        packet = Path(args.packet_file).read_text() if args.packet_file else args.packet
        res = run_agent(
            args.role,
            args.run_id,
            inputs=inputs,
            packet=packet,
            network=args.network,
        )
        print(f"exit={res.exit_code} audit={res.audit_path}")
        result_path = res.workspace.outbox / "result.json"
        if result_path.exists():
            print(result_path.read_text())
        else:
            print(res.stdout()[-3000:])
            print(res.stderr()[-3000:], file=__import__("sys").stderr)
        raise SystemExit(0 if res.exit_code == 0 else 1)


def cmd_ensemble(args) -> None:
    from .ensemble import build_ensembles_and_report

    info = build_ensembles_and_report()
    print(info["scoreboard"].to_string(index=False))
    print(f"\nweights: {len(info['weights'])} cells")
    print(f"wrote {config.EVAL / 'ensemble_scoreboard.csv'}")


def cmd_lockbox(args) -> None:
    from .lockbox import build_final_report, lockbox_status, open_lockbox

    if args.action == "status":
        status = lockbox_status()
        print(json.dumps(status, indent=2) if status else "lockbox not opened")
        return
    info = open_lockbox(force=args.force, reason=args.reason or "")
    print(json.dumps(info, indent=2))


def cmd_final_report(args) -> None:
    from .lockbox import build_final_report

    path = build_final_report()
    print(path)


def cmd_report(args) -> None:
    from .report import build_report

    info = build_report()
    print(json.dumps(info, indent=2))


def cmd_check(args) -> None:
    ok = print_checks()
    raise SystemExit(0 if ok else 1)


def cmd_spec(args) -> None:
    card = load_card(args.model)
    problems = validate_card(card)
    print(f"model={args.model} hash={hash_card(args.model)}")
    print("valid" if not problems else f"invalid: {problems}")
    raise SystemExit(0 if not problems else 1)


def cmd_audit(args) -> None:
    obs = load_observations()
    model = model_registry()[args.model](variant=args.variant)
    diag = model.diagnostics(Panel.build(date.fromisoformat(args.origin), obs))
    print(json.dumps(diag, indent=2, default=str))


def cmd_provenance(args) -> None:
    from .provenance import provenance_text

    print(provenance_text())


def cmd_findings(args) -> None:
    from . import findings

    ledger = Path(args.ledger) if args.ledger else None
    try:
        if args.findings_command == "add":
            added = findings.add(Path(args.result), ledger)
            for ident in added:
                print(ident)
            if not added:
                print("no new findings (already in the ledger)", file=sys.stderr)
        elif args.findings_command == "decide":
            entry = findings.decide(args.finding_id, args.decision, args.reason, ledger)
            print(f"{entry['finding_id']} {entry['decision']}")
        else:
            for row in findings.status_table(ledger):
                print(json.dumps(row, sort_keys=True))
    except findings.FindingError as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(1) from None


def main() -> None:
    parser = argparse.ArgumentParser(prog="econ", description="Brazil macro model hub")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("ingest", help="fetch and curate all catalog series")
    p.add_argument(
        "--add-missing",
        action="store_true",
        help="fetch only catalog series not yet curated; existing rows are kept",
    )
    p.add_argument(
        "--append-new",
        action="store_true",
        help="add periods not yet curated (for the forward ledger); history is never rewritten",
    )
    p.set_defaults(func=cmd_ingest)

    p = sub.add_parser("forward", help="the forward ledger: file, verify, score, status")
    p.add_argument("action", choices=["file", "verify", "score", "status"])
    p.add_argument("--origin", default=None, help="month-end origin (default: the latest that has passed)")
    p.add_argument("--late-reason", default=None)
    p.set_defaults(func=cmd_forward)

    p = sub.add_parser(
        "rebuild-releases",
        help="recompute release dates from catalog lags without re-fetching",
    )
    p.set_defaults(func=cmd_rebuild_releases)

    p = sub.add_parser("backtest", help="run models over monthly origins")
    p.add_argument("--models", default="all")
    p.add_argument("--start", default=config.VALIDATION_START)
    p.add_argument("--end", default=config.VALIDATION_END)
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--force", action="store_true")
    p.add_argument("--unseal-reason", default=None, help=UNSEAL_HELP)
    p.set_defaults(func=cmd_backtest)

    p = sub.add_parser("score", help="evaluate registry forecasts")
    p.add_argument("--run-id", default=None)
    p.add_argument("--lockbox", action="store_true", help="evaluate through the lockbox end")
    p.add_argument("--unseal-reason", default=None, help=UNSEAL_HELP)
    p.set_defaults(func=cmd_score)

    p = sub.add_parser("density", help="density forecasts and scores for the validation runs (A6)")
    p.set_defaults(func=cmd_density)

    p = sub.add_parser("scenario", help="conditional policy scenarios and episode scores (A8)")
    p.add_argument("--episode", default="tightening_2015_16")
    p.add_argument("--origin", default=None, help="print policy responses at this origin instead")
    p.add_argument("--shift", type=float, default=1.0, help="Selic shift in percentage points")
    p.set_defaults(func=cmd_scenario)

    p = sub.add_parser("phase2", help="FTPL regimes and decomposition, PK sectoral balances")
    p.set_defaults(func=cmd_phase2)

    p = sub.add_parser("panel", help="inspect an as-of data slice")
    p.add_argument("--origin", required=True)
    p.set_defaults(func=cmd_panel)

    p = sub.add_parser("web", help="serve the read-only local dashboard")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8000)
    p.set_defaults(func=cmd_web)

    p = sub.add_parser("console", help="serve the local development console shell")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8100)
    p.set_defaults(func=cmd_console)

    p = sub.add_parser("loop", help="run the school-model critic loop")
    p.add_argument("--model", default="new_keynesian")
    p.add_argument("--start", default=config.VALIDATION_START)
    p.add_argument("--end", default=config.VALIDATION_END)
    p.add_argument("--max-rounds", type=int, default=None,
                   help="default: the card's revision_policy.max_rounds")
    p.add_argument("--agents", action="store_true", help="add sandboxed LLM advisory critics")
    p.add_argument("--api-key-file", default=None, help="file containing OPENCODE_API_KEY")
    p.add_argument(
        "--anthropic-key-file",
        default=None,
        help="file containing ANTHROPIC_API_KEY for Claude-runtime agents",
    )
    p.add_argument("--unseal-reason", default=None, help=UNSEAL_HELP)
    p.set_defaults(func=cmd_loop)

    p = sub.add_parser("report", help="build the monthly report and chart")
    p.set_defaults(func=cmd_report)

    p = sub.add_parser("ensemble", help="build equal/performance ensembles and the fan chart")
    p.set_defaults(func=cmd_ensemble)

    p = sub.add_parser("lockbox", help="open or inspect the one-time lockbox")
    p.add_argument("action", choices=["open", "status"])
    p.add_argument("--force", action="store_true")
    p.add_argument("--reason", default="")
    p.set_defaults(func=cmd_lockbox)

    p = sub.add_parser("final-report", help="build the final cross-phase report")
    p.set_defaults(func=cmd_final_report)

    p = sub.add_parser("check", help="run the Phase 0 / Phase 1 gates")
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("spec", help="validate and hash a model card")
    p.add_argument("--model", default="new_keynesian")
    p.set_defaults(func=cmd_spec)

    p = sub.add_parser("audit", help="print a school model's diagnostics at an origin")
    p.add_argument("--model", default="new_keynesian")
    p.add_argument("--origin", required=True)
    p.add_argument("--variant", default="R1")
    p.set_defaults(func=cmd_audit)

    p = sub.add_parser("provenance", help="print data provenance notes (read-only, no model)")
    p.set_defaults(func=cmd_provenance)

    p = sub.add_parser("agents", help="render and validate the research agents")
    p.add_argument("action", choices=["render", "check", "list", "validate"])
    p.set_defaults(func=cmd_agents)

    p = sub.add_parser("sandbox", help="build and run the agent sandbox")
    p.add_argument("action", choices=["build", "setup", "smoke", "run"])
    p.add_argument("--role", default=None)
    p.add_argument("--run-id", default="manual")
    p.add_argument("--packet-file", default=None)
    p.add_argument("--packet", default=None)
    p.add_argument("--input", action="append", default=[])
    p.add_argument("--network", choices=["offline", "data", "none"], default=None)
    p.add_argument("--api-key-file", default=None, help="file containing OPENCODE_API_KEY")
    p.add_argument(
        "--anthropic-key-file",
        default=None,
        help="file containing ANTHROPIC_API_KEY for Claude-runtime agents",
    )
    p.set_defaults(func=cmd_sandbox)

    p = sub.add_parser("findings", help="append-only findings ledger: add, list, decide")
    fsub = p.add_subparsers(dest="findings_command", required=True)
    for name, text in (
        ("add", "import a critic result.json (invalid results are refused)"),
        ("list", "one JSON line per finding with its latest decision"),
        ("decide", "append a human decision for one finding"),
    ):
        q = fsub.add_parser(name, help=text)
        q.add_argument("--ledger", help="ledger path (default findings/ledger.jsonl)")
        if name == "add":
            q.add_argument("result", help="critic result.json to import")
        elif name == "decide":
            q.add_argument("finding_id")
            q.add_argument(
                "--decision", required=True, choices=("confirmed", "rejected", "deferred")
            )
            q.add_argument("--reason", required=True)
    p.set_defaults(func=cmd_findings)

    from .dev.cli import add_parser as add_dev_parser

    add_dev_parser(sub)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
