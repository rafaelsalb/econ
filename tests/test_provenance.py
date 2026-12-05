import sys

from econ import cli, provenance
from econ.config import SeriesSpec, load_catalog

SINGLE = provenance.SINGLE_VINTAGE_GAP
NOT_ASSESSED = provenance.NOT_ASSESSED


def _spec(sid, freq="M", start="2000-01-01", lag=10):
    return SeriesSpec(
        series_id=sid,
        description="",
        source="sgs",
        freq=freq,
        unit="",
        start=start,
        release_lag_days=lag,
    )


def _entry(min_ref, max_ref, rows, vintages=("2026-11-24",)):
    return {
        "rows": rows,
        "min_ref": min_ref,
        "max_ref": max_ref,
        "vintages": list(vintages),
        "source": "sgs",
    }


def _gaps_by_series(text):
    out = {}
    for line in text.splitlines():
        if " | gaps: " in line:
            out[line.split()[0]] = line.split(" | gaps: ")[1]
    return out


def test_real_inputs_cover_every_series():
    text = provenance.provenance_text()
    catalog = load_catalog()
    gaps = _gaps_by_series(text)
    assert set(gaps) == set(catalog)
    assert all("not in" not in g for g in gaps.values())
    assert "history starts 2001-11-07, catalog start 1994-01-01" in gaps["focus_ipca_12m"]
    assert text.startswith("# Data provenance: pseudo-vintages, not a revision archive")


def test_render_is_deterministic_and_sorted():
    manifest = {
        "file": "observations.parquet",
        "sha256": "abc",
        "rows": 3,
        "series": {
            "zeta": _entry("2000-01-01", "2000-03-01", 3),
            "alpha": _entry("2000-01-01", "2000-01-01", 1),
        },
    }
    catalog = {"zeta": _spec("zeta"), "alpha": _spec("alpha")}
    first = provenance.render(manifest, catalog)
    assert first == provenance.render(manifest, catalog)
    series = [line.split()[0] for line in first.splitlines() if " | gaps: " in line]
    assert series == ["alpha", "zeta"]


def test_gap_rules_on_synthetic_inputs():
    manifest = {
        "file": "observations.parquet",
        "sha256": "abc",
        "rows": 1,
        "series": {
            # Monthly, starts 2 months after catalog start, 4 rows over 4 periods.
            "late": _entry("2000-03-01", "2000-06-01", 4),
            # Monthly, 4 rows over 6 periods: two months missing.
            "holes": _entry("2000-01-01", "2000-06-01", 4),
            # Quarterly, complete, two vintages: no gap at all.
            "qtr": _entry("1996-01-01", "1996-10-01", 4, vintages=("2026-11-24", "2026-11-25")),
            # Daily: a 4-day business-day offset is tolerated; no period-count check.
            "daily": _entry("1999-03-05", "2026-11-24", 5),
            # Daily Focus-style series: default catalog start 1994, history from 2000.
            "focus": _entry("2000-01-03", "2026-11-19", 5),
            "extra": _entry("2000-01-01", "2000-01-01", 1),
        },
    }
    catalog = {
        "late": _spec("late"),
        "holes": _spec("holes"),
        "qtr": _spec("qtr", freq="Q", start="1996-01-01"),
        "daily": _spec("daily", freq="D", start="1999-03-01"),
        "focus": _spec("focus", freq="D", start="1994-01-01"),
        "absent": _spec("absent"),
    }
    gaps = _gaps_by_series(provenance.render(manifest, catalog))
    assert gaps["late"] == f"{SINGLE}; history starts 2000-03-01, catalog start 2000-01-01"
    assert gaps["holes"] == f"{SINGLE}; rows 4 != 6 periods"
    assert gaps["qtr"] == provenance.NONE_BY_COUNT
    assert gaps["daily"] == f"{SINGLE}; {NOT_ASSESSED}"
    assert gaps["focus"] == (
        f"{SINGLE}; history starts 2000-01-03, catalog start 1994-01-01; {NOT_ASSESSED}"
    )
    assert gaps["extra"] == "not in catalog"
    assert gaps["absent"] == "not in manifest"


def test_cli_prints_provenance(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["econ", "provenance"])
    cli.main()
    out = capsys.readouterr().out
    assert out.startswith("# Data provenance: pseudo-vintages")
    lag = load_catalog()["gdp_qq"].release_lag_days
    assert f"gdp_qq | sidra | Q | lag={lag}d |" in out
