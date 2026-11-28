# Improvement plan: Post-Keynesian stock-flow-consistent (PK-SFC)

Follows [pk_sfc.review.md](pk_sfc.review.md). Shared architecture items
(A1–A10) are in [IMPROVEMENT_PLAN.md](IMPROVEMENT_PLAN.md). This plan is input
for a new pre-registered card, not an edit to v1.0.1.

## In plain language

**What the school says.** Output is driven by spending (demand): households
consume, firms invest when they expect sales and profits, and the government
and foreigners buy. Every payment is someone else's income, and every deficit
is someone else's surplus. A "stock-flow consistent" model tracks all of these
flows and the stocks of wealth and debt they build up, so nothing leaks out of
the accounts. Inflation comes mainly from **costs and bargaining**: wages,
import prices and firms' markups, not from "too much demand". Wynne Godley
used this approach to anticipate the build-up of household debt before the
2008 crisis.

**What went wrong.**

1. **The data were not seasonally adjusted.** Government spending swings
   −16% in a typical first quarter and +15% in a typical fourth, so the model
   learned the calendar instead of the economy. Both "refutations" were
   calendar effects.
2. **GDP was forecast and scored on different definitions** (unadjusted
   forecast, adjusted target).
3. **The inflation link was empty.** The forecast came out as a constant 5.5%
   a year.
4. **The model was not really stock-flow consistent or Post-Keynesian.**
   - no wealth, no balance sheets, no disposable income;
   - inflation was modelled as demand-driven, not cost-driven;
   - the interest-rate tests were borrowed from another school.

**The fix.** Fix the data first. Then build a small but genuine SFC model:
households with disposable income and wealth, a government with debt that
pays interest to households, firms that invest on expected sales and profits,
and a cost-based inflation block with wages and import prices. Test
predictions this school actually makes.

## Reference models to follow

| Reference | Why |
|---|---|
| **Godley & Lavoie (2007)**, *Monetary Economics* | The textbook. Model **PC** (ch. 4: government money, bills, households with wealth) and model **BMW**/**DIS** (ch. 7–9: firms, inventories, cost-based pricing) are the templates. They give the exact accounting matrices and behavioural equations. |
| **Burgess, Burrows, Godin, Kinsella & Millard (2016)**, Bank of England Staff WP 614 | An SFC model of sectoral financial balances estimated on real data at a central bank. The closest template for an *empirical, forecasting* SFC. |
| **Dos Santos & Zezza (2008)** | A compact "benchmark" SFC growth model, small enough to estimate. |
| **Godley (1999)**, "Seven unsustainable processes" (Levy Institute) | How SFC sectoral-balance reasoning is used for medium-term projections. It shows the school's style of forecasting claim. |
| **Lavoie (2014)**, ch. 3, 5, 8; **Rowthorn (1977)** | PK pricing (markup on unit costs) and conflict inflation (workers and firms bargaining over income shares). The template for the inflation block. |
| **Bhaduri & Marglin (1990); Kalecki (1971)** | PK investment: driven by capacity utilisation and the profit share, with interest rates secondary. |
| **Caverzasi & Godin (2015); Nikiforos & Zezza (2017)** | Surveys: what counts as SFC, the common pitfalls, and how empirical SFC models are estimated. |
| **Blecker & Setterfield (2019)** | A rigorous modern textbook for demand-led and distribution models. Useful for writing testable equations. |

## Phase 0: data and definitions (blocking; do these first)

| # | Change | Why | Test of success |
|---|---|---|---|
| 0.1 | **Seasonally adjusted national accounts**: IBGE SIDRA 1621 (SA volume index) for real growth, and STL adjustment at each origin (A1) for nominal components. Alternatively, work in year-over-year terms with matching targets. | The data defect behind both refutations. | Quarterly means of every growth series no longer differ by season (an F-test on quarter dummies, p > 0.10) |
| 0.2 | **Forecast the scored definition**: produce SA q/q GDP growth, the same as the `gdp_qq` target. Add a unit test that the model's GDP is in the target's definition. | The definition mismatch (D2/D3). | Test passes |
| 0.3 | **Close the identity**: add changes in inventories (A10) so C + I + G + X − M + ΔInventories = GDP. Make the identity check meaningful by comparing the *model's* simulated GDP with the sum of its *simulated* components, not the data with itself. | The current check is a tautology. | Simulated identity error < 0.1% |
| 0.4 | **Work in nominal shares of GDP** (the SFC convention) or in real growth rates of each component's own volume index. Do not divide every component by the GDP deflator. | Chain-linked volumes are not additive (Whelan, 2002). | — |
| 0.5 | Put the **real rate on a compounded quarterly basis** (A2). | Consistency. | Unit test |

## Phase 1: a genuine SFC-lite model (a v1.1 card)

The model has four sectors (households, firms, government, rest of the world)
with a transactions-flow matrix in the card: a table where every row and
column sums to zero. That table is the defining SFC artefact. It should be
written down before any equation is estimated.

| # | Block | Specification | Reference |
|---|---|---|---|
| 1.1 | **Disposable income** | YD = wages + profits distributed + **interest on government debt held by households** − taxes, built from `taxes_nominal` (already loaded, currently unused) and the debt stock | Godley & Lavoie (2007), ch. 4 |
| 1.2 | **Consumption** | C = α1·YD + α2·V_{−1}, where V is household wealth (accumulated saving). Tests: α1 ∈ (0, 1); α2 > 0 | Godley & Lavoie (2007), model PC |
| 1.3 | **Investment** | Growth of real investment on lagged capacity utilisation (or output growth, an accelerator) and the profit share. The real rate is included but **not sign-restricted**. | Bhaduri & Marglin (1990); Kalecki (1971) |
| 1.4 | **Government** | Spending and taxes from the fiscal data; the debt stock accumulates the deficit *and pays interest that flows into YD*. That feedback makes the stock matter. | Godley & Lavoie (2007) |
| 1.5 | **External** | Exports on world demand and the real exchange rate; imports on domestic demand and the real exchange rate | Standard; Godley & Lavoie (2007), ch. 12 |
| 1.6 | **Inflation (cost-push)** | Price inflation = markup dynamics + unit labour cost growth + import price inflation in BRL (FX × world prices, or commodity prices in BRL). Wage growth responds to unemployment and past inflation (conflict claims). Map to the IPCA with import prices included. | Rowthorn (1977); Lavoie (2014), ch. 8 |
| 1.7 | **Selic** | Exogenous, held at its origin value or set to the Focus path as a scenario. This is consistent with endogenous-money theory (Moore, 1988). | Lavoie (2014) |

**Refutation tests that follow from PK theory** (each with a `source:` field, A3):

- The marginal propensity to consume out of income lies in (0, 1); the
  propensity out of wealth is positive.
- Investment responds positively to capacity utilisation or the accelerator.
- The pass-through of unit labour costs and import prices to prices is
  positive. The **sum** of those coefficients is close to 1 in the long run
  (full cost pass-through with a stable markup).
- The simulated stock-flow identity holds: all sectoral balances sum to zero,
  and stocks equal accumulated flows.
- **Not** tested as a refutation: the sign of the real-rate effect on
  consumption. PK theory allows it to be positive through interest income.

**Data needed (A10):** wages or unit labour costs (PNAD Contínua from 2012,
which shortens the sample; consider formal-sector wages for earlier years),
inventories, commodity or import prices in BRL, capacity utilisation, and
world demand.

**Pre-registered ladder for v1.1.** R1 = Phase 0 + 1.1–1.7. R2 = add the
household *debt* stock and debt service (the credit cycle). R3 = endogenous
markup (profit share responding to the wage share).

## Phase 2: full sectoral balances (v2.0)

- Add **financial balances** by sector (households, firms, government,
  rest of the world) from IBGE's integrated economic accounts, and check that
  they sum to zero. These are annual, so use them as a quarterly
  interpolation anchor. This is where SFC models make their distinctive
  medium-term claims ("the private sector's deficit is unsustainable").
- Follow the Bank of England template (Burgess et al., 2016): estimate the
  behavioural equations and impose the accounting exactly.
- **Medium-term projections** (two to five years) as a separate product,
  scored on the A7 forward ledger, not on monthly inflation.

## How to judge the new version

- Gate on GDP (h=1, h=4) and IPCA 12m as now, plus the nested test (A4): the
  full model against the same model without the stock feedbacks (wealth and
  interest-income effects). That tests the "stocks matter" claim directly.
- Use episode scores (2015–16 recession) and conditional scenarios (A8), for
  example "fiscal consolidation of 1% of GDP". SFC models are built for these
  questions.
- Fresh evidence: the A7 forward ledger.

**Realistic expectation.** Phase 0 alone will change every result, so the
current rejection says little about the school. Expect a genuine SFC model to
be competitive on GDP and medium-term questions, and weaker than Focus on
monthly inflation. That would be consistent with how this school is used in
practice.

## References

- Bhaduri, A. & Marglin, S. (1990). Unemployment and the real wage. *Cambridge Journal of Economics*, 14(4).
- Blecker, R. A. & Setterfield, M. (2019). *Heterodox Macroeconomics: Models of Demand, Distribution and Growth*. Edward Elgar.
- Burgess, S., Burrows, O., Godin, A., Kinsella, S. & Millard, S. (2016). A dynamic model of financial balances for the United Kingdom. Bank of England Staff Working Paper 614.
- Caverzasi, E. & Godin, A. (2015). Post-Keynesian stock-flow-consistent modelling: A survey. *Cambridge Journal of Economics*, 39(1).
- Dos Santos, C. H. & Zezza, G. (2008). A simplified, 'benchmark', stock-flow consistent post-Keynesian growth model. *Metroeconomica*, 59(3).
- Godley, W. (1999). Seven unsustainable processes: Medium-term prospects and policies for the United States and the world. Levy Economics Institute, Special Report.
- Godley, W. & Lavoie, M. (2007). *Monetary Economics: An Integrated Approach to Credit, Money, Income, Production and Wealth*. Palgrave Macmillan.
- Kalecki, M. (1971). *Selected Essays on the Dynamics of the Capitalist Economy, 1933–1970*. Cambridge University Press.
- Lavoie, M. (2014). *Post-Keynesian Economics: New Foundations*. Edward Elgar.
- Moore, B. J. (1988). *Horizontalists and Verticalists: The Macroeconomics of Credit Money*. Cambridge University Press.
- Nikiforos, M. & Zezza, G. (2017). Stock-flow consistent macroeconomic models: A survey. *Journal of Economic Surveys*, 31(5).
- Rowthorn, R. E. (1977). Conflict, inflation and money. *Cambridge Journal of Economics*, 1(3).
- Whelan, K. (2002). A guide to U.S. chain aggregated NIPA data. *Review of Income and Wealth*, 48(2).
