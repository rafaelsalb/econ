from __future__ import annotations

import json
from pathlib import Path

from econ.dev.artifacts import write_json
from econ.dev.review import (
    build_review_packet,
    canonical_sha256,
    load_review_packet,
    parse_diff,
    route_channel,
    write_review_packet,
)

from dev_support import default_policy, demo_task

CLEAN_DIFF = """diff --git a/src/econ/feature.py
--- a/src/econ/feature.py
+++ b/src/econ/feature.py
@@ -1 +1,2 @@
+import random
 def add(a, b):
diff --git a/tests/test_feature.py b/tests/test_feature.py
--- a/tests/test_feature.py
+++ b/tests/test_feature.py
@@ -1,2 +1,3 @@
 def test_add():
-    assert add(2, 3) == 5
+    assert add(2, 3) == 6
+    # pytest.mark.skip
"""

DIFF = """diff --git a/src/econ/dev/pipeline.py b/src/econ/dev/pipeline.py
--- a/src/econ/dev/pipeline.py
+++ b/src/econ/dev/pipeline.py
@@ -1,2 +1,4 @@
 def existing():
     return 1
+def public_api():
+    return 2
diff --git a/src/econ/feature.py b/src/econ/feature.py
--- a/src/econ/feature.py
+++ b/src/econ/feature.py
@@ -1 +1,2 @@
+import random
 def add(a, b):
diff --git a/tests/test_feature.py b/tests/test_feature.py
--- a/tests/test_feature.py
+++ b/tests/test_feature.py
@@ -1,2 +1,3 @@
 def test_add():
-    assert add(2, 3) == 5
+    assert add(2, 3) == 6
+    # pytest.mark.skip
diff --git a/pyproject.toml b/pyproject.toml
--- a/pyproject.toml
+++ b/pyproject.toml
@@ -1 +1,2 @@
 [project]
+version = "9.9.9"
"""


def _gate(
    name: str,
    ok: bool,
    detail: str = "",
    *,
    evidence: dict | None = None,
    blocking: bool = True,
    human_required: bool = False,
) -> dict:
    return {
        "name": name,
        "ok": ok,
        "detail": detail or name,
        "blocking": blocking,
        "human_required": human_required,
        "evidence": evidence or {},
        "duration_s": 0.0,
    }


def _report(stage: str, gates: list[dict]) -> dict:
    return {
        "stage": stage,
        "ok": all(gate["ok"] for gate in gates),
        "auto_merge_ok": all(gate["ok"] for gate in gates)
        and not any(gate["human_required"] for gate in gates),
        "human_required": [
            gate["name"] for gate in gates if gate["human_required"]
        ],
        "gates": gates,
    }


def _run_dir(tmp_path: Path, *, diff: str = DIFF, split: bool = True) -> Path:
    run_dir = tmp_path / "runs" / "dev" / "tasks" / "DEV-0001"
    (run_dir / "out").mkdir(parents=True)
    (run_dir / "patch.diff").write_text(diff)
    (run_dir / "task.sha256").write_text("a" * 64 + "\n")
    write_json(
        run_dir / "decision.json",
        {
            "task_id": "DEV-0001",
            "status": "escalated",
            "commit": "c" * 40,
            "reviews": [],
            "verifier": {"verdict": "pass", "checks": []},
            "science_guard": {"verdict": "clear", "checks": []},
        },
    )
    pre = _report(
        "pre",
        [
            _gate(
                "protected",
                True,
                "protected paths touched: src/econ/dev/pipeline.py "
                "(risk-3 auto-merge enabled)",
                evidence={"paths": ["src/econ/dev/pipeline.py"]},
                blocking=False,
            ),
            _gate(
                "size",
                False,
                "364 changed lines > 320",
                evidence={
                    "files": 4,
                    "lines": 364,
                    "added": 360,
                    "deleted": 4,
                    "limit_files": 25,
                    "limit_lines": 320,
                    "over_lines": 44,
                    "over_files": 0,
                },
            ),
            _gate("secrets", True, "no secret-like strings"),
        ],
    )
    post = _report(
        "post",
        [
            _gate(
                "coverage_delta",
                False,
                "coverage dropped on: src/econ/feature.py (-1.50)",
                evidence={
                    "sources": ["src/econ/feature.py"],
                    "rows": [
                        {
                            "file": "src/econ/feature.py",
                            "base_pct": 90.0,
                            "patch_pct": 88.5,
                            "delta": -1.5,
                        }
                    ],
                },
                blocking=False,
                human_required=True,
            ),
            _gate("lockbox", True, "lockbox unchanged"),
            _gate("registry_append_only", True, "registry changes are append-only"),
        ],
    )
    write_json(run_dir / "gates-pre.json", pre)
    write_json(run_dir / "gates-post.json", post)
    write_json(
        run_dir / "out" / "review-1-1.json",
        {
            "role": "reviewer",
            "verdict": "approve",
            "findings": [],
        },
    )
    write_json(
        run_dir / "out" / "review-1-2.json",
        {
            "role": "reviewer",
            "verdict": "changes_requested" if split else "approve",
            "findings": [
                {
                    "severity": "major",
                    "file": "src/econ/feature.py",
                    "line": 1,
                    "issue": "random import makes the function nondeterministic",
                    "suggestion": "inject the value",
                }
            ]
            if split
            else [],
        },
    )
    write_json(
        run_dir / "out" / "verifier.json",
        {"role": "verifier", "verdict": "pass", "checks": ["acceptance"]},
    )
    write_json(
        run_dir / "out" / "science_guard.json",
        {"role": "science_guard", "verdict": "clear", "checks": ["lockbox"]},
    )
    return run_dir


def _packet(tmp_path: Path, *, split: bool = True, diff: str = DIFF):
    task = demo_task(risk=2)
    run_dir = _run_dir(tmp_path, diff=diff, split=split)
    return task, run_dir, build_review_packet(
        task, run_dir, policy=default_policy()
    )


def test_packet_facts_match_the_recorded_artifacts(tmp_path):
    task, run_dir, packet = _packet(tmp_path)
    assert packet["task_id"] == "DEV-0001"
    assert packet["risk"] == 2
    assert packet["commit"] == "c" * 40
    assert packet["diff"]["files"] == 4
    assert packet["diff"]["added"] == 6
    assert packet["diff"]["deleted"] == 1
    assert "src/econ/dev/pipeline.py" in packet["diff"]["changed_files"]
    assert packet["gates"]["pre"]["ok"] is False
    assert packet["gates"]["post"]["ok"] is False
    assert packet["reviews"][0]["role"] == "reviewer"
    assert packet["reviews"][1]["role"] == "reviewer_alt"
    assert packet["verifier"]["verdict"] == "pass"
    assert packet["science_guard"]["verdict"] == "clear"
    assert len(packet["evidence_hash"]) == 64
    assert packet["rollback"] == "revert " + "c" * 40


def test_attention_points_cover_protected_size_coverage_and_split(tmp_path):
    _, _, packet = _packet(tmp_path)
    points = packet["attention_points"]
    severities = {(point["severity"], point["reason"]) for point in points}
    reasons = " ".join(point["reason"] for point in points)
    assert any(
        point["severity"] == "blocker"
        and point["file"] == "src/econ/dev/pipeline.py"
        for point in points
    )
    assert "size" in reasons
    assert "coverage" in reasons
    assert "reviewer split" in reasons
    assert "dependency change" in reasons
    assert "new public API" in reasons
    assert "nondeterminism" in reasons
    assert "test skipped" in reasons
    assert "assertion removed" in reasons
    assert packet["waivers"]
    assert {waiver["gate"] for waiver in packet["waivers"]} == {
        "size",
        "coverage_delta",
    }
    assert packet["channel"] == "pr"
    assert packet["proposed_decision"] == "merge_with_waiver"
    assert severities


def test_evidence_hash_is_stable_across_timestamps_and_changes_with_the_diff(
    tmp_path,
):
    task, run_dir, first = _packet(tmp_path)
    # A timestamp or duration elsewhere in the artifacts must not move the hash.
    decision = json.loads((run_dir / "decision.json").read_text())
    decision["finished_at"] = "2099-01-01T00:00:00+00:00"
    decision["duration_s"] = 999
    write_json(run_dir / "decision.json", decision)
    (run_dir / "gates-pre.json").write_text(
        json.dumps(
            {
                **json.loads((run_dir / "gates-pre.json").read_text()),
                "generated_at": "2099-01-01T00:00:00+00:00",
            }
        )
    )
    second = build_review_packet(task, run_dir, policy=default_policy())
    assert second["evidence_hash"] == first["evidence_hash"]

    changed = DIFF.replace('version = "9.9.9"', 'version = "9.9.10"')
    third = build_review_packet(task, run_dir, policy=default_policy())
    assert third["evidence_hash"] == first["evidence_hash"]
    (run_dir / "patch.diff").write_text(changed)
    fourth = build_review_packet(task, run_dir, policy=default_policy())
    assert fourth["evidence_hash"] != first["evidence_hash"]


def test_evidence_hash_changes_with_a_gate_verdict(tmp_path):
    task, run_dir, first = _packet(tmp_path)
    post = json.loads((run_dir / "gates-post.json").read_text())
    post["gates"][0]["ok"] = True
    post["gates"][0]["human_required"] = False
    post["ok"] = True
    write_json(run_dir / "gates-post.json", post)
    second = build_review_packet(task, run_dir, policy=default_policy())
    assert second["evidence_hash"] != first["evidence_hash"]


def test_route_channel_uses_policy_not_prose(tmp_path):
    task, run_dir, packet = _packet(tmp_path)
    policy = default_policy()
    assert route_channel(task, packet, policy) == "pr"
    # A packet loaded from disk has no private helper keys; routing must still
    # see the coverage drop and waiver.
    public = write_review_packet(run_dir, packet)
    assert route_channel(task, public, policy) == "pr"

    task = demo_task(risk=2)
    run_dir = _run_dir(tmp_path / "clean", split=False, diff=CLEAN_DIFF)
    gates = [
        _gate("protected", True, evidence={"paths": []}),
        _gate("critical_paths", True, evidence={"paths": []}),
        _gate("size", True, evidence={"lines": 10, "limit_lines": 400}),
    ]
    write_json(run_dir / "gates-pre.json", _report("pre", gates))
    write_json(
        run_dir / "gates-post.json",
        _report("post", [_gate("coverage_delta", True, blocking=False)]),
    )
    clean = build_review_packet(task, run_dir, policy=policy)
    assert clean["waivers"] == []
    assert route_channel(task, clean, policy) == "local"

    risk3 = task.model_copy(update={"risk": 3})
    assert policy.auto_merge.risk_3_merge == "pr"
    assert route_channel(risk3, clean, policy) == "pr"


def test_write_packet_round_trips_without_private_keys(tmp_path):
    _, run_dir, packet = _packet(tmp_path)
    public = write_review_packet(run_dir, packet)
    assert "_gates_by_name" not in public
    loaded = load_review_packet(run_dir)
    assert loaded["evidence_hash"] == packet["evidence_hash"]
    markdown = (run_dir / "review-packet.md").read_text()
    assert "Review packet" in markdown
    assert packet["evidence_hash"] in markdown
    assert (run_dir / "review-packet.json").exists()


def test_parse_diff_counts_and_line_numbers():
    files = {entry["file"]: entry for entry in parse_diff(DIFF)}
    assert files["src/econ/feature.py"]["added"] == [(1, "import random")]
    assert files["tests/test_feature.py"]["added_lines"] == 2
    assert files["tests/test_feature.py"]["deleted_lines"] == 1
    assert canonical_sha256({"b": 1, "a": 2}) == canonical_sha256({"a": 2, "b": 1})
