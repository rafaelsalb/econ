from __future__ import annotations

from datetime import date

import pytest
from fastapi.testclient import TestClient

from econ import web
from econ.ingest import load_observations
from econ.vintage import Panel

ORIGIN = date(2019, 12, 31)
SERIES = "focus_ipca_annual"


@pytest.fixture(scope="module")
def panel():
    return Panel.build(ORIGIN, load_observations())


@pytest.mark.parametrize("accessor", ["latest", "monthly", "daily"])
def test_flattening_a_multi_year_series_is_refused(panel, accessor):
    with pytest.raises(ValueError, match="reference year"):
        getattr(panel, accessor)(SERIES)


def test_values_are_keyed_by_reference_year(panel):
    survey, values = panel.latest_by_year(SERIES)
    assert survey.date() <= ORIGIN
    assert values[2019] == pytest.approx(4.09, abs=0.005)
    assert sorted(values) == [2019, 2020, 2021, 2022, 2023]


def test_data_page_shows_one_value_per_reference_year():
    response = TestClient(web.create_app()).get(
        "/data", params={"origin": str(ORIGIN), "series": SERIES}
    )
    assert response.status_code == 200
    for year in range(2019, 2024):
        assert response.text.count(f"<td>reference year {year}</td>") == 1
