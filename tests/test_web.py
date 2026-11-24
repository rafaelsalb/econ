from __future__ import annotations

import sys
import re
from datetime import date
from types import SimpleNamespace
from xml.etree import ElementTree

import pandas as pd
from fastapi import FastAPI
from fastapi.testclient import TestClient

from econ import cli, web


def _observations() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "series_id": "monthly_a",
                "ref_date": date(2020, 1, 1),
                "period_end": date(2020, 1, 31),
                "release_date": date(2020, 2, 10),
                "vintage_date": date(2020, 2, 10),
                "value": 1.25,
                "freq": "M",
            },
            {
                "series_id": "monthly_a",
                "ref_date": date(2020, 2, 1),
                "period_end": date(2020, 2, 29),
                "release_date": date(2020, 3, 10),
                "vintage_date": date(2020, 3, 10),
                "value": 9.99,
                "freq": "M",
            },
            {
                "series_id": "quarterly",
                "ref_date": date(2020, 1, 1),
                "period_end": date(2020, 3, 31),
                "release_date": date(2020, 5, 30),
                "vintage_date": date(2020, 5, 30),
                "value": 7.5,
                "freq": "Q",
            },
            {
                "series_id": "quarterly",
                "ref_date": date(2020, 4, 1),
                "period_end": date(2020, 6, 30),
                "release_date": date(2020, 8, 30),
                "vintage_date": date(2020, 8, 30),
                "value": 8.5,
                "freq": "Q",
            },
        ]
    )


def _catalog() -> dict[str, SimpleNamespace]:
    return {
        "monthly_a": SimpleNamespace(freq="M", description="Monthly series", unit="percent"),
        "quarterly": SimpleNamespace(freq="Q", description="Quarterly series", unit="index"),
        "empty_m": SimpleNamespace(freq="M", description="No observations", unit="index"),
    }


def _forecasts() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "model_id": "<script>alert(1)</script>",
                "target": "IPCA",
                "horizon": 1,
                "produced_at": "2026-01-02T00:00:00",
                "point": 11.5,
                "q05": 9.5,
                "q95": 13.5,
            },
            {
                "model_id": "<script>alert(1)</script>",
                "target": "IPCA",
                "horizon": 1,
                "produced_at": "2026-01-01T00:00:00",
                "point": 100.0,
                "q05": 8.0,
                "q95": 12.0,
            },
            {
                "model_id": "<script>alert(1)</script>",
                "target": "IPCA",
                "horizon": 2,
                "produced_at": "2026-01-03T00:00:00",
                "point": 12.0,
                "q05": 10.0,
                "q95": 14.0,
            },
            {
                "model_id": "other",
                "target": "Selic",
                "horizon": 1,
                "produced_at": "2026-01-04T00:00:00",
                "point": 20.0,
                "q05": 18.0,
                "q95": 22.0,
            },
        ]
    )


def _client(monkeypatch) -> TestClient:
    monkeypatch.setattr(web, "load_observations", _observations)
    monkeypatch.setattr(web, "load_catalog", _catalog)
    return TestClient(web.create_app())


def test_app_factory_and_module_app():
    assert isinstance(web.create_app(), FastAPI)
    assert isinstance(web.app, FastAPI)


def test_home_links_to_data(monkeypatch):
    response = _client(monkeypatch).get("/")
    assert response.status_code == 200
    assert 'href="/data"' in response.text
    assert 'href="/forecasts"' in response.text


def test_data_filters_observations_as_of_origin(monkeypatch):
    response = _client(monkeypatch).get(
        "/data", params={"origin": "2020-02-15", "series": "monthly_a"}
    )
    assert response.status_code == 200
    assert "1.25" in response.text
    assert "9.99" not in response.text


def test_data_defaults_to_latest_release_date(monkeypatch):
    response = _client(monkeypatch).get("/data")
    assert response.status_code == 200
    assert "2020-08-30" in response.text
    assert "monthly_a" in response.text
    assert 'href="/forecasts"' in response.text


def test_data_shows_em_dash_when_series_has_no_visible_observations(monkeypatch):
    response = _client(monkeypatch).get(
        "/data", params={"origin": "2020-01-01", "series": "empty_m"}
    )
    assert response.status_code == 200
    assert "—" in response.text


def test_data_renders_quarterly_history(monkeypatch):
    response = _client(monkeypatch).get(
        "/data", params={"origin": "2020-06-01", "series": "quarterly"}
    )
    assert response.status_code == 200
    assert "2020Q1" in response.text
    assert "7.5" in response.text
    assert "8.5" not in response.text


def test_data_rejects_malformed_origin(monkeypatch):
    response = _client(monkeypatch).get("/data", params={"origin": "not-a-date"})
    assert response.status_code == 400


def test_data_rejects_unknown_series(monkeypatch):
    response = _client(monkeypatch).get("/data", params={"series": "missing"})
    assert response.status_code == 400


def test_forecasts_renders_latest_rows_and_inline_fan(monkeypatch):
    monkeypatch.setattr(web, "read_forecasts", _forecasts)

    response = TestClient(web.create_app()).get("/forecasts")

    assert response.status_code == 200
    assert "<td>11.5</td>" in response.text
    assert "<td>100.0</td>" not in response.text
    assert "<td>12.0</td>" in response.text
    assert "<td>20.0</td>" in response.text
    tbody = re.search(r"<tbody>(.*?)</tbody>", response.text, flags=re.DOTALL)
    assert tbody is not None
    assert tbody.group(1).count("<tr>") == 3
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in response.text
    assert "<script>alert(1)</script>" not in response.text
    assert "<svg" in response.text
    assert "<polyline" in response.text
    assert "<polygon" in response.text


def test_forecasts_ties_follow_registry_registration_order(monkeypatch, tmp_path):
    registry = tmp_path
    (registry / "runs.jsonl").write_text(
        '{"run_id":"z-run"}\n{"run_id":"a-run"}\n'
    )
    monkeypatch.setattr(web, "REGISTRY", registry, raising=False)
    # read_forecasts concatenates run files in run_id order, not ledger order.
    forecasts = pd.DataFrame(
        [
            {
                "model_id": "model",
                "target": "IPCA",
                "horizon": 1,
                "produced_at": "2026-01-02T00:00:00",
                "point": 2.0,
                "run_id": "a-run",
            },
            {
                "model_id": "model",
                "target": "IPCA",
                "horizon": 1,
                "produced_at": "2026-01-02T00:00:00",
                "point": 1.0,
                "run_id": "z-run",
            },
        ]
    )
    monkeypatch.setattr(web, "read_forecasts", lambda: forecasts)

    response = TestClient(web.create_app()).get("/forecasts")

    assert response.status_code == 200
    assert "<td>2.0</td>" in response.text
    assert "<td>1.0</td>" not in response.text


def test_forecasts_unknown_filters_fall_back_to_first_values(monkeypatch):
    monkeypatch.setattr(web, "read_forecasts", _forecasts)

    response = TestClient(web.create_app()).get(
        "/forecasts", params={"model": "missing", "target": "missing"}
    )

    assert response.status_code == 200
    assert 'value="&lt;script&gt;alert(1)&lt;/script&gt;" selected' in response.text
    assert 'value="IPCA" selected' in response.text
    assert "<polygon" in response.text


def test_forecasts_single_point_has_line_without_band(monkeypatch):
    monkeypatch.setattr(web, "read_forecasts", _forecasts)

    response = TestClient(web.create_app()).get(
        "/forecasts", params={"model": "other", "target": "Selic"}
    )

    assert response.status_code == 200
    assert "<polyline" in response.text
    assert "<polygon" not in response.text


def test_forecasts_without_quantiles_has_line_without_band(monkeypatch):
    forecasts = _forecasts()
    selected = forecasts["model_id"] == "<script>alert(1)</script>"
    forecasts.loc[selected, ["q05", "q95"]] = None
    monkeypatch.setattr(web, "read_forecasts", lambda: forecasts)

    response = TestClient(web.create_app()).get("/forecasts")

    assert response.status_code == 200
    assert "<polyline" in response.text
    assert "<polygon" not in response.text


def test_forecasts_empty_registry_renders_empty_table_and_svg(monkeypatch):
    empty = pd.DataFrame(
        columns=["model_id", "target", "horizon", "produced_at", "point", "q05", "q95"]
    )
    monkeypatch.setattr(web, "read_forecasts", lambda: empty)

    response = TestClient(web.create_app()).get("/forecasts")

    assert response.status_code == 200
    assert re.search(r"<tbody>\s*</tbody>", response.text)
    svg = re.search(r"(<svg\b.*?</svg>)", response.text, flags=re.DOTALL)
    assert svg is not None
    ElementTree.fromstring(svg.group(1))


def test_web_cli_parses_defaults_and_options(monkeypatch):
    parsed = []
    monkeypatch.setattr(cli, "cmd_web", lambda args: parsed.append(args))

    monkeypatch.setattr(sys, "argv", ["econ", "web"])
    cli.main()
    monkeypatch.setattr(sys, "argv", ["econ", "web", "--host", "0.0.0.0", "--port", "8123"])
    cli.main()

    assert [(args.host, args.port) for args in parsed] == [
        ("127.0.0.1", 8000),
        ("0.0.0.0", 8123),
    ]


def test_cmd_web_runs_uvicorn_with_configured_host_and_port(monkeypatch):
    calls = []
    monkeypatch.setitem(
        sys.modules,
        "uvicorn",
        SimpleNamespace(run=lambda app, **kwargs: calls.append((app, kwargs))),
    )

    cli.cmd_web(SimpleNamespace(host="localhost", port=9000))

    assert calls == [(web.app, {"host": "localhost", "port": 9000})]
