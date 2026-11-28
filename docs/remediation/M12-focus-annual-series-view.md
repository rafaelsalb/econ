# M12: `/data` collapses annual Focus forecasts

| Field | Value |
|---|---|
| Status | Done (b681438) |
| Severity | Medium |
| Area | Web |
| Evidence | Reproduced |
| Protected paths | `src/econ/vintage.py` if fixed there |
| Depends on | None |

## Problem

The `focus_*_annual` series have one row per survey date **per reference year**.
`Panel._raw` (`src/econ/vintage.py:39`) keeps one row per survey date, so
`latest` and `monthly` return an arbitrary year. The `/data` page
(`src/econ/web.py:222, 241`) shows it as the series value. Models use
`focus_annual`, which handles years correctly.

## Evidence

At origin 2019-12-31 the last survey has years 2019-2023 (2019 = 4.09), and
`latest("focus_ipca_annual")` returns 3.5.

## Required behaviour

- `Panel` refuses to flatten a series with several rows per date, or exposes it
  keyed by reference year.
- `/data` shows the reference year.

## Done when

- [x] The page shows one value per reference year.
- [x] Forecasts from all models are unchanged.

## Constraints

- `Panel` stays the only data access path.
