# Data layer

## Schema

`data/curated/observations.parquet`:

| Column | Meaning |
|---|---|
| `series_id` | Catalog key |
| `ref_date` | First day of the reference period (month/quarter) or the observation date for daily series |
| `period_end` | Last day of the reference period (equal to `ref_date` for daily series) |
| `release_date` | `period_end + release_lag_days` (or `ref_date + lag` for daily series) |
| `vintage_date` | Date the snapshot was pulled |
| `value` | Observation |
| `source` | `sgs`, `sidra`, `focus`, `focus_annual` |
| `unit`, `freq`, `sa_flag` | Metadata |
| `extra` | Reference year for annual Focus expectations; empty otherwise |

`ref_date` is the period start, not the release date. A monthly value for
January 2019 has `ref_date = 2019-01-01`, `period_end = 2019-01-31`, and
`release_date = 2019-02-10` for IPCA.

## Series

| ID | Source | Code | Freq | Release lag | Role |
|---|---|---|---|---|---|
| `ipca_m` | BCB SGS | 433 | M | 12 days | Target, NKPC |
| `ipca_12m` | BCB SGS | 13522 | M | 12 days | Cross-check |
| `selic_target` | BCB SGS | 432 | D | 0 | Target, policy rate |
| `ibc_br` | BCB SGS | 24364 | M | 45 days | Activity, output gap |
| `fx_usdbrl` | BCB SGS | 3695 | M | 1 day | FX pass-through |
| `gdp_qq` | IBGE SIDRA | 5932/6564, class 11255[90707] | Q | 66 days | Target |
| `gdp_level` | IBGE SIDRA | 6612/9318, class 11255[90707] | Q | 66 days | Cross-check |
| `focus_ipca_12m` | BCB Focus | `ExpectativasMercadoInflacao12Meses` | D | 0 | Expectations, benchmark |
| `focus_ipca_annual` | BCB Focus | `ExpectativasMercadoAnuais` | D | 0 | Focus path |
| `focus_gdp_annual` | BCB Focus | `ExpectativasMercadoAnuais` | D | 0 | Focus path |
| `focus_selic_annual` | BCB Focus | `ExpectativasMercadoAnuais` | D | 0 | Focus path |
| `m2` | BCB SGS | 27810 | M | 30 days | Monetarist money stock |
| `credit_total` | BCB SGS | 2064 | M | 30 days | Monetarist credit stock |
| `debt_gdp` | BCB SGS | 13762 | M | 30 days | FTPL gross debt |
| `primary_balance_12m` | BCB SGS | 5793 | M | 30 days | FTPL primary balance |
| `net_debt_gdp` | BCB SGS | 4513 | M | 30 days | Fiscal cross-check |
| `gdp_nominal` | IBGE SIDRA | 1846/585, class 11255[90707] | Q | 66 days | SFC nominal GDP |
| `consumption_nominal` | IBGE SIDRA | 1846/585, class 11255[93404] | Q | 66 days | SFC consumption |
| `govt_consumption_nominal` | IBGE SIDRA | 1846/585, class 11255[93405] | Q | 66 days | SFC government |
| `investment_nominal` | IBGE SIDRA | 1846/585, class 11255[93406] | Q | 66 days | SFC investment |
| `exports_nominal` | IBGE SIDRA | 1846/585, class 11255[93407] | Q | 66 days | SFC exports |
| `imports_nominal` | IBGE SIDRA | 1846/585, class 11255[93408] | Q | 66 days | SFC imports |
| `taxes_nominal` | IBGE SIDRA | 1846/585, class 11255[90706] | Q | 66 days | SFC taxes |

### Where the lags come from

Checked on 2026-11-28. A lag is chosen so that a month-end origin never sees a
number before it was published.

| Series | Observed delay after period end | Lag | Source |
|---|---|---|---|
| IPCA | 6-12 days (2019-2026) | 12 | [IBGE calendar API](https://servicodados.ibge.gov.br/api/v3/calendario/) |
| Quarterly national accounts | 59-66 days (2019Q1-2026Q3) | 66 | IBGE calendar API |
| IBC-Br | "about 45 days"; 41-47 for Aug-Oct 2026 | 45 | [BCB IBC-Br page](https://www.bcb.gov.br/en/statistics/ibc-br-en), [BCB calendar](https://www.bcb.gov.br/en/about/bcb-calendar) |
| Fiscal statistics (debt, primary balance, net debt) | 30 days (Oct 2026) | 30 | BCB calendar |
| Monetary and credit statistics (M2, credit) | about 30 days; press reports only, the official calendar page did not list a past release | 30 | not independently confirmed |
| Selic target, Focus, USD/BRL | same or next day | 0, 0, 1 | publication practice, not re-checked |

The IBC-Br lag was 20 days until 2026-11-28, which showed every model one month
of activity it would not have had. The GDP lag was 60, which showed Q2 and Q3
early at the end-August and end-November origins. Release dates were rebuilt
from the stored values (`econ rebuild-releases`); nothing was re-fetched. The
data hash and every run ID changed.

**The lockbox cannot be re-run.** Its recorded results used the old lags.

SIDRA quarterly periods use `YYYYQQ` (202401 = 2024Q1), not `YYYYMM`. The
adapter maps quarter codes to the first month of the quarter. The SIDRA range
end is clamped to the latest period advertised in the aggregate metadata; asking
for a future quarter returns HTTP 500.

Focus annual series contain multiple reference years per survey date. They are
stored with `extra = DataReferencia` and deduplicated on
`(series_id, ref_date, extra)`.

## 2026-11-28 additions (improvement plan A10)

Seventeen series were added in **one** batch with `econ ingest --add-missing`,
which fetches only catalog series that are not yet curated and leaves every
existing row byte-for-byte unchanged (checked: the 23 original series are
identical to the previous snapshot). The data hash changed to
`c26543925bb490431e9715d5dc524048a76654ddd8fc7480b00f0b51c7a36b5f`; every run
id after that date differs from earlier ones.

| ID | Source | Code | Freq | Lag | Use | How the code was checked |
|---|---|---|---|---|---|---|
| `ipca_free_m` | SGS | 11428 | M | 12 | NK free-price Phillips curve | BCB open-data catalog title; free + administered reproduce headline with weights 0.74/0.26 |
| `ipca_admin_m` | SGS | 4449 | M | 12 | NK administered block | catalog title; as above |
| `focus_ipca_admin_annual` | Focus | `IPCA Administrados` | D | 0 | NK administered path | Olinda query, 2003-05 onwards |
| `focus_primary_annual` | Focus | `Resultado primário` | D | 0 | FTPL R2 survey news | Olinda; 1999 median 3.03 = the surplus Brazil ran (positive is a surplus) |
| `commodities_brl` | SGS | 27574 | M | 15 | NK and PK import costs | IC-Br pattern: 2015 BRL spike, 2020-21 surge |
| `interest_12m_gdp` | SGS | 5760 | M | 30 | FTPL implicit rate, PK interest income | catalog title (NFSP nominal interest, 12 months, % GDP) |
| `savings_yield_old` | SGS | 25 | D | 0 | Monetarist own rate before 2012-05-04 | catalog title |
| `savings_yield_new` | SGS | 195 | D | 0 | Monetarist own rate from 2012-05-04 | catalog title |
| `household_income_nominal` | SGS | 29023 | M | 60 | PK disposable income | catalog title; consumption/income about 0.86 |
| `min_wage` | SGS | 1619 | M | 0 | PK wage costs | values match the decreed minimum wage (R$510 in 2010, R$998 in 2019, R$1,621 in 2026) |
| `inventories_nominal` | SIDRA | 1846/585, class 11255[102880] | Q | 66 | PK identity | IBGE metadata; C+I+G+X−M+ΔN reproduces nominal GDP to 6e-7 |
| `gdp_sa` and five components (`consumption_sa`, `govt_consumption_sa`, `investment_sa`, `exports_sa`, `imports_sa`) | SIDRA | 1621/584 | Q | 66 | PK on adjusted volumes | IBGE metadata; `gdp_sa` growth matches the `gdp_qq` target (max gap 0.05 pp) |

`sa_flag` is now set from the catalog's `sa: official` key (the six table 1621
series). Official adjustment is re-estimated by IBGE with later data, so these
series carry hindsight the pseudo-vintages do not remove; models that adjust
data themselves use STL on the as-of sample (`models/transforms.py`).

Release lags for IC-Br (15 days) and household income (60 days) are
conservative choices: the official calendars were not confirmed. At month-end
origins anything up to 30 days behaves identically.

**Not added.**

- *EMBI+ Brazil* (FTPL risk premium): JPMorgan's index redistributed by
  IPEADATA. Its licence for a **public** repository could not be confirmed, so
  the FTPL v1.1 card drops the risk-premium link.
- *Capacity utilisation* (PK investment): SGS codes 1344, 24352 and 28561 return
  plausible values, but their names could not be verified (the SGS metadata
  page refuses automated requests). The PK card uses the accelerator only.
- *Wages or unit labour costs*: PNAD Contínua starts in 2012; the minimum wage
  (an institutional wage-setting rule) is used instead.
- *Deposit rates (CDB)*: SGS 28663 stopped in 2024; the savings yield is the
  own-rate proxy.

### Two more series for PK Phase 2 (2026-11-28 c)

| ID | Source | Code | Freq | Lag | Use | Check |
|---|---|---|---|---|---|---|
| `nominal_balance_12m` | SGS | 5727 | M | 30 | Government balance (sign reversed) | catalog title; 10.2% deficit in Dec 2015 |
| `current_account_12m_gdp` | SGS | 23079 | M | 30 | Rest-of-world balance (sign reversed) | catalog title; -3.5% in Dec 2015 |

Added with `econ ingest --add-missing`; existing rows unchanged; data hash
`53f8042cd5e303240567b4ce5d7cc126a158091d3f8dc3b3514c7179c4255c5a`.

### Four more for Divisia money and the household split (2026-11-28 d)

| ID | Source | Code | Freq | Lag | Use | Check |
|---|---|---|---|---|---|---|
| `m1` | SGS | 27791 | M | 30 | Divisia component | catalog title (M1, new methodology) |
| `private_securities` | SGS | 27809 | M | 30 | Divisia component | catalog title; time deposits + financial bills + credit bills + other = this series (Dec 2015) |
| `cdb_rate` | SGS | 28663 | M | 30 | Own rate of private securities | catalog title; ends 2024-01; 0.64-0.95 of the Selic, so likely an average over outstanding contracts |
| `household_gfcf` | SIDRA | 1196/2518, class 2848[119533] | A | 700 | Household capital formation | IBGE metadata; data only to 2009 |

Savings deposits are M2 − M1 − private securities (R$659bn in Dec 2015,
matching the published savings stock). Annual SIDRA tables are now supported
(`Panel.annual`). Data hash
`4d85e74f07507dfb135d860dc709e6f6cf2082938f2b30f5c7bd451b86008e85`.

### Forward refresh

`econ ingest --append-new` re-fetches every series and appends only periods
that are not curated yet; a revised past value is ignored, so history stays as
it was filed. It exists for the forward ledger (`docs/METHOD.md`), which needs
data through each new origin.

## Pseudo-vintages

At forecast origin `t`:

```
visible = observations[observations.release_date <= t]
```

This removes publication-timing look-ahead. It does not remove revision
look-ahead, because the public APIs return the current (final) vintage for most
series. Where a real-time archive exists, it should replace the pseudo-vintage;
the catalog is the place to add it.

Daily series are visible through `t`. Monthly series whose release date falls
after `t` are excluded, which is why at the last business day of month `M` the
latest IPCA and IBC-Br observations are for `M-1`.

## Leakage rules

1. Models never see `release_date > origin`. The `Panel` class is the only
   sanctioned access path.
2. Outcome data are joined only in `evaluate.realized_table`, never in a model.
3. Focus expectations are used as of the origin only.
4. `econ check` runs the leak test at two validation origins: it changes every
   value released after the origin and requires that the `Panel.build` view and
   every model's forecasts stay the same. It also checks that each release date
   equals period end plus the catalog lag.
5. `tests/test_data.py` asserts the boundary for every sampled origin.

## Validation purge

Backtests purge any forecast whose `ref_date` is after the requested end date.
For the 2010-01..2019-12 validation window this drops the 2020 targets that
would otherwise be scored by late-2019 origins: 12/120 h=12 cells and 6/120 h=6
cells. The lockbox is defined by the *outcome* date, not only the origin date, so
this purge is required to keep 2020-01..2026-10 sealed.

`econ check` asserts that the latest qualifying run has `embargo_until` equal to
the validation end and `max(ref_date) <= 2019-12-31`.

## The seal

Once `registry/lockbox.json` exists, `econ backtest`, `econ loop` and `econ
score` refuse any window reaching 2020-01 unless `--unseal-reason` is given; the
reason is appended to `registry/lockbox_overrides.jsonl` (`src/econ/seal.py`).
Unsaved backtests and `econ report` are exempt: they write nothing to the
registry, and the report issues forward forecasts without joining outcomes.

## Sandbox data access

Agent roles receive a projected `in/` directory built by `econ.sandbox`. The
projection contains only the files explicitly passed by the driver: the card,
the packet, diagnostics, and optionally a code snapshot. `eval/`, the registry,
the raw data, and the lockbox are not mounted. The librarian's `data` profile is
the only role with a network allowlist, and that allowlist is limited to the
BCB/IBGE hosts.

## Known issues

- No revision history: final-vintage values are used for the historical
  pseudo-vintages. This biases real-time evaluation in favour of models that
  benefit from revised data.
- Focus history starts in 2000 for annual expectations and 2001-11 for the
  12-month series. Earlier origins are not supported for survey-based models.
- The Selic target series is a daily step function filled across weekends; the
  monthly panel takes the last value in the month.
- SIDRA GDP is quarterly and released with a lag; at some origins the latest
  published quarter is two quarters old.
- The GDP chain-linked level is an index in 1995 prices, not a seasonally
  adjusted level; the model uses q/q growth, not the level.
- Fiscal series (`debt_gdp`, `primary_balance_12m`) have a ~30-day release lag,
  so the FTPL model starts from the latest available fiscal month rather than
  assuming M-1.
- The SFC uses quarterly national accounts; its effective validation sample
  starts in 2012 because the behavioral system needs 20 quarters.
- M2 has a null observation at the start of the SGS series; the adapter skips it.

## Adding a series

1. Add an entry to `catalog.yaml` with `source`, `freq`, `unit`, `start`,
   `release_lag_days`, and the source-specific fields.
2. Implement the adapter in `src/econ/sources.py` if the source is new.
3. Run `econ ingest`. The manifest records rows, min/max dates, and the new hash.
4. Add a leak test or a panel accessor if the series has a special frequency.
