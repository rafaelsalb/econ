# L06: `latest_run_forecasts` picks by hash order

| Field | Value |
|---|---|
| Status | Done (d25882e) |
| Severity | Low |
| Area | Registry |
| Evidence | Reproduced |
| Protected paths | None |
| Depends on | None |

## Problem

`latest_run_forecasts` (`src/econ/backtest.py:130`) takes the last row of
`read_forecasts()`, whose order is the sorted run-ID hash, not time.

## Evidence

It returned a run other than the most recent one. No caller in `src/`.

## Required behaviour

- Delete it, or select by `produced_at`.

## Done when

- [x] No unused function remains, or a test shows the newest run is returned.

## Constraints

- Search tests and scripts for callers before deleting.
