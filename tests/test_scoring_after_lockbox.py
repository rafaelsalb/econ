"""A newer lockbox run must not hide the validation runs from scoring."""

from __future__ import annotations

from argparse import Namespace

import pandas as pd

from econ import cli, config, ensemble

MODELS = ["random_walk", "focus_consensus", "monetarist"]


def _run(run_id: str, produced_at: str, first_origin: str, point: float) -> pd.DataFrame:
    rows = []
    for end in pd.date_range(first_origin, periods=12, freq="ME"):
        for model in MODELS:
            rows.append(
                {
                    "model_id": model,
                    "school": model,
                    "target": "ipca_m",
                    "horizon": 0,
                    "origin_date": end.date(),
                    "ref_date": end.date(),
                    "point": point,
                    "anchor": 0.0,
                    "notes": "",
                    "run_id": run_id,
                    "produced_at": produced_at,
                }
            )
    return pd.DataFrame(rows)


def _registry() -> pd.DataFrame:
    return pd.concat(
        [
            _run("validation", "2026-01-01T00:00:00", "2018-01-31", 0.5),
            _run("lockbox", "2026-02-01T00:00:00", "2021-01-31", 9.0),
        ],
        ignore_index=True,
    )


def _score(monkeypatch, *, lockbox: bool) -> pd.DataFrame:
    written = []
    monkeypatch.setattr(cli, "read_forecasts", _registry)
    # Never touch the tracked eval/ directory.
    monkeypatch.setattr(cli, "write_outputs", lambda metrics, _: written.append(metrics))
    cli.cmd_score(Namespace(run_id=None, lockbox=lockbox, unseal_reason=None))
    return written[0]


def test_score_uses_the_latest_run_inside_the_validation_window(monkeypatch):
    metrics = _score(monkeypatch, lockbox=False)

    assert set(metrics["model_id"]) == set(MODELS)
    assert metrics["max_ref_date"].max().year == 2018


def test_score_through_the_lockbox_still_picks_the_newest_run(monkeypatch, tmp_path):
    # Selection logic only: use a registry whose lockbox was never sealed.
    monkeypatch.setattr(config, "REGISTRY", tmp_path)
    metrics = _score(monkeypatch, lockbox=True)

    assert metrics["max_ref_date"].max().year == 2021


def test_ensemble_uses_the_latest_run_inside_the_validation_window(monkeypatch):
    monkeypatch.setattr(ensemble, "read_forecasts", _registry)

    info = ensemble.build_ensembles_and_report(write=False)

    # 12 validation origins for each of the school and combined, equal and perf.
    assert info["n_ensemble_rows"] == 48
