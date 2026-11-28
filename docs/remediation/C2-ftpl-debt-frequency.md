# C2: FTPL monthly debt equation applies an annual rate

| Field | Value |
|---|---|
| Status | Done (ac1aa05) |
| Severity | Critical |
| Area | Models |
| Evidence | Reproduced |
| Protected paths | `specs/fiscal_ftpl.yaml` |
| Depends on | None. Deliver with C1 |

## Problem

`src/econ/models/fiscal_ftpl.py:180-183` steps debt monthly but uses
`selic / 100`, an annual rate, against *monthly* nominal growth. The card's debt
equation has the same defect. Debt feeds the inflation and policy equations, so
the error reaches the forecasts.

## Evidence

At origin 2015-12-31 (debt 64.29% of GDP, Selic 14.25%), one month of the coded
interest term is 9.16 points of GDP. With the rate converted to monthly first, it is about 0.72.

## Required behaviour

- Convert the annual rate to a monthly rate (compound conversion) before the
  debt step, and state the conversion in the card.
- Check the units of every other term in the identity. PK-SFC uses `selic / 400`
  quarterly, which is a simple approximation; decide whether to keep it.

## Done when

- [x] With zero growth and zero primary balance, twelve monthly steps raise debt by the annual rate (within a stated tolerance).
- [x] Over the forecast horizon at 2015-12-31, simulated debt stays within a plausible range that the test states.
- [x] A new FTPL validation decision is recorded.

## Constraints

- Same card, registry and lockbox constraints as C1.
