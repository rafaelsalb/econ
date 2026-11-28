# Superseded cards and decisions

Copies of every school card and decision as they stood before the 2026-11-28
re-validation. They are records; nothing reads them.

## Why the decisions in `specs/` were revised

One validation re-run after the corrections in `docs/remediation/`. These are
corrections of data definitions, code and evaluation rules, all decided before
the re-run; none was chosen to change a model's result.

| Change | Affects |
|---|---|
| Primary balance sign (C1), card 1.0.1 | FTPL, PK-SFC |
| Per-period interest rate in the debt identity (C2), card 1.0.1 | FTPL, PK-SFC |
| IBC-Br, GDP and IPCA release lags (M06) | all |
| Calendar month indexing (H3) | Monetarist, `bvar` |
| Minnesota prior (H5) | Monetarist, `bvar` |
| DM and MZ overlap treatment (H2), collinearity (H4) | all gates |
| Gate blocks on rule breaches and requires value added (H6) | all gates |

| Model | Before | After |
|---|---|---|
| New Keynesian | REJECTED (`3f0d230adab02ce7`) | REJECTED (`7fe5d2e5fe50c443`) |
| Monetarist | REJECTED (`8ab354e552e0c374`) | REJECTED (`af3322074ffe1aae`) |
| Fiscal/FTPL | REJECTED (`08a33e57b8676d20`) | REJECTED (`dbdfdeea24133136`) |
| PK-SFC | REJECTED (`893c058bf19467b9`) | REJECTED (`b31648f785642881`) |

No terminal state changed. The reasons did: FTPL no longer fails the Ricardian
or primary-balance tests (both followed from the reversed sign) and fails on the
debt-inflation sign and forecast gates; no model shows value added over Focus.
