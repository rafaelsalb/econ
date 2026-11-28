# M11: Workflows holding secrets use unpinned code

| Field | Value |
|---|---|
| Status | Done (efd2550) |
| Severity | Medium |
| Area | CI |
| Evidence | By reading |
| Protected paths | `.github/workflows/**` |
| Depends on | None |

## Problem

`dev-daemon.yml`, `dev-maintenance.yml` and `release.yml` use `actions/*@v4`/`@v5`
tags, and `dev-daemon.yml:34` installs `@opencode/cli` without a version. These
jobs have write access, and the daemon has API keys. `ci.yml` already pins SHAs.

## Evidence

`ci.yml` pins; the other three do not.

## Required behaviour

- Pin every action to a commit SHA and every installed CLI to a version.
- Note how pins get updated.

## Done when

- [x] A test rejects any unpinned `uses:` or `npm install` in `.github/workflows/`.

## Constraints

- Take versions from the official release pages, not from memory.
