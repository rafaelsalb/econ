# Improvement plan: Fiscal theory of the price level (FTPL)

Follows [fiscal_ftpl.review.md](fiscal_ftpl.review.md). Shared architecture
items (A1–A10) are in [IMPROVEMENT_PLAN.md](IMPROVEMENT_PLAN.md). This plan is
input for a new pre-registered card, not an edit to v1.0.1.

## In plain language

**What the school says.** Money is ultimately backed by the government's
ability to run budget surpluses in the future. If investors stop believing the
government will raise enough taxes, or cut enough spending, to cover its debt,
the real value of that debt has to fall. The way it falls is inflation. In
this view, inflation is about **fiscal credibility**, not about the money
supply or the output gap. Brazil is a classic case study: the 1980s
hyperinflation and the 2002 and 2015 confidence crises.

**What went wrong.**

1. **The theory tests cannot tell the theory apart from its rival.** The
   "does the surplus respond to debt?" regression comes out the same whether
   the FTPL is true or false. Economists showed this in the late 1990s
   (Cochrane, 1998).
2. **"More debt means more inflation" is not something the theory predicts.**
   The theory says inflation reacts to *news about future surpluses*. Also,
   inflation itself shrinks the debt-to-GDP ratio, which pushes the estimate
   toward the wrong sign.
3. **A units mistake.** The activity equation subtracts monthly inflation from
   an annual interest rate.
4. **The model's own numbers argue against the FTPL.** Its policy rule implies
   the central bank was fighting inflation strongly, which in the standard
   framework (Leeper, 1991) is the *opposite* of the regime the FTPL needs.

**The fix.** Test the FTPL the way the modern literature does:

- check the **joint monetary–fiscal regime** (Leeper's active/passive
  condition);
- **decompose inflation surprises** into "news about future surpluses" and
  "news about interest rates" (Cochrane's method);
- test the **Brazil-specific channel**: debt fears raise the country risk
  premium, which weakens the real, which raises inflation (Blanchard, 2005).

## Reference models to follow

| Reference | Why |
|---|---|
| **Leeper (1991)** | Defines active/passive monetary and fiscal policy and which combination gives the FTPL. The basis for the regime test. |
| **Cochrane (2023)**, *The Fiscal Theory of the Price Level*; **Cochrane (2022)**, "The fiscal roots of inflation" | The modern statement of the theory and an empirical VAR method that splits unexpected inflation into surplus news and discount-rate news. The template for Phase 2. |
| **Cochrane (1998, 2001); Canzoneri, Cumby & Diba (2001)** | Why the surplus-on-debt regression cannot identify the regime: the "observational equivalence" problem. Read before writing any test. |
| **Bohn (1998)** | The surplus-on-debt regression as a *sustainability* test, which is what it actually measures. |
| **Blanchard (2005)** | The Brazilian fiscal-dominance channel through the risk premium and the exchange rate, estimated for 2002–2003. The template for Phase 1's channel test. |
| **Favero & Giavazzi (2004); Tanner & Ramos (2003); Loyo (1999)** | Brazilian evidence and history: what the regimes looked like and how others identified them. |
| **Davig & Leeper (2006); Bianchi & Ilut (2017)** | Regimes that *switch* over time: Brazil may have moved between regimes within 2007–2019. Phase 3. |

## Phase 0: data and definitions

| # | Change | Why | Test of success |
|---|---|---|---|
| 0.1 | **Fix the real rate**: Selic minus *annualised* inflation, preferably minus the Focus 12-month expectation (A2). | Units error (D2). | Unit test on the real-rate column |
| 0.2 | Seasonal dummies or STL for monthly IPCA (A1). | Calendar noise. | No residual seasonality |
| 0.3 | Add **net public debt** (already in the catalog as `net_debt_gdp`) and an **implicit interest rate** (interest paid divided by debt) to the identity. | Brazil's FX reserves make net debt the relevant credibility measure, and gross debt does not pay the Selic. | Identity reproduces actual debt changes within a stated tolerance |
| 0.4 | Add a **sovereign risk premium** (EMBI+ Brazil, A10) and make the **exchange rate endogenous** (an equation, not a random walk). | Needed for the Blanchard channel. | — |
| 0.5 | Use **changes** in debt and surplus, or deviations from trend, as regressors where levels are trending. | Removes mechanical accounting correlations. | Residuals pass Ljung–Box at lag 12 |

## Phase 1: tests that can identify the theory (a v1.1 card)

| # | Change | Why | Reference |
|---|---|---|---|
| 1.1 | **Remove** the Bohn-sign test as a regime refutation. Keep it, renamed, as a **sustainability diagnostic** (a positive response means debt is being stabilised). | It cannot distinguish regimes. | Cochrane (1998, 2001); Bohn (1998) |
| 1.2 | **Leeper regime test**: estimate the forward-looking policy rule and its long-run inflation response φ_π. The FTPL regime requires φ_π < 1 (passive monetary) **and** a fiscal response too weak to stabilise debt. Pre-register: FTPL-consistent only if both hold. This needs the A3 `ratio_lt` and joint operators. | This is the theory's actual equilibrium condition. | Leeper (1991) |
| 1.3 | **Blanchard channel test**: debt or deficit news → risk premium ↑ → BRL depreciation → inflation ↑, estimated as a small system with the risk premium and FX equations. Test the *product* of the three effects (a signed indirect effect), not one coefficient. | The FTPL-relevant mechanism in Brazil. | Blanchard (2005); Favero & Giavazzi (2004) |
| 1.4 | **Delete** "debt level raises inflation" as a refutation. | Not implied by the theory, and biased by the denominator. | Cochrane (2023) |
| 1.5 | **Policy rule in standard form**, the same as the NK plan 1.2, so the two schools' rules can be compared. | Consistency across schools. | Clarida, Galí & Gertler (2000) |
| 1.6 | **Nested test** (A4): the model against the same model without the fiscal variables (debt, surplus, risk premium). | That is the school's forecasting claim. | Clark & West (2007) |

**Pre-registered ladder for v1.1.** R1 = Phase 0 + 1.1–1.6. R2 = add the
surplus-news proxy (changes in Focus primary-balance expectations, if
available). R3 = a regime dummy for 2014–2016, pre-registered as a single
date chosen from the fiscal-rule history, not from fit.

## Phase 2: the valuation-equation decomposition (v2.0)

Follow Cochrane (2022, 2023). Estimate a VAR in inflation, the nominal and
real returns on government debt, the primary surplus/GDP and GDP growth. Use
the government's present-value identity to split each **unexpected
inflation** episode into:

- news about future surpluses;
- news about future real interest rates (discount rates);
- news about future growth.

The FTPL claim becomes: "a material share of Brazil's inflation surprises is
explained by surplus news, and that share rises in credibility crises (2002,
2015)". This is a quantitative, falsifiable statement. It also produces a
**fiscal-credibility indicator** that can enter forecasts.

Data needed: the market value of the debt and its return. These can be built
from the Tesouro Nacional's bond stock and price data (verify availability).
This is the most data-intensive item in any of the four plans.

## Phase 3: regime switching (optional, research-grade)

A Markov-switching model in which monetary and fiscal policy move between
active and passive regimes, estimated on 2003–2019 (Davig & Leeper, 2006;
Bianchi & Ilut, 2017). It answers "when, if ever, was Brazil in an FTPL
regime?" rather than forcing one answer for the whole sample. It is
computationally heavy and needs careful pre-registration of the number of
regimes.

## How to judge the new version

- Theory: the Leeper joint test (1.2) and the Blanchard channel test (1.3)
  are the high-severity refutations. A result of "Brazil 2007–2019 was in
  monetary dominance" is a legitimate finding *against* the FTPL for this
  period. It should be reported as such, not treated as a modelling failure.
- Forecasts: the core gate plus the nested and encompassing tests (A4, A5).
  Episode scores for 2015–16 matter most: that is when the theory should help.
- Fresh evidence: the A7 forward ledger.

**Realistic expectation.** The FTPL is better at explaining crises than at
month-to-month forecasting. Expect the main value to be in episode and
scenario analysis (A8) and in the Phase 2 decomposition, not in average
forecast accuracy.

## References

- Bianchi, F. & Ilut, C. (2017). Monetary/fiscal policy mix and agents' beliefs. *Review of Economic Dynamics*, 26.
- Blanchard, O. (2005). Fiscal dominance and inflation targeting: Lessons from Brazil. In Giavazzi, Goldfajn & Herrera (eds.), *Inflation Targeting, Debt, and the Brazilian Experience, 1999 to 2003*. MIT Press.
- Bohn, H. (1998). The behavior of U.S. public debt and deficits. *Quarterly Journal of Economics*, 113(3).
- Canzoneri, M. B., Cumby, R. E. & Diba, B. T. (2001). Is the price level determined by the needs of fiscal solvency? *American Economic Review*, 91(5).
- Clarida, R., Galí, J. & Gertler, M. (2000). Monetary policy rules and macroeconomic stability. *Quarterly Journal of Economics*, 115(1).
- Clark, T. E. & West, K. D. (2007). Approximately normal tests for equal predictive accuracy in nested models. *Journal of Econometrics*, 138(1).
- Cochrane, J. H. (1998). A frictionless view of U.S. inflation. *NBER Macroeconomics Annual*, 13.
- Cochrane, J. H. (2001). Long-term debt and optimal policy in the fiscal theory of the price level. *Econometrica*, 69(1).
- Cochrane, J. H. (2022). The fiscal roots of inflation. *Review of Economic Dynamics*, 45.
- Cochrane, J. H. (2023). *The Fiscal Theory of the Price Level*. Princeton University Press.
- Davig, T. & Leeper, E. M. (2006). Fluctuating macro policies and the fiscal theory. *NBER Macroeconomics Annual*, 21.
- Favero, C. A. & Giavazzi, F. (2004). Inflation targeting and debt: Lessons from Brazil. NBER Working Paper 10390.
- Leeper, E. M. (1991). Equilibria under 'active' and 'passive' monetary and fiscal policies. *Journal of Monetary Economics*, 27(1).
- Loyo, E. (1999). Tight money paradox on the loose: A fiscalist hyperinflation. Mimeo, Harvard University.
- Tanner, E. & Ramos, A. M. (2003). Fiscal sustainability and monetary versus fiscal dominance: Evidence from Brazil, 1991–2000. *Applied Economics*, 35(7).
