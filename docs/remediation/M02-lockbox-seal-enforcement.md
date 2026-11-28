# M02: Lockbox seal only blocks `lockbox open`

| Field | Value |
|---|---|
| Status | Done (faf46de) |
| Severity | Medium |
| Area | Evaluator |
| Evidence | By reading |
| Protected paths | `src/econ/lockbox.py` if the guard lives there |
| Depends on | None |

## Problem

`econ backtest` over 2020-2026 and `econ score --lockbox`
(`src/econ/cli.py:61, 74`) run freely, as does `econ loop` with a late `--end`.
The one-time rule relies on people remembering it.

## Evidence

No window check exists in `run_backtest` or `cmd_score`.

## Required behaviour

- Once `registry/lockbox.json` exists, saved backtests, loop runs and scoring that
  reach `LOCKBOX_START` are refused unless explicitly overridden with a recorded reason.
- `open_lockbox` itself keeps working as today, including its refusal of a second open.

## Done when

- [x] Each of the three commands refuses a lockbox window.
- [x] The validation window is unaffected.
- [x] Tests never write to the tracked `registry/` or `eval/`.

## Constraints

- Decide whether the latest-forecast report, which uses recent data, is exempt, and say why.
