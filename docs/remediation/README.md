# Remediation specs

Findings from the codebase review of 2026-11-28, one file each. All were worked on
the same day; each file records its commit. Line numbers
refer to commit `20d1b0b`.

These are **not** task contracts. Nothing in `src/econ/dev/` reads them, they are
not promoted or scheduled, and they have no `scope` or budget. A person (or an
interactive session) works through one at a time. They are also unrelated to the
pre-registered model cards in `specs/`.

## How to work a spec

1. Re-check the evidence. Code may have moved, and some items were only read,
   never run. If a finding does not hold, record why and close it.
2. Write a test that shows the problem before changing code.
3. Meet every item under "Done when", then run `make gate`.
4. Set `Status` to `Done` with the commit hash, or `Rejected` with the reason.

## Rules that apply to every spec

- Never reopen the lockbox or use lockbox outcomes to choose a fix.
- `registry/` is append-only. Add new runs; keep old ones.
- Changes to protected paths need human sign-off.
- A change to a model or to the evaluation rules is decided and written down
  before anyone looks at which models it helps.

## Index

| ID | Severity | Area | Finding |
|---|---|---|---|
| [C1](C1-primary-balance-sign.md) | Critical | Models | Primary balance sign is inverted |
| [C2](C2-ftpl-debt-frequency.md) | Critical | Models | FTPL monthly debt equation applies an annual rate |
| [H2](H2-overlap-aware-tests.md) | High | Evaluator | DM and MZ tests use too few autocorrelation lags |
| [H3](H3-monetarist-horizon-alignment.md) | High | Models | Monetarist forecasts shift by one month |
| [H4](H4-scale-free-collinearity.md) | High | Evaluator | Collinearity check depends on variable units |
| [H5](H5-minnesota-prior-variance.md) | High | Models | Minnesota prior omits the error variance |
| [H6](H6-decision-rule-matches-method.md) | High | Critic loop | Critic gate rejects on any core forecast defect |
| [H7](H7-revision-ladder-next.md) | High | Critic loop | Revision ladder ignores the chosen step |
| [H8](H8-gate-execution-isolation.md) | High | Dev controller | Merge gates run agent code on the host with all secrets |
| [H9](H9-daemon-push-verification.md) | High | CI | Daemon pushes merges that CI never checks |
| [M01](M01-registry-append-only-writes.md) | Medium | Registry | `--force` overwrites past runs |
| [M02](M02-lockbox-seal-enforcement.md) | Medium | Evaluator | Lockbox seal only blocks `lockbox open` |
| [M03](M03-data-hash-verification.md) | Medium | Data layer | Data hash is never checked against the data |
| [M04](M04-meaningful-leak-test.md) | Medium | Evaluator | The leak tests cannot fail |
| [M05](M05-ensemble-out-of-sample-weights.md) | Medium | Ensemble | Ensemble weights are fitted and scored on the same window |
| [M06](M06-ibc-release-lag.md) | Medium | Data layer | IBC-Br release lag may allow look-ahead |
| [M07](M07-bwrap-readonly-inputs.md) | Medium | Research sandbox | Fallback sandbox mounts inputs writable |
| [M08](M08-fail-closed-test-gates.md) | Medium | Dev controller | Red/green and coverage gates pass too easily |
| [M09](M09-glob-leading-dots.md) | Medium | Dev controller | Path matching strips leading dots |
| [M10](M10-scheduler-cumulative-budget.md) | Medium | Dev controller | Scheduler checks task budgets one at a time |
| [M11](M11-pinned-workflow-dependencies.md) | Medium | CI | Workflows holding secrets use unpinned code |
| [M12](M12-focus-annual-series-view.md) | Medium | Web | `/data` collapses annual Focus forecasts |
| [L01](L01-dashboard-data-caching.md) | Low | Web | Dashboard rereads all data on each request |
| [L02](L02-backtest-panel-cost.md) | Low | Performance | Backtest repeats data preparation at every origin |
| [L03](L03-narrow-code-hash.md) | Low | Registry | Any source edit changes every run ID |
| [L04](L04-deduplicate-helpers.md) | Low | Maintainability | Helpers are duplicated |
| [L05](L05-generated-report-narrative.md) | Low | Reports | Report conclusions are hard-coded |
| [L06](L06-latest-run-forecasts-order.md) | Low | Registry | `latest_run_forecasts` picks by hash order |
| [F01](F01-official-run-selection.md) | Low | Evaluator | Scoring may pick a non-final run |

## Suggested order

1. **Safety of automation:** H8, H9, M09, M08, M11, M10.
2. **Data and access rules, which later results depend on:** M06, M03, M04, M02, M01.
3. **Evaluation rules, fixed before any model is re-run:** H2, H4, H6, H7, F01, M05.
4. **Models:** C1 with C2, then H3, H5. Re-run validation once, after these.
5. **Everything else:** M07, M12, L01 to L06.

## Already fixed, so no spec

| Finding | Commit |
|---|---|
| C3: renames and quoted paths slipped past merge gates | `7c7fe04` |
| H1: `score` and `ensemble` crashed after the lockbox run | `20d1b0b` |

## Not covered

The review read little of the web console, the container setup and parts of the
dev controller. No spec here means "not found", not "checked and clean".
