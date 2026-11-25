from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Iterable

from .artifacts import read_json, utcnow
from .models import Task
from .policy import DevPolicy, NON_WAIVABLE_GATES, protected_hits

SEVERITY_ORDER = {"blocker": 0, "major": 1, "minor": 2, "nit": 3}

_HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")
_SECRET_PATTERNS = (
    re.compile(r"sk-[A-Za-z0-9]{16,}"),
    re.compile(r"gh[pousr]_[A-Za-z0-9]{16,}"),
    re.compile(r"-----BEGIN (RSA |OPENSSH |EC )?PRIVATE KEY-----"),
    re.compile(r"(OPENCODE|ANTHROPIC|CLAUDE_CODE)_[A-Z_]*(?:KEY|TOKEN)\s*=\s*\S+"),
)

# A changed file under these prefixes is part of the scientific contract: it is
# a blocker for a human even when the mechanical gate is green.
_SCIENTIFIC_PREFIXES = (
    "specs/",
    "data/",
    "registry/",
    "eval/",
    "reports/final_report.md",
    "reports/lockbox_report.md",
)
_DEPENDENCY_FILES = {
    "pyproject.toml",
    "uv.lock",
    "requirements.txt",
    "requirements-dev.txt",
}


def canonical_json(payload: Any) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)


def canonical_sha256(payload: Any) -> str:
    return hashlib.sha256(canonical_json(payload).encode()).hexdigest()


def _read(path: Path, default: Any = None) -> Any:
    return read_json(path, default)


def parse_diff(diff: str) -> list[dict]:
    """Parse a unified diff into per-file added lines and counters.

    Binary and mode-only changes still appear as changed files. Added lines are
    kept with their new-file line numbers so an attention point can cite one.
    """
    files: list[dict] = []
    current: dict | None = None
    new_line = 0
    for raw in diff.splitlines():
        if raw.startswith("diff --git "):
            match = re.match(r"diff --git a/(.*?) b/(.*)$", raw)
            path = match.group(2) if match else ""
            current = {
                "file": path,
                "added": [],
                "removed": [],
                "added_lines": 0,
                "deleted_lines": 0,
            }
            files.append(current)
            new_line = 0
            continue
        if current is None:
            continue
        if raw.startswith("+++ b/"):
            current["file"] = raw[6:]
            continue
        if raw.startswith("--- "):
            continue
        if raw.startswith("Binary files "):
            continue
        match = _HUNK.match(raw)
        if match:
            new_line = int(match.group(1))
            continue
        if raw.startswith("+") and not raw.startswith("+++"):
            current["added"].append((new_line, raw[1:]))
            current["added_lines"] += 1
            new_line += 1
            continue
        if raw.startswith("-") and not raw.startswith("---"):
            current["removed"].append(raw[1:])
            current["deleted_lines"] += 1
            continue
        if raw.startswith(" "):
            new_line += 1
    # A pure rename or mode change has no hunks but is still a changed file.
    for entry in files:
        if not entry["file"]:
            entry["file"] = "<unknown>"
    return files


def changed_files_from_diff(diff: str) -> list[str]:
    return [entry["file"] for entry in parse_diff(diff) if entry["file"]]


def _gate_map(gates: Iterable[dict]) -> dict[str, dict]:
    return {
        str(gate.get("name")): gate
        for gate in gates
        if isinstance(gate, dict) and gate.get("name")
    }


def _normalize_report(raw: Any) -> dict:
    if not isinstance(raw, dict):
        return {"ok": False, "gates": []}
    return {
        "ok": bool(raw.get("ok")),
        "auto_merge_ok": bool(raw.get("auto_merge_ok", raw.get("ok"))),
        "human_required": list(raw.get("human_required") or []),
        "gates": list(raw.get("gates") or []),
    }


def reviewer_payloads(run_dir: Path, decision: dict) -> list[dict]:
    files = sorted(
        run_dir.glob("out/review-*.json"),
        key=lambda p: [int(part) for part in re.findall(r"\d+", p.name)],
    )
    reviews: list[dict] = []
    for index, path in enumerate(files):
        payload = _read(path, {}) or {}
        role = "reviewer" if index == 0 else "reviewer_alt"
        reviews.append(
            {
                "role": role,
                "verdict": payload.get("verdict"),
                "findings": [
                    finding
                    for finding in (payload.get("findings") or [])
                    if isinstance(finding, dict)
                ],
            }
        )
    if reviews:
        return reviews
    for index, payload in enumerate(decision.get("reviews") or []):
        if not isinstance(payload, dict):
            continue
        reviews.append(
            {
                "role": "reviewer" if index == 0 else "reviewer_alt",
                "verdict": payload.get("verdict"),
                "findings": [
                    finding
                    for finding in (payload.get("findings") or [])
                    if isinstance(finding, dict)
                ],
            }
        )
    return reviews


def reviewer_split(reviews: list[dict]) -> bool:
    verdicts = {str(review.get("verdict")) for review in reviews}
    return "approve" in verdicts and "changes_requested" in verdicts


def _size_waiver(gate: dict, policy: DevPolicy) -> dict | None:
    if not policy.waivable("size") or gate.get("ok"):
        return None
    evidence = gate.get("evidence") or {}
    lines = int(evidence.get("lines") or 0)
    limit_lines = int(evidence.get("limit_lines") or 0)
    files = int(evidence.get("files") or 0)
    limit_files = int(evidence.get("limit_files") or 0)
    overs = []
    if lines > limit_lines:
        overs.append(f"{lines} changed lines > {limit_lines}")
    if files > limit_files:
        overs.append(f"{files} changed files > {limit_files}")
    if not overs:
        overs.append("the contract size budget")
    return {
        "gate": "size",
        "current": lines,
        "limit": limit_lines,
        "policy_cap": policy.gates.max_diff_lines,
        "reason": "size overage: " + ", ".join(overs),
    }


def _coverage_waiver(gate: dict, policy: DevPolicy) -> dict | None:
    if not policy.waivable("coverage_delta"):
        return None
    if gate.get("ok") and not gate.get("human_required"):
        return None
    rows = (gate.get("evidence") or {}).get("rows") or []
    drops = [row for row in rows if float(row.get("delta", 0.0)) < 0]
    if not drops:
        return None
    files = ", ".join(str(row.get("file")) for row in drops)
    worst = min(float(row.get("delta", 0.0)) for row in drops)
    return {
        "gate": "coverage_delta",
        "current": round(worst, 2),
        "limit": 0,
        "policy_cap": None,
        "reason": f"coverage dropped on {files} (worst {worst:+.2f})",
    }


def requested_waivers(gates: dict[str, dict], policy: DevPolicy) -> list[dict]:
    waivers: list[dict] = []
    size = gates.get("size")
    if size is not None:
        waiver = _size_waiver(size, policy)
        if waiver:
            waivers.append(waiver)
    coverage = gates.get("coverage_delta")
    if coverage is not None:
        waiver = _coverage_waiver(coverage, policy)
        if waiver:
            waivers.append(waiver)
    return waivers


def _add(
    points: list[dict],
    *,
    severity: str,
    file: str,
    line: int,
    reason: str,
    source: str,
) -> None:
    candidate = {
        "severity": severity,
        "file": file,
        "line": int(line or 0),
        "reason": reason,
        "source": source,
    }
    if candidate not in points:
        points.append(candidate)


def _diff_heuristics(
    diff: str,
    policy: DevPolicy,
    changed_files: list[str],
) -> list[dict]:
    points: list[dict] = []
    files = parse_diff(diff)
    test_added = sum(
        entry["added_lines"]
        for entry in files
        if entry["file"].startswith("tests/")
    )
    source_added = sum(
        entry["added_lines"]
        for entry in files
        if entry["file"].startswith("src/")
    )
    for entry in files:
        path = entry["file"]
        for line_no, text in entry["added"]:
            stripped = text.strip()
            if path.startswith("tests/"):
                if re.search(
                    r"pytest\.mark\.(skip|xfail)|unittest\.skip|@skip\b", stripped
                ):
                    _add(
                        points,
                        severity="major",
                        file=path,
                        line=line_no,
                        reason="test skipped or expected-failure marker added",
                        source="diff_heuristic",
                    )
                if stripped == "assert True":
                    _add(
                        points,
                        severity="major",
                        file=path,
                        line=line_no,
                        reason="weakened assertion (assert True)",
                        source="diff_heuristic",
                    )
            for pattern in _SECRET_PATTERNS:
                if pattern.search(text):
                    _add(
                        points,
                        severity="blocker",
                        file=path,
                        line=line_no,
                        reason="secret-like string in the diff",
                        source="gate",
                    )
                    break
            if path.startswith("src/"):
                if re.search(
                    r"^(async\s+def|def|class)\s+[A-Za-z][A-Za-z0-9_]*", stripped
                ) or re.match(
                    r"^@(app|router)\.(get|post|put|delete|patch)\(", stripped
                ):
                    _add(
                        points,
                        severity="major",
                        file=path,
                        line=line_no,
                        reason="new public API/symbol; check compatibility",
                        source="diff_heuristic",
                    )
                if re.search(
                    r"(^|\s)(import\s+(time|random)\b|from\s+(time|random)\b|"
                    r"datetime\.now\(|time\.time\(|random\.)",
                    stripped,
                ):
                    _add(
                        points,
                        severity="minor",
                        file=path,
                        line=line_no,
                        reason="nondeterminism (time/random) in source",
                        source="diff_heuristic",
                    )
                if re.search(r"\b(requests|httpx|urllib)\.", stripped):
                    _add(
                        points,
                        severity="minor",
                        file=path,
                        line=line_no,
                        reason="network access in source",
                        source="diff_heuristic",
                    )
            if path.startswith("src/") and (
                "/migrations/" in f"/{path}" or "/alembic/" in f"/{path}"
            ):
                _add(
                    points,
                    severity="major",
                    file=path,
                    line=line_no,
                    reason="schema/migration change",
                    source="diff_heuristic",
                )
            if re.match(r"^(CREATE|ALTER)\s+TABLE\b", stripped, re.IGNORECASE):
                _add(
                    points,
                    severity="major",
                    file=path,
                    line=line_no,
                    reason="schema/migration change",
                    source="diff_heuristic",
                )
        for text in entry["removed"]:
            if path.startswith("tests/") and re.match(r"\s*assert\s+", text):
                _add(
                    points,
                    severity="major",
                    file=path,
                    line=0,
                    reason="assertion removed in tests; prove the behavior is still covered",
                    source="diff_heuristic",
                )
    if source_added and test_added > 2 * source_added and test_added >= 50:
        _add(
            points,
            severity="nit",
            file="tests/",
            line=0,
            reason=f"large test-to-code ratio ({test_added} test lines vs {source_added} source lines)",
            source="diff_heuristic",
        )
    return points


def build_attention_points(
    *,
    task: Task,
    policy: DevPolicy,
    diff: str,
    changed_files: list[str],
    gates: dict[str, dict],
    reviews: list[dict],
    waivers: list[dict],
) -> list[dict]:
    points: list[dict] = []
    for gate_name in ("protected", "critical_paths"):
        gate = gates.get(gate_name)
        if not gate:
            continue
        for path in (gate.get("evidence") or {}).get("paths") or []:
            _add(
                points,
                severity="blocker",
                file=str(path),
                line=0,
                reason=f"{gate_name.replace('_', ' ')} gate hit; the merge authority is in the diff",
                source="gate",
            )
    for path in changed_files:
        if path.startswith(_SCIENTIFIC_PREFIXES):
            _add(
                points,
                severity="blocker",
                file=path,
                line=0,
                reason="scientific contract path (lockbox/registry/data/specs/eval)",
                source="diff_heuristic",
            )
        if path in _DEPENDENCY_FILES or path.rsplit("/", 1)[-1] in _DEPENDENCY_FILES:
            _add(
                points,
                severity="major",
                file=path,
                line=0,
                reason="dependency change; requires sign-off",
                source="gate",
            )
    coverage = gates.get("coverage_delta")
    if coverage and (not coverage.get("ok") or coverage.get("human_required")):
        _add(
            points,
            severity="major",
            file="",
            line=0,
            reason=str(coverage.get("detail") or "coverage delta requires review"),
            source="gate",
        )
    size = gates.get("size")
    if size and not size.get("ok"):
        _add(
            points,
            severity="major",
            file="",
            line=0,
            reason=str(size.get("detail") or "size gate failed"),
            source="gate",
        )
    secrets = gates.get("secrets")
    if secrets and not secrets.get("ok"):
        _add(
            points,
            severity="blocker",
            file="",
            line=0,
            reason=str(secrets.get("detail") or "secret-like strings in the diff"),
            source="gate",
        )
    if reviewer_split(reviews):
        _add(
            points,
            severity="major",
            file="",
            line=0,
            reason="reviewer split: one approval and one change request",
            source="reviewer",
        )
    for review in reviews:
        for finding in review.get("findings") or []:
            severity = str(finding.get("severity") or "").lower()
            if severity not in {"blocker", "major"}:
                continue
            _add(
                points,
                severity=severity,
                file=str(finding.get("file") or ""),
                line=int(finding.get("line") or 0),
                reason=str(
                    finding.get("issue")
                    or finding.get("reason")
                    or finding.get("summary")
                    or "reviewer finding"
                ),
                source="reviewer",
            )
    for waiver in waivers:
        _add(
            points,
            severity="major",
            file="",
            line=0,
            reason=f"waiver requested for {waiver['gate']}: {waiver['reason']}",
            source="gate",
        )
    points.extend(_diff_heuristics(diff, policy, changed_files))
    points.sort(
        key=lambda point: (
            SEVERITY_ORDER.get(point["severity"], 9),
            point["file"],
            point["line"],
            point["reason"],
        )
    )
    return points


def route_channel(task: Task, packet: dict, policy: DevPolicy) -> str:
    """Deterministic risk routing: local fast-forward or GitHub PR.

    The decision is policy, not prose. Risk 3 is governed by `risk_3_merge`;
    every other condition is an explicit `pr_required_when` rule.
    """
    if task.risk >= 3:
        return "pr" if policy.auto_merge.risk_3_merge == "pr" else "local"
    rules = set(policy.auto_merge.pr_required_when)
    if task.depends_on:
        return "pr"
    if "risk_3" in rules and task.risk >= 3:
        return "pr"
    gate_map = packet.get("_gates_by_name") or {}
    if not gate_map:
        gate_map = _gate_map(
            list((packet.get("gates") or {}).get("pre", {}).get("gates") or [])
            + list((packet.get("gates") or {}).get("post", {}).get("gates") or [])
        )
    if "protected_path" in rules and (
        (gate_map.get("protected") or {}).get("evidence", {}).get("paths")
        or protected_hits(packet["diff"]["changed_files"], policy.protected)
    ):
        return "pr"
    if "critical_path" in rules and (
        (gate_map.get("critical_paths") or {}).get("evidence", {}).get("paths")
        or protected_hits(
            packet["diff"]["changed_files"], policy.auto_merge.critical_paths
        )
    ):
        return "pr"
    if "waiver" in rules and packet.get("waivers"):
        return "pr"
    if "coverage_drop" in rules and (
        gate_map.get("coverage_delta") or {}
    ).get("human_required"):
        return "pr"
    if "reviewer_split" in rules and reviewer_split(packet.get("reviews") or []):
        return "pr"
    if "size_over_task_cap" in rules and not (gate_map.get("size") or {}).get(
        "ok", True
    ):
        return "pr"
    return "local"


def _proposed_decision(
    packet: dict, *, non_waivable_failures: list[str]
) -> str:
    gates = packet["gates"]
    reviews = packet.get("reviews") or []
    verifier = packet.get("verifier") or {}
    if non_waivable_failures:
        return "reject"
    if not gates["pre"]["ok"] or not gates["post"]["ok"]:
        return "merge_with_waiver" if packet.get("waivers") else "reject"
    if verifier.get("verdict") not in (None, "pass"):
        return "reject"
    if any(review.get("verdict") == "changes_requested" for review in reviews):
        return "requeue"
    if packet.get("waivers"):
        return "merge_with_waiver"
    return "merge"


def build_review_packet(
    task: Task,
    run_dir: Path,
    *,
    worktree: Any | None = None,
    policy: DevPolicy | None = None,
    channel: str | None = None,
    post_report: dict | None = None,
) -> dict:
    """Assemble the deterministic review packet.

    Facts come from run artifacts and the diff; no model writes into this
    structure. `worktree` may be a `Worktree`, a path, or omitted, in which
    case the recorded `patch.diff` is the source of truth.
    """
    policy = policy or DevPolicy()
    run_dir = Path(run_dir)
    if hasattr(worktree, "diff"):
        diff = worktree.diff(getattr(worktree, "base", None))
        changed = list(worktree.changed_files(getattr(worktree, "base", None)))
        added, deleted = worktree.diff_numstat(getattr(worktree, "base", None))
        commit = worktree.commit_sha()
    else:
        diff = (run_dir / "patch.diff").read_text() if (run_dir / "patch.diff").exists() else ""
        changed = changed_files_from_diff(diff)
        parsed = parse_diff(diff)
        added = sum(entry["added_lines"] for entry in parsed)
        deleted = sum(entry["deleted_lines"] for entry in parsed)
        commit = (read_json(run_dir / "decision.json", {}) or {}).get("commit")
    decision = read_json(run_dir / "decision.json", {}) or {}
    task_sha = (
        (run_dir / "task.sha256").read_text().strip()
        if (run_dir / "task.sha256").exists()
        else task.sha256()
    )
    pre = _normalize_report(read_json(run_dir / "gates-pre.json"))
    post = _normalize_report(
        post_report
        if post_report is not None
        else read_json(
            run_dir / "gates-post.json",
            read_json(run_dir / "gates.json", read_json(run_dir / "gates-merge.json")),
        )
    )
    gate_list = list(pre["gates"]) + list(post["gates"])
    gate_map = _gate_map(gate_list)
    reviews = reviewer_payloads(run_dir, decision)
    verifier = read_json(run_dir / "out" / "verifier.json", decision.get("verifier") or {}) or {}
    guard = read_json(
        run_dir / "out" / "science_guard.json", decision.get("science_guard") or {}
    ) or {}
    waivers = requested_waivers(gate_map, policy)
    packet: dict = {
        "task_id": task.id,
        "risk": task.risk,
        "goal": task.goal,
        "channel": channel or "local",
        "commit": commit,
        "diff_sha256": hashlib.sha256(diff.encode()).hexdigest(),
        "task_sha256": task_sha,
        "policy_sha256": canonical_sha256(policy.model_dump(mode="json")),
        "evidence_hash": "",
        "diff": {
            "files": len(changed),
            "added": added,
            "deleted": deleted,
            "lines": added + deleted,
            "changed_files": changed,
        },
        "gates": {"pre": pre, "post": post},
        "reviews": reviews,
        "verifier": {
            "verdict": verifier.get("verdict"),
            "checks": verifier.get("checks") or [],
        },
        "science_guard": {
            "verdict": guard.get("verdict"),
            "checks": guard.get("checks") or [],
        },
        "attention_points": [],
        "waivers": waivers,
        "proposed_decision": "merge",
        "rollback": f"revert {commit}" if commit else "revert <merged sha>",
        "verification_commands": [
            *task.acceptance,
            "make gate",
        ],
        "_gates_by_name": gate_map,
    }
    packet["attention_points"] = build_attention_points(
        task=task,
        policy=policy,
        diff=diff,
        changed_files=changed,
        gates=gate_map,
        reviews=reviews,
        waivers=waivers,
    )
    packet["channel"] = channel or route_channel(task, packet, policy)
    non_waivable = []
    for name, gate in gate_map.items():
        if gate.get("ok"):
            continue
        if name in NON_WAIVABLE_GATES or not policy.waivable(name):
            non_waivable.append(name)
    packet["non_waivable_failures"] = non_waivable
    packet["proposed_decision"] = _proposed_decision(
        packet, non_waivable_failures=non_waivable
    )
    packet["evidence_hash"] = evidence_hash(packet)
    return packet


def evidence_hash(packet: dict) -> str:
    """Hash the facts a human approval is bound to.

    Canonical JSON, sorted keys, no timestamps or durations. A rebase that
    preserves the diff keeps this hash; any content, gate, review, waiver, or
    policy change invalidates it.
    """
    gate_statuses: dict[str, bool] = {}
    for stage in ("pre", "post"):
        for gate in (packet.get("gates") or {}).get(stage, {}).get("gates", []):
            if isinstance(gate, dict) and gate.get("name"):
                gate_statuses[str(gate["name"])] = bool(gate.get("ok"))
    payload = {
        "task_sha256": packet.get("task_sha256"),
        "diff_sha256": packet.get("diff_sha256"),
        "policy_sha256": packet.get("policy_sha256"),
        "gate_statuses": gate_statuses,
        "reviews": [
            {
                "role": review.get("role"),
                "verdict": review.get("verdict"),
                "findings_hash": canonical_sha256(review.get("findings") or []),
            }
            for review in packet.get("reviews") or []
        ],
        "verifier_verdict": (packet.get("verifier") or {}).get("verdict"),
        "science_guard_verdict": (packet.get("science_guard") or {}).get("verdict"),
        "waivers": [
            {"gate": waiver.get("gate"), "reason": waiver.get("reason")}
            for waiver in packet.get("waivers") or []
        ],
    }
    return canonical_sha256(payload)


def write_review_packet(run_dir: Path, packet: dict) -> dict:
    run_dir = Path(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    public = {key: value for key, value in packet.items() if not key.startswith("_")}
    (run_dir / "review-packet.json").write_text(
        json.dumps(public, indent=2, sort_keys=False, default=str) + "\n"
    )
    (run_dir / "review-packet.md").write_text(render_packet_markdown(public))
    return public


def load_review_packet(run_dir: Path) -> dict | None:
    return read_json(Path(run_dir) / "review-packet.json")


def human_reasons(packet: dict) -> list[str]:
    reasons: list[str] = []
    if int(packet.get("risk", 0)) >= 3:
        reasons.append("risk 3 / scientific or merge-authority change")
    if packet.get("waivers"):
        reasons.append(
            "waiver requested: "
            + ", ".join(str(waiver["gate"]) for waiver in packet["waivers"])
        )
    if any(point["severity"] == "blocker" for point in packet.get("attention_points") or []):
        reasons.append("a blocker attention point needs a human decision")
    if reviewer_split(packet.get("reviews") or []):
        reasons.append("reviewer disagreement")
    if not reasons:
        reasons.append("policy routes this run through the PR channel")
    return reasons


def _gate_detail(packet: dict, name: str) -> str:
    for stage in ("post", "pre"):
        for gate in (packet.get("gates") or {}).get(stage, {}).get("gates", []):
            if gate.get("name") == name:
                return str(gate.get("detail") or "")
    return "not recorded"


def render_pr_body(packet: dict) -> str:
    diff = packet.get("diff") or {}
    files = diff.get("changed_files") or []
    lines = [
        "## What changed",
        "",
        f"`{packet.get('task_id')}` changes {len(files)} file(s), "
        f"+{diff.get('added', 0)}/−{diff.get('deleted', 0)} lines. "
        f"Risk {packet.get('risk')}. {str(packet.get('goal') or '').strip()}",
        "",
        "Changed files: " + (", ".join(f"`{path}`" for path in files) or "none"),
        "",
        "## ⚠️ Review these first",
        "",
    ]
    points = packet.get("attention_points") or []
    if points:
        for index, point in enumerate(points, start=1):
            location = (
                f"`{point['file']}:{point['line']}`"
                if point.get("line")
                else (f"`{point['file']}`" if point.get("file") else "repository-wide")
            )
            lines.append(
                f"{index}. {location} — {point['reason']} "
                f"({point['severity']}, {point['source']})."
            )
    else:
        lines.append("No attention points; the evidence table below is the record.")
    lines += ["", "## Why this needs a human", ""]
    for reason in human_reasons(packet):
        lines.append(f"- {reason}")
    lines += [
        "",
        "## Evidence",
        "",
        "| Gate | Result |",
        "|---|---|",
    ]
    gate_names: list[str] = []
    for stage in ("pre", "post"):
        for gate in (packet.get("gates") or {}).get(stage, {}).get("gates", []):
            name = str(gate.get("name"))
            if name in gate_names:
                continue
            gate_names.append(name)
            detail = str(gate.get("detail") or "")[:120].replace("|", "\\|")
            lines.append(
                f"| {name} | {'pass' if gate.get('ok') else 'fail'} — {detail} |"
            )
    if not gate_names:
        lines.append("| — | no gate evidence recorded |")
    lines += [
        "",
        f"Local gate report: `{packet.get('diff_sha256', '')[:16]}` · "
        f"evidence `{packet.get('evidence_hash', '')[:16]}`",
        "",
    ]
    waivers = packet.get("waivers") or []
    lines += ["## Waiver requested", ""]
    if waivers:
        for waiver in waivers:
            lines.append(
                f"`{waiver['gate']}`: current {waiver.get('current')} > limit "
                f"{waiver.get('limit')}; policy cap {waiver.get('policy_cap')}. "
                f"Reason: {waiver.get('reason')}"
            )
    else:
        lines.append("None.")
    lines += [
        "",
        "## Not covered / known limitations",
        "",
        "See `runs/dev/tasks/"
        f"{packet.get('task_id')}/` for the full run evidence. The packet does "
        "not claim real-time vintages or scientific re-validation.",
        "",
        "## How to verify locally",
        "",
        "```bash",
    ]
    for command in packet.get("verification_commands") or []:
        lines.append(command)
    lines += [
        "```",
        "",
        "## Rollback",
        "",
        f"{packet.get('rollback')}.",
        "",
    ]
    return "\n".join(lines)


def render_packet_markdown(packet: dict) -> str:
    lines = [
        f"# Review packet — {packet.get('task_id')}",
        "",
        f"- Risk: {packet.get('risk')}",
        f"- Channel: `{packet.get('channel')}`",
        f"- Proposed decision: `{packet.get('proposed_decision')}`",
        f"- Evidence hash: `{packet.get('evidence_hash')}`",
        f"- Diff SHA-256: `{packet.get('diff_sha256')}`",
        f"- Commit: `{packet.get('commit')}`",
        "",
        "## Attention points",
        "",
    ]
    points = packet.get("attention_points") or []
    if points:
        lines += ["| Severity | Location | Reason | Source |", "|---|---|---|---|"]
        for point in points:
            lines.append(
                f"| {point['severity']} | `{point['file']}:{point['line']}` | "
                f"{point['reason']} | {point['source']} |"
            )
    else:
        lines.append("None.")
    lines += ["", "## Waivers", ""]
    if packet.get("waivers"):
        for waiver in packet["waivers"]:
            lines.append(f"- `{waiver['gate']}`: {waiver['reason']}")
    else:
        lines.append("None.")
    lines += ["", "## PR body", "", render_pr_body(packet)]
    return "\n".join(lines)


def generated_at() -> str:
    return utcnow()
