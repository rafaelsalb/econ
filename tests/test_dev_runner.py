from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
import yaml

from econ.dev.pr_sync import (
    RUNNER_LABELS,
    runner_sync_command,
    validate_runner_labels,
)
from econ.dev.runner import parse_opencode_events

ROOT = Path(__file__).resolve().parents[1]
COMPOSE = ROOT / "docker-compose.runner.yml"
WORKFLOW = ROOT / ".github" / "workflows" / "dev-pr-sync.yml"
DOCKERFILE = ROOT / "docker" / "runner" / "Dockerfile"


def _workflow() -> dict:
    data = yaml.safe_load(WORKFLOW.read_text())
    # PyYAML resolves the `on` key as boolean True under YAML 1.1.
    return data.get("on", data.get(True))


def test_workflow_only_runs_on_a_merged_pull_request():
    triggers = _workflow()
    assert triggers["pull_request"]["types"] == ["closed"]
    assert "pull_request_target" not in WORKFLOW.read_text()
    jobs = yaml.safe_load(WORKFLOW.read_text())["jobs"]
    job = jobs["sync"]
    assert job["if"] == "github.event.pull_request.merged == true"
    assert job["runs-on"] == ["self-hosted", "linux", "x64", "econ-local"]
    commands = " ".join(
        str(step.get("run") or "") for step in job["steps"]
    )
    assert "sync-pr" in commands
    assert "dev-pr-sync" not in commands
    # No checkout of PR-head code is allowed in the runner job.
    assert all("actions/checkout" not in str(step) for step in job["steps"])
    assert "permissions" in yaml.safe_load(WORKFLOW.read_text())


def test_runner_compose_is_opt_in_and_hardened():
    data = yaml.safe_load(COMPOSE.read_text())
    service = data["services"]["runner"]
    assert service["profiles"] == ["runner"]
    assert service["restart"] == "unless-stopped"
    assert service["cap_drop"] == ["ALL"]
    assert any("no-new-privileges" in item for item in service["security_opt"])
    assert "/var/run/docker.sock" not in COMPOSE.read_text()
    assert "privileged: true" not in COMPOSE.read_text()
    assert "network_mode: host" not in COMPOSE.read_text()
    assert service["environment"]["RUNNER_LABELS"] == ",".join(RUNNER_LABELS)
    assert "runner-config:/actions-runner" in service["volumes"]
    assert "REPO_URL" in service["environment"]
    assert "RUNNER_TOKEN" in service["environment"]


def test_runner_dockerfile_is_pinned_and_non_root():
    text = DOCKERFILE.read_text()
    assert "FROM ghcr.io/actions/actions-runner@sha256:" in text
    assert "USER runner" in text
    assert "docker.sock" not in text
    assert "RUNNER_TOKEN" not in text


def test_runner_labels_require_the_econ_local_scope():
    assert validate_runner_labels(RUNNER_LABELS) == []
    assert any(
        "econ-local" in problem
        for problem in validate_runner_labels(["self-hosted", "linux", "x64"])
    )
    assert any(
        "wildcard" in problem
        for problem in validate_runner_labels(["self-hosted", "linux", "x64", "econ-local", "*"])
    )
    assert any(
        "duplicates" in problem
        for problem in validate_runner_labels(["self-hosted", "linux", "x64", "econ-local", "linux"])
    )


def test_runner_command_is_fixed_and_validates_the_pr_number():
    command = runner_sync_command(42)
    assert command == (
        "cd /workspace && python3 -m econ.cli dev sync-pr 42 --repo /workspace"
    )
    assert runner_sync_command(7, repo="/srv/econ") == (
        "cd /srv/econ && python3 -m econ.cli dev sync-pr 7 --repo /srv/econ"
    )
    with pytest.raises(ValueError):
        runner_sync_command(0)
    with pytest.raises(ValueError):
        runner_sync_command("42; rm -rf /")  # type: ignore[arg-type]


def test_runner_workflow_command_matches_the_fixed_builder():
    job = yaml.safe_load(WORKFLOW.read_text())["jobs"]["sync"]
    run = " ".join(str(step.get("run") or "") for step in job["steps"])
    assert "python3 -m econ.cli dev sync-pr" in run
    assert "--repo /workspace" in run
    # The PR number comes from the event env, never from prose interpolation.
    env = job["steps"][0]["env"]
    assert env["PR"] == "${{ github.event.pull_request.number }}"
    assert "GH_TOKEN" in env


def test_runner_compose_config_is_valid_when_docker_is_available():
    import shutil

    if shutil.which("docker") is None:
        return
    proc = subprocess.run(
        [
            "docker",
            "compose",
            "-f",
            str(COMPOSE),
            "--profile",
            "runner",
            "config",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    assert proc.returncode == 0, proc.stderr
    assert "runner" in proc.stdout


def test_nested_opencode_usage_is_counted_once():
    step = {
        "type": "step_finish",
        "tokens": 999,  # a top-level copy must not be added on top
        "part": {
            "cost": 0,
            "tokens": {
                "input": 100,
                "output": 20,
                "reasoning": 5,
                "cache": {"read": 7, "write": 3},
            },
        },
    }
    _, cost, tokens, steps = parse_opencode_events(json.dumps(step))
    assert (cost, tokens, steps) == (0.0, 135, 1)


def test_top_level_usage_still_counts():
    event = {"type": "usage", "cost": 0.5, "usage": {"input_tokens": 4, "output_tokens": 6}}
    _, cost, tokens, _ = parse_opencode_events(json.dumps(event))
    assert (cost, tokens) == (0.5, 10)
