from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import yaml

from econ.dev.policy import load_policy

ROOT = Path(__file__).resolve().parents[1]
COMPOSE = ROOT / "docker-compose.sync.yml"
ENTRYPOINT = ROOT / "docker" / "sync" / "entrypoint.sh"
DOCKERFILE = ROOT / "docker" / "sync" / "Dockerfile"


def _compose() -> dict:
    return yaml.safe_load(COMPOSE.read_text())


def test_sync_compose_is_hardened_and_ledger_only():
    data = _compose()
    service = data["services"]["dev-sync"]
    assert service["restart"] == "unless-stopped"
    assert service["user"] == "1000:1000"
    assert service["read_only"] is True
    assert service["cap_drop"] == ["ALL"]
    assert any("no-new-privileges" in item for item in service["security_opt"])
    assert service["pids_limit"] == 256
    assert service["mem_limit"] == "1g"
    assert service["cpus"] == 1.0
    assert "/var/run/docker.sock" not in COMPOSE.read_text()
    assert "network_mode: host" not in COMPOSE.read_text()
    assert "privileged: true" not in COMPOSE.read_text()
    assert service["environment"]["GH_TOKEN_FILE"] == "/config/gh-token"
    assert service["environment"]["REPO"] == "/workspace"
    assert service["volumes"][1].endswith(":/config:ro")
    policy = load_policy(ROOT)
    assert (
        int(service["environment"]["SYNC_INTERVAL_SECONDS"])
        == policy.sync.poll_interval_seconds
    )
    assert service["logging"]["options"]["max-size"] == "10m"
    assert "healthcheck" in service


def test_sync_dockerfile_pins_the_base_and_drops_root():
    text = DOCKERFILE.read_text()
    assert "FROM python:3.12-slim@sha256:" in text
    assert "USER 1000:1000" in text
    assert "docker.sock" not in text
    assert "--privileged" not in text
    assert "GH_TOKEN" not in text  # never baked into a layer
    assert "pip install" in text
    assert "PYTHONPATH=/workspace/src" in text


def test_sync_entrypoint_runs_one_fixed_command_and_reads_the_token(tmp_path):
    fake_python = tmp_path / "python"
    fake_python.write_text(
        "#!/bin/sh\n"
        'echo "ARGS:$@" >> "$FAKE_LOG"\n'
        'echo "TOKEN:${GH_TOKEN:-}" >> "$FAKE_LOG"\n'
    )
    fake_python.chmod(0o755)
    token = tmp_path / "gh-token"
    token.write_text("read-only-token\n")
    log = tmp_path / "calls.log"
    env = {
        **os.environ,
        "PATH": f"{tmp_path}:{os.environ['PATH']}",
        "REPO": str(tmp_path),
        "GH_TOKEN_FILE": str(token),
        "FAKE_LOG": str(log),
    }
    proc = subprocess.run(
        [str(ENTRYPOINT), "--once"], env=env, capture_output=True, text=True
    )
    assert proc.returncode == 0, proc.stderr
    calls = log.read_text()
    assert "ARGS:-m econ.cli dev sync-pr --all --repo" in calls
    assert "TOKEN:read-only-token" in calls


def test_sync_entrypoint_is_executable():
    assert ENTRYPOINT.stat().st_mode & 0o111


def test_compose_config_is_valid_when_docker_is_available():
    if shutil.which("docker") is None:
        return
    proc = subprocess.run(
        ["docker", "compose", "-f", str(COMPOSE), "config"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    assert proc.returncode == 0, proc.stderr
    assert "dev-sync" in proc.stdout
