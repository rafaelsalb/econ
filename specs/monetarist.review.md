# Review: Monetarist block (`monetarist`, card v1.0.0)

Reviewed 2026-11-28 against `specs/monetarist.yaml`,
`src/econ/models/monetarist.py`, `common.py` (`MinnesotaBVAR`), the decision
`specs/monetarist.decision.json` (run `af3322074ffe1aae`) and
`eval/scoreboard.csv`. Coefficients come from read-only re-estimation at the
2012-12-31 and 2019-12-31 origins. No lockbox outcome was used. This review is
advisory and does not change the frozen card or its decision.

## 1. Verdict

The card tests one claim: money and credit growth carry information about
inflation beyond activity and the policy rate. The repository already contains
a clean test of that claim, but the gate does not look at it. The monetarist
BVAR is exactly the benchmark `bvar` (IPCA, IBC-Br growth, Selic, FX growth;
p = 2; same Minnesota prior) with M2 growth and credit growth added. Adding
them makes IPCA forecasts slightly *worse*. On the card's own core question
the result is negative, and the `REJECTED` verdict is sound.

Three construction problems weaken the structural part of the card:

1. **The P-star sign restriction is backwards.** The card expects a positive
   coefficient on (p − p\*). Hallman, Porter & Small (1991) predict a negative
   one.
2. **The money-demand and P-star equations do not feed the forecast.** They
   are diagnostics only. The refutation tests and the forecasts concern
   different objects.
3. **Money demand is a levels regression on trending series.** It has no
   cointegration test, and its long-run elasticities (income 2.5–3.9;
   interest semi-elasticity changing sign) are not economically credible.

## 2. What the model is

| Block | As implemented | Used in forecast? |
|---|---|---|
| Money demand | log(M2/P) on log IBC-Br, log(1 + Selic), and its own lag. P is IPCA cumulated from 2004 = 1. OLS, HAC(12). | No |
| P-star | p\* = m − [a0 + a1·y + a2·i]/(1 − a3). π_t on π_{t−1}, (p − p\*)_{t−1}, Δfx_{t−1}. OLS, HAC(12). | No |
| BVAR | [IPCA m/m, ΔM2, Δcredit, ΔIBC-Br, Selic, ΔFX], p = 2, Minnesota prior λ = 0.2, δ = 0.5 on every own first lag. | **Yes**: IPCA, Selic and the IBC-Br path |
| GDP | Shared IBC-Br bridge on the BVAR activity path (satellite) | Reported, not gated |

## 3. Construction and internal logic

### 3.1 The P-star sign is inverted

In Hallman, Porter & Small (1991), P\* is the price level consistent with the
current money stock at equilibrium velocity and potential output. When P is
*below* P\*, real balances exceed desired holdings and inflation should
*rise*. The gap equation is therefore Δπ_t = α(p − p\*)_{t−1} + …, with
**α < 0**. Gerlach & Svensson (2003) write the same channel as a positive
effect of the real money gap (m − p) − (m − p)\* = p\* − p.

The code defines `price_gap = log(cpi) − (log(m2) − long_run)`, which is
p − p\*. The test `pstar_gap` requires its coefficient to be **> 0**, and the
discriminating prediction states "a positive price gap (p > p\*) predicts
higher inflation". Both are the opposite of the source theory. A negative
coefficient would have supported the monetarist mechanism. A positive one, as
currently pre-registered, is the anomaly.

The current estimates are insignificant (−0.017, t = −0.15 at 2012; +0.029,
t = 0.25 at 2019), so this test does not drive the present rejection. The
2026-11-24 status notes recorded a "negative P-star sign" as a refutation.
That result was in fact consistent with the theory.

### 3.2 It is not P-star as defined in the literature

Hallman, Porter & Small (1991) build P\* from *equilibrium* velocity V\* and
*potential* output Q\*. Here p\* is computed from *actual* activity and the
current interest rate. The resulting gap is the residual of the long-run
money-demand relation (a monetary overhang, or error-correction term), not the
P-star gap. Both are legitimate monetary indicators, but they are different
objects with different timing implications. The card should name the one it
uses.

### 3.3 Money demand is a spurious-regression risk

| Origin | a1 (income) | a2 (interest) | a3 (lag) | Long-run income elasticity | Long-run interest semi-elasticity | LB p |
|---|---:|---:|---:|---:|---:|---:|
| 2012-12 | 0.157 (t 3.2) | +0.103 (t 1.3) | 0.960 | **3.89** | **+2.54** | 0.000 |
| 2019-12 | 0.075 (t 2.6) | −0.040 (t −1.0) | 0.970 | **2.50** | **−1.32** | 0.000 |

- **Implausible magnitudes.** Theory and evidence put long-run income
  elasticities between about 0.5 (Baumol–Tobin) and 1 (quantity theory), with
  most estimates near 1 (Lucas, 1988; Ball, 2001). Values of 2.5 to 3.9 show
  that the financial-deepening trend of 2004–2014 (M2 and credit roughly
  doubling relative to GDP) is loading onto the activity trend.
- **Near-unit-root partial adjustment.** With a3 ≈ 0.97, long-run elasticities
  are a/(1 − a3), a ratio with a denominator near zero. Their sign and size are
  unstable, as the interest semi-elasticity's sign flip shows. Goodfriend
  (1985) shows that a lagged dependent variable in money-demand regressions
  often reflects measurement error and serial correlation, not slow adjustment.
- **No cointegration test.** A levels regression of I(1) series is meaningful
  only if they cointegrate (Engle & Granger, 1987; Johansen, 1991). The card
  neither tests nor assumes it. The residuals are strongly autocorrelated
  (Ljung–Box p = 0.000).
- **The Brazilian opportunity cost is mis-measured.** Most of Brazilian M2 is
  time deposits whose return is indexed to the CDI, which tracks the Selic.
  The opportunity cost of holding M2 is the spread between the Selic and M2's
  own rate, not the Selic level. A Selic-level semi-elasticity of either sign
  is therefore hard to interpret, and the `money_interest` test (coefficient
  < 0) does not test the opportunity-cost motive for this aggregate.

### 3.4 BVAR prior and data

- **One prior mean for levels and growth rates.** δ = 0.5 is applied to every
  own first lag. The usual Minnesota practice is a prior mean of 1 for
  persistent levels and 0 for growth rates (Litterman, 1986; Bańbura,
  Giannone & Reichlin, 2010). For the Selic, which is a level, δ = 0.5 shrinks
  the forecast toward the sample mean (about 11–12% for 2004–2019). This shows
  up as a Selic h=12 bias of **+1.6 pp** (benchmark `bvar`: +2.0 pp), during a
  decade when the Selic trended down.
- **No seasonality.** IPCA m/m (SGS 433) is not seasonally adjusted and a
  2-lag VAR cannot represent a 12-month seasonal cycle. `ipca_m` forecasts are
  seasonally flat. The 12-month target averages most of this out.
- The prior-variance unit fix (H5) is correct: the likelihood and the prior
  are now on the same scale.

### 3.5 The structural evidence never reaches the forecast

Neither the money-demand equation nor the P-star gap enters the BVAR.
Rejecting or accepting them cannot change a forecast, and the forecasts
cannot be credited to them. A monetarist forecasting model should include the
monetary indicator (P-star gap or overhang) in the inflation equation that
produces the forecast, for example as an exogenous regressor in the VAR or as
an error-correction term.

## 4. Academic and bibliographic accuracy

| Card claim | Assessment |
|---|---|
| Partial-adjustment money demand (m − p) = a0 + a1·y + a2·i + a3·(m − p)_{−1} | **Standard textbook form** (Goldfeld, 1973; Goldfeld & Sichel, 1990). Long-run elasticities a/(1 − a3) correctly derived. Known weaknesses are not disclosed (§3.3). |
| "P-star price gap" | **Misattributed in form and inverted in sign** (§3.1, §3.2). |
| "Positive price gap predicts higher inflation" | **Incorrect** relative to Hallman, Porter & Small (1991). |
| "Money and credit growth carry information about inflation" | A fair statement of the monetarist indicator view (Friedman & Schwartz, 1963; Nelson, 2003). Credit is closer to the **credit view** (Bernanke & Blinder, 1988) than to monetarism. Including it is reasonable but should be named. |
| Minnesota-prior BVAR | **Correctly described.** The prior means are non-standard (§3.4). |
| "No structural identification claimed" | **Accurate and appropriately modest.** |

## 5. Evidence

### 5.1 The nested test the gate does not use

Validation 2010–2019, `eval/scoreboard.csv`. The monetarist model is the
benchmark `bvar` plus ΔM2 and Δcredit:

| Target | h | `bvar` RMSE | Monetarist RMSE | Change |
|---|---:|---:|---:|---:|
| IPCA 12m | 6 | 1.500 | 1.516 | +1.1% (worse) |
| IPCA 12m | 12 | 2.218 | 2.227 | +0.4% (worse) |
| Selic | 12 | 3.378 | 3.136 | −7.2% (better) |
| GDP q/q | 1 | 1.083 | 1.069 | −1.3% |
| GDP q/q | 4 | 1.182 | 1.204 | +1.9% |

Money and credit add nothing to inflation forecasts. The one improvement is
the Selic forecast, and that is in a block the card does not attribute to
money. It may simply reflect money and credit acting as extra persistent
regressors that offset the δ = 0.5 mean reversion.

### 5.2 Gate cells

IPCA 12m h=6: Focus ratio 1.372 (DM p < 0.001). IPCA 12m h=12: Focus ratio
1.229, MZ slope −1.40 (p = 0.037). Selic h=12: Theil U 1.092. These are
`REJECTED` on forecast grounds alone.

## 6. Recommendations for a successor card

1. **Reverse the P-star sign restriction** (coefficient on p − p\* < 0), or
   state the gap as p\* − p. Define P\* with potential output and equilibrium
   velocity if the HPS concept is intended.
2. **Pre-register the nested comparison** of the monetarist BVAR against the
   identical BVAR without money, at the core horizons. That comparison *is*
   the school's claim.
3. Put the monetary indicator **inside** the forecasting equation.
4. Model money demand as a **cointegrating relation**: test first, then use a
   VECM or an ARDL bounds test. Allow for a financial-deepening trend or
   break, and measure the opportunity cost as Selic minus M2's own rate.
5. Use **standard Minnesota prior means**: 1 for the Selic, 0 for growth rates.
   Seasonally adjust IPCA or add seasonal dummies.

The repository's status notes say a v1.1 P-star revision was motivated by the
lockbox. The sign correction in recommendation 1 follows from the source
literature alone, and this review did not consult the lockbox to reach it.
That provenance does not make a lockbox score on a v1.1 card a clean test.

## References

- Ball, L. (2001). Another look at long-run money demand. *Journal of Monetary Economics*, 47(1).
- Bańbura, M., Giannone, D. & Reichlin, L. (2010). Large Bayesian vector auto regressions. *Journal of Applied Econometrics*, 25(1).
- Bernanke, B. S. & Blinder, A. S. (1988). Credit, money, and aggregate demand. *American Economic Review*, 78(2).
- Engle, R. F. & Granger, C. W. J. (1987). Co-integration and error correction: Representation, estimation, and testing. *Econometrica*, 55(2).
- Friedman, M. & Schwartz, A. J. (1963). *A Monetary History of the United States, 1867–1960*. Princeton University Press.
- Gerlach, S. & Svensson, L. E. O. (2003). Money and inflation in the euro area: A case for monetary indicators? *Journal of Monetary Economics*, 50(8).
- Goldfeld, S. M. (1973). The demand for money revisited. *Brookings Papers on Economic Activity*, 1973(3).
- Goldfeld, S. M. & Sichel, D. E. (1990). The demand for money. In *Handbook of Monetary Economics*, vol. 1.
- Goodfriend, M. (1985). Reinterpreting money demand regressions. *Carnegie-Rochester Conference Series on Public Policy*, 22.
- Hallman, J. J., Porter, R. D. & Small, D. H. (1991). Is the price level tied to the M2 monetary aggregate in the long run? *American Economic Review*, 81(4).
- Johansen, S. (1991). Estimation and hypothesis testing of cointegration vectors in Gaussian vector autoregressive models. *Econometrica*, 59(6).
- Litterman, R. B. (1986). Forecasting with Bayesian vector autoregressions: Five years of experience. *Journal of Business & Economic Statistics*, 4(1).
- Lucas, R. E. (1988). Money demand in the United States: A quantitative review. *Carnegie-Rochester Conference Series on Public Policy*, 29.
- Nelson, E. (2003). The future of monetary aggregates in monetary policy analysis. *Journal of Monetary Economics*, 50(5).
