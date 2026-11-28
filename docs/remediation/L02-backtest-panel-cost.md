# L02: Backtest repeats data preparation at every origin

| Field | Value |
|---|---|
| Status | Done (c08f247) |
| Severity | Low |
| Area | Performance |
| Evidence | By reading; not profiled |
| Protected paths | `src/econ/vintage.py` |
| Depends on | None |

## Problem

Every origin copies the filtered observations table (`src/econ/vintage.py:30`),
comparing Python `date` objects, and each model rebuilds the same series from it.

Correction to the review report: refitting at every origin is **required** by a
recursive backtest and is not waste. Only the repeated filtering and conversion is.

## Evidence

Not profiled.

## Required behaviour

- Profile one validation backtest first. Act only on what the profile shows.
- Likely candidates: native datetime columns, per-origin series caching.

## Done when

- [x] Before and after timings are recorded.
- [x] Forecasts are bit-identical (`save=False` comparison).

## Constraints

- The as-of rule must not weaken. Close the spec if the profile shows little to gain.

## Resolution

Profiled a ten-model validation backtest (`save=False`): `Panel` series access
dominated the shared cost. Part of it was a regression from the M12 fix (a
reference-year check on every call). Each series is now checked and converted
once per panel. 126.7 s before, 85.8 s after; 25,645 forecast rows bit-identical.
The as-of filter in `Panel.build` is unchanged.
