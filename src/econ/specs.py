from __future__ import annotations

from pathlib import Path

import yaml

from . import config
from .utils import sha256_file

REQUIRED = [
    "school",
    "model_id",
    "version",
    "equations",
    "observables",
    "identification",
    "calibration",
    "estimation",
    "forecast_recipe",
    "refutation_conditions",
    "discriminating_predictions",
    "known_limitations",
    "revision_policy",
    "pass_criteria",
]


def card_path(model_id: str) -> Path:
    return config.SPECS / f"{model_id}.yaml"


def load_card(model_id: str) -> dict:
    path = card_path(model_id)
    if not path.exists():
        raise FileNotFoundError(f"no model card at {path}")
    return yaml.safe_load(path.read_text())


def _version(card: dict) -> tuple[int, ...]:
    try:
        return tuple(int(x) for x in str(card.get("version", "0")).split("."))
    except ValueError:
        return (0,)


def _validate_v11(card: dict) -> list[str]:
    """Rules for cards written under the 2026-11-28 improvement plan."""
    from .critics import GROUP_OPS, REFUTATION_OPS

    problems = []
    for name, obs in (card.get("observables") or {}).items():
        if isinstance(obs, dict) and "adjustment" not in obs:
            problems.append(f"observable {name}: state its seasonal adjustment (A1)")
    seen = set()
    for test in card.get("refutation_tests") or []:
        tid = test.get("id", "?")
        if tid in seen:
            problems.append(f"refutation test {tid}: duplicate id")
        seen.add(tid)
        for field in ("id", "op", "message", "severity", "source"):
            if not test.get(field):
                problems.append(f"refutation test {tid}: missing {field}")
        op = test.get("op")
        if op not in REFUTATION_OPS:
            problems.append(f"refutation test {tid}: unknown op {op!r}")
            continue
        if op == "between" and not {"lower", "upper"} <= set(test):
            problems.append(f"refutation test {tid}: between needs lower and upper")
        if op != "between" and "threshold" not in test:
            problems.append(f"refutation test {tid}: missing threshold")
        if op in GROUP_OPS and not test.get("terms"):
            problems.append(f"refutation test {tid}: {op} needs terms")
        if op in {"ratio_gt", "ratio_lt"} and not test.get("persistence"):
            problems.append(f"refutation test {tid}: {op} needs persistence terms")
        if op == "abs_ge":
            problems.append(f"refutation test {tid}: abs_ge cannot encode a sign; use gt/lt on tstat")
    ladder = (card.get("revision_policy") or {}).get("ladder")
    if not ladder:
        problems.append("revision_policy.ladder is required")
    else:
        rungs = [r.get("rung") for r in ladder]
        if len(set(rungs)) != len(rungs):
            problems.append("revision_policy.ladder: duplicate rung")
        if ladder[0].get("targets"):
            problems.append("revision_policy.ladder: the baseline rung targets nothing")
        for r in ladder[1:]:
            if not r.get("targets") or not r.get("change"):
                problems.append(f"rung {r.get('rung')}: needs change and targets")
    nested = card.get("nested_test")
    if not nested or not nested.get("restricted_model") or not nested.get("cells"):
        problems.append("nested_test with restricted_model and cells is required (A4)")
    return problems


def validate_card(card: dict) -> list[str]:
    problems = []
    for key in REQUIRED:
        if key not in card or card[key] in (None, "", {}, []):
            problems.append(f"missing field: {key}")
    eq = card.get("equations", {})
    if not isinstance(eq, dict) or not eq:
        problems.append("equations must be a non-empty mapping")
    for name in ["pi", "activity", "policy_rate", "expectations"]:
        if name not in card.get("observables", {}):
            problems.append(f"missing observable mapping: {name}")
    if _version(card) >= (1, 1):
        problems += _validate_v11(card)
    return problems


def hash_card(model_id: str) -> str:
    return sha256_file(card_path(model_id))
