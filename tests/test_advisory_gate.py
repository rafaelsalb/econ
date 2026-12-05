"""metrics_gate.json follows the mechanical defect list. run_agent is stubbed."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pandas as pd

from econ import loop, sandbox
from econ.diagnostics import Defect


def _row(target: str, horizon: int, *, primary: bool = True, satellite: bool = False) -> dict:
    # Scores that pass every threshold, so only the defect list can fail a cell.
    return {
        "target": target, "horizon": horizon, "primary": primary, "satellite": satellite,
        "theil_u": 0.8, "mz_slope_p": 0.9, "focus_ratio": 0.9, "dm_focus_p": 0.5,
    }


def _d5(severity: str, target: str, horizon: int, rule: str | None = None) -> Defect:
    evidence = {"target": target, "horizon": horizon}
    if rule:
        evidence["rule"] = rule
    return Defect("D5", severity, "x", evidence)


METRICS = pd.DataFrame(
    [
        _row("ipca_12m", 6),
        _row("ipca_12m", 12),
        _row("gdp_qq", 1),
        _row("gdp_qq", 4),
        _row("selic", 1, satellite=True),
        _row("usdbrl", 1, primary=False),
    ]
)


def _gate(defects: list[Defect], tmp_path, monkeypatch) -> dict[tuple[str, int], bool]:
    def _no_agent(*args, **kwargs):
        return SimpleNamespace(exit_code=1, audit_path="a", stdout=lambda: "", stderr=lambda: "")

    monkeypatch.setattr(sandbox, "run_agent", _no_agent)
    loop._run_advisory("new_keynesian", {}, "hash", tmp_path, defects, METRICS, "run", 1, "R1")
    gate = json.loads((tmp_path / "advisory" / "metrics_gate.json").read_text())
    return {(c["target"], c["horizon"]): c["pass"] for c in gate}


def test_cells_fail_exactly_on_blocking_defects(tmp_path, monkeypatch):
    defects = [
        _d5("high", "ipca_12m", 12, "core"),
        _d5("medium", "gdp_qq", 1, "aux"),
        _d5("medium", "ipca_12m", 6),  # recorded, not blocking
        _d5("high", "usdbrl", 1, "nested"),  # blocking, outside the primary cells
        _d5("high", "selic", 1, "core"),  # satellite cells are never reported
    ]
    assert _gate(defects, tmp_path, monkeypatch) == {
        ("ipca_12m", 6): True,
        ("ipca_12m", 12): False,
        ("gdp_qq", 1): False,
        ("gdp_qq", 4): True,
        ("usdbrl", 1): False,
    }


def test_clean_defect_list_passes_every_cell(tmp_path, monkeypatch):
    gate = _gate([], tmp_path, monkeypatch)
    assert gate == {
        ("ipca_12m", 6): True,
        ("ipca_12m", 12): True,
        ("gdp_qq", 1): True,
        ("gdp_qq", 4): True,
    }
