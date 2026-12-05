# Development tasks

A task is a frozen YAML contract. Put runnable tasks in `ready/`; the scheduler
only picks those. `proposed/` holds issues that have not been promoted yet.

Required fields:

```yaml
id: DEV-0001
title: ...
status: proposed        # proposed | ready | active | awaiting_review | done | escalated | failed | shadow
risk: 1                 # 0 docs, 1 tests/refactor, 2 behavior, 3 protected/science
priority: 50
created: 2026-11-24
depends_on: []           # optional: ids that must be `done` (merged) first
goal: |
  What must be true when this is done.
acceptance:
  - python -m pytest tests/test_example.py -q
scope:
  allow: ["src/econ/example.py", "tests/test_example.py"]
  deny: ["specs/**", "registry/**"]
limits:
  max_review_rounds: 2
  max_usd: 5
  max_changed_files: 10
  max_diff_lines: 400
```

Limits are hard gates. `max_diff_lines` counts added + deleted lines for the
whole branch diff, including tests and templates. Leave headroom for at least
one review-fix cycle; for risk 2, prefer the policy auto-merge cap (400) or
split the task. `max_changed_files` should be above the number of entries in
`scope.allow`. `econ dev validate` warns when a risk-2 line cap is below the
policy cap or the file cap has no headroom.

Rules:

- Acceptance criteria are executable commands, never prose. Shell metacharacters
  are rejected so an imported issue cannot smuggle a second command.
- `scope.allow` must name the paths. `**` is rejected.
- If the change needs a protected path, set `risk: 3`. The default policy
  escalates it for human sign-off; this repository has enabled
  `auto_merge.risk_3: auto` with `max_risk: 3`, so a risk-3 task runs like risk 2.
  Restoring either switch escalates it instead.
- `depends_on` lists predecessor task ids. A dependent may be promoted before
  its predecessor runs (staging is allowed); the scheduler holds it until every
  dependency is `done` (merged). `shadow`, `escalated`, `failed`, `active`, and
  `ready` do not satisfy a dependency. Promotion rejects cycles and unknown ids;
  `econ dev validate` rejects cycles and warns on unknown ids (a worktree sees a
  committed task snapshot that can lag the live store).
- A behavior change needs a test that fails on the base commit and passes on the
  patch. The controller enforces this.
- `demo` is only for the deterministic fake runner used by tests, smoke runs, and
  canaries. Real agents ignore it.

## Gate isolation

Acceptance commands, the full suite, red/green and coverage run code an agent
wrote. They get an allowlisted environment with no credentials and run under
bubblewrap (`src/econ/dev/isolation.py`): no network, no home directory or
runtime sockets, and write access only to the task worktree and scratch. The
controller's own git operations stay outside.

Gates fail closed when bubblewrap or unprivileged user namespaces are missing.
To opt out, set `gates.isolation: none` in `config/dev_policy.yaml` or export
`ECON_GATE_ISOLATION=none`; credentials stay stripped either way.

## Red/green and coverage

Red means at least one test fails (pytest exit 1). Collection, import, syntax
and usage errors do not count. So that a missing name cannot stand in for a
failing assertion, the base tree is first given the patch's new names without
their implementation (`src/econ/dev/stubs.py`): new functions raise
`NotImplementedError` and a new module's literals are `None`. A test that only imports something new passes there and
is rejected. A risk-2 run with no coverage report needs human review.

## Publishing from CI

No workflow runs `git push`. The scheduled jobs call `econ dev publish`, which
commits only task state and dashboards, and when the push would carry anything
else it first runs `make gate` (sandboxed) on that exact commit. A failure
pushes nothing. The daemon keeps the day's spend in an Actions cache so every
run shares one daily budget. `main` has no branch protection (checked
2026-11-28), so this step is the guard.

## Agent step budgets

`steps` in `config/dev_agents.yaml` is a **per-turn** cap on model steps, not a
session budget. On the final step OpenCode removes tools and asks the agent to
summarize. The `question` tool does not reset the allowance; a new user prompt
does. Keep every dev agent at or below `budget.max_agent_steps` in
`config/dev_policy.yaml`; `econ dev agents check` enforces the ceiling. Each task
records `runs/dev/tasks/<id>/steps.json`, and the dashboard shows the highest
utilization plus any step-limited runs.

Authoring in the interactive CLI:

```text
/dev/propose Fix the percent-sign formatting bug in labels
```

`dev-pm` writes to `tasks/proposed/`. Promotion to the runnable queue is a
separate human step:

```bash
econ dev promote DEV-0001
econ dev validate DEV-0001
```

Commands:

```bash
econ dev validate --all
econ dev list
econ dev promote DEV-0001
econ dev run --task DEV-0001
econ dev run --task DEV-0001 --shadow
econ dev status
econ dev show DEV-0001        # explain one run from its artifacts
econ dev watch --once         # in-flight runs; drop --once to follow
econ dev daemon --once
```

## Merge review and `awaiting_review`

A run that escalates can be reviewed and merged without hand-editing JSON:

```bash
econ dev review DEV-0001 --format markdown   # deterministic packet + evidence hash
econ dev approve DEV-0001 --evidence <hash>  # human identity required
econ dev merge DEV-0001                      # local channel only
```

Risk-3, protected, waiver, coverage-drop, reviewer-split, stacked, and any
risk-2-over-cap task is routed to a GitHub PR instead. `econ dev pr` authors the
PR from the same packet, and the task sits in `tasks/awaiting_review/` until
`econ dev sync-pr` reconciles the merge. `awaiting_review` satisfies no
dependency; only `done` does. See [`docs/merge-review.md`](../docs/merge-review.md).
