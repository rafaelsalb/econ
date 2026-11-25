# Optional self-hosted runner for immediate `pull_request.closed` sync.
#
# Private repositories only. The runner group is repository-scoped, the token
# is read-only, and no pull-request code is checked out. The poller remains the
# default; this profile is opt-in.
FROM ghcr.io/actions/actions-runner@sha256:6d0b2d80d80f143f77dcb676e50920100bbb547e39e883454d57f45ab8c31300

USER root

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ca-certificates \
        curl \
        git \
        python3 \
        python3-pip \
        python3-venv \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /opt/runner /actions-runner \
    && cp -a /actions-runner/. /opt/runner/ \
    && chown -R runner:runner /actions-runner /opt/runner

COPY docker/runner/entrypoint.sh /usr/local/bin/econ-runner
RUN chmod 0755 /usr/local/bin/econ-runner

WORKDIR /actions-runner
USER runner

ENTRYPOINT ["/usr/local/bin/econ-runner"]
