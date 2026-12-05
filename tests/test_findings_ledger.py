"""The append-only findings ledger. Every test uses a temporary ledger path."""

from __future__ import annotations

import json
import sys

import pytest

from econ import cli, findings


def _defect(ident: str = "f1", **over) -> dict:
    base = {
        "id": ident,
        "code": "D3",
        "severity": "high",
        "claim": "A realized outcome reaches the forecast.",
        "file": "in/src/models/new_keynesian.py",
        "line": 42,
        "check": "grep realized in/src/models/new_keynesian.py",
    }
    base.update(over)
    return base


def _result(**over) -> dict:
    base = {
        "role": "critic_fidelity",
        "defects": [_defect("f1"), _defect("f2", code="D7", claim="Wrong sign.")],
        "recommendation": "revise",
        "reasoning": "one paragraph",
    }
    base.update(over)
    return base


@pytest.fixture
def paths(tmp_path):
    result = tmp_path / "result.json"
    result.write_text(json.dumps(_result()))
    return result, tmp_path / "findings" / "ledger.jsonl"


def _lines(ledger) -> list[dict]:
    return [json.loads(line) for line in ledger.read_text().splitlines()]


def test_add_appends_one_finding_per_defect(paths):
    result, ledger = paths
    ids = findings.add(result, ledger)
    assert len(ids) == 2 and len(set(ids)) == 2
    lines = _lines(ledger)
    assert [e["kind"] for e in lines] == ["finding", "finding"]
    assert [e["finding_id"] for e in lines] == ids
    assert [e["defect"] for e in lines] == _result()["defects"]
    assert {e["role"] for e in lines} == {"critic_fidelity"}


def test_add_refuses_invalid_results_and_writes_nothing(paths, tmp_path):
    _, ledger = paths
    bad = [
        _result(recommendation="maybe"),
        _result(defects=[_defect(code="D9")]),
        _result(defects=[_defect(severity="critical")]),
        _result(defects=[_defect(file="/etc/passwd")]),
        _result(defects=[_defect("same"), _defect("same", claim="other")]),
        _result(reasoning=""),
        ["not", "an", "object"],
    ]
    for i, payload in enumerate(bad):
        path = tmp_path / f"bad{i}.json"
        path.write_text(json.dumps(payload))
        with pytest.raises(findings.FindingError, match="invalid result"):
            findings.add(path, ledger)
    garbage = tmp_path / "garbage.json"
    garbage.write_text("{not json")
    with pytest.raises(findings.FindingError, match="not valid JSON"):
        findings.add(garbage, ledger)
    with pytest.raises(findings.FindingError, match="cannot read"):
        findings.add(tmp_path / "absent.json", ledger)
    assert not ledger.exists()


def test_add_skips_defects_already_in_the_ledger(paths, tmp_path):
    result, ledger = paths
    first = findings.add(result, ledger)
    before = ledger.read_bytes()
    assert findings.add(result, ledger) == []
    assert ledger.read_bytes() == before
    more = tmp_path / "more.json"
    more.write_text(json.dumps(_result(defects=[_defect("f1"), _defect("f3", line=7)])))
    added = findings.add(more, ledger)
    assert len(added) == 1 and added[0] not in first
    assert ledger.read_bytes().startswith(before)


def test_decide_appends_and_never_rewrites_earlier_lines(paths):
    result, ledger = paths
    ident = findings.add(result, ledger)[0]
    before = ledger.read_bytes()
    findings.decide(ident, "deferred", "need the vintage check", ledger)
    after = ledger.read_bytes()
    assert after.startswith(before) and len(after) > len(before)
    last = _lines(ledger)[-1]
    assert last["kind"] == "decision" and last["decision"] == "deferred"
    assert last["reason"] == "need the vintage check"
    findings.decide(ident, "confirmed", "vintage checked", ledger)
    assert ledger.read_bytes().startswith(after)
    rows = {row["finding_id"]: row for row in findings.status_table(ledger)}
    assert (rows[ident]["status"], rows[ident]["reason"]) == ("confirmed", "vintage checked")


def test_decide_refuses_bad_input_and_writes_nothing(paths):
    result, ledger = paths
    ident = findings.add(result, ledger)[0]
    before = ledger.read_bytes()
    with pytest.raises(findings.FindingError, match="decision must be"):
        findings.decide(ident, "accepted", "ok", ledger)
    with pytest.raises(findings.FindingError, match="non-empty reason"):
        findings.decide(ident, "rejected", "   ", ledger)
    with pytest.raises(findings.FindingError, match="no finding"):
        findings.decide("missing", "rejected", "why", ledger)
    assert ledger.read_bytes() == before


def test_status_table_is_pending_by_default(paths):
    result, ledger = paths
    ids = findings.add(result, ledger)
    rows = findings.status_table(ledger)
    assert [row["finding_id"] for row in rows] == ids
    assert rows[0] == {
        "finding_id": ids[0],
        "role": "critic_fidelity",
        "code": "D3",
        "severity": "high",
        "claim": "A realized outcome reaches the forecast.",
        "status": "pending",
        "reason": "",
    }


def test_corrupt_ledger_line_is_an_error(paths):
    result, ledger = paths
    findings.add(result, ledger)
    with ledger.open("a") as fh:
        fh.write("{half a line\n")
    with pytest.raises(findings.FindingError, match="corrupt ledger line"):
        findings.status_table(ledger)


def test_cli_round_trip(paths, monkeypatch, capsys):
    result, ledger = paths

    def run(*argv):
        monkeypatch.setattr(sys, "argv", ["econ", "findings", *argv, "--ledger", str(ledger)])
        cli.main()
        return capsys.readouterr().out

    ids = run("add", str(result)).split()
    assert len(ids) == 2
    assert run("decide", ids[0], "--decision", "rejected", "--reason", "sign error").split() == [
        ids[0],
        "rejected",
    ]
    listed = [json.loads(line) for line in run("list").splitlines()]
    assert [(row["finding_id"], row["status"]) for row in listed] == [
        (ids[0], "rejected"),
        (ids[1], "pending"),
    ]
    with pytest.raises(SystemExit) as exc:
        run("decide", "nope", "--decision", "confirmed", "--reason", "x")
    assert exc.value.code == 1
