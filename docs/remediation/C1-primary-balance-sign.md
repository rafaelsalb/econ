# C1: Primary balance sign is inverted

| Field | Value |
|---|---|
| Status | Done (ac1aa05) |
| Severity | Critical |
| Area | Models |
| Evidence | Data checked; the series convention is also from general knowledge |
| Protected paths | `specs/fiscal_ftpl.yaml`, `specs/pk_sfc.yaml` |
| Depends on | None. Deliver with C2 |

## Problem

SGS series 5793 (`primary_balance_12m`, `catalog.yaml:155`) reports the public
sector borrowing requirement convention: **positive is a deficit**. The FTPL and
PK-SFC cards and code treat it as a surplus.

- `src/econ/models/fiscal_ftpl.py:183` subtracts `pb_t / 12` from debt, so a
  deficit lowers debt.
- `src/econ/models/pk_sfc.py:215` does the same with `pb / 4`.
- `specs/fiscal_ftpl.yaml` reads a positive fiscal reaction as Ricardian
  (`ftpl_non_ricardian`) and a positive inflation coefficient as "a higher
  surplus raises inflation" (`ftpl_primary_inflation`). Both readings are
  reversed.

## Evidence

- Stored values: 2011-12 = -2.94 (a surplus year), 2015-12 = +1.86 (a deficit year).
- At origin 2015-12-31 the fiscal reaction coefficient on debt is about +0.21 on
  the raw series, which means the surplus *falls* as debt rises.

## Required behaviour

1. Confirm the sign convention in the BCB series metadata before changing
   anything. If it is not as described, close this spec with that evidence.
2. Choose one convention (surplus positive is what the cards describe) and apply
   it in one place, with the series description in `catalog.yaml` stating it.
3. Both debt identities, the refutation tests and their messages use that
   convention consistently.

## Done when

- [x] A unit test shows that, all else equal, a primary deficit raises simulated debt in both models.
- [x] A unit test shows the series handed to the fiscal equations is positive for a surplus.
- [x] The card text, refutation messages and `docs/METHOD.md` state the same convention.
- [x] A new FTPL and PK-SFC validation decision is recorded next to the old one, with the reason for the revision.

## Constraints

- This changes pre-registered cards: record it as a correction of a data
  definition, not as a performance-driven revision.
- Do not delete or rewrite old registry runs or decisions without keeping them.
- Do not reopen the lockbox. Existing lockbox results for these models keep the
  error; annotate that, do not recompute them.

## Resolution

Confirmed from the BCB open-data metadata for SGS 5793: it is a borrowing
requirement (the nominal result is the change in net debt and the primary result
is that minus interest), so positive is a deficit. Both models now use the
surplus. New decisions: `specs/history/README.md`.
