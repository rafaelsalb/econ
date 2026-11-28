from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pandas as pd
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from .config import OBSERVATIONS, REGISTRY, load_catalog
from .ingest import load_observations
from .registry import read_forecasts
from .vintage import Panel

_templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
_templates.env.autoescape = True

_SVG_WIDTH = 640
_SVG_HEIGHT = 360


def _parse_origin(value: str) -> date:
    try:
        parsed = date.fromisoformat(value)
        if parsed.isoformat() != value:
            raise ValueError
        return parsed
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="origin must be YYYY-MM-DD") from exc


def _display_value(value: float) -> str:
    return f"{value:g}"


def _latest_forecasts(forecasts: pd.DataFrame) -> pd.DataFrame:
    if forecasts.empty:
        return forecasts.copy()

    ordered = forecasts.copy()
    registration_order = list(range(len(ordered)))
    ledger_path = REGISTRY / "runs.jsonl"
    if "run_id" in ordered.columns and ledger_path.is_file():
        registered_runs: dict[str, int] = {}
        with ledger_path.open() as ledger:
            for order, line in enumerate(ledger):
                run_id = json.loads(line).get("run_id")
                if run_id is not None:
                    registered_runs.setdefault(str(run_id), order)
        run_order = ordered["run_id"].astype(str).map(registered_runs)
        if registered_runs and run_order.notna().all():
            registration_order = (
                run_order.astype(int) * (len(ordered) + 1)
                + pd.Series(range(len(ordered))).to_numpy()
            ).tolist()
    ordered["_registration_order"] = registration_order
    ordered["_produced_at_order"] = pd.to_datetime(
        ordered["produced_at"], errors="coerce", utc=True
    )
    ordered = ordered.sort_values(
        ["_produced_at_order", "_registration_order"],
        kind="stable",
        na_position="first",
    )
    latest = ordered.drop_duplicates(
        ["model_id", "target", "horizon"], keep="last"
    ).sort_values("_registration_order", kind="stable")
    return latest.drop(columns=["_registration_order", "_produced_at_order"])


def _forecast_svg(forecasts: pd.DataFrame) -> str:
    empty_svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 360" '
        'role="img" aria-label="Forecast chart"></svg>'
    )
    if forecasts.empty or not {"horizon", "point"}.issubset(forecasts.columns):
        return empty_svg

    points = forecasts.copy()
    points["horizon"] = pd.to_numeric(points["horizon"], errors="coerce")
    points["point"] = pd.to_numeric(points["point"], errors="coerce")
    points = points.dropna(subset=["horizon", "point"]).sort_values("horizon")
    if points.empty:
        return empty_svg

    band = points.iloc[0:0]
    if {"q05", "q95"}.issubset(points.columns):
        points["q05"] = pd.to_numeric(points["q05"], errors="coerce")
        points["q95"] = pd.to_numeric(points["q95"], errors="coerce")
        band = points.dropna(subset=["q05", "q95"])
    if len(points) < 2:
        band = points.iloc[0:0]

    left, right, top, bottom = 50.0, 20.0, 20.0, 40.0
    x_min, x_max = float(points["horizon"].min()), float(points["horizon"].max())
    if x_min == x_max:
        x_min -= 0.5
        x_max += 0.5
    values = points["point"].tolist()
    if not band.empty:
        values.extend(band["q05"].tolist())
        values.extend(band["q95"].tolist())
    y_min, y_max = min(values), max(values)
    if y_min == y_max:
        padding = max(abs(y_min) * 0.05, 1.0)
        y_min -= padding
        y_max += padding

    plot_width = _SVG_WIDTH - left - right
    plot_height = _SVG_HEIGHT - top - bottom

    def coordinates(horizon: float, value: float) -> str:
        x = left + (horizon - x_min) / (x_max - x_min) * plot_width
        y = top + (y_max - value) / (y_max - y_min) * plot_height
        return f"{x:.1f},{y:.1f}"

    point_coords = " ".join(
        coordinates(float(row.horizon), float(row.point))
        for row in points.itertuples()
    )
    svg_parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 360" '
        'role="img" aria-label="Forecast chart">',
        f'<line x1="{left:g}" y1="{top:g}" x2="{left:g}" y2="{_SVG_HEIGHT - bottom:g}" '
        'stroke="currentColor"/>',
        f'<line x1="{left:g}" y1="{_SVG_HEIGHT - bottom:g}" '
        f'x2="{_SVG_WIDTH - right:g}" y2="{_SVG_HEIGHT - bottom:g}" '
        'stroke="currentColor"/>',
    ]
    if len(band) >= 2:
        lower = [
            coordinates(float(row.horizon), float(row.q05))
            for row in band.itertuples()
        ]
        upper = [
            coordinates(float(row.horizon), float(row.q95))
            for row in reversed(list(band.itertuples()))
        ]
        svg_parts.append(
            f'<polygon points="{" ".join(lower + upper)}" '
            'fill="steelblue" fill-opacity="0.2"/>'
        )
    svg_parts.extend(
        [
            f'<polyline points="{point_coords}" fill="none" '
            'stroke="steelblue" stroke-width="2"/>',
            f'<text x="{_SVG_WIDTH / 2:g}" y="{_SVG_HEIGHT - 8:g}" '
            'text-anchor="middle">Horizon</text>',
            "</svg>",
        ]
    )
    return "".join(svg_parts)


def _stamp(paths: list[Path]) -> tuple:
    out = []
    for path in paths:
        if path.exists():
            info = path.stat()
            out.append((str(path), info.st_mtime_ns, info.st_size))
    return tuple(out)


class _FileCache:
    """One loaded value, rebuilt when the files behind it change."""

    def __init__(self) -> None:
        self._stamp: tuple | None = None
        self._value: pd.DataFrame | None = None

    def get(self, paths: list[Path], load) -> pd.DataFrame:
        stamp = _stamp(paths)
        if self._value is None or stamp != self._stamp:
            self._value, self._stamp = load(), stamp
        return self._value


def create_app() -> FastAPI:
    web_app = FastAPI(title="Brazil macro data")
    observations_cache, forecasts_cache = _FileCache(), _FileCache()

    def cached_forecasts() -> pd.DataFrame:
        parts = sorted((REGISTRY / "forecasts").glob("run_id=*/part.parquet"))
        return forecasts_cache.get(
            [*parts, REGISTRY / "runs.jsonl"],
            lambda: _latest_forecasts(read_forecasts()),
        )

    @web_app.get("/", response_class=HTMLResponse)
    def home(request: Request) -> HTMLResponse:
        return _templates.TemplateResponse(
            request=request, name="index.html", context={}
        )

    @web_app.get("/forecasts", response_class=HTMLResponse)
    def forecasts_view(
        request: Request, model: str | None = None, target: str | None = None
    ) -> HTMLResponse:
        forecasts = cached_forecasts()
        models = list(dict.fromkeys(forecasts["model_id"].dropna().tolist()))
        targets = list(dict.fromkeys(forecasts["target"].dropna().tolist()))
        selected_model = model if model in models else (models[0] if models else None)
        selected_target = target if target in targets else (targets[0] if targets else None)

        chart_data = forecasts.iloc[0:0]
        if selected_model is not None and selected_target is not None:
            chart_data = forecasts.loc[
                (forecasts["model_id"] == selected_model)
                & (forecasts["target"] == selected_target)
            ]
        return _templates.TemplateResponse(
            request=request,
            name="forecasts.html",
            context={
                "forecasts": forecasts.to_dict(orient="records"),
                "forecast_columns": list(forecasts.columns),
                "models": models,
                "targets": targets,
                "selected_model": selected_model,
                "selected_target": selected_target,
                "chart_svg": _forecast_svg(chart_data),
            },
        )

    @web_app.get("/data", response_class=HTMLResponse)
    def data_view(
        request: Request, origin: str | None = None, series: str | None = None
    ) -> HTMLResponse:
        if origin is not None:
            as_of = _parse_origin(origin)

        observations = observations_cache.get([OBSERVATIONS], load_observations)
        if origin is None:
            if observations.empty:
                raise HTTPException(status_code=400, detail="no curated observations")
            as_of = _parse_origin(str(observations["release_date"].max())[:10])

        catalog = load_catalog()
        if series is None:
            series = next(
                (series_id for series_id, spec in catalog.items() if spec.freq == "M"),
                next(iter(catalog), None),
            )
        if series is None or series not in catalog:
            raise HTTPException(status_code=400, detail="unknown series")

        panel = Panel.build(as_of, observations)
        series_list = []
        for series_id, spec in catalog.items():
            try:
                if panel.has_reference_years(series_id):
                    survey, by_year = panel.latest_by_year(series_id)
                    period_text = str(survey.date())
                    value_text = ", ".join(
                        f"{year}: {_display_value(v)}" for year, v in sorted(by_year.items())
                    )
                else:
                    latest_period, latest_value = panel.latest(series_id)
                    period_text = str(latest_period)
                    value_text = _display_value(latest_value)
            except KeyError:
                period_text = value_text = "—"
            series_list.append(
                {
                    "id": series_id,
                    "description": spec.description,
                    "freq": spec.freq,
                    "latest_period": period_text,
                    "latest_value": value_text,
                }
            )

        selected_spec = catalog[series]
        try:
            if panel.has_reference_years(series):
                _, by_year = panel.latest_by_year(series)
                history = [
                    {"period": f"reference year {year}", "value": _display_value(v)}
                    for year, v in sorted(by_year.items())
                ]
            else:
                history_series = (
                    panel.quarterly(series)
                    if selected_spec.freq == "Q"
                    else panel.monthly(series)
                )
                history = [
                    {"period": str(period), "value": _display_value(value)}
                    for period, value in history_series.items()
                ]
        except KeyError:
            history = []

        return _templates.TemplateResponse(
            request=request,
            name="data.html",
            context={
                "origin": as_of.isoformat(),
                "series": series,
                "series_list": series_list,
                "selected_spec": selected_spec,
                "history": history,
            },
        )

    return web_app


app = create_app()
