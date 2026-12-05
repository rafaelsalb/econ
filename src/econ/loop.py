from __future__ import annotations

import json
from dataclasses import asdict
from datetime import date
from pathlib import Path

import pandas as pd

from . import config
from .backtest import run_backtest
from .critics import (
    adequacy_critique,
    check_refutations,
    nested_defects,
    value_added,
)
from .diagnostics import Defect, forecast_sanity, stability
from .evaluate import attach_realized, evaluate, nested_metrics
from .findings import validate_result
from .ingest import load_observations
from .seal import require_open_window
from .specs import hash_card, load_card, validate_card
from .vintage import Panel

DIAG_ORIGINS = [date(2015, 12, 31), date(2019, 12, 31)]


def defect_tags(defect: Defect) -> set[str]:
    """What a ladder rung may name in its `targets` to address this defect."""
    ev = defect.evidence or {}
    tags = {defect.code}
    if ev.get("test"):
        tags.add(str(ev["test"]))
    rule = ev.get("rule")
    if rule:
        tags.add(str(rule))
        if ev.get("target"):
            tags.add(f"{rule}:{ev['target']}")
    return tags


def blocking_defects(defects: list[Defect]) -> list[Defect]:
    return [
        d for d in defects
        if d.severity == "high" or (d.code == "D5" and d.evidence.get("rule") in {"core", "aux", "nested"})
    ]


def next_rung(
    defects: list[Defect], ladder: list[dict], ran: list[str], cumulative: bool = True
) -> str | None:
    """The first rung not yet run whose pre-registered targets name a blocking defect.

    In a cumulative ladder each rung keeps every earlier one, so once a rung
    has run, the rungs below it have been tested inside it: only higher rungs
    remain admissible.
    """
    tags: set[str] = set()
    for d in blocking_defects(defects):
        tags |= defect_tags(d)
    order = [r["rung"] for r in ladder]
    floor = max((order.index(r) for r in ran if r in order), default=-1) if cumulative else -1
    for pos, rung in enumerate(ladder):
        if rung["rung"] in ran or pos <= floor:
            continue
        if tags & set(rung.get("targets", []) or []):
            return rung["rung"]
    return None


def _decide(
    defects: list[Defect],
    round_no: int,
    max_rounds: int,
    ladder: list[dict] | None = None,
    ran: list[str] | None = None,
    cumulative: bool = True,
) -> dict:
    decision = _status(defects, round_no, max_rounds)
    if ladder is not None and decision["status"] == "REVISE":
        decision["next"] = next_rung(defects, ladder, ran or [], cumulative)
        hard = [d for d in blocking_defects(defects) if d.evidence.get("rule") != "aux"]
        if decision["next"] is None and not hard:
            # The card's auxiliary rule: limitations once the ladder has nothing left for them.
            return _status(defects, max_rounds, max_rounds)
    return decision


def _status(defects: list[Defect], round_no: int, max_rounds: int) -> dict:
    high = [d for d in defects if d.severity == "high"]
    # Only a breach of the card's core or auxiliary rule blocks on D5.
    core = [d for d in defects if d.code == "D5" and d.evidence.get("rule") == "core"]
    aux = [d for d in defects if d.code == "D5" and d.evidence.get("rule") == "aux"]
    medium = [d for d in defects if d.severity == "medium"]
    low = [d for d in defects if d.severity == "low"]

    if high:
        return {
            "status": "REVISE" if round_no < max_rounds else "REJECTED",
            "reason": "high-severity defects remain",
            "blocking": [d.to_dict() for d in high],
            "next": None,
        }
    if core:
        return {
            "status": "REVISE" if round_no < max_rounds else "REJECTED",
            "reason": "core inflation target fails",
            "blocking": [d.to_dict() for d in core],
            "next": None,
        }
    if aux:
        if round_no < max_rounds:
            targets = {d.evidence.get("target") for d in aux}
            next_variant = "R2" if "gdp_qq" in targets else "R3"
            return {
                "status": "REVISE",
                "reason": f"auxiliary target defect: {sorted(targets)}",
                "blocking": [d.to_dict() for d in aux],
                "next": next_variant,
            }
        return {
            "status": "PASS_WITH_LIMITATIONS",
            "reason": "core inflation passes; auxiliary target limitations remain after the ladder",
            "blocking": [d.to_dict() for d in aux],
            "next": None,
        }
    if medium:
        return {
            "status": "PASS_WITH_LIMITATIONS",
            "reason": "core and auxiliary gates pass; medium-severity limitations recorded",
            "limitations": [d.to_dict() for d in medium],
            "next": None,
        }
    return {
        "status": "PASS",
        "reason": "all gates pass",
        "limitations": [d.to_dict() for d in low],
        "next": None,
    }


def _value_added_defects(
    fc: pd.DataFrame, obs: pd.DataFrame, model_id: str
) -> list[Defect]:
    won, evidence = value_added(attach_realized(fc, obs).dropna(subset=["error"]), model_id)
    if won:
        return []
    return [
        Defect(
            "D5",
            "high",
            "No value added over the Focus consensus at a core horizon or validation episode",
            {"target": "ipca_12m", "horizon": 12, "rule": "core", "test": "value_added", **evidence},
        )
    ]


def _modeler_view(defects: list[Defect]) -> list[dict]:
    """Typed defects without numeric validation scores (binary gate, not gradient)."""
    out = []
    for d in defects:
        dd = d.to_dict()
        if dd["code"] == "D5":
            ev = dd.get("evidence", {})
            dd["evidence"] = {
                "target": ev.get("target"),
                "horizon": ev.get("horizon"),
                "gate": "fail",
            }
            dd["message"] = (
                f"{ev.get('target')} h={ev.get('horizon')} fails the forecast gate"
            )
        out.append(dd)
    return out


def _packets(out: Path, card: dict, card_hash: str, round_no: int, variant: str,
             defects: list[Defect], decision: dict) -> None:
    out.mkdir(parents=True, exist_ok=True)
    blind = [d.to_dict() for d in defects]
    modeler = _modeler_view(defects)
    (out / "critic_packet.md").write_text(
        "# Blind critic packet\n\n"
        f"Model card hash: `{card_hash}`\n\n"
        f"Round: {round_no} · variant: {variant}\n\n"
        "You see only the frozen card, the code, and the diagnostics. You do not see "
        "the modeler's rationale or the validation score table.\n\n"
        "## Typed defects\n\n```json\n"
        + json.dumps(blind, indent=2)
        + "\n```\n"
    )
    (out / "modeler_packet.md").write_text(
        "# Modeler packet\n\n"
        f"Round: {round_no} · variant: {variant}\n\n"
        "You receive typed defects only, with no numeric validation scores. You may "
        "apply one revision from the pre-registered ladder in the card; you may not "
        "add variables or change the estimation sample.\n\n"
        "## Defects\n\n```json\n"
        + json.dumps(modeler, indent=2)
        + "\n```\n"
    )
    (out / "theorist_packet.md").write_text(
        "# Theorist packet\n\n"
        f"Frozen card: `specs/{card['model_id']}.yaml` (sha256 `{card_hash}`)\n\n"
        f"Round {round_no} decision: **{decision['status']}** — {decision.get('reason','')}\n\n"
        "If the loop continues, the only admissible revision is the next rung of the "
        "pre-registered ladder. The card itself is not editable inside the loop.\n"
    )


def _stdout_text(path: Path) -> str:
    """Collect assistant text from `opencode run --format json` output."""
    texts = []
    if not path.exists():
        return ""
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            event = json.loads(line)
        except Exception:
            continue
        if event.get("type") == "text" and isinstance(event.get("part"), dict):
            text = event["part"].get("text")
            if text:
                texts.append(text)
    return "\n\n".join(texts)


def _advisory_gate(defects: list[Defect], metrics: pd.DataFrame) -> list[dict]:
    """Pass/fail per school cell, read off the defects the mechanical gate blocks on.

    The critics see no thresholds of their own: a cell fails exactly when a
    blocking D5 defect names it. Satellite cells are left out.
    """
    failing = {
        (d.evidence["target"], int(d.evidence["horizon"]))
        for d in blocking_defects(defects)
        if d.code == "D5" and d.evidence.get("target") and d.evidence.get("horizon") is not None
    }
    cells: list[tuple[str, int]] = []
    satellite: set[tuple[str, int]] = set()
    for _, row in metrics.iterrows():
        cell = (row["target"], int(row["horizon"]))
        if row["satellite"]:
            satellite.add(cell)
        elif row["primary"]:
            cells.append(cell)
    # A blocking cell is reported even when the score table has no primary row for it.
    cells += sorted(failing - set(cells) - satellite)
    return [
        {"target": target, "horizon": horizon, "pass": (target, horizon) not in failing}
        for target, horizon in cells
    ]


def _run_advisory(
    model_id: str,
    card: dict,
    card_hash: str,
    out: Path,
    defects: list[Defect],
    nk_metrics: pd.DataFrame,
    run_id: str,
    round_no: int,
    variant: str,
) -> list[dict]:
    """Run the sandboxed LLM critics. Advisory only: the mechanical gate decides."""
    from .sandbox import run_agent

    gate = _advisory_gate(defects, nk_metrics)
    advisory_dir = out / "advisory"
    advisory_dir.mkdir(parents=True, exist_ok=True)
    (advisory_dir / "metrics_gate.json").write_text(json.dumps(gate, indent=2))

    packet = (
        f"# Advisory critic packet — round {round_no}\n\n"
        f"Model: {model_id} · variant: {variant} · card hash: `{card_hash}`\n\n"
        "The mechanical gate is authoritative. Your role is advisory: return "
        "typed defects and a recommendation, but do not claim to grant PASS.\n\n"
        "Files in /workspace/in: spec.yaml, defects.json, diagnostics.json, "
        "metrics_gate.json (pass/fail only), src/ (code snapshot).\n"
    )
    inputs = {
        "spec.yaml": config.SPECS / f"{model_id}.yaml",
        "defects.json": out / "defects.json",
        "diagnostics.json": out / "diagnostics.json",
        "metrics_gate.json": advisory_dir / "metrics_gate.json",
        f"src/models/{model_id}.py": config.ROOT / "src" / "econ" / "models" / f"{model_id}.py",
        "src/critics.py": config.ROOT / "src" / "econ" / "critics.py",
        "src/diagnostics.py": config.ROOT / "src" / "econ" / "diagnostics.py",
        "src/evaluate.py": config.ROOT / "src" / "econ" / "evaluate.py",
        "src/loop.py": config.ROOT / "src" / "econ" / "loop.py",
    }

    results = []
    for role in ["critic_fidelity", "critic_adequacy"]:
        record = {"role": role, "status": "skipped"}
        try:
            res = run_agent(
                role,
                f"{run_id}-r{round_no}",
                inputs=inputs,
                packet=packet,
            )
            result_file = res.workspace.outbox / "result.json"
            if res.exit_code == 0 and result_file.exists():
                raw = result_file.read_text(errors="replace")
                problems = validate_result(raw)
                if problems:
                    # Kept verbatim for inspection; never read back as a critic result.
                    raw_path = advisory_dir / f"{role}.invalid.txt"
                    raw_path.write_text(raw)
                    record.update(
                        {
                            "status": "invalid",
                            "exit_code": res.exit_code,
                            "audit": str(res.audit_path),
                            "raw_path": str(raw_path),
                            "problems": problems,
                        }
                    )
                else:
                    payload = json.loads(raw)
                    (advisory_dir / f"{role}.json").write_text(
                        json.dumps(payload, indent=2)
                    )
                    record.update(
                        {
                            "status": "ok",
                            "exit_code": res.exit_code,
                            "audit": str(res.audit_path),
                            "n_defects": len(payload["defects"]),
                        }
                    )
            elif res.exit_code == 0:
                text = res.text or _stdout_text(res.stdout_path)
                if text:
                    text_path = advisory_dir / f"{role}.md"
                    text_path.write_text(text)
                    record.update(
                        {
                            "status": "text_only",
                            "exit_code": res.exit_code,
                            "audit": str(res.audit_path),
                            "text_path": str(text_path),
                            "problems": ["result.json missing; free text kept"],
                        }
                    )
                else:
                    record.update(
                        {
                            "status": "missing",
                            "exit_code": res.exit_code,
                            "audit": str(res.audit_path),
                            "problems": ["result.json missing and no text output"],
                            "stdout_tail": res.stdout()[-800:],
                            "stderr_tail": res.stderr()[-800:],
                        }
                    )
            else:
                record.update(
                    {
                        "status": "error",
                        "exit_code": res.exit_code,
                        "audit": str(res.audit_path),
                        "stdout_tail": res.stdout()[-800:],
                        "stderr_tail": res.stderr()[-800:],
                    }
                )
        except Exception as exc:  # noqa: BLE001
            record.update({"status": "skipped", "error": f"{type(exc).__name__}: {exc}"})
        results.append(record)
        print(f"  advisory {role}: {record['status']}")
    (advisory_dir / "summary.json").write_text(json.dumps(results, indent=2))
    return results


def _school_defects(
    model,
    model_id: str,
    card: dict,
    fc: pd.DataFrame,
    mm: pd.DataFrame,
    nested: pd.DataFrame,
    obs: pd.DataFrame,
) -> tuple[list[Defect], dict]:
    """Every mechanical check on one round: the card's tests, then the gates."""
    panels = {str(o): Panel.build(o, obs) for o in DIAG_ORIGINS}
    diags = {key: model.diagnostics(panels[key]) for key in panels}
    late = diags[str(DIAG_ORIGINS[-1])]
    stab = stability(diags[str(DIAG_ORIGINS[0])], late)

    defects = check_refutations(late, card)
    defects += adequacy_critique(late, mm, stab, card=card, model_id=model_id)
    defects += _value_added_defects(fc, obs, model_id)
    defects += nested_defects(nested, card)
    if late.get("identity_ok") is False:
        defects.append(
            Defect(
                "D2",
                "high",
                "Accounting identity does not close within the card's tolerance",
                {"identity_error": late.get("identity_error"), "test": "identity"},
            )
        )
    if late.get("bvar_stable") is False:
        defects.append(Defect("D6", "high", "BVAR companion matrix is unstable", {}))
    if not (mm["target"] == "ipca_12m").any():
        defects.append(
            Defect(
                "D5",
                "high",
                "Core inflation target is not produced by the model",
                {"target": "ipca_12m", "horizon": 12, "rule": "core", "gate": "fail"},
            )
        )
    sanity = forecast_sanity(model.forecast(panels[str(DIAG_ORIGINS[-1])]))
    if not all(v["in_range"] for v in sanity.values()):
        defects.append(
            Defect("D6", "high", "Forecast path outside admissible range", {"sanity": sanity})
        )
    return defects, {"late": late, "stability": stab, "sanity": sanity}


def _terminal_status(defects: list[Defect]) -> str:
    """REJECTED, unless a blocking test pre-registered another terminal state.

    A card may declare that a failed test makes a block unestimable (no stable
    relation to estimate) rather than refuted.
    """
    for d in blocking_defects(defects):
        if (d.evidence or {}).get("terminal") == "UNESTIMABLE":
            return "UNESTIMABLE"
    return "REJECTED"


def card_ladder(card: dict) -> list[dict]:
    """The pre-registered rungs, baseline first."""
    policy = card.get("revision_policy", {}) or {}
    ladder = policy.get("ladder")
    if ladder:
        return list(ladder)
    return [{"rung": "R1", "targets": []}]


def run_card_loop(
    model_id: str,
    start: date = date.fromisoformat(config.VALIDATION_START),
    end: date = date.fromisoformat(config.VALIDATION_END),
    max_rounds: int | None = None,
    agents: bool = False,
    unseal_reason: str | None = None,
) -> dict:
    """The critic loop for any school card.

    Round 1 runs the baseline rung. A later round runs only the rung the card's
    ladder pre-registered for a blocking defect that remains; no rung runs
    twice, and the loop stops at the card's `max_rounds`. The gate is
    mechanical; agents (`--agents`) are advisory.
    """
    from .backtest import model_registry

    require_open_window(end, action="loop", reason=unseal_reason)
    card = load_card(model_id)
    problems = validate_card(card)
    if problems:
        raise ValueError(f"invalid card: {problems}")
    card_hash = hash_card(model_id)
    registry = model_registry()
    model_cls = registry[model_id]
    ladder = card_ladder(card)
    policy = card.get("revision_policy", {}) or {}
    if max_rounds is None:
        max_rounds = int(policy.get("max_rounds", len(ladder)))
    max_rounds = min(max_rounds, len(ladder))
    restricted = (card.get("nested_test") or {}).get("restricted_model")
    if restricted and restricted not in registry:
        raise ValueError(f"restricted model {restricted} is not registered")

    obs = load_observations()
    loop_dir = config.RUNS / "loop" / model_id
    loop_dir.mkdir(parents=True, exist_ok=True)
    history = []
    final = None
    variant = ladder[0]["rung"]
    ran: list[str] = []
    for round_no in range(1, max_rounds + 1):
        ran.append(variant)
        print(f"loop round {round_no}: {model_id} {variant}")
        models = ["random_walk", "focus_consensus", model_id]
        kwargs = {model_id: {"variant": variant}}
        if restricted:
            models.append(restricted)
            kwargs[restricted] = {"variant": variant}
        ctx, fc = run_backtest(models, start, end, model_kwargs=kwargs, unseal_reason=unseal_reason)
        fc = fc[fc["run_id"] == ctx.run_id]
        metrics = evaluate(fc, obs, validation_end=end)
        mm = metrics[metrics["model_id"] == model_id]
        if mm.empty:
            raise RuntimeError(f"{model_id}: no metrics produced")
        nested = (
            nested_metrics(fc, obs, model_id, restricted, validation_end=end)
            if restricted
            else pd.DataFrame(columns=["target", "horizon", "cw_p", "rmse_ratio"])
        )

        model = model_cls(variant=variant)
        defects, diagnostics = _school_defects(model, model_id, card, fc, mm, nested, obs)
        decision = _decide(defects, round_no, max_rounds, ladder, ran,
                           bool(policy.get("cumulative", True)))

        out = loop_dir / f"round-{round_no}"
        _packets(out, card, card_hash, round_no, variant, defects, decision)
        (out / "diagnostics.json").write_text(json.dumps(diagnostics, indent=2, default=str))
        (out / "defects.json").write_text(json.dumps([d.to_dict() for d in defects], indent=2, default=str))
        # The score table is stored for the human, not passed to the modeler packet.
        mm.to_csv(out / "metrics.csv", index=False)
        nested.to_csv(out / "nested.csv", index=False)
        (out / "decision.json").write_text(json.dumps(decision, indent=2, default=str))

        advisory: list[dict] = []
        if agents:
            advisory = _run_advisory(
                model_id, card, card_hash, out, defects, mm, ctx.run_id, round_no, variant
            )

        history.append(
            {
                "round": round_no,
                "variant": variant,
                "run_id": ctx.run_id,
                "status": decision["status"],
                "reason": decision.get("reason"),
                "n_high": sum(d.severity == "high" for d in defects),
                "n_medium": sum(d.severity == "medium" for d in defects),
                "defect_codes": sorted({d.code for d in defects}),
                "core": mm[
                    (mm["target"] == "ipca_12m") & (mm["horizon"].isin([6, 12]))
                ][["horizon", "theil_u", "mz_slope_p"]].to_dict(orient="records"),
                "nested": nested.to_dict(orient="records"),
                "advisory": advisory,
            }
        )
        final = {**decision, "round": round_no, "variant": variant, "run_id": ctx.run_id}
        if decision["status"] == "REJECTED":
            final["status"] = _terminal_status(defects)
        if decision["status"] != "REVISE":
            break
        nxt = decision.get("next")
        stop = None
        if not nxt:
            stop = "no admissible revision targets the blocking defect"
        elif nxt in ran:
            stop = f"the requested revision {nxt} already ran"
        elif round_no >= max_rounds:
            stop = "no rounds remain"
        if stop:
            final = {**final, "status": _terminal_status(defects),
                     "reason": f"{decision.get('reason', '')}; {stop}"}
            break
        rung = next(r for r in ladder if r["rung"] == nxt)
        (out / "revision.json").write_text(
            json.dumps(
                {"next_round": round_no + 1, "applied": nxt, "hypothesis": rung.get("change", "")},
                indent=2,
            )
        )
        variant = nxt

    result = {
        "model_id": model_id,
        "card_version": str(card.get("version", "")),
        "card_hash": card_hash,
        "validation_window": [str(start), str(end)],
        "max_rounds": max_rounds,
        "history": history,
        "terminal": final,
    }
    (loop_dir / "decision.json").write_text(json.dumps(result, indent=2, default=str))
    (config.SPECS / f"{model_id}.decision.json").write_text(json.dumps(result, indent=2, default=str))
    return result


def run_loop(model_id: str = "new_keynesian", start: date = date.fromisoformat(config.VALIDATION_START),
             end: date = date.fromisoformat(config.VALIDATION_END), max_rounds: int | None = None,
             agents: bool = False, unseal_reason: str | None = None) -> dict:
    """Kept for the CLI and old callers: every school now runs `run_card_loop`."""
    return run_card_loop(model_id, start, end, max_rounds, agents, unseal_reason)


run_generic_loop = run_loop
