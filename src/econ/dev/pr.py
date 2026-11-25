from __future__ import annotations

import fnmatch
import json
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Protocol

from .artifacts import read_json, write_json
from .models import Task
from .policy import DevPolicy
from .review import render_pr_body
from .tasks import TaskStore
from .workspace import GitError, Worktree, git


class PRError(RuntimeError):
    pass


class PRClient(Protocol):
    def view(self, number: int) -> dict: ...
    def find_by_head(self, head: str) -> dict | None: ...
    def create(
        self, *, title: str, body: str, base: str, head: str, labels: list[str]
    ) -> dict: ...
    def edit(
        self, number: int, *, title: str, body: str, base: str | None = None
    ) -> dict: ...
    def add_labels(self, number: int, labels: list[str]) -> None: ...
    def request_reviewers(self, number: int, reviewers: list[str]) -> None: ...
    def mark_ready(self, number: int) -> None: ...
    def comment(self, number: int, body: str) -> None: ...
    def list_prs(self, state: str = "all", limit: int = 100) -> list[dict]: ...


class GitHubPRClient:
    """Thin `gh` wrapper.

    The client owns network calls only. Every policy decision (labels, base
    branch, body, reviewers) is made by the deterministic caller, so a fake
    client can exercise the whole flow in tests.
    """

    FIELDS = (
        "number,url,state,isDraft,mergedAt,mergeCommit,headRefName,"
        "baseRefName,baseRefOid,reviews,statusCheckRollup,title,body,author"
    )

    def __init__(self, repo: Path, executable: str = "gh", slug: str | None = None):
        self.repo = repo
        self.executable = executable
        self.slug = slug or None

    def _run(
        self, args: list[str], *, check: bool = True
    ) -> subprocess.CompletedProcess[str]:
        command = [self.executable, *args]
        if self.slug:
            command.extend(["--repo", self.slug])
        proc = subprocess.run(
            command,
            cwd=self.repo,
            capture_output=True,
            text=True,
            check=False,
        )
        if check and proc.returncode != 0:
            raise PRError(
                f"gh {' '.join(args)} failed ({proc.returncode}): "
                f"{(proc.stderr or proc.stdout).strip()[:1000]}"
            )
        return proc

    def _json(self, args: list[str]) -> dict | list:
        proc = self._run(args)
        text = proc.stdout.strip()
        start = min(
            (index for index in (text.find("["), text.find("{")) if index >= 0),
            default=-1,
        )
        if start == -1:
            raise PRError("gh returned no JSON")
        return json.loads(text[start:])

    def view(self, number: int) -> dict:
        return dict(self._json(["pr", "view", str(number), "--json", self.FIELDS]))

    def find_by_head(self, head: str) -> dict | None:
        rows = self._json(
            [
                "pr",
                "list",
                "--head",
                head,
                "--state",
                "all",
                "--limit",
                "10",
                "--json",
                "number,url,state,isDraft,headRefName,baseRefName,mergedAt",
            ]
        )
        if isinstance(rows, list) and rows:
            return dict(rows[0])
        return None

    def create(
        self, *, title: str, body: str, base: str, head: str, labels: list[str]
    ) -> dict:
        body_path = Path(tempfile.mkstemp(prefix="econ-pr-", suffix=".md")[1])
        try:
            body_path.write_text(body)
            args = [
                "pr",
                "create",
                "--draft",
                "--base",
                base,
                "--head",
                head,
                "--title",
                title,
                "--body-file",
                str(body_path),
            ]
            for label in labels:
                args.extend(["--label", label])
            proc = self._run(args)
            match = re.search(r"https://github\.com/[^\s]+/pull/(\d+)", proc.stdout)
            if not match:
                raise PRError(f"cannot parse PR URL from gh output: {proc.stdout!r}")
            number = int(match.group(1))
            return {"number": number, "url": match.group(0)}
        finally:
            body_path.unlink(missing_ok=True)

    def edit(
        self, number: int, *, title: str, body: str, base: str | None = None
    ) -> dict:
        body_path = Path(tempfile.mkstemp(prefix="econ-pr-", suffix=".md")[1])
        try:
            body_path.write_text(body)
            args = [
                "pr",
                "edit",
                str(number),
                "--title",
                title,
                "--body-file",
                str(body_path),
            ]
            if base:
                args.extend(["--base", base])
            self._run(args)
            return self.view(number)
        finally:
            body_path.unlink(missing_ok=True)

    def add_labels(self, number: int, labels: list[str]) -> None:
        for label in labels:
            self._run(["pr", "edit", str(number), "--add-label", label], check=False)

    def request_reviewers(self, number: int, reviewers: list[str]) -> None:
        for reviewer in reviewers:
            self._run(
                ["pr", "edit", str(number), "--add-reviewer", reviewer], check=False
            )

    def mark_ready(self, number: int) -> None:
        self._run(["pr", "ready", str(number)], check=False)

    def comment(self, number: int, body: str) -> None:
        self._run(["pr", "comment", str(number), "--body", body], check=False)

    def list_prs(self, state: str = "all", limit: int = 100) -> list[dict]:
        rows = self._json(
            [
                "pr",
                "list",
                "--state",
                state,
                "--limit",
                str(limit),
                "--json",
                self.FIELDS,
            ]
        )
        return [dict(row) for row in rows] if isinstance(rows, list) else []


def pr_title(task: Task) -> str:
    return f"dev({task.id}): {task.title}"


def pr_labels(packet: dict, policy: DevPolicy) -> list[str]:
    labels: list[str] = []
    labels.append(f"dev:risk-{packet.get('risk')}")
    if packet.get("channel") == "pr":
        labels.append("needs-human-signoff")
    for waiver in packet.get("waivers") or []:
        labels.append(f"waiver:{waiver['gate']}")
    if int(packet.get("risk", 0)) >= 3 or any(
        point.get("source") == "gate" and point.get("severity") == "blocker"
        for point in packet.get("attention_points") or []
    ):
        labels.append("science-review")
    return list(dict.fromkeys(labels))


def reviewer_comment(packet: dict) -> str:
    """The PR comment carrying blind reviewer findings.

    It is explicitly marked agent-generated. The comment is evidence, not a
    merge decision: a human Code Owner still approves the PR.
    """
    lines = [
        "<!-- econ-dev:agent-generated -->",
        "### Blind reviewer findings (agent-generated)",
        "",
        "These findings came from reviewers who did not see the implementer's "
        "rationale. They are advisory; the gate table and the human approval "
        "are the merge authority.",
        "",
    ]
    if not packet.get("reviews"):
        lines.append("No reviewer artifacts were recorded.")
        return "\n".join(lines)
    for review in packet["reviews"]:
        lines.append(
            f"**{review.get('role')}**: `{review.get('verdict')}`"
        )
        findings = review.get("findings") or []
        if not findings:
            lines.append("")
            lines.append("No findings.")
            continue
        for finding in findings:
            location = ""
            if finding.get("file"):
                location = f"`{finding['file']}`"
                if finding.get("line"):
                    location += f":{finding['line']}"
                location += " — "
            lines.append(
                f"- {location}**{finding.get('severity', 'finding')}**: "
                f"{finding.get('issue') or finding.get('reason') or 'finding'}"
            )
        lines.append("")
    return "\n".join(lines)


def _codeowner_match(pattern: str, path: str) -> bool:
    pattern = pattern.strip()
    if pattern.startswith("/"):
        pattern = pattern[1:]
    if pattern.endswith("/"):
        return path.startswith(pattern)
    if any(char in pattern for char in "*?["):
        return fnmatch.fnmatch(path, pattern)
    return path == pattern or path.startswith(pattern.rstrip("/") + "/")


def codeowners_for(files: list[str], path: Path) -> list[str]:
    """Return the owners for the changed files, using CODEOWNERS order.

    The last matching rule wins, as GitHub does. `*` is the repository-wide
    fallback and never grants the bot an approval: reviewers are humans.
    """
    if not path.exists():
        return []
    rules: list[tuple[str, list[str]]] = []
    for line in path.read_text().splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        rules.append((parts[0], [owner.lstrip("@") for owner in parts[1:]]))
    owners: list[str] = []
    for file in files:
        matched: list[str] = []
        for pattern, rule_owners in rules:
            if _codeowner_match(pattern, file):
                matched = rule_owners
        for owner in matched:
            if owner and owner != "*" and owner not in owners:
                owners.append(owner)
    if not owners:
        for pattern, rule_owners in rules:
            if pattern == "*":
                return [owner for owner in rule_owners if owner != "*"]
    return owners


def _dependency_pr(repo: Path, task: Task) -> dict | None:
    store = TaskStore(repo)
    for dependency in task.depends_on:
        try:
            if store.load(dependency).status == "done":
                # The dependency already merged; GitHub retargeted or deleted
                # the branch, so the new PR belongs on the base branch.
                continue
        except FileNotFoundError:
            continue
        payload = read_json(
            repo / "runs" / "dev" / "tasks" / dependency / "pr.json", None
        )
        if payload and payload.get("headRefName"):
            return payload
    return None


def _push_branch(repo: Path, worktree: Worktree, policy: DevPolicy) -> None:
    git(
        ["push", "-u", policy.github.remote, worktree.branch],
        repo,
        check=True,
        timeout=300,
    )


def publish_pr(
    repo: Path,
    task: Task,
    packet: dict,
    policy: DevPolicy,
    *,
    client: PRClient | None = None,
    worktree: Worktree | None = None,
    base: str | None = None,
    dry_run: bool = False,
    push: bool = True,
) -> dict:
    """Push the branch and open/update the PR for a reviewed run.

    The body is rendered from the packet, not written by a model. In dry-run
    mode the exact body, labels, base, and reviewers are written to
    `pr-preview.json`/`pr-preview.md` and nothing leaves the machine.
    """
    repo = repo.resolve()
    run_dir = repo / "runs" / "dev" / "tasks" / task.id
    if worktree is None:
        state = read_json(run_dir / "state.json", {}) or {}
        path = state.get("worktree")
        if not path or not Path(path).exists():
            raise PRError(f"{task.id}: no pending worktree to publish")
        worktree = Worktree(
            repo=repo,
            path=Path(path),
            branch=str(state["branch"]),
            base=str(state["base"]),
            task_id=task.id,
        )
    dependency = _dependency_pr(repo, task)
    target_base = base or (
        str(dependency["headRefName"]) if dependency else policy.branch
    )
    body = render_pr_body(packet)
    if dependency and dependency.get("number"):
        body = f"Depends on: #{dependency['number']}\n\n" + body
    labels = pr_labels(packet, policy)
    reviewers = (
        codeowners_for(packet["diff"]["changed_files"], repo / ".github" / "CODEOWNERS")
        if policy.github.codeowners
        else []
    )
    result: dict = {
        "task_id": task.id,
        "title": pr_title(task),
        "body": body,
        "baseRefName": target_base,
        "headRefName": worktree.branch,
        "labels": labels,
        "reviewers": reviewers,
        "dry_run": dry_run,
    }
    if dry_run:
        write_json(run_dir / "pr-preview.json", result)
        (run_dir / "pr-preview.md").write_text(body)
        result["status"] = "preview"
        return result

    client = client or GitHubPRClient(repo, slug=policy.github.repo or None)
    if push:
        try:
            _push_branch(repo, worktree, policy)
        except GitError as exc:
            raise PRError(f"cannot push {worktree.branch}: {exc}") from exc
    existing = client.find_by_head(worktree.branch)
    if existing:
        number = int(existing["number"])
        detail = client.edit(
            number, title=result["title"], body=body, base=target_base
        )
        result.update({"number": number, "url": detail.get("url") or existing.get("url")})
        result["updated"] = True
    else:
        # Labels are added after creation so a missing repository label does
        # not prevent the PR from opening; the runbook creates the labels.
        created = client.create(
            title=result["title"],
            body=body,
            base=target_base,
            head=worktree.branch,
            labels=[],
        )
        result.update({"number": created["number"], "url": created["url"]})
        result["updated"] = False
    client.add_labels(int(result["number"]), labels)
    if reviewers:
        client.request_reviewers(int(result["number"]), reviewers)
    client.comment(int(result["number"]), reviewer_comment(packet))
    client.mark_ready(int(result["number"]))
    result["headRefName"] = worktree.branch
    result["baseRefName"] = target_base
    write_json(run_dir / "pr.json", result)

    store = TaskStore(repo)
    current = store.load(task.id)
    decision = read_json(run_dir / "decision.json", {}) or {}
    decision.update(
        {
            "status": "awaiting_review",
            "pr_number": result["number"],
            "pr_url": result["url"],
            "merge_channel": "pr",
            "evidence_hash": packet.get("evidence_hash"),
            "base": target_base,
        }
    )
    write_json(run_dir / "decision.json", decision)
    write_json(
        run_dir / "state.json",
        {
            **(read_json(run_dir / "state.json", {}) or {}),
            "status": "awaiting_review",
            "pr_number": result["number"],
        },
    )
    store.save(current, status="awaiting_review")
    return result

