# M09: Path matching strips leading dots

| Field | Value |
|---|---|
| Status | Done (98e132a) |
| Severity | Medium |
| Area | Dev controller |
| Evidence | Reproduced |
| Protected paths | `src/econ/dev/**` |
| Depends on | None |

## Problem

`normalize` (`src/econ/dev/paths.py:11`) uses `lstrip("./")`, which removes any
run of leading dots and slashes. `.github/x` and `github/x` become the same
path, so a scope of `claude/**` also allows `.claude/`.

## Evidence

`matches_any('.claude/settings.json', ['claude/**'])` is `True`.

## Required behaviour

- Remove only literal leading `./` segments.

## Done when

- [x] `claude/**` does not match `.claude/settings.json`.
- [x] `./src/x.py` still matches `src/**`.
- [x] Existing protected patterns still match their dot-directories.

## Constraints

- `dirty_paths` in `workspace.py` also reads only the destination of a staged rename; check it while here.
