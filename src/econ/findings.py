"""Checkable finding schema for critic results.

Each defect a critic reports carries an ``id``, a taxonomy ``code`` (D1-D7), a
``severity``, a one-sentence ``claim``, the ``file`` it concerns (a relative path
under ``in/`` after normalization) and 1-based ``line``, and a ``check`` that
reproduces it. ``line`` may be null only when the defect refers to an input file
as a whole (under ``in/`` but not ``in/src/``).

``validate_result`` returns readable problems and never raises: malformed input
becomes a problem string. The append-only ledger at the end of this module
keeps validated findings and the human decisions on them.
"""

from __future__ import annotations

import hashlib
import json
import posixpath
from datetime import datetime, timezone
from pathlib import Path

CODES = tuple(f"D{i}" for i in range(1, 8))
SEVERITIES = ("high", "medium", "low")
RECOMMENDATIONS = ("uphold", "revise", "reject")
DEFECT_FIELDS = ("id", "code", "severity", "claim", "file", "line", "check")
RESULT_FIELDS = ("role", "defects", "recommendation", "reasoning")


def _text(value: object) -> bool:
    return isinstance(value, str) and value.strip() != ""


def _one_of(value: object, allowed: tuple[str, ...]) -> bool:
    return isinstance(value, str) and value in allowed


def _input_path(file: object) -> str | None:
    """Normalized path if ``file`` is a relative path under in/, else None."""
    if not isinstance(file, str):
        return None
    path = posixpath.normpath(file)
    return path if path.split("/")[0] == "in" and path != "in" else None


def validate_defect(defect: object, where: str = "defect") -> list[str]:
    """Return readable problems with one defect; an empty list means valid."""
    if not isinstance(defect, dict):
        return [f"{where}: expected an object, got {type(defect).__name__}"]
    problems = [f"{where}: missing field '{f}'" for f in DEFECT_FIELDS if f not in defect]
    for field in ("id", "claim", "check"):
        if field in defect and not _text(defect[field]):
            problems.append(f"{where}.{field}: must be a non-empty string")
    if "file" in defect and _input_path(defect["file"]) is None:
        problems.append(
            f"{where}.file: must be a relative path under in/, got {defect['file']!r}"
        )
    if "code" in defect and not _one_of(defect["code"], CODES):
        problems.append(f"{where}.code: must be one of {', '.join(CODES)}, got {defect['code']!r}")
    if "severity" in defect and not _one_of(defect["severity"], SEVERITIES):
        problems.append(
            f"{where}.severity: must be one of {', '.join(SEVERITIES)}, got {defect['severity']!r}"
        )
    if "line" in defect:
        line = defect["line"]
        if line is None:
            path = _input_path(defect.get("file"))
            if path is None or path.split("/")[1] == "src":
                problems.append(
                    f"{where}.line: null is only allowed for an input file "
                    "(a path under in/ but not in/src/)"
                )
        elif type(line) is not int or line < 1:
            problems.append(f"{where}.line: must be a positive integer or null, got {line!r}")
    return problems


def validate_result(payload: object) -> list[str]:
    """Validate a critic result (a dict, or the JSON text of one). Never raises."""
    if isinstance(payload, (str, bytes, bytearray)):
        try:
            payload = json.loads(payload)
        except (ValueError, RecursionError) as exc:
            return [f"result: not valid JSON ({exc})"]
    if not isinstance(payload, dict):
        return [f"result: expected an object, got {type(payload).__name__}"]
    problems = [f"result: missing field '{f}'" for f in RESULT_FIELDS if f not in payload]
    for field in ("role", "reasoning"):
        if field in payload and not _text(payload[field]):
            problems.append(f"result.{field}: must be a non-empty string")
    if "recommendation" in payload and not _one_of(payload["recommendation"], RECOMMENDATIONS):
        problems.append(
            f"result.recommendation: must be one of {', '.join(RECOMMENDATIONS)}, "
            f"got {payload['recommendation']!r}"
        )
    if "defects" in payload and not isinstance(payload["defects"], list):
        return problems + ["result.defects: must be a list"]
    seen: set[str] = set()
    for i, defect in enumerate(payload.get("defects") or []):
        where = f"defects[{i}]"
        problems += validate_defect(defect, where)
        ident = defect.get("id") if isinstance(defect, dict) else None
        if _text(ident):
            if ident in seen:
                problems.append(f"{where}.id: duplicate id {ident!r}")
            seen.add(ident)
    return problems


# --- Append-only ledger -------------------------------------------------------
#
# `add` imports a critic result.json: one "finding" line per defect. `decide`
# appends a human "decision" line (confirmed, rejected or deferred, with a
# reason). Lines are only ever appended; the latest decision is a finding's
# current status. No agent or loop calls `decide`.

DECISIONS = ("confirmed", "rejected", "deferred")


class FindingError(ValueError):
    """A ledger operation was refused; nothing was written."""


def default_ledger() -> Path:
    from . import config

    return config.ROOT / "findings" / "ledger.jsonl"


def read_ledger(ledger: Path | None = None) -> list[dict]:
    """Every ledger line. A corrupt line is an error, never skipped silently."""
    path = ledger or default_ledger()
    if not path.exists():
        return []
    entries = []
    for number, line in enumerate(path.read_text().splitlines(), start=1):
        if not line.strip():
            continue
        try:
            entry = json.loads(line)
        except ValueError as exc:
            raise FindingError(f"{path}:{number}: corrupt ledger line ({exc})") from None
        if not isinstance(entry, dict):
            raise FindingError(f"{path}:{number}: ledger line is not an object")
        entries.append(entry)
    return entries


def _append(ledger: Path, entries: list[dict]) -> None:
    ledger.parent.mkdir(parents=True, exist_ok=True)
    with ledger.open("a") as fh:
        fh.write("".join(json.dumps(e, sort_keys=True) + "\n" for e in entries))


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def finding_id(role: str, defect: dict) -> str:
    """Content hash of one defect and the critic that reported it."""
    canonical = json.dumps({"role": role, "defect": defect}, sort_keys=True)
    return hashlib.sha256(canonical.encode()).hexdigest()[:12]


def add(result_path: Path, ledger: Path | None = None) -> list[str]:
    """Validate a critic result.json and append its defects as findings.

    Returns the ids added. An invalid result is refused whole and writes
    nothing; a defect already in the ledger is not added again.
    """
    ledger = ledger or default_ledger()
    try:
        raw = Path(result_path).read_text()
    except OSError as exc:
        raise FindingError(f"cannot read {result_path}: {exc}") from None
    problems = validate_result(raw)
    if problems:
        raise FindingError(f"invalid result {result_path}: " + "; ".join(problems))
    payload = json.loads(raw)
    known = {e.get("finding_id") for e in read_ledger(ledger) if e.get("kind") == "finding"}
    added_at = _now()
    entries = []
    for defect in payload["defects"]:
        ident = finding_id(payload["role"], defect)
        if ident in known:
            continue
        known.add(ident)
        entries.append(
            {
                "kind": "finding",
                "finding_id": ident,
                "role": payload["role"],
                "recommendation": payload["recommendation"],
                "source": str(result_path),
                "added_at": added_at,
                "defect": defect,
            }
        )
    if entries:
        _append(ledger, entries)
    return [e["finding_id"] for e in entries]


def decide(ident: str, decision: str, reason: str, ledger: Path | None = None) -> dict:
    """Append a human decision for an existing finding; earlier lines stay untouched."""
    ledger = ledger or default_ledger()
    if decision not in DECISIONS:
        raise FindingError(f"decision must be one of {', '.join(DECISIONS)}, got {decision!r}")
    if not _text(reason):
        raise FindingError("a decision needs a non-empty reason")
    if not any(
        e.get("kind") == "finding" and e.get("finding_id") == ident for e in read_ledger(ledger)
    ):
        raise FindingError(f"no finding {ident!r} in {ledger}")
    entry = {
        "kind": "decision",
        "finding_id": ident,
        "decision": decision,
        "reason": reason.strip(),
        "decided_at": _now(),
    }
    _append(ledger, [entry])
    return entry


def status_table(ledger: Path | None = None) -> list[dict]:
    """One row per finding, in ledger order, with its latest decision or 'pending'."""
    rows: dict[str, dict] = {}
    for e in read_ledger(ledger):
        if e.get("kind") == "finding":
            defect = e.get("defect") or {}
            rows[e["finding_id"]] = {
                "finding_id": e["finding_id"],
                "role": e.get("role"),
                "code": defect.get("code"),
                "severity": defect.get("severity"),
                "claim": defect.get("claim"),
                "status": "pending",
                "reason": "",
            }
        elif e.get("kind") == "decision" and e.get("finding_id") in rows:
            rows[e["finding_id"]].update(status=e["decision"], reason=e["reason"])
    return list(rows.values())
