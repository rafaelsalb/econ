from __future__ import annotations

import pandas as pd
from fastapi.testclient import TestClient

from econ import web


def _forecast(model: str) -> pd.DataFrame:
    return pd.DataFrame(
        [{"model_id": model, "target": "selic", "horizon": 1, "run_id": model,
          "produced_at": "2026-01-01T00:00:00", "point": 1.0}]
    )


def test_files_are_read_once_until_they_change(tmp_path, monkeypatch):
    forecasts = tmp_path / "registry" / "forecasts"
    (forecasts / "run_id=a").mkdir(parents=True)
    (forecasts / "run_id=a" / "part.parquet").write_bytes(b"a")
    reads = []

    def read():
        names = sorted(p.parent.name[-1] for p in forecasts.glob("run_id=*/part.parquet"))
        reads.append(names)
        return pd.concat([_forecast(f"model_{n}") for n in names], ignore_index=True)

    monkeypatch.setattr(web, "REGISTRY", tmp_path / "registry")
    monkeypatch.setattr(web, "read_forecasts", read)
    client = TestClient(web.create_app())

    client.get("/forecasts")
    client.get("/forecasts")
    assert len(reads) == 1

    (forecasts / "run_id=b").mkdir()
    (forecasts / "run_id=b" / "part.parquet").write_bytes(b"b")
    assert "model_b" in client.get("/forecasts").text
    assert len(reads) == 2


def test_observations_are_read_once(tmp_path, monkeypatch):
    path = tmp_path / "observations.parquet"
    path.write_bytes(b"1")
    reads = []
    real = web.load_observations()
    monkeypatch.setattr(web, "OBSERVATIONS", path)
    monkeypatch.setattr(web, "load_observations", lambda: reads.append(1) or real)
    client = TestClient(web.create_app())

    assert client.get("/data").status_code == 200
    client.get("/data")
    assert len(reads) == 1

    path.write_bytes(b"22")
    client.get("/data")
    assert len(reads) == 2
