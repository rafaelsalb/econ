# Review: Post-Keynesian SFC-lite block (`pk_sfc`, card v1.0.1)

Reviewed 2026-11-28 against `specs/pk_sfc.yaml`, `src/econ/models/pk_sfc.py`,
`phase2_common.py`, the decision `specs/pk_sfc.decision.json` (run
`b31648f785642881`), `docs/DATA.md` and `eval/scoreboard.csv`. Coefficients and
seasonal statistics come from read-only re-estimation at the 2012-12-31 and
2019-12-31 origins. No lockbox outcome was used. This review is advisory and
does not change the frozen card or its decision.

## 1. Verdict

The model has a data-definition defect serious enough that neither its
rejection reasons nor its scores say much about Post-Keynesian theory. **Every
quarterly input is not seasonally adjusted, and no equation removes the
seasonality.** Both blocking sign refutations (deflator persistence −0.61 and a
positive real-rate effect on consumption) are what quarterly seasonal
sawtooths produce. In addition, the model's **GDP forecast is non-seasonally
adjusted q/q growth, scored against the seasonally adjusted `gdp_qq` target**.

Separately from the data problem, the specification is only loosely
Post-Keynesian or stock-flow consistent:

- there are no sectoral balance sheets, no disposable income and no wealth;
- the inflation block is demand-pull rather than cost-push;
- the interest-rate channels being tested are neoclassical ones;
- the debt stock is computed but feeds back into nothing.

Its IPCA forecast is in practice a constant, because the deflator-to-IPCA
bridge has a slope of about 0 and an R² of about 0.

`REJECTED` is the right terminal state for this implementation. It should not
be read as evidence against the school.

## 2. What the model is

| Block | As implemented | Estimator |
|---|---|---|
| Data | SIDRA 1846 nominal components (not SA), SIDRA 6612 chain-linked real GDP at 1995 prices (not SA). Implicit deflator = nominal/real. Real components = nominal/deflator. | — |
| Consumption | C_t on Y_{t−1}, real rate_{t−1} = Selic/4 − π^defl, in levels | OLS, HAC(12) |
| Investment | I_t on Y_{t−1}, real rate_{t−1}, in levels | OLS, HAC(12) |
| Government | G_t on G_{t−1} | OLS, HAC(12) |
| Exports / imports | X_t on X_{t−1}, Δfx_{t−1}; M_t on Y_{t−1}, Δfx_{t−1} | OLS, HAC(12) |
| Identity | Y = C + I + G + X − M | Accounting |
| Deflator | π^defl on its lag, Δfx_{t−1}, GDP growth_{t−1} | OLS, HAC(12) |
| IPCA bridge | quarterly IPCA on π^defl; the monthly path is flat within the quarter | OLS, HAC(12) |
| Debt | d_t = d_{t−1}(1 + r_q)/(1 + g) − s/4, surplus held constant | Accounting |
| Selic | Held at its origin value (an exogenous scenario) | — |

## 3. Construction and internal logic

### 3.1 Seasonality drives the estimates

Mean quarterly values over 2007–2019 at the 2019 origin:

| Series | Q1 | Q2 | Q3 | Q4 |
|---|---:|---:|---:|---:|
| Deflator inflation, % q/q | −1.36 | 2.18 | 0.75 | **5.25** |
| Real GDP growth, % q/q (NSA) | −1.98 | 2.58 | 2.36 | −1.19 |
| Real government consumption, % q/q | **−16.3** | 6.8 | −0.7 | **15.2** |

With swings like these, an AR(1) coefficient picks up the alternation between
quarters, not the underlying persistence:

- The deflator "persistence" is **−0.62 (t = −10)** at 2012 and **−0.61
  (t = −22)** at 2019. This is the blocking `deflator_persistence` refutation,
  and it is a seasonal artefact. Seasonally adjusted GDP deflator inflation is
  positively autocorrelated in any normal sample.
- Government consumption, a near-unit-root series once adjusted, shows
  persistence of 0.09 to 0.28 with an R² of 0.01 to 0.08.
- The real rate is Selic/4 − π^defl, so it inherits the deflator's seasonal
  pattern, and consumption is seasonal in levels. The positive consumption
  real-rate coefficient (+724, t = 6.2; +655, t = 2.9) is a correlation
  between two seasonal series, not evidence about the interest-rate channel.
  The investment real-rate coefficient changes sign between origins (+373 to
  −279).

### 3.2 GDP is scored on a different definition

`gdp_g = 100·Δlog(gdp_level)` is computed from the NSA chain-linked index.
The `gdp_qq` target is the seasonally adjusted q/q rate (SIDRA 5932/6564).
Over 2012–2019 the two series correlate only 0.52, and their standard
deviations are 1.99 and 0.99. The model forecasts one variable and is scored
on another. This is a D2/D3 data-contract defect. It accounts for the h=1 bias
of −1.17 pp and the Theil U of 1.46. The apparently good h=4 score (Theil U
0.78) is probably a coincidence of h=4 landing in the same calendar quarter as
the origin, so it should not count in the model's favour.

### 3.3 The identity check is close to a tautology

The real components are each nominal component divided by the *same* GDP
deflator. So ΣC + I + G + X − M = Y holds exactly whenever the nominal
components add up to nominal GDP. The 1.3–1.4% "identity error" measures only
what is missing from the nominal sum: changes in inventories (investment here
is gross fixed capital formation) and the statistical discrepancy. The check
cannot detect a modelling error. Chain-linked volumes are also *not* additive
(Whelan, 2002). Deflating by a common deflator is the only way to obtain
additivity, but the resulting "real" components are nominal shares in
disguise.

### 3.4 The IPCA forecast is a constant

The bridge slope is −0.018 (t = −0.9, R² 0.010) at 2012 and +0.004 (t = 0.2,
R² 0.000) at 2019, and the correlation of quarterly IPCA with π^defl is 0.016.
The fitted constant is about 1.36% a quarter, so the model forecasts IPCA at
**about 5.5% a year whatever its state**. The `ipca_bridge` refutation test
passes at 2019 on a coefficient of 0.004. Two further mismatches:

- The GDP deflator *excludes* import prices, which are a direct IPCA input,
  and includes investment and export prices that the IPCA does not.
- The monthly path is flat within each quarter, so `ipca_m` has no
  within-quarter dynamics or seasonality.

### 3.5 Levels regressions

Consumption, investment and imports are regressed in levels on lagged GDP
levels, all trending. Condition numbers before the H4 fix reached about 4.5
million. The H4 scale-free measure removes the unit effect but not the
spurious-regression risk (Granger & Newbold, 1974). Residuals are
autocorrelated (Ljung–Box p = 0.000 at 2019 in every behavioural equation).

### 3.6 Stocks and flows

The government debt identity is iterated, but debt enters no behavioural
equation and is not reported. The surplus is held constant. `taxes_nominal` is
loaded and never used. No household or firm stock exists, so the "stock-flow
consistent" property does no work in the forecasts.

## 4. Academic and bibliographic accuracy

| Card claim | Assessment |
|---|---|
| "Stock-flow consistent (SFC-lite)" | **Overstated.** In SFC modelling (Godley & Lavoie, 2007; Caverzasi & Godin, 2015; Nikiforos & Zezza, 2017) the defining features are a transactions-flow matrix, sectoral balance sheets, and behaviour that depends on stocks (for example, consumption out of wealth). None of these is present. "Demand-side income-expenditure model with a debt identity" would be accurate. The card's disclaimer ("not a full transaction-flow matrix") understates the gap. |
| Consumption C = f(Y_{−1}, real rate) | **Not the SFC consumption function**, which is C = α1·YD + α2·V_{−1} (disposable income and wealth; Godley & Lavoie, 2007, ch. 3–4). Taxes are available and unused, so YD could be built. |
| Investment on income and real rate | Post-Keynesian investment functions emphasise the accelerator, capacity utilisation and profitability (Kalecki; Bhaduri & Marglin, 1990), with a weak or ambiguous interest effect. The **real-rate sign test is a neoclassical/NK channel** imposed on a PK model. |
| "A non-negative consumption response to the real rate refutes the interest-rate channel" | **Not a PK refutation.** PK authors stress the distributional and interest-income effects of policy rates (Lavoie, 2014; Hein, 2014), which can make the consumption response positive. In Brazil, much public debt pays the Selic directly, so a rentier-income channel is plausible. A positive sign is theoretically admissible in this school. |
| Markup/deflator inflation block | **Mislabelled.** PK inflation theory is cost-push and conflict-based: unit labour costs, wage bargaining, target markups, import prices (Rowthorn, 1977; Lavoie, 2014, ch. 8). The equation has lagged inflation, FX and lagged real GDP growth, which is a demand-pull Phillips term. There are no wages or unit labour costs. |
| "Exogenous Selic" | **Consistent with PK endogenous-money theory**: the central bank sets the rate and money is endogenous (Moore, 1988; Lavoie, 2014). This is the most faithful element of the card. |
| Expenditure identity and debt identity | **Correctly stated as accounting.** See §3.3 for why the identity check is weak. |

## 5. Evidence

Validation 2010–2019 (effective 2012–2019; 23 early origins fail the 20-quarter
minimum):

| Target | h | n | RMSE | Focus ratio | Theil U | MZ slope |
|---|---:|---:|---:|---:|---:|---:|
| IPCA 12m | 6 | 91 | 1.638 | 1.434 (p < 0.001) | 0.688 | 1.34 |
| IPCA 12m | 12 | 85 | 2.526 | 1.319 (p = 0.029) | 0.641 | −4.44 |
| GDP q/q | 1 | 94 | 1.627 | 1.915 (p = 0.012) | 1.460 | 0.19 |
| GDP q/q | 4 | 85 | 1.034 | 1.030 | 0.779 | 0.94 |

The constant inflation forecast (§3.4) explains the h=12 MZ slope of −4.4. The
GDP definition mismatch (§3.2) explains the h=1 failure.

## 6. Recommendations for a successor card

Fixing the data definition comes first. Theory tests on unadjusted quarterly
data are not informative.

1. **Use seasonally adjusted national accounts**: SIDRA 1621 for the SA volume
   index, or X-13 adjustment of the 1846 and 6612 series. Alternatively use
   year-over-year growth with matching targets. Forecast the SA q/q rate
   that is scored.
2. Model **real components by their own chain-linked volumes in growth
   rates**, or keep nominal accounting but in shares of GDP, which is the SFC
   convention. Add inventories so the identity closes.
3. Build **disposable income** from taxes and transfers, and a household
   wealth stock. Use the Godley–Lavoie consumption function.
4. Use a **PK inflation block**: unit labour costs or wages, import prices in
   BRL, and markup dynamics. Map to the IPCA with import prices included.
5. Test **PK-consistent predictions**: demand-led output, accelerator
   investment, and the debt path's dependence on the interest–growth
   differential. Do not use neoclassical real-rate signs.
6. Make the debt stock feed back (interest income to households) or drop it
   from the card.

## References

- Bhaduri, A. & Marglin, S. (1990). Unemployment and the real wage: The economic basis for contesting political ideologies. *Cambridge Journal of Economics*, 14(4).
- Caverzasi, E. & Godin, A. (2015). Post-Keynesian stock-flow-consistent modelling: A survey. *Cambridge Journal of Economics*, 39(1).
- Dos Santos, C. H. & Zezza, G. (2008). A simplified, 'benchmark', stock-flow consistent post-Keynesian growth model. *Metroeconomica*, 59(3).
- Godley, W. & Lavoie, M. (2007). *Monetary Economics: An Integrated Approach to Credit, Money, Income, Production and Wealth*. Palgrave Macmillan.
- Granger, C. W. J. & Newbold, P. (1974). Spurious regressions in econometrics. *Journal of Econometrics*, 2(2).
- Hein, E. (2014). *Distribution and Growth after Keynes: A Post-Keynesian Guide*. Edward Elgar.
- Lavoie, M. (2014). *Post-Keynesian Economics: New Foundations*. Edward Elgar.
- Moore, B. J. (1988). *Horizontalists and Verticalists: The Macroeconomics of Credit Money*. Cambridge University Press.
- Nikiforos, M. & Zezza, G. (2017). Stock-flow consistent macroeconomic models: A survey. *Journal of Economic Surveys*, 31(5).
- Rowthorn, R. E. (1977). Conflict, inflation and money. *Cambridge Journal of Economics*, 1(3).
- Whelan, K. (2002). A guide to U.S. chain aggregated NIPA data. *Review of Income and Wealth*, 48(2).
