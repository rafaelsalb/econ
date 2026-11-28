# L01: Dashboard rereads all data on each request

| Field | Value |
|---|---|
| Status | Open |
| Severity | Low |
| Area | Web |
| Evidence | By reading |
| Protected paths | None |
| Depends on | None |

## Problem

`/data` loads the whole observations file (`src/econ/web.py:203`) and
`/forecasts` reads every run file (`:170`) on every request.

## Evidence

No cache exists. The cost was not timed.

## Required behaviour

- Cache both, invalidated by file path and modification time.
- Measure before and after.

## Done when

- [ ] Two requests read the files once.
- [ ] A new run appears without a restart.

## Constraints

- Routes stay read-only.
