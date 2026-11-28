# M01: `--force` overwrites past runs

| Field | Value |
|---|---|
| Status | Done (1640faf) |
| Severity | Medium |
| Area | Registry |
| Evidence | Ledger duplicates reproduced |
| Protected paths | `registry/**` (data only) |
| Depends on | None |

## Problem

`append_run` (`src/econ/registry.py:113`) writes `part.parquet` over an existing
run directory when `--force` is used (`backtest.py:62`) and appends a second
ledger line. The registry is documented as append-only. The write is not atomic.

## Evidence

`registry/runs.jsonl` has five run IDs that appear twice.

## Required behaviour

- Writing to an existing run directory is refused. A forced re-run gets a new
  identifier or a numbered attempt.
- Write to a temporary file and rename.

## Done when

- [x] A forced re-run leaves the earlier `part.parquet` byte-identical.
- [x] An interrupted write leaves no partial run.

## Constraints

- Leave the existing duplicate ledger lines as they are.
