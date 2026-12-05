from __future__ import annotations

import html
import json
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from .artifacts import read_json, write_json
from .view import in_flight

STATUS_ORDER = [
    "done",
    "shadow",
    "escalated",
    "failed",
    "awaiting_review",
    "awaiting_merge",
    "active",
]


def load_index(repo: Path) -> list[dict]:
    path = repo / "runs" / "dev" / "index.jsonl"
    if not path.exists():
        return []
    out = []
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return out


def canary_status(repo: Path) -> dict:
    path = repo / "runs" / "dev" / "canaries" / "latest.json"
    if not path.exists():
        return {"total": 0, "passed": 0, "failed": 0, "results": []}
    try:
        payload = json.loads(path.read_text())
    except json.JSONDecodeError:
        return {"total": 0, "passed": 0, "failed": 0, "results": []}
    results = payload.get("results") or []
    return {
        "generated_at": payload.get("generated_at"),
        "total": len(results),
        "passed": sum(1 for row in results if row.get("ok")),
        "failed": sum(1 for row in results if not row.get("ok")),
        "results": results,
    }


def load_attestations(repo: Path) -> list[dict]:
    out: list[dict] = []
    for path in sorted((repo / "runs" / "dev" / "tasks").glob("*/merge-attestation.json")):
        payload = read_json(path, None)
        if isinstance(payload, dict):
            out.append(payload)
    return out


def _parse_ts(text: str | None) -> datetime | None:
    if not text:
        return None
    try:
        value = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        return None
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def review_metrics(repo: Path, *, now: datetime | None = None) -> dict:
    """Merge-review observability: queue, latency, waivers, calibration.

    All inputs are deterministic files: merge attestations, the append-only
    approval ledger, review packets, the sync cursor, and the task store.
    """
    from .approvals import load_approvals
    from .pr_sync import cursor_lag_seconds, load_cursor
    from .policy import load_policy

    current = now or datetime.now(timezone.utc)
    attestations = load_attestations(repo)
    approvals = load_approvals(repo)
    rows = load_index(repo)
    queue_dir = repo / "tasks" / "awaiting_review"
    queue_length = len(list(queue_dir.glob("*.yaml"))) if queue_dir.exists() else 0
    merge_rows = [row for row in rows if row.get("merged_commit")]
    splits = [row for row in merge_rows if row.get("reviewer_split")]
    merged_total = len(merge_rows) or len(attestations)
    merged_pr = sum(1 for row in attestations if row.get("channel") == "pr")
    merged_local = sum(1 for row in attestations if row.get("channel") == "local")
    waiver_approvals = [item for item in approvals if item.waivers]
    merge_approvals = [
        item for item in approvals if item.decision in {"merge", "merge_with_waiver"}
    ]
    latencies: list[float] = []
    for attestation in attestations:
        merged_at = _parse_ts(attestation.get("merged_at"))
        state = read_json(
            repo
            / "runs"
            / "dev"
            / "tasks"
            / str(attestation.get("task_id"))
            / "state.json",
            {},
        ) or {}
        started_at = _parse_ts(state.get("started_at"))
        if merged_at and started_at:
            latencies.append((merged_at - started_at).total_seconds() / 3600)
    first_review_latencies: list[float] = []
    for pr_path in (repo / "runs" / "dev" / "tasks").glob("*/pr.json"):
        pr = read_json(pr_path, {}) or {}
        state = read_json(pr_path.parent / "state.json", {}) or {}
        started_at = _parse_ts(state.get("started_at"))
        submitted = [
            _parse_ts(review.get("submittedAt"))
            for review in pr.get("reviews") or []
            if isinstance(review, dict)
        ]
        submitted = [value for value in submitted if value is not None]
        if started_at and submitted:
            first_review_latencies.append(
                (min(submitted) - started_at).total_seconds() / 3600
            )
    sync_failures = 0
    sync_log = repo / "runs" / "dev" / "sync.log"
    if sync_log.exists():
        for line in sync_log.read_text().splitlines()[-200:]:
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if row.get("event") == "sync_pr_failed":
                sync_failures += 1
    policy = load_policy(repo)
    try:
        lag = cursor_lag_seconds(load_cursor(repo, policy), now=current)
    except Exception:  # noqa: BLE001
        lag = None
    rollbacks = sum(1 for row in rows if row.get("rolled_back"))
    calibration_total = 0
    calibration_agree = 0
    for path in (repo / "runs" / "dev" / "tasks").glob("*/review-packet.json"):
        packet = read_json(path, {}) or {}
        task_id = str(packet.get("task_id") or "")
        decision = read_json(path.parent / "decision.json", {}) or {}
        human = decision.get("approval_id")
        if not human:
            continue
        approval = next(
            (item for item in approvals if item.approval_id == human), None
        )
        if approval is None or approval.decision not in {
            "merge",
            "merge_with_waiver",
            "reject",
            "requeue",
        }:
            continue
        verdicts = {
            str(review.get("verdict")) for review in packet.get("reviews") or []
        }
        human_accept = approval.decision in {"merge", "merge_with_waiver"}
        agent_accept = "changes_requested" not in verdicts
        calibration_total += 1
        calibration_agree += int(human_accept == agent_accept)
    return {
        "queue_length": queue_length,
        "merges": len(attestations),
        "pr_merges": merged_pr,
        "local_merges": merged_local,
        "waiver_rate": round(len(waiver_approvals) / len(merge_approvals), 3)
        if merge_approvals
        else 0.0,
        "waivers": len(waiver_approvals),
        "reviewer_disagreement_rate": round(len(splits) / merged_total, 3)
        if merged_total
        else 0.0,
        "reviewer_splits": len(splits),
        "avg_time_to_merge_hours": round(sum(latencies) / len(latencies), 2)
        if latencies
        else 0.0,
        "max_time_to_merge_hours": round(max(latencies), 2) if latencies else 0.0,
        "avg_time_to_first_review_hours": round(
            sum(first_review_latencies) / len(first_review_latencies), 2
        )
        if first_review_latencies
        else 0.0,
        "sync_failures": sync_failures,
        "sync_cursor_lag_seconds": round(lag, 1) if lag is not None else None,
        "sync_cursor_lag_hours": round(lag / 3600, 2) if lag is not None else None,
        # A cursor older than three poll intervals is stale; this is the
        # alertable condition for a stopped poller or an expired token.
        "sync_cursor_stale": bool(
            lag is not None
            and lag > max(3 * policy.sync.poll_interval_seconds, 3600)
        ),
        "rollbacks": rollbacks,
        "rollback_rate": round(rollbacks / merged_total, 3) if merged_total else 0.0,
        "reviewer_calibration": {
            "samples": calibration_total,
            "agreement_rate": round(calibration_agree / calibration_total, 3)
            if calibration_total
            else 0.0,
        },
    }


def metrics(repo: Path, *, now: datetime | None = None) -> dict:
    flight = in_flight(repo, now or datetime.now(timezone.utc))
    rows = load_index(repo)
    by_status = Counter(row.get("status", "unknown") for row in rows)
    by_risk = Counter(str(row.get("risk", "?")) for row in rows)
    done = [row for row in rows if row.get("status") in {"done", "shadow"}]
    merged = [row for row in rows if row.get("merged_commit")]
    first_pass = [row for row in done if int(row.get("rounds", 0)) <= 1]
    escalated = by_status.get("escalated", 0)
    failed = by_status.get("failed", 0)
    total = len(rows)
    cost = sum(float(row.get("cost_usd", 0) or 0) for row in rows)
    rounds = [int(row.get("rounds", 0)) for row in done if row.get("rounds")]
    step_limited = sum(1 for row in rows if row.get("step_limit_reached"))
    max_utilization = max(
        (float(row.get("max_step_utilization", 0.0) or 0.0) for row in rows),
        default=0.0,
    )
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "total": total,
        "in_flight": len(flight["active"]),
        "awaiting_merge": len(flight["awaiting_merge"]),
        "stale": sum(1 for row in flight["active"] if row["stale"]),
        "in_flight_rows": [
            *({**row, "state": "active"} for row in flight["active"]),
            *({**row, "state": "awaiting_merge"} for row in flight["awaiting_merge"]),
        ],
        "by_status": dict(by_status),
        "by_risk": dict(by_risk),
        "merged": len(merged),
        "shadow": by_status.get("shadow", 0),
        "escalated": escalated,
        "failed": failed,
        "first_pass": len(first_pass),
        "first_pass_rate": round(len(first_pass) / len(done), 3) if done else 0.0,
        "autonomy_rate": round(len(merged) / total, 3) if total else 0.0,
        "human_intervention_rate": round(escalated / total, 3) if total else 0.0,
        "avg_rounds": round(sum(rounds) / len(rounds), 2) if rounds else 0.0,
        "cost_usd": round(cost, 6),
        "step_limited": step_limited,
        "max_step_utilization": round(max_utilization, 3),
        "recent": rows[-15:],
        "canaries": canary_status(repo),
        "review": review_metrics(repo),
    }


def dashboard_markdown(repo: Path) -> str:
    m = metrics(repo)
    lines = [
        "# Development dashboard",
        "",
        f"Generated: `{m['generated_at']}`",
        "",
        "| Metric | Value |",
        "|---|---:|",
        f"| Tasks recorded | {m['total']} |",
        f"| Merged | {m['merged']} |",
        f"| Shadow approvals | {m['shadow']} |",
        f"| Escalated to human | {m['escalated']} |",
        f"| Failed | {m['failed']} |",
        f"| First-pass rate | {m['first_pass_rate']:.1%} |",
        f"| Autonomy rate (merged / total) | {m['autonomy_rate']:.1%} |",
        f"| Human intervention rate | {m['human_intervention_rate']:.1%} |",
        f"| Average review rounds | {m['avg_rounds']} |",
        f"| Step-limited runs | {m['step_limited']} |",
        f"| Highest step utilization | {m['max_step_utilization']:.0%} |",
        f"| Recorded model cost | ${m['cost_usd']:.2f} |",
        "",
        "## In flight",
        "",
        f"Active: {m['in_flight']}. Awaiting merge: {m['awaiting_merge']}. Stale: {m['stale']}.",
        "",
        "| Task | State | Phase | Round | Elapsed (s) | Stale |",
        "|---|---|---|---:|---:|---|",
        *(
            f"| {row['task_id']} | {row['state']} | {row['phase'] or '—'} | "
            f"{row['round'] or '—'} | {row['elapsed_s'] if row['elapsed_s'] is not None else '—'} | "
            f"{'yes' if row['stale'] else 'no'} |"
            for row in m["in_flight_rows"]
        ),
        *([] if m["in_flight_rows"] else ["| — | — | — | — | — | — |"]),
        "",
        "## Merge review",
        "",
        "| Metric | Value |",
        "|---|---:|",
        f"| Awaiting review (queue) | {m['review']['queue_length']} |",
        f"| PR merges | {m['review']['pr_merges']} |",
        f"| Local merges | {m['review']['local_merges']} |",
        f"| Waiver rate | {m['review']['waiver_rate']:.1%} |",
        f"| Reviewer disagreement | {m['review']['reviewer_disagreement_rate']:.1%} |",
        f"| Average time to merge | {m['review']['avg_time_to_merge_hours']:.2f} h |",
        f"| Average time to first review | "
        f"{m['review']['avg_time_to_first_review_hours']:.2f} h |",
        f"| Sync failures (last 200 log lines) | {m['review']['sync_failures']} |",
        f"| Sync cursor lag | "
        + (
            f"{m['review']['sync_cursor_lag_hours']:.2f} h"
            + (" (STALE)" if m["review"].get("sync_cursor_stale") else "")
            if m["review"].get("sync_cursor_lag_hours") is not None
            else "no cursor"
        )
        + " |",
        f"| Rollback rate | {m['review']['rollback_rate']:.1%} |",
        f"| Reviewer calibration | "
        f"{m['review']['reviewer_calibration']['agreement_rate']:.1%} "
        f"({m['review']['reviewer_calibration']['samples']} samples) |",
        "",
        "## By risk",
        "",
        "| Risk | Tasks |",
        "|---|---:|",
    ]
    for risk, count in sorted(m["by_risk"].items()):
        lines.append(f"| {risk} | {count} |")
    c = m["canaries"]
    lines += [
        "",
        "## Held-out canaries",
        "",
        f"Passed {c['passed']} of {c['total']}."
        + (f" Generated: `{c.get('generated_at')}`." if c.get("generated_at") else ""),
        "",
        "| Task | Result | Status | Rounds |",
        "|---|---|---|---:|",
    ]
    if c["results"]:
        for row in c["results"]:
            lines.append(
                f"| {row.get('task_id','?')} | {'PASS' if row.get('ok') else 'FAIL'} | "
                f"{row.get('status','?')} | {row.get('rounds','?')} |"
            )
    else:
        lines.append("| — | — | — | — |")
    lines += ["", "## Recent tasks", "", "| Task | Status | Risk | Rounds | Reason |", "|---|---|---:|---:|---|"]
    for row in m["recent"]:
        reason = str(row.get("reason", "")).replace("|", "\\|")[:100]
        lines.append(
            f"| {row.get('task_id','?')} | {row.get('status','?')} | "
            f"{row.get('risk','?')} | {row.get('rounds','?')} | {reason} |"
        )
    return "\n".join(lines) + "\n"


def dashboard_html(repo: Path) -> str:
    m = metrics(repo)
    rows = []
    for row in m["recent"]:
        rows.append(
            "<tr>"
            f"<td>{html.escape(str(row.get('task_id','')))}</td>"
            f"<td><span class='pill {html.escape(str(row.get('status','')))}'>"
            f"{html.escape(str(row.get('status','')))}</span></td>"
            f"<td>{html.escape(str(row.get('risk','')))}</td>"
            f"<td>{html.escape(str(row.get('rounds','')))}</td>"
            f"<td>{html.escape(str(row.get('reason',''))[:160])}</td>"
            "</tr>"
        )
    flight_rows = "".join(
        "<tr>"
        + "".join(
            f"<td>{html.escape(str(value))}</td>"
            for value in (
                row["task_id"], row["state"], row["phase"] or "—", row["round"] or "—",
                "yes" if row["stale"] else "no",
            )
        )
        + "</tr>"
        for row in m["in_flight_rows"]
    )
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>Development dashboard</title>
<style>
:root {{ color-scheme: light dark; }}
body {{ font: 15px/1.5 system-ui, sans-serif; margin: 2rem auto; max-width: 1000px; padding: 0 1rem; }}
h1 {{ margin-bottom: .25rem; }}
.muted {{ color: #666; }}
.cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: .75rem; margin: 1.5rem 0; }}
.card {{ border: 1px solid #8884; border-radius: 10px; padding: .9rem 1rem; }}
.card b {{ display: block; font-size: 1.5rem; }}
table {{ border-collapse: collapse; width: 100%; }}
th, td {{ text-align: left; border-bottom: 1px solid #8884; padding: .45rem .5rem; }}
.pill {{ border-radius: 999px; padding: .1rem .55rem; font-size: .85em; background: #8883; }}
.pill.done {{ background: #2a7f3f33; }}
.pill.escalated {{ background: #b7791f33; }}
.pill.failed {{ background: #b8323233; }}
.pill.shadow {{ background: #4a556833; }}
</style></head><body>
<h1>Development dashboard</h1>
<p class="muted">Generated {html.escape(m['generated_at'])}</p>
<div class="cards">
  <div class="card"><span>Tasks</span><b>{m['total']}</b></div>
  <div class="card"><span>Merged</span><b>{m['merged']}</b></div>
  <div class="card"><span>Escalated</span><b>{m['escalated']}</b></div>
  <div class="card"><span>First-pass</span><b>{m['first_pass_rate']:.0%}</b></div>
  <div class="card"><span>Autonomy</span><b>{m['autonomy_rate']:.0%}</b></div>
  <div class="card"><span>Canaries</span><b>{m['canaries']['passed']}/{m['canaries']['total']}</b></div>
  <div class="card"><span>Awaiting review</span><b>{m['review']['queue_length']}</b></div>
  <div class="card"><span>Waiver rate</span><b>{m['review']['waiver_rate']:.0%}</b></div>
  <div class="card"><span>Time to merge</span><b>{m['review']['avg_time_to_merge_hours']:.1f}h</b></div>
  <div class="card"><span>Step-limited</span><b>{m['step_limited']}</b></div>
  <div class="card"><span>Max steps</span><b>{m['max_step_utilization']:.0%}</b></div>
  <div class="card"><span>Cost</span><b>${m['cost_usd']:.2f}</b></div>
</div>
<h2>In flight</h2>
<p class="muted">Active {m['in_flight']} · awaiting merge {m['awaiting_merge']} · stale {m['stale']}</p>
<table><thead><tr><th>Task</th><th>State</th><th>Phase</th><th>Round</th><th>Stale</th></tr></thead>
<tbody>{flight_rows or '<tr><td colspan="5">Nothing in flight.</td></tr>'}</tbody></table>
<h2>Recent tasks</h2>
<table><thead><tr><th>Task</th><th>Status</th><th>Risk</th><th>Rounds</th><th>Reason</th></tr></thead>
<tbody>{''.join(rows) or '<tr><td colspan="5">No tasks yet.</td></tr>'}</tbody></table>
</body></html>
"""


def write_dashboard(repo: Path) -> dict:
    reports = repo / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    md = reports / "dev_dashboard.md"
    html_path = reports / "dev_dashboard.html"
    md.write_text(dashboard_markdown(repo))
    html_path.write_text(dashboard_html(repo))
    write_json(repo / "runs" / "dev" / "dashboard.json", metrics(repo))
    return {"markdown": str(md), "html": str(html_path), "metrics": metrics(repo)}


def daily_digest(repo: Path, *, days: int = 1) -> str:
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    rows = []
    for row in load_index(repo):
        try:
            ts = datetime.fromisoformat(str(row.get("ts", "")).replace("Z", "+00:00"))
        except ValueError:
            continue
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        if ts >= cutoff:
            rows.append(row)
    m = metrics(repo)
    lines = [
        f"# Development digest — {date.today().isoformat()}",
        "",
        f"Last {days} day(s): {len(rows)} task outcome(s).",
        f"Merged: {sum(1 for r in rows if r.get('merged_commit'))}; "
        f"escalated: {sum(1 for r in rows if r.get('status') == 'escalated')}; "
        f"failed: {sum(1 for r in rows if r.get('status') == 'failed')}.",
        "",
        "## Outcomes",
        "",
    ]
    for row in rows:
        lines.append(
            f"- `{row.get('task_id')}` — **{row.get('status')}** "
            f"(risk {row.get('risk')}, {row.get('rounds', 0)} round(s)): "
            f"{row.get('reason', '')}"
        )
    if not rows:
        lines.append("- No outcomes in this window.")
    lines += ["", f"Overall first-pass rate: {m['first_pass_rate']:.1%}", ""]
    return "\n".join(lines)
