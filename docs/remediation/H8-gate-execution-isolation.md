# H8: Merge gates run agent code on the host with all secrets

| Field | Value |
|---|---|
| Status | Done (90f7788) |
| Severity | High |
| Area | Dev controller |
| Evidence | By reading |
| Protected paths | `src/econ/dev/**` |
| Depends on | None |

## Problem

`command_env` (`src/econ/dev/workspace.py:96`) copies the whole environment.
Acceptance commands, the full test suite, red/green and coverage
(`gates.py:184, 511, 590`) then execute agent-written code directly on the host.
That code can read API keys and tokens, and can write to the main checkout,
including the controller that judges it.

## Evidence

The daemon workflow sets `ANTHROPIC_API_KEY`, `OPENCODE_API_KEY` and `GH_TOKEN` for the step that runs the gates.

## Required behaviour

- Gate subprocesses get an allowlisted environment with no credentials.
- Gate subprocesses run isolated: no network, and write access only to their
  worktree and scratch directory.
- Fail closed when isolation is unavailable, unless the operator opts out explicitly.

## Done when

- [x] A test under a gate cannot see a sentinel secret set in the parent environment.
- [x] A test under a gate cannot modify a file in the main checkout.
- [x] Existing gate tests still pass.

## Constraints

- Git operations the controller itself performs stay outside the isolation.
