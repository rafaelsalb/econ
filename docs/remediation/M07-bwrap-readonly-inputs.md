# M07: Fallback sandbox mounts inputs writable

| Field | Value |
|---|---|
| Status | Done (bb32d86) |
| Severity | Medium |
| Area | Research sandbox |
| Evidence | By reading |
| Protected paths | None (`sandbox/**` is protected; `src/econ/sandbox.py` is not) |
| Depends on | None |

## Problem

`_run_bwrap` (`src/econ/sandbox.py:417`) uses `--bind` for the inbox (`:452`),
which is writable, while the audit record says `bwrap:in:ro` (`:494`). It also
binds all of the host `/etc`.

## Evidence

The Docker path mounts the same inbox `:ro`.

## Required behaviour

- Use `--ro-bind` for the inbox.
- Bind only the `/etc` entries that are needed.
- Build the audit mount list from the actual arguments.

## Done when

- [x] A test inspects the bwrap command and asserts a read-only inbox.
- [x] The audit record matches the command.

## Constraints

- Keep the Docker path unchanged.
