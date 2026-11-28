from __future__ import annotations

import json

import pandas as pd
import pytest

from econ import config, lockbox
from econ.narrative import interpretation, school_summary


def _decision(status, variant="R1"):
    return {"status": status, "variant": variant, "blocking": [{"message": "gap is wrong"}]}


SCHOOLS = {m: _decision("REJECTED") for m in
           ["new_keynesian", "monetarist", "fiscal_ftpl", "pk_sfc"]}


def _board(ratio, model="ensemble_combined_perf"):
    return pd.DataFrame(
        [{"model_id": model, "target": t, "horizon": 12, "focus_ratio": ratio,
          "primary": True, "n": 100, "rmse": 1.0, "theil_u": 0.9, "satellite": False}
         for t in ["ipca_12m", "selic"]]
    )


def test_school_sentence_follows_the_decisions():
    assert "All 4 school models are rejected" in school_summary(SCHOOLS)
    mixed = {**SCHOOLS, "monetarist": _decision("PASS")}
    text = school_summary(mixed)
    assert "All" not in text and "`monetarist` is `PASS`" in text


@pytest.mark.parametrize("ratio, expected", [(0.857, True), (1.2, False)])
def test_the_beats_focus_sentence_follows_the_scoreboard(ratio, expected):
    text = "\n".join(interpretation(SCHOOLS, _board(1.1), _board(ratio), _board(1.3), _board(ratio)))
    assert ("`ensemble_combined_perf` (0.857) beats Focus" in text) is expected
    assert ("No ensemble beats Focus on the lockbox for IPCA 12m h=12" in text) is not expected


def test_the_final_report_is_built_from_the_files(tmp_path, monkeypatch):
    for name in ("EVAL", "REPORTS", "SPECS"):
        path = tmp_path / name.lower()
        path.mkdir()
        monkeypatch.setattr(config, name, path)
    monkeypatch.setattr(lockbox, "LEDGER", tmp_path / "lockbox.json")
    (config.SPECS / "monetarist.decision.json").write_text(
        json.dumps({"terminal": _decision("PASS")})
    )
    _board(0.9).to_csv(config.EVAL / "scoreboard.csv", index=False)
    _board(0.9).to_csv(config.EVAL / "ensemble_scoreboard.csv", index=False)

    text = lockbox.build_final_report().read_text()

    assert "`monetarist` is `PASS`" in text
    assert "all `REJECTED`" not in text
    assert "(0.900) beats Focus on validation" in text
