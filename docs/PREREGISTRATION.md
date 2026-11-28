# Pre-registered rule changes

Gate and evaluation rules are written here, with their date, **before** any
model they apply to is estimated. A later entry may add rules; it never
rewrites an earlier one. Code constants named here must match.

## 2026-11-28 (a): value added over Focus, head to head

Recorded in `docs/METHOD.md` ("Loop protocol") before the 2026-11-28
re-validation of the v1.0 cards. At a core horizon (IPCA 12m, h=6 or h=12):
RMSE at least 5% below Focus over the validation window, or at least 10% below
over 12 or more common origins in `recession_2015_16` or `truckers_2018`.
(`critics.VALUE_ADDED_*`.)

## 2026-11-28 (b): improvement plan gates A3–A5

Written after the v1.0 re-validation and before any v1.1 card was frozen or
estimated. The v1.0 decisions stand; these rules apply to v1.1 cards and later.

### A3. Refutation tests derived from theory

- New operators (`critics.REFUTATION_OPS`): `between`; `sum_gt`/`sum_lt` over
  `terms`, with `stat: tstat` using the coefficient covariance;
  `ratio_gt`/`ratio_lt`, the long-run response `sum(terms) / (1 - sum(persistence))`,
  undefined (and failing) when the persistence sum is 1 or more;
  `product_gt`, a signed indirect effect across blocks, with a Sobel t statistic
  when `stat: tstat`; `wald_p_lt`, a joint test within one block.
- From card version 1.1, every test needs a `source:` naming the paper that
  implies it, and `abs_ge` is refused: a sign claim must be `gt`/`lt` on the
  t statistic. Every observable states its seasonal treatment (`adjustment:`),
  per plan A1. (`specs.validate_card`.)

### A4. Nested comparison

- From card version 1.1, every card names `nested_test.restricted_model`: the
  same model and rung without the school's variables, and the cells it is
  judged on. The evaluator reports the RMSE ratio and the one-sided
  Clark–West (2007) test with the overlap-aware variance used for DM
  (`evaluate.clark_west`, `evaluate.nested_metrics`).
- The school passes the nested test if Clark–West p < `alpha` (default 0.10)
  at one of its named cells. With `blocking: true` a failure is a high
  severity D5 defect with rule `nested`; otherwise it is a recorded limitation.

### A5. Value added relative to Focus

The 2026-11-28 (a) rule stays. A model also has value added if, at a core
horizon, **both** hold (`critics.ENCOMPASSING_P`, `critics.COMBINATION_RATIO`):

1. the Harvey–Leybourne–Newbold (1998) test rejects "Focus encompasses the
   model" at 5%, one-sided (`evaluate.encompassing_test`); and
2. a real-time combination `w·model + (1 − w)·Focus` has RMSE at most 0.97 of
   Focus's on the same origins. At each origin `w` is the least-squares weight
   on pairs whose outcomes were public by then (15 days after the reference
   month; 70 for GDP), clipped to [0, 1], from at least 12 such pairs; earlier
   origins are not scored (`evaluate.realtime_combination`).

Both are required so that neither a significant but negligible gain nor a
large but noisy one counts. The core rule's "no significant loss to Focus"
condition is unchanged: a model that adds information but loses to Focus
significantly head to head still fails the core gate.

Every scoreboard now reports `enc_focus_p`, `combo_focus_ratio`, `combo_weight`
and `combo_n` for every model against Focus.

### The ladder loop

From card version 1.1 the revision ladder is machine-readable
(`revision_policy.ladder`). Each rung names the defects it may address in
`targets`: a refutation test id, `value_added`, `nested`, `core`,
`core:<target>`, `aux:<target>`, or a defect code. After a round with blocking
defects, the loop runs the first rung not yet run whose targets name one of
them, and otherwise stops with `REJECTED`. No rung runs twice; at most
`max_rounds` rounds (`loop.run_card_loop`). Rungs are cumulative unless the
card says otherwise.

### What these rules cannot fix

- The 2020–2026 lockbox has been read. A v1.1 lockbox score is a diagnostic,
  never a verdict. Fresh evidence comes only from the forward ledger (plan A7).
- The v1.1 cards were designed after the v1.0 validation results were known.
  The validation window is therefore not a clean test of the v1.1 *designs*
  either: each card says which defect each change answers, and a v1.1 PASS on
  validation is provisional until the forward ledger confirms it.

## 2026-11-28 (c): Phase 2 and 3 analyses (FTPL, PK) and Monetarist Phase 2

Written before any of these was computed. All use data through 2019-12 only
(the validation window); none touches the read lockbox.

### Monetarist Phase 2 (`specs/monetarist_hbvar.yaml`)

A card, run through the ladder loop under the 2026-11-28 (b) gates; its
stored quantiles are scored by `econ density` (reported, not a gate).

### FTPL Phase 3: regime switching (`econ.fiscal_analysis.regimes`)

Two-regime Markov-switching regressions, switching coefficients and
variances, monthly 2004-01..2019-12, smoothed regime probabilities:

- monetary: `i_t = c_s + rho_s*i_{t-1} + b_s*(E_t - target_t) + e`; regime s is
  *passive* if `b_s/(1 - rho_s) < 1` (or `rho_s >= 1`);
- fiscal: `s_t = c_s + gamma_s*nd_{t-1} + beta_s*ibc12_{t-1} + e`; regime s is
  *active* if `gamma_s - (r - g)/(1 + g) < 0`, with r and g as in the FTPL v1.1
  fiscal margin.

A month is in an **FTPL regime** if P(monetary passive) > 0.5 and P(fiscal
active) > 0.5. Claim tested: *the 2015-16 credibility crisis was an FTPL
regime*, supported if more than half of 2015-01..2016-12 is classified FTPL.

### FTPL Phase 2: valuation decomposition (`econ.fiscal_analysis.decomposition`)

Quarterly 2004Q1..2019Q4. VAR(1) in `[pi, rn, g, s, v]` (demeaned): quarterly
IPCA, the implicit nominal rate per quarter (12-month interest over net debt a
year earlier; a **book-value** approximation to the market return on debt,
which this repository cannot build), SA real GDP growth, the quarterly primary
surplus over net debt, and log net debt (all as fractions). With `rho = 0.99`
per quarter (0.98 and 0.995 reported), each inflation innovation is split
(Cochrane, 2022) into surplus news `-e_s'(I - rho A)^-1 eps`, growth news
`-e_g'(I - rho A)^-1 eps`, discount-rate news `(e_rn - e_pi)' rho A (I - rho A)^-1 eps`
and the bond-return surprise. Variance shares are covariances with the
inflation innovation over its variance.

Claims tested: (1) surplus news explains a **material share** of unexpected
inflation: share >= 0.25; (2) the share **rises in the credibility crisis**:
higher in 2015Q1..2016Q4 than in 2006Q1..2013Q4.

### PK Phase 2: sectoral balances (`econ.sectoral`)

Twelve-month balances in % of GDP: government `-nominal_balance_12m`,
rest of the world `-current_account_12m_gdp`, private sector `-(government +
rest of the world)`. The private balance is the identity's residual, so the
balances sum to zero by construction; independent household and firm data
(IBGE integrated accounts) are not in the catalog.

Claim tested (Godley, 1999): *private-sector deficits precede slower growth*.
At each quarter-end origin 2010-03..2019-12, with data visible at the origin,
GDP growth over the next four quarters (SA volume, annual rate) is forecast by
an AR(1) on four-quarter growth, and by the same AR plus the latest private
balance. Supported if the balance's coefficient in the full-sample (2004-2019)
regression is positive with HAC t > 1.65 **and** Clark-West p < 0.10 for the
real-time forecasts (overlap 4 quarterly steps).

**Amendment, same day, before any estimate was seen.** With switching
variances the monetary likelihood is unbounded: the Selic target is a step
function, so months without a move fit exactly in one regime and its variance
goes to zero (the fit failed at every start). Both regime regressions
therefore switch coefficients only and share one variance (as in Davig &
Leeper, 2006). Nothing else changes.

## 2026-11-28 (d): Divisia money and the household/firm balances

Written before the data below were fetched.

### Monetarist Phase 2, Divisia money (`specs/monetarist_divisia.yaml`)

A Törnqvist Divisia index of M2 (Barnett, 1980) from three components:
M1 (own rate 0), savings deposits (M2 − M1 − private securities; the
savings yield), and private securities issued by depository institutions
(SGS 27809; the CDB rate, SGS 28663, and after its last observation the Selic
times the CDB/Selic ratio of its last 12 months). Benchmark rate: Selic + 1
point. User costs `(R − r_i)/(1 + R)`, expenditure shares averaged over
adjacent months. The card is the v1.1 R2 BVAR with 12-month Divisia growth in
place of 12-month simple-sum M2 growth, no P-star block; the nested test
(Clark-West, IPCA 12m h=12, blocking) compares it with the money-free BVAR.
Its refutation test: Divisia growth must raise inflation (posterior t of its
first lag in the inflation equation > 1.65; Barnett, 1980; Belongia & Ireland,
2014).

### PK Phase 2, households and firms (`econ.sectoral.household_split`)

Household net lending = disposable income − consumption − household gross
capital formation (IBGE table 1196, annual, which ends in 2012), in % of GDP;
firms (including financial firms) = private balance − households. Annual,
2004-2012. Nine points support no test: the split is reported as a
description only, together with the shortfall of data after 2012.

**Amendment (d), same day, before the index was computed.** The CDB rate
(SGS 28663) sometimes exceeds the Selic (2004: 1.18 times), which would make
the private-securities user cost negative. The benchmark is therefore the
upper envelope of the rates, `max(Selic, own rates) + 1` point (Barnett,
1980). IBGE table 1196 has household capital formation only to 2009, not
2012, so the descriptive split covers 2004-2009.
