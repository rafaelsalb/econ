# M06: IBC-Br release lag may allow look-ahead

| Field | Value |
|---|---|
| Status | Done (0345c81) |
| Severity | Medium |
| Area | Data layer |
| Evidence | From general knowledge; NOT verified |
| Protected paths | `data/**` |
| Depends on | None |

## Problem

`catalog.yaml:44` gives `ibc_br` a 20-day release lag. I believe the central bank
publishes it about 45 days after the month ends. If so, every model that uses it
sees one month it would not have had.

## Evidence

Not verified. Check the BCB release calendar first.

## Required behaviour

- Record the observed release delays with their source in `docs/DATA.md`.
- If the lag is wrong, correct it and rebuild release dates **without** re-fetching values.
- Review the other lags against the same calendar.
- Models that require IBC data through `m0 - 1` (several raise otherwise) must handle a longer lag.

## Done when

- [x] The documented source supports each lag.
- [x] If changed: a test pins the visible IBC month at a known origin, and all models still produce forecasts.

## Constraints

- A change alters the data hash and every run ID, and interacts with H3.
- The lockbox cannot be re-run with the new lag; say so.
