# H9: Daemon pushes merges that CI never checks

| Field | Value |
|---|---|
| Status | Done (62e8fa8) |
| Severity | High |
| Area | CI |
| Evidence | By reading |
| Protected paths | `.github/workflows/**` |
| Depends on | None |

## Problem

`.github/workflows/dev-daemon.yml:54-57` commits task state with `[skip ci]` and
runs `git push`, which also carries any local auto-merges made in that tick.
CI is skipped for them (and pushes made with `GITHUB_TOKEN` do not start
workflows).

Separately, the daily budget lives in gitignored `runs/dev/budget.json`
(`src/econ/dev/budget.py:13`), so each CI run starts from zero.

## Evidence

Read from the workflow and controller; not observed on a live run.

## Required behaviour

- In CI, merges go through a pull request that must pass the `gate` check; or the
  gate runs on the merged commit before the push and a failure blocks it.
- State commits never include source changes.
- The daily spend survives between runs (persisted artifact, cache or tracked ledger).

## Done when

- [x] No workflow path can push a source change to `main` without a gate run on that exact commit.
- [x] Two scheduled runs on the same day share one budget total.

## Constraints

- Check the branch protection settings first; they are not visible in the repository.
- `dev-maintenance.yml` and `release.yml` also push; review them under the same rule.
