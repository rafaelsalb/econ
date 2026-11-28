# H7: Revision ladder ignores the chosen step

| Field | Value |
|---|---|
| Status | Done (04b7a5b) |
| Severity | High |
| Area | Critic loop |
| Evidence | By reading |
| Protected paths | `src/econ/loop.py` |
| Depends on | None |

## Problem

`run_loop` iterates `VARIANTS` in order (`src/econ/loop.py:422`).
`_decide` may return `next = "R3"` (`:65`), and `revision.json` records it as
applied, but round 2 runs `R2`. The record then disagrees with what ran.

## Evidence

Read from the code; no run exercises it today.

## Required behaviour

- Either run the variant named by `next`, or make the ladder strictly sequential
  and remove `next`. The card says R3 keeps R2, so say which is intended.
- Never run the same variant twice; stop with a stated reason instead.
- `revision.json` names the variant that actually runs.

## Done when

- [x] With a stubbed decision asking for R3, the next round's variant and `revision.json` agree.
- [x] `max_rounds` is still respected.

## Constraints

- Do not run `econ loop` against the tracked registry to test this.
