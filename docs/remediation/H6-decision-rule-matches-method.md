# H6: Critic gate rejects on any core forecast defect

| Field | Value |
|---|---|
| Status | Open |
| Severity | High |
| Area | Critic loop |
| Evidence | Rejection reproduced; the missing rule checked by search |
| Protected paths | `src/econ/loop.py`, `src/econ/critics.py` |
| Depends on | None |

## Problem

`src/econ/loop.py:40` collects every D5 defect on `ipca_12m`, whatever its
severity. A **low** one (a non-significant loss to Focus, directional accuracy
below 45%, fewer than 30 origins) therefore rejects or forces a revision.
`aux` at `:41` has the same pattern.

The card and `docs/METHOD.md` require "no significant loss to Focus" **and** "a
documented value-added win over Focus at one core horizon or a validation
episode". The second condition is not implemented anywhere.

## Evidence

`_decide([Defect("D5", "low", ..., {"target": "ipca_12m"})], 1, 1)` returns `REJECTED`.

## Required behaviour

- Only D5 defects that break the card's `core_rule` or `auxiliary_rule` block.
- Lower-severity findings are recorded as limitations.
- Implement the value-added condition with a definition written down first (which
  episodes, which margin).

## Done when

- [ ] A table-driven test covers every severity and target combination.
- [ ] A model that passes all numeric thresholds but never beats Focus does not get `PASS`.
- [ ] Existing four decisions are re-evaluated and any change is reported (each also has high defects, so none is expected).

## Constraints

- Define the value-added rule without looking at which model would pass it.
