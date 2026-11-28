# Improvement plan: Monetarist

Follows [monetarist.review.md](monetarist.review.md). Shared architecture
items (A1–A10) are in [IMPROVEMENT_PLAN.md](IMPROVEMENT_PLAN.md). This plan is
input for a new pre-registered card, not an edit to v1.0.0.

## In plain language

**What the school says.** In the long run, inflation is driven by how fast the
money supply grows relative to the economy ("too much money chasing too few
goods"; Friedman & Schwartz, 1963). Money and credit data should therefore
warn of inflation before other indicators do.

**What went wrong.**

1. **The key sign was written backwards.** The card's main test, the "P-star
   gap", expected the opposite sign from the paper it comes from.
2. **The money equations never reached the forecast.** The forecast came from
   a separate statistical model (a BVAR), so testing the money equations could
   not affect the forecasts, and the forecasts could not be credited to them.
3. **Money added nothing.** The BVAR with money and credit forecast inflation
   no better than the same BVAR without them.
4. **The money-demand equation was unreliable.** It produced implausible
   numbers, because Brazil's financial system grew rapidly in 2004–2014 and
   because Brazilian M2 mostly pays interest linked to the Selic itself.

**The fix.** Correct the sign. Build money demand properly, as a long-run
relationship that is tested before it is used. Put the money signal *inside*
the forecasting equation. Make "does money help?" the central, formally tested
question. Modern monetarist evidence says money matters mostly at **low
frequencies** (multi-year trends), so test it at the 12-month horizon and
beyond rather than month to month.

## Reference models to follow

| Reference | Why |
|---|---|
| **Hallman, Porter & Small (1991)** | The original P-star model: definition, sign, and the "inflation converges toward P\*" mechanism. |
| **Gerlach & Svensson (2003)** | P-star and the real money gap compared side by side for the euro area, with a clear forecasting setup. The template for the inflation equation. |
| **Assenmacher-Wesche & Gerlach (2007)** | Evidence that money and inflation are linked mainly at low frequencies. Motivates long horizons and filtered money growth. |
| **Ball (2001); Lucas (1988)** | How to estimate stable long-run money demand and what plausible elasticities look like (income elasticity about 0.5–1). |
| **Johansen (1991); Pesaran, Shin & Smith (2001)** | Tests that a long-run relationship among trending series actually exists before it is used. |
| **Bańbura, Giannone & Reichlin (2010); Giannone, Lenza & Primiceri (2015)** | How to set BVAR priors properly, including choosing their tightness from the data. |
| **Nelson (2003)** | A modern statement of why monetary aggregates may matter even in an interest-rate-setting regime. |

## Phase 0: data and definitions

| # | Change | Why | Test of success |
|---|---|---|---|
| 0.1 | **Reverse the P-star sign**: the coefficient on (p − p\*) must be **negative**. Equivalently, define the gap as p\* − p and require a positive coefficient. | Matches Hallman, Porter & Small (1991). | Card text and test agree with the cited paper |
| 0.2 | Seasonal dummies or STL adjustment for monthly IPCA (A1). M2 and credit are also seasonal (December). | Calendar noise. | No seasonal pattern in residuals |
| 0.3 | **Standard Minnesota prior means**: 1 for the Selic level, 0 for growth rates. Choose the overall tightness λ by maximising the marginal likelihood at each origin. | δ = 0.5 drags Selic forecasts toward the 2004–2019 average (bias +1.6 pp). | Selic h=12 bias closer to 0 |
| 0.4 | Add the **M2 own rate**, or a deposit-rate proxy (A10), so the opportunity cost is Selic minus the M2 own rate. | Most Brazilian M2 pays interest linked to the Selic. | Interest semi-elasticity stable in sign across origins |

## Phase 1: specification fixes (a v1.1 card)

| # | Change | Why | Reference |
|---|---|---|---|
| 1.1 | **Money demand as a cointegrating relation.** First test cointegration of real M2, activity and the opportunity cost (Johansen trace test, or an ARDL bounds test). Estimate it as a VECM if it holds. If it fails, the card's terminal state is `UNESTIMABLE` for the P-star block. That is an honest outcome. | Avoids spurious regression (current long-run income elasticity 2.5–3.9). | Engle & Granger (1987); Johansen (1991); Pesaran, Shin & Smith (2001) |
| 1.2 | **Allow for financial deepening**: a deterministic trend or a pre-registered structural break around 2004–2014 in the money-demand relation. Report the income elasticity with and without it. | M2 and credit roughly doubled relative to GDP. | Ball (2001) on trend shifts in money demand |
| 1.3 | **Define P\* properly**: p\* = m + v\* − y\*, with potential output y\* from a one-sided filter (Hamilton, 2018) and equilibrium velocity v\* from the money-demand relation. Alternatively, label the gap a "real money gap" (Gerlach & Svensson, 2003) and use that name in the card. | The current gap uses actual output and is neither concept. | Hallman, Porter & Small (1991); Gerlach & Svensson (2003) |
| 1.4 | **Put the gap in the forecasting model**: add the P-star gap (or the money-demand error-correction term) to the BVAR as an exogenous regressor, or forecast inflation from the P-star equation directly. | A refutation test should apply to the model that forecasts. | Gerlach & Svensson (2003) |
| 1.5 | **The nested test is the headline**: compare the monetarist model with the identical model without money and credit, using Clark–West (A4), at IPCA 12m h=12 and, as a secondary horizon, h=24 if added. | That comparison is the school's claim. | Clark & West (2007) |
| 1.6 | **Low-frequency money signal**: use 12- or 24-month money growth (or a band-pass filter) rather than monthly growth. | Money matters at long horizons, and monthly growth is noise. | Assenmacher-Wesche & Gerlach (2007) |
| 1.7 | Name **credit** as a *credit-view* variable, not a monetarist one, and test it separately so the two claims are not confused. | Different theories. | Bernanke & Blinder (1988) |

**Pre-registered ladder for v1.1.** R1 = Phase 0 + 1.1–1.5. R2 = add the
low-frequency money signal (1.6). R3 = add the credit-view block (1.7) as a
separate hypothesis.

## Phase 2: optional extensions

- **Hierarchical BVAR** with data-chosen prior tightness (Giannone, Lenza &
  Primiceri, 2015), with posterior draws for density forecasts (A6).
- A **sum-of-coefficients prior** to discipline long-run behaviour (Doan,
  Litterman & Sims, 1984).
- **Divisia money**: aggregate M2 components weighted by their interest
  yields instead of simple sums. This addresses the "M2 pays interest"
  problem at its root. It needs component data and rates and is a data
  project in its own right (Barnett, 1980).

## How to judge the new version

- Pass requires the core gate *and* a significant Clark–West improvement over
  the money-free model at h=12. Without the second, the school's claim is
  unsupported however good the forecasts are.
- The P-star sign test (now the correct sign) stays a high-severity
  refutation.
- Fresh evidence: the A7 forward ledger only. The repository notes say a v1.1
  P-star idea was lockbox-motivated, so a lockbox score is a diagnostic, never
  a verdict.

**Realistic expectation.** The literature finds that money's forecasting value
for inflation in low-inflation, rate-targeting regimes is small at short
horizons and stronger at long ones. A negative result here would be
informative, not a failure of the project.

## References

- Assenmacher-Wesche, K. & Gerlach, S. (2007). Money at low frequencies. *Journal of the European Economic Association*, 5(2–3).
- Ball, L. (2001). Another look at long-run money demand. *Journal of Monetary Economics*, 47(1).
- Bańbura, M., Giannone, D. & Reichlin, L. (2010). Large Bayesian vector auto regressions. *Journal of Applied Econometrics*, 25(1).
- Barnett, W. A. (1980). Economic monetary aggregates: An application of index number and aggregation theory. *Journal of Econometrics*, 14(1).
- Bernanke, B. S. & Blinder, A. S. (1988). Credit, money, and aggregate demand. *American Economic Review*, 78(2).
- Clark, T. E. & West, K. D. (2007). Approximately normal tests for equal predictive accuracy in nested models. *Journal of Econometrics*, 138(1).
- Doan, T., Litterman, R. & Sims, C. (1984). Forecasting and conditional projection using realistic prior distributions. *Econometric Reviews*, 3(1).
- Engle, R. F. & Granger, C. W. J. (1987). Co-integration and error correction. *Econometrica*, 55(2).
- Friedman, M. & Schwartz, A. J. (1963). *A Monetary History of the United States, 1867–1960*. Princeton University Press.
- Gerlach, S. & Svensson, L. E. O. (2003). Money and inflation in the euro area: A case for monetary indicators? *Journal of Monetary Economics*, 50(8).
- Giannone, D., Lenza, M. & Primiceri, G. E. (2015). Prior selection for vector autoregressions. *Review of Economics and Statistics*, 97(2).
- Hallman, J. J., Porter, R. D. & Small, D. H. (1991). Is the price level tied to the M2 monetary aggregate in the long run? *American Economic Review*, 81(4).
- Hamilton, J. D. (2018). Why you should never use the Hodrick-Prescott filter. *Review of Economics and Statistics*, 100(5).
- Johansen, S. (1991). Estimation and hypothesis testing of cointegration vectors. *Econometrica*, 59(6).
- Lucas, R. E. (1988). Money demand in the United States: A quantitative review. *Carnegie-Rochester Conference Series on Public Policy*, 29.
- Nelson, E. (2003). The future of monetary aggregates in monetary policy analysis. *Journal of Monetary Economics*, 50(5).
- Pesaran, M. H., Shin, Y. & Smith, R. J. (2001). Bounds testing approaches to the analysis of level relationships. *Journal of Applied Econometrics*, 16(3).
