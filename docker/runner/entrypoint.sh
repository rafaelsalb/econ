#!/bin/sh
# Register a repository-scoped self-hosted runner once, then run it.
#
# Required:
#   REPO_URL       https://github.com/<owner>/<private-repo>
#   RUNNER_TOKEN   short-lived registration token (rotate on restart)
#
# The runner never checks out PR-head code: the only workflow it serves is the
# fixed `pull_request.closed` sync command. Credentials and the work directory
# live in the mounted volume, never in an image layer.
set -eu

: "${REPO_URL:?REPO_URL is required}"
: "${RUNNER_TOKEN:?RUNNER_TOKEN is required}"
RUNNER_NAME="${RUNNER_NAME:-econ-local-1}"
RUNNER_LABELS="${RUNNER_LABELS:-self-hosted,linux,x64,econ-local}"
RUNNER_WORKDIR="${RUNNER_WORKDIR:-/tmp/runner/work}"

if [ -z "$(ls -A /actions-runner 2>/dev/null)" ]; then
    cp -a /opt/runner/. /actions-runner/
fi

cd /actions-runner

if [ ! -f .runner ]; then
    ./config.sh \
        --unattended \
        --replace \
        --url "${REPO_URL}" \
        --token "${RUNNER_TOKEN}" \
        --name "${RUNNER_NAME}" \
        --labels "${RUNNER_LABELS}" \
        --work "${RUNNER_WORKDIR}"
fi

exec ./run.sh
