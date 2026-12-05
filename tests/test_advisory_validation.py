"""Critic results are checked with the finding validator. run_agent is stubbed."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pandas as pd

from econ import loop, sandbox
from econ.diagnostics import Defect

DEFECT = {
    "id": "f1",
    "code": "D5",
    "severity": "high",
    "claim": "Core inflation misses at h=12.",
    "file": "in/defects.json",
    "line": None,
    "check": "read in/defects.json",
}
GOOD = {
    "role": "critic_fidelity",
    "defects": [DEFECT],
    "recommendation": "revise",
    "reasoning": "one paragraph",
}


def _metrics() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "target": "ipca_12m", "horizon": 12, "primary": True, "satellite": False,
                "theil_u": 0.9, "mz_slope_p": 0.5, "focus_ratio": 1.0, "dm_focus_p": 0.5,
            }
        ]
    )


def _advise(monkeypatch, tmp_path, results: dict[str, tuple[str | None, str]]):
    """Run the advisory pass; results maps role -> (result.json text or None, free text)."""

    def run_agent(role, run_id, inputs, packet):
        outbox = tmp_path / role / "outbox"
        outbox.mkdir(parents=True)
        body, text = results[role]
        if body is not None:
            (outbox / "result.json").write_text(body)
        stdout = tmp_path / role / "stdout.txt"
        stdout.write_text("")
        return SimpleNamespace(
            workspace=SimpleNamespace(outbox=outbox),
            exit_code=0,
            audit_path=tmp_path / role / "audit.json",
            stdout_path=stdout,
            text=text,
            stdout=lambda: "",
            stderr=lambda: "",
        )

    monkeypatch.setattr(sandbox, "run_agent", run_agent)
    defects = [Defect("D5", "high", "core fails", {"target": "ipca_12m", "horizon": 12})]
    before = [d.to_dict() for d in defects]
    decision = loop._decide(defects, 1, 3)
    out = tmp_path / "round-1"
    records = loop._run_advisory(
        "new_keynesian", {}, "hash", out, defects, _metrics(), "run", 1, "R1"
    )
    # The advisory pass never changes what the mechanical gate decides on.
    assert [d.to_dict() for d in defects] == before
    assert loop._decide(defects, 1, 3) == decision
    summary = json.loads((out / "advisory" / "summary.json").read_text())
    assert summary == records
    return {r["role"]: r for r in records}, out


def test_valid_result_is_ok(monkeypatch, tmp_path):
    adequacy = {**GOOD, "role": "critic_adequacy", "defects": []}
    records, out = _advise(
        monkeypatch,
        tmp_path,
        {
            "critic_fidelity": (json.dumps(GOOD), ""),
            "critic_adequacy": (json.dumps(adequacy), ""),
        },
    )
    assert records["critic_fidelity"]["status"] == "ok"
    assert records["critic_fidelity"]["n_defects"] == 1
    assert "problems" not in records["critic_fidelity"]
    assert json.loads((out / "advisory" / "critic_fidelity.json").read_text()) == GOOD
    assert records["critic_adequacy"]["n_defects"] == 0


def test_malformed_json_is_invalid(monkeypatch, tmp_path):
    records, out = _advise(
        monkeypatch,
        tmp_path,
        {
            "critic_fidelity": ("{not json", ""),
            "critic_adequacy": (json.dumps(GOOD), ""),
        },
    )
    rec = records["critic_fidelity"]
    assert rec["status"] == "invalid"
    assert rec["problems"][0].startswith("result: not valid JSON")
    assert not (out / "advisory" / "critic_fidelity.json").exists()
    assert (out / "advisory" / "critic_fidelity.invalid.txt").read_text() == "{not json"
    assert records["critic_adequacy"]["status"] == "ok"


def test_schema_violations_are_listed(monkeypatch, tmp_path):
    bad_defect = {**DEFECT, "code": "D9", "severity": "critical", "file": "/etc/passwd"}
    bad = {**GOOD, "defects": [bad_defect], "recommendation": "pass"}
    records, out = _advise(
        monkeypatch,
        tmp_path,
        {
            "critic_fidelity": (json.dumps(bad), ""),
            "critic_adequacy": (json.dumps(GOOD), ""),
        },
    )
    rec = records["critic_fidelity"]
    assert rec["status"] == "invalid"
    joined = "\n".join(rec["problems"])
    assert "defects[0].code" in joined
    assert "defects[0].severity" in joined
    assert "defects[0].file" in joined
    assert "result.recommendation" in joined
    assert not (out / "advisory" / "critic_fidelity.json").exists()


def test_missing_fields_are_invalid(monkeypatch, tmp_path):
    records, _ = _advise(
        monkeypatch,
        tmp_path,
        {
            "critic_fidelity": ("[1, 2]", ""),
            "critic_adequacy": ('{"defects": [], "recommendation": "uphold"}', ""),
        },
    )
    assert records["critic_fidelity"]["status"] == "invalid"
    assert records["critic_fidelity"]["problems"] == ["result: expected an object, got list"]
    assert records["critic_adequacy"]["status"] == "invalid"
    assert "result: missing field 'role'" in records["critic_adequacy"]["problems"]


def test_missing_result_without_text_is_missing(monkeypatch, tmp_path):
    records, _ = _advise(
        monkeypatch,
        tmp_path,
        {
            "critic_fidelity": (None, ""),
            "critic_adequacy": (json.dumps(GOOD), ""),
        },
    )
    rec = records["critic_fidelity"]
    assert rec["status"] == "missing"
    assert rec["problems"] == ["result.json missing and no text output"]


def test_missing_result_with_text_is_text_only(monkeypatch, tmp_path):
    records, out = _advise(
        monkeypatch,
        tmp_path,
        {
            "critic_fidelity": (None, "free-form critique"),
            "critic_adequacy": (json.dumps(GOOD), ""),
        },
    )
    rec = records["critic_fidelity"]
    assert rec["status"] == "text_only"
    assert rec["problems"] == ["result.json missing; free text kept"]
    assert (out / "advisory" / "critic_fidelity.md").read_text() == "free-form critique"
