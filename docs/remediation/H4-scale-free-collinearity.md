# H4: Collinearity check depends on variable units

| Field | Value |
|---|---|
| Status | Done (ff2d196) |
| Severity | High |
| Area | Evaluator |
| Evidence | Reproduced |
| Protected paths | `src/econ/critics.py`, `src/econ/diagnostics.py` |
| Depends on | None |

## Problem

The condition number is computed on the raw design matrix
(`src/econ/models/phase2_common.py:29`, `new_keynesian.py:148`).
`src/econ/critics.py:193` raises a **high** defect above 1000. Level variables in
millions trip it with no collinearity at all. `docs/METHOD.md` also classes D4
as medium or low, not high.

## Evidence

PK-SFC consumption equation at 2019-12-31: 4,476,235 raw, 1.24 standardized.

## Required behaviour

- Compute the condition number on standardized (centred, unit-variance)
  regressors, or use variance inflation factors.
- Decide whether D4 may ever be high; make code and `docs/METHOD.md` agree.

## Done when

- [x] Multiplying a regressor by 1000 does not change the reported collinearity measure.
- [x] A truly collinear design is still flagged.
- [x] A test pins the severity levels D4 can take.

## Constraints

- Set thresholds for the new measure before re-running any model.
