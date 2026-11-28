# Improvement plans: read this first

Written 2026-11-28 as a follow-up to the reviews in [REVIEWS.md](REVIEWS.md).
This page explains, without assuming economics training, how the models are
judged and why they failed. It then lists the **architectural changes shared by
all models**. Each model has its own plan:

| Model | Plan | Effort | Main fix |
|---|---|---|---|
| New Keynesian | [new_keynesian.plan.md](new_keynesian.plan.md) | Medium | Clean inflation data; one consistent neutral rate; a forward-looking policy rule; a gap estimated without peeking at future data |
| Monetarist | [monetarist.plan.md](monetarist.plan.md) | Medium | Correct the P-star sign; put money *into* the forecasting equation; test whether money helps |
| Fiscal/FTPL | [fiscal_ftpl.plan.md](fiscal_ftpl.plan.md) | Large | Replace sign tests that cannot identify the theory with ones that can; fix the units error |
| PK-SFC | [pk_sfc.plan.md](pk_sfc.plan.md) | Large | Seasonally adjusted data first; then a model that is actually stock-flow consistent |

None of these plans edits a frozen card. In this repository a model change is
a **new pre-registered card version** (for example `new_keynesian` v1.1 or
v2.0) that then goes through the critic loop (`AGENTS.md`, "Scientific
invariants"). The plans below are the raw material for those cards.

## Status (applied 2026-11-28, in the suggested order)

| Step | Item | State | Where |
|---|---|---|---|
| 1 | A1 seasonal layer | Done: dummies, centred contrasts, STL at each origin, reseasonalising, F-test | `src/econ/models/transforms.py` |
| 1 | A2 unit-safe rates | Done: compounding conversions, `real_rate` refuses mixed units | `src/econ/models/units.py` |
| 1 | A10 catalog | Done: 17 series in one ingest that kept every existing row; EMBI+ (licence), capacity utilisation (unverifiable code), PNAD wages and CDB rates not added | `catalog.yaml`, `docs/DATA.md` |
| 2 | A3 theory-derived tests | Done: sum, ratio, product, between, Wald operators; `source` required | `src/econ/critics.py` |
| 2 | A4 nested comparison | Done: Clark-West against each card's restricted model, blocking | `src/econ/evaluate.py`, `src/econ/backtest.py` |
| 2 | A5 value added relative to Focus | Done: HLN encompassing plus real-time combination | `docs/PREREGISTRATION.md` |
| 3 | Phase 0 + 1, all four schools | Done: cards v1.1.0 frozen and run through the ladder loop; all fail (one UNESTIMABLE) | `specs/*.yaml`, `specs/*.decision.json`, `docs/STATUS.md` |
| 4 | A7 forward ledger | Built and tested; **first filing due 2026-11-30**, needs a monthly scheduled run | `src/econ/forward.py` |
| 5 | A6 density forecasts | Done (error-based quantiles, CRPS, log score, coverage, PIT) | `src/econ/density.py`, `eval/density_scoreboard.csv` |
| 5 | A8 scenarios | Done: imposed Selic paths, policy responses, 2015-16 conditional scores | `src/econ/scenario.py`, `eval/scenario_scores.csv` |
| 5 | A9 state-space toolkit | Done: local level and local linear trend, one-sided | `src/econ/models/statespace.py` |
| 5 | NK Phase 2 (2.1-2.5) | Done: `new_keynesian_ss` 2.0.0, joint ML state-space QPM; time-varying r* (R3); densities; scenarios | `specs/new_keynesian_ss.yaml` |
| 5 | Monetarist Phase 2 | Done: `monetarist_hbvar` 2.0.0 (data-chosen tightness, sum-of-coefficients prior, posterior-draw densities in the registry) and `monetarist_divisia` 2.0.0 (Törnqvist Divisia M2 from M1, savings and private securities with their own rates) | `specs/monetarist_hbvar.yaml`, `specs/monetarist_divisia.yaml` |
| 5 | FTPL Phase 3 (regime switching) | Done: two-regime Markov switching for the policy and fiscal rules | `src/econ/fiscal_analysis.py`, `eval/phase2_analyses.json` |
| 5 | FTPL Phase 2 (valuation decomposition) | Done with **book-value** returns (implicit rate) in place of market returns, which this repository cannot build; the identity gap is reported | `src/econ/fiscal_analysis.py` |
| 5 | PK Phase 2 (sectoral financial balances) | Done: Godley's three balances (government, rest of the world, private by identity) with the pre-registered growth test, and the household/firm split for 2004-2009, the years IBGE publishes household capital formation (table 1196); descriptive only | `src/econ/sectoral.py` |

## 1. How a forecasting model is judged here (plain language)

- **The task.** On the last weekday of every month from 2010 to 2019 (an
  *origin*), each model sees only the data that had been published by that
  day. It forecasts inflation, GDP growth and the policy interest rate
  (Selic) for the coming months (the *horizons*). Those forecasts are later
  compared with what actually happened.
- **The score.** The main score is the typical size of the forecast error
  (*RMSE*: root mean squared error, where smaller is better).
- **The opponents.**
  - *Benchmarks* are deliberately simple methods, such as "tomorrow equals
    today" (random walk) or a plain statistical model.
  - *Focus* is the Central Bank of Brazil's weekly survey of about a hundred
    professional forecasters. It is the hard opponent. Surveys of
    professionals are known to beat most models at forecasting inflation (Ang,
    Bekaert & Wei, 2007; Faust & Wright, 2013).
- **The theory test.** Each school of economics makes claims, such as
  "higher interest rates reduce demand". Before seeing any results, each card
  writes these down as checks on the estimated numbers: their sign, and
  whether they are distinguishable from zero. This is **pre-registration**.
  It stops anyone moving the goalposts after seeing the data (Nosek et al.,
  2018).
- **The lockbox.** The 2020–2026 data were kept sealed as a final exam. They
  were opened once, on 2026-11-24, so they can never again be a fresh test
  (§2, A7).

**Why all four models failed**, in one sentence each:

- **New Keynesian:** it was mostly copying the Focus survey.
- **Monetarist:** money data added nothing.
- **FTPL:** its theory tests could not tell the theory apart from its rival.
- **PK-SFC:** its data still contained calendar effects, so its tests measured
  the seasons instead of the economy.

## 2. Architectural changes shared by all models

They are listed in the order I would do them. Items marked **(protected)**
touch files listed in `config/dev_policy.yaml` and are risk 3. Under the
current experiment those can auto-merge, so they deserve a human read
before merging.

### A1. A shared seasonal-adjustment and transformation layer

**Problem.** Monthly IPCA inflation and quarterly national accounts are used
raw. Brazilian inflation is about 0.65% in a typical January and 0.22% in a
typical August for calendar reasons (school fees, food harvests). Models with
no seasonal terms confuse these calendar effects with economics. This is the
largest single defect across the models.

**Proposal.** Add a module, for example `src/econ/models/transforms.py`, that
every model uses for derived series:

- `seasonal_dummies(index)`: monthly or quarterly indicator columns to add to
  regressions. This is the simplest option and is fully real-time.
- `sa(series, method="stl")`: seasonal adjustment *re-estimated at each
  origin* on data up to the origin only, using STL (Cleveland et al., 1990,
  already in statsmodels). Official agencies use X-13ARIMA-SEATS (Findley et
  al., 1998), which needs an external binary and a dependency sign-off.
- Fetch officially adjusted series where they exist, for example IBGE table
  1621 for seasonally adjusted quarterly GDP volumes. Officially adjusted
  history is revised with hindsight. That look-ahead must be listed as a
  limitation, in the same way the pseudo-vintages already are.

**Rule for cards.** Every card must say, for every series, whether it is
adjusted and how. A forecast must be produced in the **same definition as the
target it is scored against** (the PK-SFC broke this rule).

### A2. Unit-safe interest and inflation rates

**Problem.** The FTPL activity equation subtracts a monthly inflation rate
from an annual interest rate. Nothing in the code prevents this mistake.

**Proposal.** A small set of helpers, `annualise(monthly)`, `to_monthly(annual)`
and `real_rate(nominal_annual, inflation_annual)`, with compounding done
correctly, plus a naming convention: `_ann` for % per year, `_m` for % per
month, `_q` for % per quarter. A unit test for each model then asserts that
every "real rate" column is built from same-unit inputs.

### A3. Refutation tests derived from theory, with joint and sum tests

**Problem.** Several tests check things the theory does not predict (§3 of
each review), and every test looks at one coefficient at a time.

**Proposal** (**protected**: `src/econ/critics.py`, `loop.py`). Extend the
`refutation_tests` schema with:

- `op: sum_gt`: the sum of a group of coefficients is positive. Example: total
  exchange-rate pass-through over six months.
- `op: ratio_gt`: for example, the long-run policy response
  g1 / (1 − ρ) > 1 (the Taylor principle).
- `op: wald_p_lt`: a joint significance test on a group of coefficients.
- A required `source:` field on each test, citing the paper that implies it.

This makes "does this test follow from the theory?" checkable at review time.

### A4. A nested comparison for every school

**Problem.** A school claims that some variables (money, debt, the output gap)
improve forecasts. The fair test is the *same* model with and without those
variables. The Monetarist model happens to be the benchmark BVAR plus two
variables, but no gate uses that comparison.

**Proposal** (**protected**: `evaluate.py`, `loop.py`). Each card names a
`restricted_model`: the same machinery without the school's variables. The
evaluator then reports the RMSE ratio and the **Clark–West test** (Clark &
West, 2007). That test is designed for nested models, where the standard
Diebold–Mariano test is biased against the larger model. "The school's
variables add information" then has a direct, correct test.

### A5. Measure value added relative to Focus, not only against it

**Problem.** Beating Focus head-to-head on average error is extremely hard,
and it is not the only way a model can be useful.

**Proposal.** Add two scores:

- **Forecast encompassing** (Harvey, Leybourne & Newbold, 1998): does adding
  the model's forecast to Focus's, with an estimated weight, reduce error? If
  so, the model knows something the survey does not, even if it loses
  head-to-head.
- **Combination** (Bates & Granger, 1969; Timmermann, 2006): the error of a
  real-time weighted average of Focus and the model. The ensemble code already
  does this for model pools. It should report "Focus + school X" pairs.

A school could then pass on value added without beating Focus outright. The
gate change itself must be pre-registered before any model is re-run.

### A6. Density forecasts

The registry already reserves columns `q05`…`q95`, which are currently empty.
Central banks publish fan charts (ranges), not single numbers. Add:

- quantiles from residual bootstraps, or from Bayesian posterior draws for the
  BVARs;
- scoring by **CRPS** and the **log score** (Gneiting & Raftery, 2007), plus
  PIT calibration checks (Diebold, Gunther & Tay, 1998).

A model that is no more accurate than Focus on average can still have
better-calibrated uncertainty, and that is genuinely useful.

### A7. A new, honest out-of-sample test

**Problem.** The lockbox has been read, so any v1.1 idea may have been
influenced by it (`docs/STATUS.md`, "Next"). Scoring a v1.1 model on
2020–2026 is no longer a clean test.

**Proposal.** A **forward ledger**: from the first month-end after a v1.1 card
is frozen, every model files its forecasts in the registry on the day, before
the outcomes exist, with an append-only, hashed entry like the lockbox ledger.
After 24–36 months there is a genuinely untouched test sample. This is how
real-time forecasting records are built (Croushore & Stark, 2001, for the
data side). It needs a scheduled job and a `forward` window in
`registry/` (**protected**).

### A8. Conditional and scenario forecasts as a scored product

Schools differ less in *unconditional* forecasts ("what will inflation be?")
than in *conditional* ones ("what if the Selic rises 2 points?" or "what if
the primary deficit widens?"). That is how central banks actually use these
models. Add a scenario harness: impose a path for one variable, let the model
produce the rest (Waggoner & Zha, 1999; Bańbura, Giannone & Lenza, 2015). Then
score each school against later realised episodes where such a move happened
(the 2015–16 tightening, the 2021–22 hiking cycle). This is where the theory
should earn its keep.

### A9. A shared state-space toolkit

Several plans call for latent (unobserved) variables estimated by the **Kalman
filter**: a real-time output gap, a time-varying neutral rate, trend
inflation. statsmodels 0.15 already provides `UnobservedComponents` and the
general state-space framework (Harvey, 1989; Durbin & Koopman, 2012). No new
dependency is needed. One shared wrapper with tested initialisation and
convergence checks avoids four inconsistent implementations.

### A10. Data catalog additions

Several plans need new series. Verify each code and licence before adding it.
Adding series means running `econ ingest`, which changes the data hash and
every run ID, so batch them into **one** ingest.

| Series | Use | Source (to verify) |
|---|---|---|
| IPCA free prices and administered prices | NK Phillips curve | BCB SGS (candidate codes 11428 free, 4449 administered) |
| Seasonally adjusted quarterly GDP and components | PK-SFC, GDP targets | IBGE SIDRA 1621 |
| Changes in inventories | PK-SFC identity | IBGE SIDRA 1846 |
| Commodity prices in BRL (IC-Br) | NK and PK inflation | BCB SGS |
| Wages or unit labour costs | PK inflation | IBGE PNAD Contínua (from 2012); formal-sector wages |
| Sovereign risk premium (EMBI+ Brazil) | FTPL fiscal channel | IPEADATA (licensing to check) |
| Net public debt | FTPL | Already in the catalog (`net_debt_gdp`) |
| M2 own rate, or deposit rates | Monetarist opportunity cost | BCB SGS |
| Capacity utilisation | PK investment | CNI/FGV (availability to check) |

## 3. Suggested order of work

1. **A1, A2, A10** (data and units). Without these, no theory test means
   much. This round needs one ingest.
2. **A3, A4, A5** (better gates). Pre-register these rule changes *before*
   re-running any model, as the 2026-11-28 value-added rule was.
3. **Model plans, phase 1** (definition fixes) for all four schools, then the
   critic loop.
4. **A7** (forward ledger) as soon as the first v1.1 cards are frozen, since
   it needs calendar time.
5. **A6, A8, A9** and the more ambitious model phases.

## 4. What success can realistically look like

Expect at most one or two schools to pass, and expect "passing" to come from
encompassing or combination value (A5), from better-calibrated ranges (A6), or
from episode and scenario performance (A8). Few will beat Focus head-to-head.
That would be a normal, publishable outcome. The value of this repository is
that the answer is trustworthy, whatever it turns out to be.

## Glossary

| Term | Meaning |
|---|---|
| Origin / horizon | The date a forecast is made / how many months or quarters ahead it looks |
| RMSE | Typical size of forecast errors; smaller is better |
| Benchmark | A deliberately simple method that any serious model should beat |
| Focus | BCB survey of professional forecasters; the strongest opponent |
| Pre-registration / card | Writing the model and its pass/fail tests down before seeing results |
| Seasonal adjustment | Removing regular calendar patterns so underlying movements are visible |
| Output gap | How far the economy is running above or below its sustainable level; not directly observed |
| Neutral rate (r\*) | The real interest rate that neither stimulates nor slows the economy |
| Phillips curve | The relationship between economic slack and inflation |
| Taylor rule | A formula describing how a central bank sets its rate given inflation and activity |
| VAR / BVAR | A statistical model where each variable is forecast from the past of all variables; "B" = Bayesian, which pulls estimates toward sensible defaults (the *prior*) |
| Cointegration | When trending series move together in the long run, so a regression in levels is meaningful |
| Kalman filter | A method to estimate unobserved quantities (like the output gap) from observed data, one period at a time |
| Nested models | A small model and the same model with extra variables; the fair test of "do the extra variables help?" |
| Encompassing | Whether one forecast adds information to another when combined |
| Density forecast | A forecast range with probabilities (a fan chart), not a single number |

## References (shared)

- Ang, A., Bekaert, G. & Wei, M. (2007). Do macro variables, asset markets, or surveys forecast inflation better? *Journal of Monetary Economics*, 54(4).
- Bańbura, M., Giannone, D. & Lenza, M. (2015). Conditional forecasts and scenario analysis with vector autoregressions for large cross-sections. *International Journal of Forecasting*, 31(3).
- Bates, J. M. & Granger, C. W. J. (1969). The combination of forecasts. *Operational Research Quarterly*, 20(4).
- Clark, T. E. & West, K. D. (2007). Approximately normal tests for equal predictive accuracy in nested models. *Journal of Econometrics*, 138(1).
- Cleveland, R. B., Cleveland, W. S., McRae, J. E. & Terpenning, I. (1990). STL: A seasonal-trend decomposition procedure based on loess. *Journal of Official Statistics*, 6(1).
- Croushore, D. & Stark, T. (2001). A real-time data set for macroeconomists. *Journal of Econometrics*, 105(1).
- Diebold, F. X., Gunther, T. A. & Tay, A. S. (1998). Evaluating density forecasts with applications to financial risk management. *International Economic Review*, 39(4).
- Durbin, J. & Koopman, S. J. (2012). *Time Series Analysis by State Space Methods*, 2nd ed. Oxford University Press.
- Faust, J. & Wright, J. H. (2013). Forecasting inflation. *Handbook of Economic Forecasting*, vol. 2A.
- Findley, D. F., Monsell, B. C., Bell, W. R., Otto, M. C. & Chen, B.-C. (1998). New capabilities and methods of the X-12-ARIMA seasonal-adjustment program. *Journal of Business & Economic Statistics*, 16(2).
- Gneiting, T. & Raftery, A. E. (2007). Strictly proper scoring rules, prediction, and estimation. *Journal of the American Statistical Association*, 102(477).
- Harvey, A. C. (1989). *Forecasting, Structural Time Series Models and the Kalman Filter*. Cambridge University Press.
- Harvey, D. I., Leybourne, S. J. & Newbold, P. (1998). Tests for forecast encompassing. *Journal of Business & Economic Statistics*, 16(2).
- Nosek, B. A., Ebersole, C. R., DeHaven, A. C. & Mellor, D. T. (2018). The preregistration revolution. *Proceedings of the National Academy of Sciences*, 115(11).
- Timmermann, A. (2006). Forecast combinations. *Handbook of Economic Forecasting*, vol. 1.
- Waggoner, D. F. & Zha, T. (1999). Conditional forecasts in dynamic multivariate models. *Review of Economics and Statistics*, 81(4).
