# M04: The leak tests cannot fail

| Field | Value |
|---|---|
| Status | Done (3ae5467) |
| Severity | Medium |
| Area | Evaluator |
| Evidence | By reading |
| Protected paths | `src/econ/checks.py`, `src/econ/diagnostics.py` |
| Depends on | None |

## Problem

`src/econ/checks.py:97-101` filters rows by `release_date <= origin` and then
counts rows that break that same condition. `leak_ok`
(`diagnostics.py:60`, `phase2_common.py:61`) is similarly true by construction.
Neither tests `Panel` or the models.

## Evidence

The violation count is zero for any input.

## Required behaviour

- Test the real access path: perturb every observation released after an origin and
  require that forecasts from `Panel.build` are unchanged.
- Check that `release_date` is consistent with `period_end` and the catalog lag.

## Done when

- [x] A deliberately broken `Panel.build` that exposes one future row makes the check fail.
- [x] The current code passes.

## Constraints

- Keep the check fast enough for `econ check`, for example a few origins.
