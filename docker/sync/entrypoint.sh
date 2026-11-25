#!/bin/sh
# Poll the GitHub PR ledger and reconcile merged/closed PRs into local state.
# Ledger-only by default: `econ dev sync-pr` never pulls code unless the caller
# passes --pull, and never runs PR-head code.
set -eu

if [ -n "${GH_TOKEN_FILE:-}" ] && [ -f "${GH_TOKEN_FILE}" ]; then
    GH_TOKEN=$(cat "${GH_TOKEN_FILE}")
    export GH_TOKEN
fi

REPO="${REPO:-/workspace}"
SYNC_INTERVAL_SECONDS="${SYNC_INTERVAL_SECONDS:-300}"

run_once() {
    cd "${REPO}"
    python -m econ.cli dev sync-pr --all --repo "${REPO}"
}

case "${1:-}" in
    --once)
        run_once
        exit 0
        ;;
    --help|-h)
        echo "usage: $0 [--once]"
        exit 0
        ;;
esac

while true; do
    if ! run_once; then
        echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) sync failed; retrying in ${SYNC_INTERVAL_SECONDS}s" >&2
    fi
    sleep "${SYNC_INTERVAL_SECONDS}"
done
