# M10: Scheduler checks task budgets one at a time

| Field | Value |
|---|---|
| Status | Done (869b9c0) |
| Severity | Medium |
| Area | Dev controller |
| Evidence | By reading |
| Protected paths | `src/econ/dev/**` |
| Depends on | None |

## Problem

`DevScheduler.select` (`src/econ/dev/scheduler.py:74`) compares each task's
`max_usd` with the full remaining budget. Several tasks selected for one tick can
together exceed it.

Related, found during the review but not listed in the report: a task left
`active` by a crashed run keeps claiming its paths, and nothing recovers it.

## Evidence

No running total is kept in `select`.

## Required behaviour

- Reserve each selected task's `max_usd` before considering the next.
- Report stale `active` tasks.

## Done when

- [x] Two $5 tasks with $8 remaining select only one.
- [x] A skipped task stays `ready`.

## Constraints

- Priority order is unchanged.
