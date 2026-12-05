from __future__ import annotations

from datetime import date

import pytest

from econ import sources
from econ.config import SeriesSpec


class _Response:
    def __init__(self, status_code: int, payload: object = None, text: str = "") -> None:
        self.status_code = status_code
        self._payload = payload
        self.text = text

    def json(self) -> object:
        return self._payload


NOT_FOUND = (
    '{"erro":{"statusCode":404,"detail":"br.gov.bcb.pec.sgs.comum.excecoes.'
    'SGSNegocioException: Value(s) not found"}}'
)


def _spec() -> SeriesSpec:
    return SeriesSpec(
        series_id="debt_gdp",
        description="test",
        source="sgs",
        freq="M",
        unit="%",
        start="2006-12-01",
        release_lag_days=30,
        code=13762,
    )


def test_sgs_window_without_values_is_empty_not_an_error(monkeypatch):
    """SGS answers 404 'Value(s) not found' for a window holding no observation.

    A 20-year window that starts after the last published month is empty, so
    the fetch must keep the earlier windows' rows instead of failing.
    """
    calls: list[str] = []

    def fake_get(url, params, timeout):
        calls.append(params["dataInicial"])
        if params["dataInicial"] == "01/12/2026":
            return _Response(404, text=NOT_FOUND)
        return _Response(200, [{"data": "01/10/2026", "valor": "77.1"}])

    monkeypatch.setattr(sources.SESSION, "get", fake_get)
    monkeypatch.setattr(sources.time, "sleep", lambda s: None)
    df = sources.fetch_sgs(_spec(), date(2026, 12, 5))
    assert calls == ["01/12/2006", "01/12/2026"]
    assert df["ref_date"].tolist() == [date(2026, 10, 1)]
    assert df["value"].tolist() == [77.1]


def test_sgs_other_errors_still_fail(monkeypatch):
    monkeypatch.setattr(
        sources.SESSION, "get", lambda url, params, timeout: _Response(500, text="boom")
    )
    monkeypatch.setattr(sources.time, "sleep", lambda s: None)
    with pytest.raises(RuntimeError, match="HTTP 500"):
        sources.fetch_sgs(_spec(), date(2026, 12, 5))
