# H5: Minnesota prior omits the error variance

| Field | Value |
|---|---|
| Status | Done (9bb2901) |
| Severity | High |
| Area | Models |
| Evidence | Reproduced |
| Protected paths | None in code; affects a benchmark and Monetarist |
| Depends on | None |

## Problem

`src/econ/models/common.py:173-174` computes the posterior as
`inv(X'X + V^-1) (X'y + V^-1 b)`. With a prior variance that includes the
equation's own scale `s[i]`, the data terms must be divided by `s[i]^2`.
Without it, the amount of shrinkage depends on each variable's units.

## Evidence

On a synthetic two-variable VAR, rescaling the second series and unscaling the
forecasts changes them by up to 0.41 (factor 0.01) and 0.21 (factor 100). A
unit-free prior should give essentially none.

## Required behaviour

- Posterior mean uses `X'X / s_i^2` and `X'y / s_i^2` for equation `i`.
- Review whether the loose intercept prior (`1e6`) needs to change with it.
- Review the fallback that keeps an unstable system after four tries (`fit`), and either raise or record it.

## Done when

- [x] Rescaling any input series rescales its forecasts and changes nothing else.
- [x] Very large `lam` reproduces OLS; very small `lam` returns the prior mean.

## Constraints

- Changes the `bvar` benchmark, so every comparison against it changes too.
- Keep `lam` and `delta` fixed; do not retune them on validation scores.
