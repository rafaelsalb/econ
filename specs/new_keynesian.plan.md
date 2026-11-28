# Improvement plan: New Keynesian QPM

Follows [new_keynesian.review.md](new_keynesian.review.md). Shared
architecture items (A1–A10) are in [IMPROVEMENT_PLAN.md](IMPROVEMENT_PLAN.md).
This plan is input for a new pre-registered card, not an edit to v1.0.1.

## In plain language

**What the school says.** Inflation rises when the economy runs hot (demand
above capacity) and when people expect inflation. The central bank raises
interest rates to cool demand, and that brings inflation back to target.
Central banks, including Brazil's, use models built on this logic every day.

**What went wrong.** The model forecast well only because it leaned on the
Focus survey. Its own "economy is running hot" signal was too weak to detect.
There are three reasons:

- it used inflation data still containing calendar effects;
- that inflation includes government-set prices (fuel, electricity) that do
  not respond to demand;
- its estimate of "running hot" (the output gap) is least reliable exactly at
  the forecast date.

Its demand block and its interest-rate rule also disagreed about what a
"neutral" interest rate is.

**The fix.** Rebuild it closer to the model the Central Bank of Brazil and the
IMF actually use: clean inflation data, government-set prices handled
separately, the output gap and neutral rate estimated together in one
consistent system, and a policy rule that reacts to *expected* inflation, as
the BCB does.

## Reference models to follow

| Reference | Why |
|---|---|
| **Berg, Karam & Laxton (2006)**, IMF WP 06/80 and 06/81 ("How-To Guide") | The standard blueprint for a quarterly projection model (QPM): equations, calibration logic, and how central banks use it. Closest in spirit to the current card. |
| **Carabenciov et al. (2008)**, IMF WP 08/278 | A worked QPM in which the output gap, potential growth and neutral rate are latent states estimated jointly with the Kalman filter. This is the template for Phase 2. |
| **BCB small aggregate model** ("modelo agregado de pequeno porte", described in boxes of several BCB *Relatório de Inflação* editions) | The Brazilian benchmark. A Phillips curve on free prices with administered prices handled separately, Focus expectations, the exchange rate and commodity prices, and a policy rule on expected inflation. Locate and cite the specific edition in the card. |
| **Minella, de Freitas, Goldfajn & Muinhos (2003)** | Evidence that the BCB reacts to *expected* inflation relative to the target. Justifies the forward-looking rule. |
| **Correa & Minella (2010)** | Brazilian exchange-rate pass-through: positive, spread over months, state-dependent. Justifies a distributed-lag FX term. |
| **SAMBA** (de Castro et al., BCB Working Paper 239, 2011) | The BCB's full DSGE model. Long-term reference only: a much larger project than this plan proposes. |

## Phase 0: data and definitions (no change to the theory)

| # | Change | Why | Reference / data | Test of success |
|---|---|---|---|---|
| 0.1 | Use **free-price IPCA** (seasonally adjusted, A1) as the Phillips-curve variable. Treat **administered prices** as a separate block: an AR process on its own history, or the Focus administered-price expectation. Recombine into headline IPCA with the official weights. | Administered prices do not respond to the output gap, so including them weakens the gap coefficient. | BCB small aggregate model; SGS free/administered series (A10) | Phillips-curve residuals with no seasonal pattern (Ljung–Box p > 0.05 at lag 12) |
| 0.2 | Add **monthly seasonal dummies**, or use within-origin STL adjustment (A1), wherever monthly inflation enters. | Calendar effects inflate noise. | Cleveland et al. (1990) | Same as above |
| 0.3 | Put **every rate in annual units** (A2) and state them in the card. | Consistency. | — | Unit test |
| 0.4 | Correct the documented neutral nominal rate to 8.5% for 2010–2018 (target 4.5%). | Documentation accuracy. | `data/reference/inflation_targets.csv` | — |

## Phase 1: specification fixes (a v1.1 card)

| # | Change | Why | Reference |
|---|---|---|---|
| 1.1 | **One neutral real rate in both blocks.** Either drop the IS constant so r\* binds there too, or estimate r\* once and impose the estimate in the Taylor rule. | The current blocks imply 4% and about 7% at the same time. | Laubach & Williams (2003) for the concept |
| 1.2 | **Forward-looking policy rule as baseline**: i_t = ρ·i_{t−1} + (1 − ρ)[r\* + π\*_t + φ_π(E_tπ_{t+12} − π\*_t) + φ_y·gap_t]. This is the old rung R3 with the standard partial-adjustment form. | It matches how the BCB behaves, and it makes the long-run response φ_π an explicit parameter. | Clarida, Galí & Gertler (2000); Minella et al. (2003) |
| 1.3 | **Taylor-principle test**: refutation if the long-run response φ_π ≤ 1 (needs the A3 `ratio_gt` operator). | The card claims it but never tests it. | Taylor (1993); Clarida, Galí & Gertler (2000) |
| 1.4 | **Distributed-lag FX pass-through**: 0–6 lags of FX change, or a 3-month cumulative change, plus **commodity prices in BRL**. Test the *sum* (A3 `sum_gt`). | Pass-through is gradual, and one lag competes with Focus. | Correa & Minella (2010) |
| 1.5 | **Phillips-curve tests**: the gap coefficient must be positive *and* significant (fix the `abs_ge` loophole), estimated on free-price inflation. Keep the 1.65 threshold. | Encodes the stated refutation correctly. | Mavroeidis, Plagborg-Møller & Stock (2014) on why weak identification is expected |
| 1.6 | **One-sided output gap**: replace the two-sided HP cycle with the **Hamilton (2018) regression filter** (log IBC-Br at t on its values at t−24…t−35). It uses only the past. | Removes the end-of-sample bias the card acknowledges. | Hamilton (2018); Orphanides & van Norden (2002) |
| 1.7 | **Expectations path**: let the Focus anchor converge from the 12-month median toward the longer-horizon annual Focus medians over the forecast horizon, instead of staying flat. | A flat anchor turns the model into a copy of Focus. | Coibion, Gorodnichenko & Kamdar (2018) |

**Pre-registered revision ladder for v1.1.** R1 = all of Phase 1. R2 = add
external demand (a world output gap) to the IS curve. R3 = time-varying r\*
(Phase 2.2). One hypothesis per rung, as now.

## Phase 2: a jointly estimated state-space QPM (v2.0)

| # | Change | Why | Reference |
|---|---|---|---|
| 2.1 | Write the IS curve, the Phillips curve and potential-output equations as **one state-space model**. The gap and potential growth are latent states; observed IBC-Br, inflation and unemployment (optional) inform them. Estimate by maximum likelihood with the Kalman filter (A9). | The gap is then estimated *using* the Phillips curve, the way central banks do it, and is real-time by construction. | Kuttner (1994); Carabenciov et al. (2008); Durbin & Koopman (2012) |
| 2.2 | **Time-varying neutral rate** as a random-walk state linked to trend growth. | Brazil's neutral rate fell over 2010–2019. A fixed 4% is wrong at both ends. | Laubach & Williams (2003); Holston, Laubach & Williams (2017) |
| 2.3 | **System estimation** (all equations together) instead of equation-by-equation OLS. | Handles simultaneity: rates affect inflation and inflation affects rates. | Same |
| 2.4 | **Density forecasts** from the state-space covariance (A6). | Fan charts, as in the BCB Inflation Report. | Gneiting & Raftery (2007) |
| 2.5 | **Scenario harness** (A8): a Selic shock and an FX shock. Compare the model's responses with later episodes (2015–16, 2021–22). | The model's real use is "what if" questions. | Waggoner & Zha (1999) |

## How to judge the new version

- Core gate unchanged (IPCA 12m at h=6 and h=12), plus the A5 **encompassing
  test against Focus**. A New Keynesian model that adds information to Focus
  is a success even if it does not beat Focus outright.
- The A4 nested comparison: the full model against the same model with the
  gap coefficient set to zero.
- Fresh evidence comes only from the A7 forward ledger. The 2020–2026 lockbox
  is spent.

**Realistic expectation.** Free-price inflation and a coherent neutral rate
should make the gap coefficient detectable and the Selic forecasts less
biased. Beating Focus on average is unlikely. Encompassing value is plausible.

## References

- Berg, A., Karam, P. & Laxton, D. (2006). A practical model-based approach to monetary policy analysis: Overview (WP 06/80) and How-To Guide (WP 06/81). IMF.
- Carabenciov, I., Ermolaev, I., Freedman, C., Juillard, M., Kamenik, O., Korshunov, D. & Laxton, D. (2008). A small quarterly projection model of the US economy. IMF Working Paper 08/278.
- Clarida, R., Galí, J. & Gertler, M. (2000). Monetary policy rules and macroeconomic stability. *Quarterly Journal of Economics*, 115(1).
- Coibion, O., Gorodnichenko, Y. & Kamdar, R. (2018). The formation of expectations, inflation, and the Phillips curve. *Journal of Economic Literature*, 56(4).
- Correa, A. S. & Minella, A. (2010). Nonlinear mechanisms of the exchange rate pass-through. *Revista Brasileira de Economia*, 64(3).
- de Castro, M. R., Gouvea, S. N., Minella, A., dos Santos, R. C. & Souza-Sobrinho, N. F. (2011). SAMBA: Stochastic Analytical Model with a Bayesian Approach. Banco Central do Brasil Working Paper 239.
- Durbin, J. & Koopman, S. J. (2012). *Time Series Analysis by State Space Methods*, 2nd ed. Oxford University Press.
- Hamilton, J. D. (2018). Why you should never use the Hodrick-Prescott filter. *Review of Economics and Statistics*, 100(5).
- Holston, K., Laubach, T. & Williams, J. C. (2017). Measuring the natural rate of interest: International trends and determinants. *Journal of International Economics*, 108.
- Kuttner, K. N. (1994). Estimating potential output as a latent variable. *Journal of Business & Economic Statistics*, 12(3).
- Laubach, T. & Williams, J. C. (2003). Measuring the natural rate of interest. *Review of Economics and Statistics*, 85(4).
- Mavroeidis, S., Plagborg-Møller, M. & Stock, J. H. (2014). Empirical evidence on inflation expectations in the New Keynesian Phillips curve. *Journal of Economic Literature*, 52(1).
- Minella, A., de Freitas, P. S., Goldfajn, I. & Muinhos, M. K. (2003). Inflation targeting in Brazil. *Journal of International Money and Finance*, 22(7).
- Orphanides, A. & van Norden, S. (2002). The unreliability of output-gap estimates in real time. *Review of Economics and Statistics*, 84(4).
- Taylor, J. B. (1993). Discretion versus policy rules in practice. *Carnegie-Rochester Conference Series on Public Policy*, 39.
