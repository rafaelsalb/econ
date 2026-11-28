# Method

## Targets and horizons

Origins are the last weekday of each month. Horizons are measured from the
origin month/quarter.

| Target | Definition | Horizons | Primary |
|---|---|---|---|
| `ipca_m` | Monthly IPCA, % m/m | 0..12 | 0, 6, 12 |
| `ipca_12m` | 12-month accumulated IPCA, derived by compounding the monthly path | 3, 6, 12 | 6, 12 |
| `gdp_qq` | GDP q/q, % | 0..4 | 1, 4 |
| `selic` | Selic target, % p.a. | 0, 3, 6, 12 | 12 |

The 12-month inflation rate is never forecast directly. The monthly path is the
object of interest; the aggregate is derived so that accounting errors are
visible.

## Windows

| Window | Period | Use |
|---|---|---|
| Estimation | Expanding from 2005-01 (series-dependent) | Model fitting |
| Validation | 2010-01..2019-12 | Critic loop, model selection |
| Lockbox | 2020-01..2026-10 | Final evaluation only; read once (2026-11-24) |

The validation window contains 120 monthly origins. The lockbox is not used by
the loop, the report, or any model-selection decision. It has been read, and
some v1.1 card ideas are lockbox-informed (see `docs/STATUS.md`, Next). It
therefore cannot serve as a clean out-of-sample test for v1.1.

## Benchmarks

| ID | Model | Purpose |
|---|---|---|
| `random_walk` | Last observed value | Minimum bar |
| `seasonal_naive` | Last 12-month seasonal pattern | Seasonality bar |
| `ar` | AR(p) with BIC selection | Univariate bar |
| `bvar` | BVAR with a Minnesota prior (monthly and quarterly systems) | Multivariate bar |
| `ibc_bridge` | GDP bridge on IBC-Br, with an AR(1) monthly path | Activity nowcast bar |
| `focus_consensus` | Focus annual medians, converted to a monthly path | Real-world consensus bar |

The Focus benchmark is the hard bar. It constructs a monthly IPCA path from the
current-year and next-year annual medians, using realised year-to-date inflation
to back out the required rate for the remaining months. GDP and Selic paths are
built from the corresponding annual medians.

The Minnesota prior (`lambda=0.2`, own first lag 0.5) divides each equation's
data by its error variance, so forecasts do not depend on units (corrected
2026-11-28). A system still unstable after tightening is kept and flagged.

## School models (cards v1.1, 2026-11-28)

The v1.0 cards and their decisions are in `specs/history/` (`*.card.v1.0.*`,
`*.decision.v1.0.*`). The v1.1 cards apply Phase 0 and Phase 1 of each plan
in `specs/*.plan.md`; each card's `revision_basis` names the v1.0 defect every
change answers. They were written after the v1.0 results were known, which is
why fresh evidence comes only from the forward ledger (below).

| Card | Inflation block | Other blocks | Nested (restricted) model |
|---|---|---|---|
| `new_keynesian` 1.1.0 | STL-adjusted free prices: expectations path, Hamilton gap, 6 FX and 3 commodity lags; administered prices from the Focus administered path; headline recombined | IS curve and forward-looking rule sharing one r* (120-month mean real rate); R2 external demand; R3 Kalman r* | no gap in the Phillips curve |
| `monetarist` 1.1.0 | BVAR on STL-adjusted IPCA, money growth and the P-star gap, prior means 1 on levels, tightness by marginal likelihood | money demand by DOLS, admissible only if Johansen finds cointegration (else UNESTIMABLE); R2 12-month money; R3 credit | no money, gap or credit |
| `fiscal_ftpl` 1.1.0 | STL-adjusted IPCA with 6-month FX pass-through and fiscal news | net debt identity with the implicit rate; Bohn regression as a diagnostic; the NK rule; Leeper regime tests; fiscal news -> FX equation; R2 survey news; R3 2014-16 regime | no fiscal news |
| `pk_sfc` 1.1.0 | cost-push: inertia, minimum wage (institutional rule in forecasts), IC-Br and FX | quarterly SFC-lite on IBGE adjusted volumes: consumption on disposable income and money wealth, interest income, accelerator investment, trade, the identity in growth contributions solved simultaneously; R2 credit cycle; R3 endogenous markup | no wealth or interest-income feedback |
| `new_keynesian_ss` 2.0.0 | as `new_keynesian`, one inflation lag | NK Phase 2: potential output, potential growth, gap and r* as latent states, all equations estimated jointly by maximum likelihood | gap coefficient fixed at zero |
| `monetarist_divisia` 2.0.0 | the v1.1 R2 BVAR with 12-month Törnqvist Divisia M2 growth (user-cost weights; benchmark = highest rate + 1 point) | Monetarist Phase 2, Divisia money | no Divisia money |
| `monetarist_hbvar` 2.0.0 | the v1.1 R3 BVAR with sum-of-coefficients dummies (mu = 10 lambda) | Monetarist Phase 2: posterior predictive quantiles (300 draws) stored in the registry's `q05..q95` | no money, gap or credit |

### Phase 2 and 3 analyses

`econ phase2` runs the pre-registered historical analyses (data through 2019,
`docs/PREREGISTRATION.md` 2026-11-28 c) and writes `eval/phase2_analyses.json`:
FTPL regime switching (two-regime Markov switching for the policy and fiscal
rules, common variance), the FTPL valuation decomposition (VAR(1), Cochrane
2022, with book-value returns and its identity gap), and the PK sectoral
balances (Godley's three balances; in-sample and real-time Clark-West tests
of whether the private balance predicts four-quarter growth) with a
descriptive household/firm split for 2004-2009.

### Shared transforms and units (plan A1, A2)

`models/transforms.py`: seasonal dummies, centred contrasts, and STL
adjustment re-estimated on the as-of sample at every origin; a model working
on adjusted data adds the projected seasonal factor (mean of the last three
estimated factors for the month) back, so every forecast is in the definition
of its target. `seasonality_pvalue` is the F-test the plans use as their
success criterion. `models/units.py`: compounding conversions and a Fisher
`real_rate` that refuses inputs in different units; derived columns carry
`_ann`, `_q` or `_m`.

### State-space toolkit (plan A9)

`models/statespace.py` wraps statsmodels' unobserved-components models with a
diffuse start, a convergence flag and the one-sided filtered estimate as the
real-time value. `new_keynesian` R3 uses its local level for r*;
`new_keynesian_ss` is a full custom state-space model.

## Evaluation

For each `(model, target, horizon)`:

- **RMSE, MAE, bias**
- **Theil U** against the random walk on the common origins
- **Diebold-Mariano** test with the Harvey-Leybourne-Newbold correction
- **Focus ratio** (model RMSE / Focus RMSE on the common origins) and a
  **Diebold-Mariano test against the Focus consensus**
- **Mincer-Zarnowitz** regression `realized = a + b*forecast`; report the
  slope, the p-value for `b=1`, the intercept, and the p-value for `a=0`
- **Directional accuracy** relative to the anchor observed at the origin
- **Episode scorecard** for 2015-16, 2018, 2020-21, 2021-22, 2023-24

**Overlap.** Origins are monthly, so errors overlap. The forecast length in
origin steps is `k = h+1` for monthly targets and `k = 3(h+1)` for quarterly
GDP. DM uses an unweighted long-run variance over `k-1` lags (Bartlett if that
is not positive) and applies the small-sample correction with `k`. MZ uses the
equal-weighted cosine covariance with
`max(3, min(floor(0.4 n^(2/3)), n // 2k))` terms and t critical values, because
Newey-West at the same lag still over-rejects. No p-value is reported when
`n < 4k`. The rule was chosen from synthetic simulations on 2026-11-28; at 120
origins a nominal 5% test rejects about 5% at `k=1` and 9-12% at `k=15`
(the old lags: about 20-25%). `docs/remediation/H2-pvalues.csv` lists old and
new p-values. Recorded decisions and lockbox outputs made before that date used
the old lags.

The Theil U is computed on the intersection of origins where both the model and
the random walk have forecasts, so models with different sample coverage are not
advantaged.

**Purge.** Every backtest purges targets after the requested end date. For the
validation window 2010-01..2019-12 this drops 12/120 h=12 targets and 6/120 h=6
targets at late origins, so no 2020 outcome enters model selection. `econ check`
asserts the purge and `max_ref_date <= 2019-12-31`.

**Satellite forecasts.** GDP in the NK model is a shared IBC-Br bridge. The rows
carry `notes = "satellite_bridge; shared with ibc_bridge"`, are reported, and are
excluded from the school's gate and mean rank.

### Gate rules added on 2026-11-28 (b)

Pre-registered in `docs/PREREGISTRATION.md` before any v1.1 card ran:

- **Refutation operators** (A3): `between`, `sum_gt/lt`, `ratio_gt/lt` (long-run
  responses), `product_gt` (indirect effects, Sobel t), `wald_p_lt`. From v1.1
  every test cites a `source`, and sign claims use `gt`/`lt` on t statistics.
- **Nested test** (A4): Clark–West against the card's restricted model; with
  `blocking: true` (all four v1.1 cards) a school whose variables add no
  significant information at a named cell is rejected.
- **Value added** (A5): also earned when the HLN encompassing test rejects
  "Focus encompasses the model" at 5% and a real-time Focus/model combination
  is at least 3% more accurate than Focus. Every scoreboard reports
  `enc_focus_p`, `combo_focus_ratio`, `combo_weight` and `combo_n`.
- **Ladder loop**: one loop for every card (`loop.run_card_loop`); a rung runs
  only if its pre-registered `targets` name a blocking defect; a test may
  declare `terminal: UNESTIMABLE`.

### Forward ledger (plan A7)

`econ forward file` files every benchmark and every school (terminal rung) with
its restricted twin at each month-end origin after the lockbox, from data
visible at the origin, before outcomes exist. `registry/forward/ledger.jsonl`
is append-only and hash-chained (each entry hashes its forecasts file and the
previous entry); `econ forward verify` and `econ check` recompute the chain.
One filing per origin; a filing more than three days late needs a recorded
reason; future and lockbox origins are refused. `econ ingest --append-new`
refreshes data without rewriting history. `econ forward score` evaluates
filings whose outcomes are published. After 24–36 months this is the first
test of the v1.1 cards that their design could not have seen.

### Density forecasts (plan A6)

`econ density`: for each model, target and horizon, quantiles q05..q95 are the
forecast minus the empirical quantiles of that model's last 60 errors whose
outcomes were public at the origin (at least 24; Knüppel, 2014). Scores: CRPS
approximated by the average quantile score (and its ratio to Focus on common
origins), a normal log score matched to the median and 5–95 range, coverage of
the 50% and 90% intervals, and a chi-square test of PIT uniformity (optimistic
under overlap). Written to `eval/density_scoreboard.csv`; the registry's
reserved `q05..q95` columns are not back-filled, because past runs are
append-only.

### Scenarios (plan A8)

Every school model accepts an imposed Selic path (`forecast(panel,
selic_path=...)`): the NK and FTPL rules and PK's exogenous rate are replaced,
and the Monetarist BVAR conditions by substitution (not Waggoner–Zha).
`econ scenario --origin D --shift 1` prints each school's response of inflation
and GDP to a one-point higher Selic path. `econ scenario` imposes the realised
Selic path over the 2015–16 tightening (validation origins 2014-10..2016-06)
and compares each school's conditional accuracy with its unconditional one
(`eval/scenario_scores.csv`). The realised path is future information by
design: a conditional evaluation, not a forecast. The 2021–22 cycle is in the
read lockbox and is not scored.

## Defect taxonomy

| Code | Class | Blocking? |
|---|---|---|
| D1 | Identification / observability | High if structural, medium if precision |
| D2 | Accounting / dimensional | High |
| D3 | Data contract / leakage | High |
| D4 | Statistical adequacy | Medium/low, recorded as limitation; never high. Collinearity is the condition number of centred, unit-variance regressors: above 30 medium, above 10 low |
| D5 | Forecast adequacy | High for core inflation, medium for auxiliary targets |
| D6 | Reproducibility / non-finite output | High |
| D7 | Economic interpretation / sign | High for sign violations, medium for negligible magnitude |

The critics are falsificationist: they return failure cases, not verdicts.

## Loop protocol

1. Freeze the card and hash it.
2. Run the model on the validation window; write forecasts to the registry.
3. Fit diagnostics at two origins; compare parameter stability.
4. Run the fidelity and adequacy critics blind (packets contain no score table
   for the modeler).
5. Apply the gate:
   - Evaluate the card's machine-readable `refutation_tests`. A failed test is
     high severity and blocks PASS.
   - High-severity defects → revise or reject. If no admissible ladder rung
     targets the blocking defect, the terminal state is `REJECTED`.
   - Core inflation (h=6,12) must have Theil U <= 1.05, MZ p >= 0.05, no
     significant loss to Focus (a loss is a ratio above 1.05 without DM
     p >= 0.10), and a value-added win. A statistic that cannot be computed
     does not pass.
   - Value added (every school): at h=6 or h=12, RMSE at least 5% below Focus
     over the validation window, or at least 10% below over 12 or more common
     origins in `recession_2015_16` or `truckers_2018`. Defined 2026-11-28
     before any model was re-evaluated.
   - Auxiliary rule per card: Selic h=12 (Theil U and MZ), except PK-SFC,
     which gates on GDP h=1 and h=4 and treats Selic as exogenous.
   - Only a D5 finding that breaks one of these rules blocks. Other D5 findings
     are recorded as limitations.
   - Medium-only defects → `PASS_WITH_LIMITATIONS`.
6. Record the terminal state in `specs/<model>.decision.json` and
   `runs/loop/<model>/`.
7. Never touch the lockbox.
8. Optionally run the sandboxed advisory critics (`--agents`). They add typed
   findings but cannot grant PASS or write to `src/`.

Terminal states: `PASS`, `PASS_WITH_LIMITATIONS`, `REJECTED`, `UNESTIMABLE`,
`UNRESOLVED`.

## Validation results

The cards v1.1 results (2026-11-28) are in `docs/STATUS.md`; the full score
table is `eval/scoreboard.csv`, with nested, encompassing and combination
columns. The v1.0 results are in `specs/history/` and in the 2026-11-24
sections of `docs/STATUS.md`.

## Phase 3 ensembles and lockbox

Equal and inverse-MSE performance weights are computed per target/horizon.
Validation scores use expanding-window weights from the outcomes published by
each origin (a model enters after 12). Weights fitted on the whole window were
frozen in `eval/ensemble_weights.json` for the lockbox and are not rewritten
once it is sealed. The recorded lockbox-era validation rows (before 2026-11-28)
were in-sample. The ensembles are
combined (all models) and school-only. The disagreement index is the cross-school
standard deviation; the fan chart is `reports/fan_chart.png`.

The one-time lockbox was opened on 2026-11-24 (run `db620d60530fb7f6`, 82
origins, 17,430 forecasts, 0 failures) and sealed in `registry/lockbox.json`.
The combined performance ensemble beats Focus on IPCA h=12 (Focus ratio 0.857)
and Selic h=12 (0.972). The Monetarist and AR models beat Focus on IPCA h=12;
the New Keynesian does not. These are single-reading results and do not reverse
the validation rejections. The lockbox must not be reopened.

## Agent sandbox

`config/agents.yaml` is the single source of truth. `econ agents render` writes
native OpenCode agents under `.opencode/agents/`; every role defaults to
`opencode-go/deepseek-v4.1-flash#max`. A role may set `runtime: claude` plus a
`claude_model`/`claude_effort`; the sandbox then mounts the Claude CLI and a
generated read-only settings file instead of OpenCode. The mechanical evaluator
is unchanged: the agent remains advisory in either runtime.

`econ sandbox run` projects a minimal read-only inbox and a writable outbox into
a Docker container with a read-only rootfs, non-root user, dropped capabilities,
PID/memory/CPU limits, and no Docker socket. The container sits on an internal
network whose only route is a CONNECT proxy with a host allowlist. Every
invocation writes `logs/invocation.json` with the image, mounts, limits, exit
code, duration, and stdout/stderr hashes.

Live model calls work with an explicit `OPENCODE_API_KEY` or
`--api-key-file`; the explicit key takes precedence over a stale stored account.
Both critics ran against card v1.0.1 on 2026-11-24 and agreed with the
mechanical `REJECTED`. They hit the old 8-step budget before writing JSON, so
their full text is preserved in
`runs/loop/new_keynesian/advisory_live_v1.0.1/`; the budget is now 12 steps.
The filesystem and network boundaries are verified independently of the
credential.

## Reproducibility

A run is identified by

```
sha256(models, config, seed, data_hash, code_hash, spec_hashes)[:16]
```

Since 2026-11-28 the code hash covers only code that can change a forecast
(`utils.FORECAST_CODE`: the models, `Panel`, targets, config, ingest and the
backtest driver), not every file under `src/`. Older run ids remain valid records
under the earlier definition.

The manifest records the data hash, code hash, spec hashes, seed, failures, and
row count. Re-running the same command on the same data and code produces the
same `run_id`. The curated data manifest records the parquet hash.

## Limitations

- Pseudo-vintages remove publication-timing look-ahead but not revision
  look-ahead; officially adjusted series (IBC-Br, IBGE table 1621) also carry
  hindsight from the agencies' re-estimation.
- Validation targets are purged at the window end; the lockbox was opened
  exactly once and remains sealed. It has been read, and the v1.1 cards were
  designed after the v1.0 validation results: neither window is a clean test
  of the v1.1 designs. The forward ledger is.
- Equation-by-equation OLS ignores simultaneity, except in `new_keynesian_ss`.
- The v1.1 gaps are one-sided (Hamilton filter, Kalman filter); the v1.0 HP gap
  was two-sided within the sample.
- Survey expectations are an anchor, not model-consistent expectations.
- The v1.1 neutral rate is a trailing 120-month mean (R1/R2) or a filtered
  local level (R3), not an equilibrium estimate; `new_keynesian_ss` calibrates
  two variances.
- GDP is a shared satellite bridge for the NK, Monetarist and FTPL cards.
- The SFC is SFC-lite: money wealth is proxied by broad money, wage costs by the
  minimum wage, and there is no profit share, capacity utilisation or world
  demand.
- The FTPL card has no sovereign risk premium (licence not confirmed for a
  public repository).
- Error-based density forecasts are badly under-dispersed at 12 months; the
  registry's `q05..q95` columns are not back-filled.
- The ensemble is a synthesis of rejected models; its validation score is not a
  PASS, and the lockbox is a single reading.
