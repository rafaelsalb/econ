# M03: Data hash is never checked against the data

| Field | Value |
|---|---|
| Status | Done (e7e63ad) |
| Severity | Medium |
| Area | Data layer |
| Evidence | By reading; the current file does match |
| Protected paths | `src/econ/checks.py` |
| Depends on | None |

## Problem

`data_hash()` (`src/econ/registry.py:41`) returns the value stored in
`manifest.json`, and `checks.py:130-135` only checks that it is non-empty. An
edited parquet file keeps the old hash, so run IDs and records would be wrong.

## Evidence

Today the manifest value equals the file's SHA-256, so nothing is currently wrong.

## Required behaviour

- Compare the file's SHA-256 with the manifest in `econ check` and before a saved run; fail on mismatch.

## Done when

- [x] A modified copy of the parquet fails the check.
- [x] The tracked data passes.

## Constraints

- Do not run `econ ingest` for this.
