# L05: Report conclusions are hard-coded

| Field | Value |
|---|---|
| Status | Done (6871b77) |
| Severity | Low |
| Area | Reports |
| Evidence | By reading |
| Protected paths | `src/econ/lockbox.py`, `reports/final_report.md` |
| Depends on | None |

## Problem

`build_final_report` writes fixed conclusions (`src/econ/lockbox.py:267-285`),
for example which ensemble beats Focus, regardless of the numbers.
`report.py:177, 188` hard-code that all schools are rejected and which variant is
terminal.

## Evidence

The strings do not depend on any computed value.

## Required behaviour

- Derive statements from the scoreboards and decision files, or mark them as dated commentary.

## Done when

- [x] Changing a fixture scoreboard changes or removes the matching sentence.

## Constraints

- Test with temporary directories. Do not regenerate the tracked lockbox report.
