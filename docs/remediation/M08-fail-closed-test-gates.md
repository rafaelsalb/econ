# M08: Red/green and coverage gates pass too easily

| Field | Value |
|---|---|
| Status | Open |
| Severity | Medium |
| Area | Dev controller |
| Evidence | By reading |
| Protected paths | `src/econ/dev/**` |
| Depends on | None |

## Problem

- `gate_red_green` treats any non-zero exit as red (`src/econ/dev/gates.py:514`):
  import errors, collection errors, usage errors. A test that asserts nothing but
  imports a new symbol passes the gate.
- `gate_coverage_delta` returns success when no report is produced (`:597`).

## Evidence

Read from the code.

## Required behaviour

- Red means at least one test **failed** (pytest exit 1). Decide how to treat a new
  module that cannot be imported on base, and write the rule down.
- A missing coverage report requires human review.

## Done when

- [ ] A syntax error in a new test does not count as red.
- [ ] A vacuous test that only imports a new symbol is handled by the stated rule.
- [ ] A missing report sets `human_required`.

## Constraints

- The surviving-paths filter added for renames stays.
