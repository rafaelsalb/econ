# L04: Helpers are duplicated

| Field | Value |
|---|---|
| Status | Done (e303bb7) |
| Severity | Low |
| Area | Maintainability |
| Evidence | By search |
| Protected paths | `src/econ/diagnostics.py` |
| Depends on | None |

## Problem

- Ljung-Box: `diagnostics.py:14` and `models/phase2_common.py:33`.
- `_c`: `models/fiscal_ftpl.py:90` and `models/pk_sfc.py:128`.
- GDP bridge and quarter averaging: `phase2_common.py:67`, `benchmarks.py:230`,
  `new_keynesian.py:287`.

The duplicate latest-run selection named in the report is already fixed.

## Evidence

Found by search.

## Required behaviour

- One definition each.
- Keep real differences (estimation start, missing-month handling) as explicit parameters.

## Done when

- [x] Forecasts and diagnostics are identical before and after.

## Constraints

- Pure refactor. Do it after H3 and H5 so behaviour changes stay separate.
