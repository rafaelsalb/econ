# Review: Fiscal theory of the price level block (`fiscal_ftpl`, card v1.0.1)

Reviewed 2026-11-28 against `specs/fiscal_ftpl.yaml`,
`src/econ/models/fiscal_ftpl.py`, `phase2_common.py`, the decision
`specs/fiscal_ftpl.decision.json` (run `dbdfdeea24133136`) and
`eval/scoreboard.csv`. Coefficients come from read-only re-estimation at the
2012-12-31 and 2019-12-31 origins. No lockbox outcome was used. This review is
advisory and does not change the frozen card or its decision.

## 1. Verdict

The model is a reduced-form monthly fiscal VAR-like system with an accounting
debt identity. That is a reasonable forecasting tool, and the card says so.
The sign-restriction tests that are meant to test the fiscal theory of the
price level (FTPL), however, do not identify it:

- **The "non-Ricardian" test is the Bohn (1998) regression.** The FTPL
  literature has shown that this regression cannot distinguish Ricardian from
  non-Ricardian regimes (Cochrane, 1998, 2001, 2023).
- **"Debt raises inflation" is not an FTPL prediction.** In the FTPL,
  inflation responds to news about the present value of future surpluses,
  not to the debt level. Inflation also mechanically lowers the debt/GDP
  ratio, which biases the regression toward the observed negative sign.
- **The FTPL regime condition is never checked.** The FTPL requires *passive*
  monetary policy alongside active fiscal policy (Leeper, 1991). The model's
  own policy rule implies an *active* long-run inflation response.

The verdict is mechanically correct, mostly on forecast grounds: this is the
worst-ranked school (mean rank 8.33), with Focus ratios of 1.54 and 1.46. But
the blocking D7 test ("debt lowers inflation") does not refute the FTPL. There
is also a units error in the activity equation (§3.3).

The 1.0.1 sign correction (C1) and the monthly compounding of the debt
identity (C2) are correct and well documented.

## 2. What the model is

| Equation | As implemented | Estimator |
|---|---|---|
| Fiscal reaction | s_t (12m primary surplus, % GDP, = −SGS 5793) on debt_{t−1}, ΔIBC_{t−1}, Selic_{t−1} | OLS, HAC(12) |
| Inflation | IPCA m/m on its lag, s_{t−1}, debt_{t−1}, Δfx_{t−1}, ΔIBC_{t−1} | OLS, HAC(12) |
| Activity | ΔIBC on its lag and "real rate" = Selic_{t−1} − IPCA m/m_{t−1} | OLS, HAC(12) |
| Policy rule | Selic on its lag, IPCA m/m_{t−1}, ΔIBC_{t−1}, debt_{t−1} | OLS, HAC(12) |
| Debt identity | d_t = d_{t−1}(1 + r)/(1 + g) − s_t/12, r the monthly compounded Selic | Accounting |
| GDP | Shared IBC-Br bridge (satellite) | — |

The five equations are iterated jointly for 15 months. Debt feeds back into
the surplus, inflation and policy equations.

## 3. Construction and internal logic

### 3.1 The fiscal reaction test does not identify the regime

The test `ftpl_non_ricardian` requires a1 < 0 and calls a positive a1
"Ricardian". This is Bohn's (1998) sustainability regression. In the FTPL the
government valuation equation, B_{t−1}/P_t = E_t Σ β^j s_{t+j}, holds in
*every* equilibrium. High debt therefore predicts high future surpluses
whether surpluses adjust to debt (Ricardian) or the price level adjusts to
surpluses (non-Ricardian). Cochrane (1998; 2001; 2023, ch. 'observational
equivalence') and Canzoneri, Cumby & Diba (2001) discuss why a reaction
coefficient cannot label the regime. A positive a1 is consistent with the
FTPL, so the card's refutation condition 1 does not follow from the theory.

The regression also has strong statistical biases in this setting:

- s_t is a **12-month rolling sum**, so it is extremely persistent
  (Ljung–Box p = 0.000).
- debt_{t−1} is the accumulation of past deficits, so a persistent deficit
  episode produces a negative s–debt correlation by accounting alone. Brazil
  2014–2016, when the primary balance moved from surplus to deficit and debt
  rose by about 20 pp of GDP, dominates the sample. The estimate goes from
  −0.07 (t = −1.7) at 2012 to −0.22 (t = −7.9) at 2019 as that episode enters.
- Bohn's specification controls for temporary spending and the cycle (Barro,
  1979, tax smoothing). Here the cycle proxy is noisy monthly IBC-Br growth.

### 3.2 The debt-inflation test is not an FTPL implication and is biased

The blocking test `ftpl_debt_inflation` requires debt_{t−1} to raise
inflation. The FTPL makes no such reduced-form prediction. Inflation moves
when *news* lowers the expected present value of surpluses or raises real
discount rates. Large debt backed by credible surpluses is not inflationary.

The Brazilian fiscal-dominance channel described by Blanchard (2005) works
through the risk premium and the exchange rate: higher debt and higher Selic
raise default risk, the real depreciates, and inflation rises. The card
includes neither a risk premium (such as EMBI+) nor an endogenous exchange
rate (Δfx is a random walk in forecasts). That channel cannot be tested here.

The regression is also biased toward a negative sign. Inflation raises nominal
GDP and lowers debt/GDP, and inflation is persistent, so high past inflation
goes with low debt_{t−1} and high π_t. The estimate is −0.0067 (t = −1.1) at
2012 and −0.0106 (t = −3.5) at 2019. With debt near 75% of GDP, this term
contributes about −0.8 pp a month, offset by a constant of 0.88. When debt
rose about 24 pp over 2014–2019, the equation's implied inflation level fell
by about 0.25 pp a month, around 3 pp a year. This instability in the level
term is a direct source of forecast error.

### 3.3 The activity equation's "real rate" mixes units

`real_rate = selic_target_1 − ipca_m_1` subtracts a **monthly** inflation rate
(around 0.5% m/m) from an **annual** policy rate (around 10% a year). The
variable is almost entirely the nominal Selic: inflation enters with 1/12 of
its proper weight. This is a dimensional defect (D2) the critics did not flag.
The real rate should be the Selic minus annualised inflation (12 × π_m or the
12-month rate) or minus the Focus 12-month expectation. The same expression is
used in `simulate`. The PK-SFC model, by contrast, puts both terms on a
quarterly basis.

### 3.4 Policy rule and the Leeper regime

| Origin | ρ | Response to π m/m | Long-run response, per pp of annualised inflation |
|---|---:|---:|---:|
| 2012-12 | 0.990 | 0.341 | 0.341 / 0.010 / 12 ≈ **2.8** |
| 2019-12 | 0.978 | 0.388 | 0.388 / 0.022 / 12 ≈ **1.5** |

Both estimates are above 1, which is *active* monetary policy in Leeper's
(1991) sense. With active monetary policy, a determinate equilibrium needs
*passive* fiscal policy: the Ricardian, monetary-dominance case. The model's
own estimates therefore place Brazil 2007–2019 outside the FTPL regime. The
card does not record or test this, although it is the most direct
regime-level evidence the system produces. The debt term in the rule is
insignificant at both origins (t = 0.16 and −1.54).

### 3.5 Debt identity

The C2 correction (monthly compounded rate) is right. Remaining
approximations:

- The gross debt (DBGG) does not pay the Selic. Its implicit rate differs
  because of fixed-rate, inflation-linked and FX-linked bonds and repos.
- Brazil has been a net external creditor since about 2007 through FX
  reserves. Depreciation lowers *net* debt and barely affects gross debt. A
  fiscal-credibility channel through the exchange rate depends on the net
  position, and the card uses gross debt.
- The s/12 spreading of a 12-month flow is disclosed.

### 3.6 Seasonality

IPCA m/m is not seasonally adjusted and has no seasonal terms. As in the
other monthly models, this inflates residual variance. It matters less for the
12-month target.

## 4. Academic and bibliographic accuracy

| Card claim | Assessment |
|---|---|
| "A non-positive a1 is the FTPL non-Ricardian regime; a positive a1 is Ricardian" | **Incorrect** as a statement of the theory. This is the observational-equivalence problem (§3.1). |
| "A positive fiscal reaction … refutes the FTPL non-Ricardian mechanism" | **Not a valid refutation** (Cochrane, 1998, 2001). |
| "A non-positive debt coefficient in the inflation equation refutes the fiscal-inflation channel" | **Not an FTPL implication**, and the regression is biased by the debt/GDP denominator (§3.2). |
| "A fiscal tightening lowers inflation" | **Consistent with the FTPL** if the tightening is a credible rise in the present value of surpluses. A lagged 12-month surplus is a crude proxy for news. |
| "The policy rule responds to debt" | A reasonable fiscal-dominance hypothesis (Blanchard, 2005; Favero & Giavazzi, 2004), but the regime test should be the Leeper condition (§3.4). |
| "Debt path moves … the exchange rate" | **Not testable here.** FX is exogenous. |
| "Reduced-form fiscal block, not a structural FTPL DSGE" | **Accurate and appropriately modest.** The refutation tests claim more than a reduced form can deliver. |

The card's Brazilian framing is well chosen. Brazil is a standard FTPL case
study: Loyo (1999) on the 1980s hyperinflation as fiscalist; Blanchard (2005)
and Favero & Giavazzi (2004) on 2002–2003; Tanner & Ramos (2003) on
monetary-versus-fiscal dominance in 1991–2000. None of these is cited in the
card, and the specification does not follow their identification strategies.

## 5. Evidence

Validation 2010–2019:

| Target | h | RMSE | Focus ratio | Theil U | MZ slope |
|---|---:|---:|---:|---:|---:|
| IPCA 12m | 6 | 1.705 | 1.543 (p < 0.001) | 0.714 | 0.68 |
| IPCA 12m | 12 | 2.651 | 1.462 | 0.681 | −0.09 |
| Selic | 12 | 3.472 | 1.718 (p = 0.003) | 1.210 | 0.37 |
| GDP q/q | 1 | 1.286 | 1.515 | 1.143 | 0.40 |

The model is worse than the AR and BVAR benchmarks on every gated cell. The
debt-level drift in §3.2 and the nominal-rate "real rate" in §3.3 are
plausible contributors.

## 6. Recommendations for a successor card

1. **Drop the Bohn-sign refutation** or reframe it as a sustainability test,
   not a regime test. Test the FTPL regime through the **Leeper joint
   condition**: the long-run monetary response (< 1 for passive) together
   with the fiscal response.
2. Replace "debt raises inflation" with a test of the **valuation equation**.
   Decompose inflation surprises into surplus news and discount-rate news, as
   Cochrane (2023) does with a VAR, or test the Blanchard channel explicitly
   with a risk premium (EMBI+ or CDS) and an endogenous exchange rate.
3. **Fix the real-rate units**: Selic minus annualised or expected inflation.
4. Use **net debt** (SGS 4513, already in the catalog) next to gross debt, and
   an implicit interest rate in the identity.
5. Express debt and surplus regressors **in changes or deviations**, or include
   a lagged surplus, so that accounting persistence does not produce the
   coefficients.

## References

- Barro, R. J. (1979). On the determination of the public debt. *Journal of Political Economy*, 87(5).
- Blanchard, O. (2005). Fiscal dominance and inflation targeting: Lessons from Brazil. In Giavazzi, F., Goldfajn, I. & Herrera, S. (eds.), *Inflation Targeting, Debt, and the Brazilian Experience, 1999 to 2003*. MIT Press. (NBER Working Paper 10389, 2004.)
- Bohn, H. (1998). The behavior of U.S. public debt and deficits. *Quarterly Journal of Economics*, 113(3).
- Canzoneri, M. B., Cumby, R. E. & Diba, B. T. (2001). Is the price level determined by the needs of fiscal solvency? *American Economic Review*, 91(5).
- Cochrane, J. H. (1998). A frictionless view of U.S. inflation. *NBER Macroeconomics Annual*, 13.
- Cochrane, J. H. (2001). Long-term debt and optimal policy in the fiscal theory of the price level. *Econometrica*, 69(1).
- Cochrane, J. H. (2023). *The Fiscal Theory of the Price Level*. Princeton University Press.
- Favero, C. A. & Giavazzi, F. (2004). Inflation targeting and debt: Lessons from Brazil. NBER Working Paper 10390.
- Leeper, E. M. (1991). Equilibria under 'active' and 'passive' monetary and fiscal policies. *Journal of Monetary Economics*, 27(1).
- Loyo, E. (1999). Tight money paradox on the loose: A fiscalist hyperinflation. Mimeo, Harvard University.
- Sims, C. A. (1994). A simple model for study of the determination of the price level and the interaction of monetary and fiscal policy. *Economic Theory*, 4(3).
- Tanner, E. & Ramos, A. M. (2003). Fiscal sustainability and monetary versus fiscal dominance: Evidence from Brazil, 1991–2000. *Applied Economics*, 35(7).
- Woodford, M. (1995). Price-level determinacy without control of a monetary aggregate. *Carnegie-Rochester Conference Series on Public Policy*, 43.
