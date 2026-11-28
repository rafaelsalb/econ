# H3: Monetarist forecasts shift by one month

| Field | Value |
|---|---|
| Status | Done (11c9b6b) |
| Severity | High |
| Area | Models |
| Evidence | Reproduced |
| Protected paths | None in code; a model change goes through the card |
| Depends on | None |

## Problem

`src/econ/models/monetarist.py:109-112` labels the first BVAR step as the origin
month `m0`. The BVAR sample is an inner join that includes `m2` and
`credit_total` (30-day lag), so it sometimes ends at `m0 - 2`. The first step is
then for `m0 - 1`, and every IPCA and Selic horizon is off by one. The IBC check
at `:115` does not catch it.

## Evidence

The BVAR sample ends two months before the origin at 33 of 120 validation origins.

## Required behaviour

- Forecast far enough to cover the gap from the last sample month, then index by
  calendar month.
- Apply the same rule to the Selic path and to the IBC growth path used by the GDP bridge.
- Audit the other BVAR user (`bvar` in `benchmarks.py`) and state why it is or is not affected.

## Done when

- [x] A test with a panel whose money data lags one extra month asserts each forecast value comes from the matching calendar month.
- [x] The test fails on the current code.
- [x] Horizon 0 for IPCA is the forecast for the origin month at every validation origin.

## Constraints

- Record new runs; keep old ones.

## Resolution

The `bvar` benchmark was affected the same way (an inner join with IBC-Br and a
step-number index) and is fixed with the same helper.
