# H2: DM and MZ tests use too few autocorrelation lags

| Field | Value |
|---|---|
| Status | Done (e6f2cda) |
| Severity | High |
| Area | Evaluator |
| Evidence | Autocorrelation reproduced |
| Protected paths | `src/econ/evaluate.py` |
| Depends on | None |

## Problem

`src/econ/evaluate.py:62` (`dm_test`) and `:95` (`mz_test`) use `max(h, 1)` HAC
lags, where `h` is in the target's own units. Origins are monthly, so quarterly
GDP errors repeat across origins and overlap for many more months. p-values are
likely too small.

Related, found during the review but not listed in the report: the small-sample
correction at `:74` uses `h` where a horizon-`h` forecast here is `h + 1` steps
ahead, so the nowcast (`h = 0`) gets no correction.

## Evidence

Validation GDP errors of the `ar` benchmark: autocorrelation 0.76 at lag 1,
0.52 at lag 2, and about 0.2-0.3 up to lag 10. `h = 1` uses one lag.

## Required behaviour

- Derive the overlap in **origin steps** from the target frequency and horizon
  (for monthly origins on a quarterly target, roughly `3 * (h + 1) - 1`).
- Use it for the HAC lag in both tests and, consistently, for the small-sample correction.
- Decide what to report when the overlap is large relative to the sample (for example, no p-value).

## Done when

- [x] A test with synthetic errors of known moving-average order shows rejection near the nominal rate under the null.
- [x] A test pins the lag chosen for each target and horizon.
- [x] Old and new p-values are listed side by side for review before scoreboards are regenerated.

## Constraints

- Changes the gate that judges models: decide the rule before looking at which
  models it helps.
- Point metrics (RMSE, Theil U) must not change.
