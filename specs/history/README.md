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

## Improvement plan, 2026-11-28 (b): cards v1.1 and v2.0

The v1.0 cards and their decisions are kept as `*.card.v1.0.*.yaml` and
`*.decision.v1.0.*.json`. The v1.1 cards (and the new `new_keynesian_ss`
2.0.0) were frozen before their first estimate, under the gate rules in
`docs/PREREGISTRATION.md` (2026-11-28 b).

The first v1.1 loop run exposed three implementation bugs, none of them a
change to a card. Each was fixed with a test, and the affected loop was run
once more. The first decisions are kept here:

| File | Bug | Effect of the fix |
|---|---|---|
| `new_keynesian.decision.v1.1.0-first-run.json` | The ladder ran R2 after R3, although rungs are cumulative and R3 already contains R2 | Terminal rung R3 instead of R2; still `REJECTED` (FX pass-through and the nested test fail at every rung) |
| `monetarist.decision.v1.1.0-first-run.json` | Without cointegration the P-star gap was entered as a column of zeros; with prior mean 1 on its own lag it was a spurious unit root ("BVAR unstable"), which also halved the prior tightness | The gap is left out when there is no cointegration. Forecasts changed (R3 now passes the core and nested gates); still `UNESTIMABLE` (no cointegration) |
| `new_keynesian_ss.decision.v2.0.0-first-run.json` | The state-space model built real-valued matrices, so complex-step derivatives (score and Hessian) were zero and every t statistic was NaN. The optimiser still moved (finite differences), so estimates and forecasts were right | Identical forecasts; the two t-statistic tests can now be computed: the gap passes (t = 2.3), FX pass-through fails (t = -0.8). Still `REJECTED` (FX and the nested test) |

`monetarist_hbvar` 2.0.0 was added later the same day (Monetarist Phase 2),
frozen before its first estimate, and run once.
`monetarist_divisia` 2.0.0 likewise (Divisia money), frozen before its first estimate and run once.
