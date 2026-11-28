# Review: New Keynesian QPM (`new_keynesian`, card v1.0.1)

Reviewed 2026-11-28 against `specs/new_keynesian.yaml`,
`src/econ/models/new_keynesian.py`, `bridge.py`, `common.py`, the decision
`specs/new_keynesian.decision.json` (run `7fe5d2e5fe50c443`) and
`eval/scoreboard.csv`. Coefficients quoted below come from read-only
re-estimation at the 2012-12-31 and 2019-12-31 origins (`estimate(panel)`, no
registry writes). No lockbox outcome was used. This review is an advisory
document. It does not change the frozen card or its decision.

## 1. Verdict

The model is a recognisable, honestly labelled small quarterly projection
model (QPM) of the Berg–Karam–Laxton type, adapted to monthly data. Its
forecasting performance comes almost entirely from the Focus 12-month anchor:
its 12-month IPCA forecasts correlate 0.97 (h=6) and 0.90 (h=12) with the Focus
benchmark. The structural blocks contribute little, and some contradict each
other. The `REJECTED` verdict is sound. Three of the reasons for it are partly
artefacts of construction, not clean refutations of New Keynesian theory:

- headline (not seasonally adjusted) IPCA is used without seasonal terms;
- headline inflation includes administered prices;
- the single-lag FX term competes with an expectations term that already
  absorbs exchange-rate news.

The card describes the theory accurately in most places. It overstates it in
three: the "hybrid NKPC" label, the "Taylor principle" prediction (which the
gate never tests), and the "calibrated r\*" (the IS curve does not actually
use it).

## 2. What the model is

| Block | As implemented | Estimator |
|---|---|---|
| Output gap | 100 × HP cycle of log IBC-Br (SA, SGS 24364), λ = 129 600. Re-filtered at each origin. The ragged edge to M−1 is filled with an AR nowcast. | Filter |
| IS | gap_t on gap_{t−1}, gap_{t−2}, (r_{t−1} − 4.0), where r = Selic − Focus 12m | OLS, HAC(12) |
| NKPC | (π_t − π^e_t) on (π_{t−1} − π^e_t), (π_{t−2} − π^e_t), gap_{t−1}, Δfx_{t−1}. The weight on π^e is 1 − b1 − b2 by construction. | OLS, HAC(12) |
| Taylor rule | (i − π\* − 4) on its own lag, (π12_{t−1} − π\*), gap_{t−1}, with no constant | OLS, HAC(12) |
| GDP | IBC-Br bridge shared with the `ibc_bridge` benchmark (satellite, excluded from the gate) | OLS |

Forecasts iterate the three blocks jointly. Focus is held at its origin value,
Δfx = 0 after the first month, and the COVID dummy is used only for origins
inside the COVID window.

The card and the code agree. Before 2026-11-28 there were sample-start and
COVID-dummy mismatches; `external_review.md` documented them and the card
changelog records the fix.

## 3. Construction and internal logic

### 3.1 The real-rate parameter r\* is not used in the IS curve

The IS curve has a free constant, so a0 + a3·(r − 4.0) is the same regression
as a0' + a3·r. The calibrated r\* = 4.0 only re-labels the intercept. The
neutral real rate the data actually imply is r̂\* = 4.0 − a0/a3:

| Origin | a0 | a3 (t) | Implied neutral real rate |
|---|---:|---:|---:|
| 2012-12 | 0.082 | −0.024 (−2.20) | **7.4%** |
| 2019-12 | 0.125 | −0.049 (−3.09) | **6.6%** |

The Taylor rule, which has no constant, does impose 4.0%. The two blocks
therefore disagree about the neutral rate by 2.5 to 3.5 percentage points.
Read through the IS curve, the policy rule treats a real rate of 4% as neutral
while the demand block treats it as clearly expansionary. A single
model-consistent r\* should appear in both blocks. Either impose it in both
(drop the IS constant) or estimate it jointly.

### 3.2 The imposed neutral nominal rate is 8.5%, not 8.0%

The CMN target was 4.5% from 2005 to 2018 and 4.25% in 2019
(`data/reference/inflation_targets.csv`). Over most of the validation window
the rule therefore pulls the Selic toward 4.5 + 4.0 = **8.5%**. The 8.0% in
`docs/METHOD.md` (Limitations) holds only from 2020. This pull shows up in the
forecasts. At the 2018-01 origin the h=12 Selic forecast is 8.73% against an
anchor of 7.00% (the realised rate in January 2019 was 6.50%). Selic h=12
loses to Focus with ratio 1.317 (DM p = 0.013).

### 3.3 Seasonality is ignored

`ipca_m` is SGS 433, which is not seasonally adjusted. Its 2005–2019 mean ranges
from 0.65% in January to 0.22% in August. The NKPC has neither seasonal dummies
nor seasonally adjusted inflation. Its residuals carry the seasonal pattern
(mean residual by calendar month at the 2019 origin: Jan +0.15, Jun −0.14,
Aug −0.14), and the Ljung–Box p-value is 0.007. The seasonal noise inflates
the residual variance and lowers the precision of every NKPC coefficient,
including the gap coefficient whose insignificance is a blocking refutation.
Compounding to a 12-month rate averages out most of the seasonal error, so the
core target suffers less than `ipca_m`. Even so, the refutation test is run on
a misspecified equation.

### 3.4 Headline inflation includes administered prices

About a quarter of the IPCA basket is administered prices (fuel, electricity,
public transport, health plans). Their dynamics follow regulation and
contracts, not the output gap. The BCB's own small aggregate model estimates
the Phillips curve on market ("free") prices and treats administered prices
separately. The 2015 administered-price realignment, inside the validation
sample, is a large shock the gap cannot explain. Pooling the two groups biases
the gap coefficient toward zero. A test of the NK transmission channel belongs
on free-price inflation.

### 3.5 The FX pass-through test competes with Focus

Δfx_{t−1} enters with one lag only, while the NKPC also contains the Focus
12-month median. Survey expectations respond to depreciation within weeks. The
expectations term therefore absorbs part of the pass-through, and the
remaining one-lag coefficient is close to zero (−0.0052 at 2012, −0.0006 at
2019, t = −0.14). Brazilian evidence finds positive pass-through to the IPCA,
spread over several months and dependent on the state of the economy (Correa
& Minella, 2010). The sign test is a fair test of *this equation*. It is a
weak test of the external channel.

### 3.6 Taylor rule

The smoothing coefficient is ρ ≈ 0.95–0.96. The long-run inflation response
g1/(1 − ρ) is **0.52** at the 2012 origin (g1 has t = 0.69, so the Taylor
principle is violated) and **1.92** at 2019. The card's discriminating
prediction says the rule satisfies the Taylor principle, but no refutation
test checks the long-run coefficient. The test that does run (g1 > 0) is much
weaker. The literature standard for Brazil is a rule that responds to the
deviation of *expected* inflation from target (Minella et al., 2003). That is
rung R3. Because the ladder stops at the first structural refutation, the
literature-standard rule was never evaluated.

### 3.7 Output gap

λ = 129 600 is the correct monthly equivalent of the quarterly 1600 (Ravn &
Uhlig, 2002). The card correctly says the filter is two-sided within the
estimation sample, which makes the endpoint estimate the least reliable point
(Orphanides & van Norden, 2002; Hamilton, 2018). The IBC-Br nowcast for M−1
adds a second endpoint error. The IS curve's high R² is largely mechanical:
the dependent variable is a smoothed cycle regressed on its own lags.

### 3.8 Gate semantics

The refutation condition reads "a negative *or* statistically insignificant
gap coefficient". The machine test is `abs_ge 1.65` on the t-statistic, so a
significantly *negative* coefficient would pass. The current estimates are
positive, so the verdict is unaffected, but the test does not encode the
condition as written. A sign test (`coef > 0`) should be added next to the
significance test.

## 4. Academic and bibliographic accuracy

| Card claim | Assessment |
|---|---|
| "Semi-structural New Keynesian QPM" | **Accurate.** It matches the QPM tradition (Berg, Karam & Laxton, 2006) and the BCB's small aggregate model in spirit. The card correctly says it is not a DSGE. |
| "Hybrid NK Phillips curve" | **Partly accurate.** The hybrid NKPC (Galí & Gertler, 1999) has one-period-ahead rational expectations and a marginal-cost driving variable. Here it is the 12-month survey median, held fixed, with an output gap. This is closer to the "expectations-augmented Phillips curve with survey data" (Coibion, Gorodnichenko & Kamdar, 2018). The card discloses the horizon mismatch. "Survey-anchored Phillips curve" would be the more accurate label. |
| "Long-run neutrality imposed (b1 + b2 + b3 = 1)" | **Accurate**, with a caveat: the free constant c = 0.02 per month moves the steady state about 0.4 pp a year above Focus. |
| "IS curve driven by the ex-ante real Selic" | **Accurate as a backward-looking IS.** It omits the external demand, real exchange rate and fiscal impulse terms present in the BCB and IMF QPMs. The card does not claim they are there. |
| "r\* = 4.0 calibrated" | **Inaccurate in effect** (§3.1). It binds only in the Taylor rule. |
| "Taylor rule with imposed neutral real rate"; "Taylor principle" prediction | **Rule correctly described** (partial adjustment as in Clarida, Galí & Gertler, 2000). **The prediction is not tested** (§3.6). |
| HP λ = 129 600 | **Correct** (Ravn & Uhlig, 2002). |
| Refutation by an insignificant gap coefficient | **Defensible but harsh.** The NKPC slope is notoriously weakly identified even with good data (Mavroeidis, Plagborg-Møller & Stock, 2014). A flat estimated curve is common in inflation-targeting samples and does not by itself refute NK theory. The card chose this falsification standard before estimation, and holding to it is legitimate. |

## 5. Evidence

Validation 2010–2019 (purged), from `eval/scoreboard.csv`:

| Target | h | RMSE | Focus RMSE | Focus ratio | Theil U | MZ slope |
|---|---:|---:|---:|---:|---:|---:|
| IPCA 12m | 6 | 1.230 | 1.105 | 1.113 | 0.515 | 1.02 |
| IPCA 12m | 12 | 1.798 | 1.813 | 0.992 | 0.462 | 1.35 |
| Selic | 12 | 2.661 | 2.021 | 1.317 | 0.927 | 0.78 |

The NK model has the best h=12 point estimate of any non-Focus model, but it
is a near-copy of Focus (correlation 0.90, mean absolute difference 0.65 pp).
Transmission is economically negligible: a 1 pp gap moves monthly inflation by
0.007 pp, about 0.09 pp a year.

## 6. Recommendations for a successor card (v1.1)

These are proposals for a newly pre-registered card, not edits to v1.0.1.

1. Estimate the Phillips curve on **seasonally adjusted free-price inflation**,
   or add monthly seasonal dummies, and model administered prices as an
   exogenous block.
2. Use **one r\***, imposed in both the IS curve and the Taylor rule or
   estimated jointly, with a time-varying option (Laubach & Williams, 2003).
3. Make the forward-looking (R3-type) Taylor rule the baseline, and add an
   explicit test that **g1/(1 − ρ) > 1**.
4. Use a distributed-lag or cumulative FX term and test the *sum* of
   pass-through coefficients.
5. Use a **one-sided gap**: a recursive HP using only data through each date,
   a Hamilton (2018) regression filter, or a Kalman-filtered unobserved-
   components model.
6. Give the gap test a sign condition as well as the significance threshold.

The value-added test against Focus remains very hard to pass. Survey forecasts
are known to beat model-based inflation forecasts (Ang, Bekaert & Wei, 2007;
Faust & Wright, 2013), so the conditional, structural use of the model may be a
more realistic goal than beating Focus on point accuracy.

## References

- Ang, A., Bekaert, G. & Wei, M. (2007). Do macro variables, asset markets, or surveys forecast inflation better? *Journal of Monetary Economics*, 54(4).
- Berg, A., Karam, P. & Laxton, D. (2006). A practical model-based approach to monetary policy analysis: Overview. IMF Working Paper 06/80.
- Clarida, R., Galí, J. & Gertler, M. (2000). Monetary policy rules and macroeconomic stability: Evidence and some theory. *Quarterly Journal of Economics*, 115(1).
- Coibion, O., Gorodnichenko, Y. & Kamdar, R. (2018). The formation of expectations, inflation, and the Phillips curve. *Journal of Economic Literature*, 56(4).
- Correa, A. S. & Minella, A. (2010). Nonlinear mechanisms of the exchange rate pass-through: A Phillips curve model with threshold for Brazil. *Revista Brasileira de Economia*, 64(3).
- Faust, J. & Wright, J. H. (2013). Forecasting inflation. *Handbook of Economic Forecasting*, vol. 2A.
- Galí, J. & Gertler, M. (1999). Inflation dynamics: A structural econometric analysis. *Journal of Monetary Economics*, 44(2).
- Hamilton, J. D. (2018). Why you should never use the Hodrick-Prescott filter. *Review of Economics and Statistics*, 100(5).
- Laubach, T. & Williams, J. C. (2003). Measuring the natural rate of interest. *Review of Economics and Statistics*, 85(4).
- Mavroeidis, S., Plagborg-Møller, M. & Stock, J. H. (2014). Empirical evidence on inflation expectations in the New Keynesian Phillips curve. *Journal of Economic Literature*, 52(1).
- Minella, A., de Freitas, P. S., Goldfajn, I. & Muinhos, M. K. (2003). Inflation targeting in Brazil: Constructing credibility under exchange rate volatility. *Journal of International Money and Finance*, 22(7).
- Orphanides, A. & van Norden, S. (2002). The unreliability of output-gap estimates in real time. *Review of Economics and Statistics*, 84(4).
- Ravn, M. O. & Uhlig, H. (2002). On adjusting the Hodrick-Prescott filter for the frequency of observations. *Review of Economics and Statistics*, 84(2).
- Taylor, J. B. (1993). Discretion versus policy rules in practice. *Carnegie-Rochester Conference Series on Public Policy*, 39.
