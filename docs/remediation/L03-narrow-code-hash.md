# L03: Any source edit changes every run ID

| Field | Value |
|---|---|
| Status | Done (6a6f52a) |
| Severity | Low |
| Area | Registry |
| Evidence | By reading |
| Protected paths | None |
| Depends on | None |

## Problem

`code_hash` (`src/econ/utils.py:26-31`) hashes every `.py` under `src/`, including
the web UI and dev controller, so unrelated edits change run IDs and defeat reuse.

## Evidence

The glob is `src/**/*.py`.

## Required behaviour

- Hash only the modules that can change a forecast, from an explicit list.
- Fail if a model imports a module outside that list.

## Done when

- [x] Editing `web.py` leaves the hash unchanged.
- [x] Editing a model or `vintage.py` changes it.

## Constraints

- Old run IDs stay valid records; note the change of definition.
