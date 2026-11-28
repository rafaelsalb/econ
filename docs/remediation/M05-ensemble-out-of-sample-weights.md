# M05: Ensemble weights are fitted and scored on the same window

| Field | Value |
|---|---|
| Status | Done (baed211) |
| Severity | Medium |
| Area | Ensemble |
| Evidence | By reading |
| Protected paths | `eval/**`, regenerated outputs only |
| Depends on | None |

## Problem

`compute_weights` (`src/econ/ensemble.py:55`, called at `:197`) uses full
validation RMSE, and the performance ensemble is then scored on those same
origins. The validation score is optimistic.

## Evidence

Both calls use the same frame and the same `validation_end`.

## Required behaviour

- Score validation with expanding-window weights that use only outcomes known at
  each origin.
- Or keep the current method and label those rows as in-sample in every report.

## Done when

- [x] Changing an outcome after an origin does not change the weights used at that origin.
- [x] Reports say which method produced each row.

## Constraints

- Frozen lockbox weights (`eval/ensemble_weights.json`) must not be overwritten.
