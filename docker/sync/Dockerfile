# Pull-based local sync for PR-routed development tasks.
#
# The image pins the base by digest, runs as a non-root user, and never bakes a
# token into a layer. The repository is mounted at /workspace; the token is a
# read-only file mounted at /config/gh-token.
FROM python:3.12-slim@sha256:191083cdf6c7bda8c76158983163ead5d5cf7b77cf3033e805bb0f5296f51b4b

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/workspace/src \
    PIP_NO_CACHE_DIR=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates git gh \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --uid 1000 --create-home --shell /usr/sbin/nologin econ

WORKDIR /workspace
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir -e .

COPY docker/sync/entrypoint.sh /usr/local/bin/econ-sync
RUN chmod 0755 /usr/local/bin/econ-sync

USER 1000:1000

HEALTHCHECK --interval=60s --timeout=10s --start-period=10s --retries=3 \
    CMD ["python", "-c", "import econ"]

ENTRYPOINT ["/usr/local/bin/econ-sync"]
