# L01: Dashboard rereads all data on each request

| Field | Value |
|---|---|
| Status | Done (943f634) |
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

- [x] Two requests read the files once.
- [x] A new run appears without a restart.

## Constraints

- Routes stay read-only.

## Resolution

Both loads are cached per app, keyed on path, modification time and size.
Mean of five requests: `/forecasts` 1.24 s before, 0.03 s after; `/data` 0.37 s
before, 0.36 s after. The rest of `/data` is the as-of view, not file reading.
