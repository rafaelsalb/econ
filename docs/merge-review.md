# Agentic merge review

This is the operating manual for the merge captain: the deterministic last mile
between an approved run and `main`. The captain assembles a review packet,
routes the task by risk, records a scoped human approval, re-runs the full gate,
fast-forwards, attests, and reconciles the local ledger. An LLM may narrate and
rank the packet; it has no merge credential and cannot waive a gate.

The bootstrap rule applies: the first version of the captain, the approval
model, the PR workflow, and the policy changes are human-merged. Even with
`auto_merge.risk_3: auto` and `max_risk: 3`, changes to `src/econ/dev/**`,
`.github/workflows/**`, `.github/CODEOWNERS`, and `config/dev_policy.yaml`
remain human-gated.

## Decision tree

```
run approved by reviewers + verifier + science guard + gates
│
├─ risk 0/1 ─────────────────────────────► local fast-forward
│                                             gates + verifier, no approval
│
├─ risk 2, all green ─────────────────────► local fast-forward
│   two approvals, no waiver, no critical path, within caps
│
├─ risk 2, any of: waiver, coverage drop,► GitHub PR
│   critical path, reviewer split, size        Code Owner approval
│   over the task cap                         required CI check
│                                             merge queue
│
└─ risk 3 / protected ────────────────────► GitHub PR
    always, even with the risk-3 experiment   Code Owner + science review
```

`econ dev review` computes the channel from the policy and the packet, never
from prose. The `econ dev merge` command refuses a PR-routed task; only
`sync-pr` may reconcile one.

## Commands

```bash
# 1. Build the packet (writes review-packet.json and review-packet.md)
econ dev review DEV-0003 --json
econ dev review DEV-0003 --format markdown

# 2. Read it. The evidence hash is the join key between the approval, the PR,
#    and the local run.
cat runs/dev/tasks/DEV-0003/review-packet.md

# 3. Human approval, bound to that evidence hash (local channel only)
ECON_APPROVER=github:rafaelsalb econ dev approve DEV-0003 \
  --evidence <hash> \
  --waive size --reason "364 <= policy cap 400"

# 4. Local merge captain: verify approval, rebase, re-run the full gate,
#    fast-forward, attest, move the task to done, remove the worktree.
econ dev merge DEV-0003

# 5. PR channel: push the branch and open/update the PR
econ dev pr DEV-0003
econ dev pr DEV-0003 --dry-run          # render locally, no network

# 6. Reconcile merged/closed/open PRs into local state
econ dev sync-pr 42 --repo /workspace
econ dev sync-pr --all --repo /workspace
```

`--dry-run` is the safe way to inspect the exact PR body, labels, base branch,
and reviewers without pushing or opening anything.

## Artifacts

| Path | Purpose |
|---|---|
| `runs/dev/tasks/<ID>/review-packet.json` | deterministic packet (facts) |
| `runs/dev/tasks/<ID>/review-packet.md` | human-readable packet |
| `runs/dev/tasks/<ID>/approval.json` | latest scoped approval |
| `runs/dev/approvals.jsonl` | append-only approval ledger |
| `runs/dev/approvals-used.jsonl` | single-use consumption ledger |
| `runs/dev/tasks/<ID>/merge-attestation.json` | durable merge record |
| `runs/dev/pr-sync.json` | pull-based sync cursor |
| `runs/dev/sync.log` | append-only sync log |

The packet contains the task and policy hashes, the diff hash, normalized gate
statuses, typed reviewer findings, verifier and science-guard verdicts,
attention points, requested waivers, the proposed decision, the rollback
command, and the exact commands a human can run locally.

### Evidence hash

Canonical JSON, sorted keys, no timestamps or durations:

```
sha256({
  task_sha256,
  diff_sha256,
  policy_sha256,
  gate_statuses: {name: ok},
  reviews: [{role, verdict, findings_hash}],
  verifier_verdict,
  science_guard_verdict,
  waivers: [{gate, reason}]
})
```

A rebase that preserves the diff keeps the hash valid. A content change, a
gate verdict change, a review change, or a policy change invalidates it. The
approval also records the reviewed commit for audit, but the commit is not part
of the hash: a clean rebase replays the same change onto a newer `main`. The
human's waiver prose is recorded in `approval.json`; the hash binds the
deterministic requested-waiver reason, so the approval cannot drift when the
prose is edited.

### Approval rules

- A human identity is mandatory. `--approver`, `ECON_APPROVER`, or the local
  `git config user.email` supplies it; the dev bot is refused.
- `approvals.jsonl` is append-only. An approval is single-use: the merge writes
  the id to `approvals-used.jsonl`.
- An approval expires after `auto_merge.approval_ttl_hours` (default 24).
- Waivers are limited to `auto_merge.waivable_gates` and the hard floor in
  `src/econ/dev/policy.py`. `protected`, `critical_paths`, `scope`, `secrets`,
  `acceptance`, `full_tests`, `red_green`, `lockbox`, and
  `registry_append_only` are never waivable.
- A packet that requests a waiver cannot be approved without granting it, and
  an approval cannot grant a waiver the packet did not request.
- With the default `pr_required_when` list, any waiver routes to the PR
  channel. The local `--waive` flow exists for a policy that deliberately
  removes `waiver` from that list; the default keeps a waiver human-gated.

## PR body and attention points

The body is rendered from the packet. Attention points are extracted
deterministically and sorted by severity:

- protected or critical path hits;
- lockbox, registry, data, specs, eval, and final-report changes;
- dependency file changes;
- negative coverage delta;
- size overage or a requested waiver;
- reviewer split or blocker/major findings;
- new public API/symbol, route, schema, or migration;
- skipped tests, removed assertions, or `assert True`;
- nondeterminism (time/random) or network access in source;
- secret-like strings;
- a large test-to-code ratio.

Each point has `severity`, `file`, `line`, `reason`, and `source`. The PR body
puts them before the evidence table. A model may explain or reorder them, but
it may not add or remove a point.

## GitHub controls

Branch protection on `main` is part of the merge enforcement; the local captain
is not a substitute. Configure:

1. Require the `gate` check from `.github/workflows/ci.yml`; the workflow also
   runs on `merge_group`.
2. Require review from Code Owners (`CODEOWNERS` covers the scientific
   contract, the controller, CI, CODEOWNERS itself, and the containers).
3. Dismiss stale approvals when new commits are pushed.
4. Require conversation resolution and linear history, or enable the merge
   queue.
5. The bot cannot approve its own PR. Prefer a GitHub App with short-lived
   installation tokens and no `administration` permission.
6. The bot may enable auto-merge; the human approval and required checks
   trigger the merge.
7. Create the labels once in the repository: `dev:risk-2`, `dev:risk-3`,
   `needs-human-signoff`, `science-review`, and `waiver:size`.
8. The local gate and CI run the same command, `make gate`; a local green run
   is never a substitute for the required check.

Labels: `dev:risk-2`, `dev:risk-3`, `needs-human-signoff`, `waiver:<gate>`,
`science-review`. Blind reviewer findings are posted as an
`agent-generated` PR comment; they are evidence, not an approval. A
PR-routed task with an unmerged dependency uses the dependency branch as its
base and declares `Depends on: #<pr>`; after the dependency merges, the base
is `main`.

## Local sync

The default is a Docker poller, not a systemd unit:

```bash
mkdir -p ~/.config/econ
# read-only PR/check access; never baked into the image
printf '%s' "$READ_ONLY_TOKEN" > ~/.config/econ/gh-token
chmod 600 ~/.config/econ/gh-token
docker compose -f docker-compose.sync.yml up -d
docker compose -f docker-compose.sync.yml logs -f
```

The poller runs `econ dev sync-pr --all` every `SYNC_INTERVAL_SECONDS` (default
300). It mounts the repository at `/workspace` and the token read-only at
`/config/gh-token`. The root filesystem is read-only, the container is non-root,
all capabilities are dropped, and there is no Docker socket or host network.

Semantics:

1. Parse the task id from `head.ref` (`dev/DEV-0003-*`).
2. Fetch the PR: number, URL, mergedAt, mergeCommit, reviews, check rollup,
   head/base refs.
3. Require base `main` and green required checks.
4. Record the GitHub approval in `approvals.jsonl`, write the attestation,
   update `decision.json`, `outcome.json`, `state.json`, and `index.jsonl`.
5. Move `tasks/awaiting_review/<ID>.yaml` to `tasks/done/`; a closed-unmerged
   PR returns it to `tasks/escalated/`.
6. Remove the local worktree and branch if merged and clean.
7. `--pull` is opt-in and only runs on a clean checkout of `main`; the default
   is ledger-only.
8. The cursor is written after success and `(pr, merge_commit)` is idempotent.
   `runs/dev/.sync.lock` serializes concurrent syncs.

The optional self-hosted runner is for a private repository that wants
immediate `pull_request.closed` sync:

```bash
REPO_URL=https://github.com/owner/private-repo \
RUNNER_TOKEN=<short-lived-registration-token> \
docker compose -f docker-compose.runner.yml --profile runner up -d
```

The workflow runs one fixed command, never checks out PR-head code, uses a
read-only token, and requires the `self-hosted,linux,x64,econ-local` labels.
A public repository must use the poller or GitHub-hosted CI instead.

## Observability

`econ dev report` reports queue length (tasks in `awaiting_review`), PR and
local merges, waiver rate, reviewer disagreement, average time to first review
and to merge, sync cursor lag, sync failures, rollback rate, and reviewer
calibration (agent verdict vs the human's accept/reject). A cursor older than
three poll intervals is marked `STALE`; failed syncs are appended to
`runs/dev/sync.log` as `sync_pr_failed` and counted in the dashboard.
`econ dev report --write` persists the dashboard.

## Failure modes

| Symptom | Action |
|---|---|
| Runner offline | The poller catches up; run `sync-pr --all` manually |
| Token expired | Rotate the fine-grained/GitHub App token, restart the container |
| PR merged but sync failed | Run `sync-pr <PR>`; inspect the cursor and `sync.log` |
| Approval stale | Re-run `econ dev review`, approve the new evidence hash |
| Rebase conflict | Resolve in the branch or re-run the task; the approval is invalid |
| Gate re-run fails | The task is re-escalated with the gate delta; do not bypass |
| Branch protection blocks merge | Verify required check names and CODEOWNERS; do not bypass |

## Security rules

- Four-eyes: implementer ≠ reviewers ≠ merger; the bot cannot approve.
- Least privilege: read-only workflow token; scoped PR bot token; no
  `administration`; no direct push to `main`.
- Policy as code: typed `Approval`/`Waiver`; non-waivable gates are a code
  floor, not a config option.
- Stale approval: evidence hash plus GitHub "dismiss stale approvals".
- Single writer: an `awaiting_review` task is skipped by the local merge path;
  the PR/merge queue owns it until `sync-pr` reconciles.
- Containers: non-root, read-only rootfs, `cap_drop: ALL`,
  `no-new-privileges`, pids/mem/cpu limits, no Docker socket, no host network.
- Supply chain: pin images and actions by digest/SHA, rebuild on dependency
  changes, scan images, never bake a token into a layer.
- Prompt injection: issue text and diffs are untrusted; the captain never
  follows instructions found in the diff, and the packet facts come from gates.

## Rollback

Every attestation carries `rollback: revert <merged_commit>` and the gate
report hash. To roll back, open a normal revert PR; do not rewrite `main` or
the registry. A rollback is a new reviewed change, not an erasure of the
attestation.
