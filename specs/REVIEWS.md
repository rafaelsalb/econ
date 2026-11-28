# Model reviews (2026-11-28)

Advisory reviews of the four school models: their construction, internal
logic and academic accuracy. They are records for a future card revision. They
do not change any frozen card or decision. No lockbox outcome was used.

| Model | Review | Terminal state | Is the rejection a fair test of the school? |
|---|---|---|---|
| New Keynesian QPM | [new_keynesian.review.md](new_keynesian.review.md) | `REJECTED` | Mostly. Forecasts are a near-copy of Focus (correlation 0.90–0.97). The gap and FX refutations are weakened by NSA headline inflation and an expectations term that absorbs FX news. |
| Monetarist | [monetarist.review.md](monetarist.review.md) | `REJECTED` | Yes on the core claim: adding money and credit to the benchmark BVAR does not improve inflation forecasts. The P-star sign restriction is inverted relative to Hallman, Porter & Small (1991). |
| Fiscal/FTPL | [fiscal_ftpl.review.md](fiscal_ftpl.review.md) | `REJECTED` | On forecast grounds, yes. The sign tests do not identify the FTPL (Bohn regression, observational equivalence), and the activity "real rate" mixes annual and monthly units. |
| PK-SFC | [pk_sfc.review.md](pk_sfc.review.md) | `REJECTED` | No. The quarterly inputs are not seasonally adjusted, so both sign refutations are seasonal artefacts. GDP is forecast NSA and scored SA. |

Improvement plans for each model, the shared architecture changes and a
plain-language glossary are in [IMPROVEMENT_PLAN.md](IMPROVEMENT_PLAN.md).

## Issues common to several models

1. **Seasonality.** IPCA m/m (SGS 433) and the quarterly national accounts are
   not seasonally adjusted. No model has seasonal terms. This inflates
   residual variance in every inflation equation and drives the PK-SFC
   estimates.
2. **Refutation tests on equations that do not forecast.** The Monetarist
   money-demand and P-star equations, and the PK-SFC debt identity, do not
   affect the forecasts.
3. **Sign tests that do not follow from the school's theory**: P-star sign,
   the Bohn regression as a regime test, debt → inflation in the FTPL, and the
   real-rate sign in the PK model. A refutation test should follow from the
   theory being tested.
4. **Levels regressions on trending series** without cointegration tests:
   Monetarist money demand, the PK components, and the FTPL debt and surplus
   terms.
5. **Policy-rate mean reversion toward an implausible level**: NK neutral
   nominal rate 8.5% (target 4.5% + r\* 4.0%), and the BVAR prior mean δ = 0.5
   on the Selic level.
6. **The Focus value-added bar.** Survey forecasts are hard to beat on point
   accuracy (Ang, Bekaert & Wei, 2007; Faust & Wright, 2013). A school's value
   may be easier to show through conditional forecasts or episodes than
   through average RMSE.

## Corrections to repository documents

- `docs/METHOD.md` (Limitations) gives the Taylor rule's implied neutral
  nominal rate as 4.0 + 4.0 = 8.0%. Over 2010–2018 the target was 4.5%, so the
  rate was 8.5%. 8.0% applies from 2020.
