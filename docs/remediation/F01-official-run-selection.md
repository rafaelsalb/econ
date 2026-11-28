# F01: Scoring may pick a non-final run

| Field | Value |
|---|---|
| Status | Done (b238330) |
| Severity | Low |
| Area | Evaluator |
| Evidence | By reading; today's selection is correct |
| Protected paths | None |
| Depends on | None |

## Problem

`latest_per_model` (`src/econ/ensemble.py:38`) takes the newest run inside the
window. A later short test run, or a non-terminal revision variant, would be
scored without warning. Raised after the scoring crash was fixed.

## Evidence

The current registry selects full runs through 2019-12 for every model.

## Required behaviour

- Select by an explicit rule: full window, and the variant named in the model's
  decision file.
- Print which run each model was scored from.

## Done when

- [x] A newer short run is not selected.
- [x] A newer non-terminal variant is not selected.
- [x] The committed scoreboards are reproduced.

## Constraints

- `score --run-id` still overrides.
