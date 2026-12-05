from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from . import config, plotting
from .evaluate import attach_realized, evaluate
from .ingest import load_observations
from .narrative import school_summary
from .registry import read_forecasts, run_manifests

SCHOOLS = ["new_keynesian", "monetarist", "fiscal_ftpl", "pk_sfc"]
BENCHMARKS = [
    "random_walk",
    "seasonal_naive",
    "ar",
    "bvar",
    "ibc_bridge",
    "focus_consensus",
]
ALL_MODELS = SCHOOLS + BENCHMARKS
ENSEMBLE_IDS = [
    "ensemble_school_equal",
    "ensemble_school_perf",
    "ensemble_combined_equal",
    "ensemble_combined_perf",
]


def terminal_variants() -> dict[str, str]:
    """The variant each school's decision file names as terminal."""
    out = {}
    for model_id in SCHOOLS:
        path = config.SPECS / f"{model_id}.decision.json"
        if path.exists():
            terminal = json.loads(path.read_text()).get("terminal") or {}
            out[model_id] = terminal.get("variant", "R1")
    return out


def _is_official(manifest: dict | None, model_id: str, until: date, variant: str | None) -> bool:
    """Full window ending at `until`, the terminal variant, no other overrides."""
    if manifest is None:  # nothing in the ledger to judge it by
        return True
    run = manifest.get("config", {})
    lockbox = until >= date.fromisoformat(config.LOCKBOX_START)
    start = config.LOCKBOX_START if lockbox else config.VALIDATION_START
    if run.get("start") != start or run.get("end") != str(until):
        return False
    kwargs = dict((run.get("model_kwargs") or {}).get(model_id, {}))
    ran = kwargs.pop("variant", "R1")
    # The lockbox ran every model with its defaults, whatever the loop chose.
    return not kwargs and (variant is None or lockbox or ran == variant)


def latest_per_model(
    df: pd.DataFrame,
    until: date | None = None,
    *,
    manifests: dict[str, dict] | None = None,
    variants: dict[str, str] | None = None,
) -> pd.DataFrame:
    """Rows of each model's official run.

    With `until`, a run counts only if it covers the whole window ending there
    and ran the variant named in the model's decision file; the newest such run
    wins. Rows after `until` are dropped before choosing, or a lockbox run would
    win and then filter away.
    """
    if until is not None and not df.empty:
        df = df[pd.to_datetime(df["ref_date"]).dt.date <= until]
    if df.empty:
        return df
    meta = df[["model_id", "run_id", "produced_at"]].drop_duplicates().copy()
    if until is not None:
        manifests = run_manifests() if manifests is None else manifests
        variants = terminal_variants() if variants is None else variants
        keep = [
            _is_official(manifests.get(run_id), model_id, until, variants.get(model_id))
            for model_id, run_id in zip(meta["model_id"], meta["run_id"])
        ]
        meta = meta[keep]
        if meta.empty:
            return df.iloc[0:0]
    meta["produced_at"] = pd.to_datetime(meta["produced_at"])
    idx = meta.groupby("model_id")["produced_at"].idxmax()
    pairs = meta.loc[idx, ["model_id", "run_id"]]
    return df.merge(pairs, on=["model_id", "run_id"], how="inner").reset_index(drop=True)


def compute_weights(
    forecasts: pd.DataFrame,
    obs: pd.DataFrame,
    validation_end: date = date.fromisoformat(config.VALIDATION_END),
) -> dict:
    ev = evaluate(forecasts, obs, validation_end=validation_end)
    out: dict[str, dict[str, float]] = {}
    for prefix, ids in [("school", SCHOOLS), ("combined", ALL_MODELS)]:
        sub = ev[ev["model_id"].isin(ids)]
        for (target, horizon), g in sub.groupby(["target", "horizon"]):
            rmse = g.set_index("model_id")["rmse"].dropna()
            if rmse.empty:
                continue
            w = 1.0 / np.maximum(rmse.to_numpy(), 0.1) ** 2
            w = w / w.sum()
            out[f"{prefix}:{target}:{int(horizon)}"] = {
                model: float(weight) for model, weight in zip(rmse.index, w)
            }
    return out


# A model enters the performance weights once this many outcomes are known.
MIN_KNOWN_OUTCOMES = 12


def _known_on(frame: pd.DataFrame, obs: pd.DataFrame) -> pd.Series:
    """The date each row's outcome had been published."""
    published = {}
    for series, targets in [
        ("ipca_m", ("ipca_m", "ipca_12m")),
        ("gdp_qq", ("gdp_qq",)),
        ("selic_target", ("selic",)),
    ]:
        g = obs[obs["series_id"] == series]
        freq = "Q" if series == "gdp_qq" else "M"
        last = g.groupby(pd.PeriodIndex(pd.to_datetime(g["ref_date"]), freq=freq))[
            "release_date"
        ].max()
        for target in targets:
            published[target] = (freq, last.to_dict())
    return pd.Series(
        [
            published[target][1].get(pd.Period(ref, published[target][0]))
            for target, ref in zip(frame["target"], frame["ref_date"])
        ],
        index=frame.index,
    )


def expanding_weights(forecasts: pd.DataFrame, obs: pd.DataFrame) -> dict:
    """Inverse-MSE weights from the outcomes published by each origin.

    Keys are `prefix:target:horizon:origin`; an origin with too little history
    has no key and the ensemble weights its members equally.
    """
    scored = attach_realized(forecasts, obs).dropna(subset=["error"])
    scored = scored.assign(known=_known_on(scored, obs)).dropna(subset=["known"])
    out: dict[str, dict[str, float]] = {}
    for prefix, ids in [("school", SCHOOLS), ("combined", ALL_MODELS)]:
        members = scored[scored["model_id"].isin(ids)]
        origins = forecasts.groupby(["target", "horizon"])["origin_date"].unique()
        for (target, horizon), dates in origins.items():
            cell = members[(members["target"] == target) & (members["horizon"] == horizon)]
            for origin in dates:
                past = cell[(cell["known"] <= origin) & (cell["origin_date"] < origin)]
                stats = past.groupby("model_id")["error"].agg(
                    n="size", mse=lambda e: float(np.mean(np.square(e)))
                )
                stats = stats[stats["n"] >= MIN_KNOWN_OUTCOMES]
                if stats.empty:
                    continue
                w = 1.0 / np.maximum(stats["mse"].to_numpy(), 0.01)
                out[f"{prefix}:{target}:{int(horizon)}:{origin}"] = {
                    model: float(x) for model, x in zip(stats.index, w / w.sum())
                }
    return out


def build_ensembles(forecasts: pd.DataFrame, weights: dict) -> pd.DataFrame:
    rows = []
    for (target, horizon, origin), g in forecasts.groupby(
        ["target", "horizon", "origin_date"]
    ):
        for prefix, ids in [("school", SCHOOLS), ("combined", ALL_MODELS)]:
            sub = g[g["model_id"].isin(ids)].dropna(subset=["point"])
            if sub.empty:
                continue
            for weighting in ["equal", "perf"]:
                if weighting == "equal":
                    w = np.ones(len(sub))
                else:
                    key = f"{prefix}:{target}:{int(horizon)}"
                    wmap = weights.get(f"{key}:{origin}") or weights.get(key, {})
                    w = np.array([wmap.get(m, 0.0) for m in sub["model_id"]])
                    if w.sum() <= 0:
                        w = np.ones(len(sub))
                w = w / w.sum()
                anchors = sub["anchor"].fillna(0).to_numpy()
                rows.append(
                    {
                        "model_id": f"ensemble_{prefix}_{weighting}",
                        "school": "ensemble",
                        "target": target,
                        "horizon": int(horizon),
                        "origin_date": origin,
                        "ref_date": sub["ref_date"].iloc[0],
                        "point": float(np.average(sub["point"], weights=w)),
                        "anchor": float(np.average(anchors, weights=w)),
                        "notes": f"{prefix}_{weighting}",
                        "n_models": int(len(sub)),
                    }
                )
    return pd.DataFrame(rows)


def disagreement(forecasts: pd.DataFrame) -> pd.DataFrame:
    school = forecasts[forecasts["model_id"].isin(SCHOOLS)]
    out = []
    for (target, horizon, origin), g in school.groupby(
        ["target", "horizon", "origin_date"]
    ):
        vals = g["point"].dropna().to_numpy()
        if len(vals) < 2:
            continue
        out.append(
            {
                "target": target,
                "horizon": int(horizon),
                "origin_date": origin,
                "n_schools": int(len(vals)),
                "mean": float(np.mean(vals)),
                "std": float(np.std(vals, ddof=1)),
                "iqr": float(np.quantile(vals, 0.75) - np.quantile(vals, 0.25)),
            }
        )
    return pd.DataFrame(out)


FAN_SPECS = [("ipca_12m", 12), ("gdp_qq", 4), ("selic", 12)]
MEANS_X = 1.3
# School dots closer than this share of their range would overlap, so they are dodged.
DODGE_FRAC = 0.04
DODGE_STEP = 0.11


def _dodge(points: pd.Series) -> dict[str, float]:
    """Sideways offsets so school dots with near-equal values stay visible."""
    if points.empty:
        return {}
    tol = float(points.max() - points.min()) * DODGE_FRAC
    xs: dict[str, float] = {}
    group: list[str] = []
    ordered = points.sort_values()
    for model in ordered.index:
        if group and ordered[model] - ordered[group[-1]] > tol:
            xs.update(_spread_x(group))
            group = []
        group.append(model)
    xs.update(_spread_x(group))
    return xs


def _spread_x(group: list[str]) -> dict[str, float]:
    start = -DODGE_STEP * (len(group) - 1) / 2
    return {m: start + i * DODGE_STEP for i, m in enumerate(group)}


def _fan_chart(
    forecasts: pd.DataFrame,
    ensembles: pd.DataFrame,
    path: Path,
    obs: pd.DataFrame | None = None,
) -> None:
    """School dispersion at the last validation origin, against the outcome.

    The file keeps its historical name, fan_chart.png, which checks and docs cite.

    The outcome line is drawn only for reference dates inside the validation
    window, so a lockbox outcome never reaches the chart.
    """
    validation_end = date.fromisoformat(config.VALIDATION_END)
    cells = []
    for target, horizon in FAN_SPECS:
        cell = ensembles[(ensembles["target"] == target) & (ensembles["horizon"] == horizon)]
        origin = max(cell["origin_date"]) if not cell.empty else None
        cells.append((target, horizon, origin))
    origins = {o for *_, o in cells if o is not None}

    with plotting.style():
        fig, axes = plt.subplots(1, 3, figsize=(14, 5.9))
        fig.subplots_adjust(left=0.045, right=0.92, top=0.77, bottom=0.17, wspace=0.75)
        ranges: list[tuple[float, str, object]] = []
        misses: list[tuple[float, str, object, float, float, float, int]] = []
        printed = []
        for (target, horizon, origin), ax in zip(cells, axes):
            if origin is None:
                plotting.panel_title(ax, plotting.TARGET_TITLES[target])
                ax.text(0.5, 0.5, "sem previsões", transform=ax.transAxes, ha="center",
                        color=plotting.PALETTE["muted"])
                continue
            sub = forecasts[
                forecasts["model_id"].isin(SCHOOLS)
                & (forecasts["target"] == target)
                & (forecasts["horizon"] == horizon)
                & (forecasts["origin_date"] == origin)
            ].dropna(subset=["point"])
            points = sub.groupby("model_id")["point"].first()
            ref = sub["ref_date"].iloc[0] if not sub.empty else None
            title = plotting.TARGET_TITLES[target]
            if ref is not None:
                title += f" · {plotting.br_period(ref, target)}"
            if len(origins) > 1:
                title += f"\nprevisão de {plotting.br_date(origin)}"
            plotting.panel_title(ax, title)

            if len(points) >= 2:
                lo, hi = float(points.min()), float(points.max())
                ax.vlines(0, lo, hi, color=plotting.PALETTE["context"], lw=6, zorder=1,
                          capstyle="butt")
                ranges.append((hi - lo, target, ref))
            xs = _dodge(points)
            for school, value in points.items():
                ax.scatter([xs[school]], [value], s=60, color=plotting.SCHOOL_COLORS.get(school, "#000000"),
                           edgecolor="white", lw=0.8, zorder=3)

            ens = ensembles[
                (ensembles["target"] == target)
                & (ensembles["horizon"] == horizon)
                & (ensembles["origin_date"] == origin)
            ].groupby("model_id")["point"].first()
            ens_styles = {
                "ensemble_school_equal": dict(marker="D", s=46, color=plotting.PALETTE["text"]),
                "ensemble_combined_equal": dict(marker="D", s=46, facecolor="white",
                                                edgecolor=plotting.PALETTE["text"], lw=1.4),
            }
            for model, kw in ens_styles.items():
                if model in ens:
                    ax.scatter([MEANS_X], [ens[model]], zorder=3, **kw)

            realized = None
            if ref is not None and obs is not None and pd.Timestamp(ref).date() <= validation_end:
                joined = attach_realized(sub.iloc[:1], obs)["realized"].dropna()
                realized = float(joined.iloc[0]) if not joined.empty else None
            if realized is not None and len(points) >= 2:
                lo, hi = float(points.min()), float(points.max())
                if lo > realized or hi < realized:
                    misses.append((min(abs(lo - realized), abs(hi - realized)), target, ref,
                                   lo, hi, realized, len(points)))
            if realized is not None:
                ax.axhline(realized, color=plotting.PALETTE["text"], lw=1.0, zorder=2)

            ax.set_xlim(-0.3, 1.9)
            values = [*points, *ens.reindex(list(ens_styles)).dropna()]
            values += [realized] if realized is not None else []
            if not values:
                ax.text(0.5, 0.5, "sem previsões", transform=ax.transAxes, ha="center",
                        color=plotting.PALETTE["muted"])
                continue
            pad = (max(values) - min(values)) * 0.12 or 0.5
            ax.set_ylim(min(values) - pad, max(values) + pad)
            ax.yaxis.grid(True, zorder=0)
            ax.set_axisbelow(True)
            ax.yaxis.set_major_formatter(plotting.br_formatter(1))
            ax.set_xticks([0, MEANS_X])
            ax.set_xticklabels(["Escolas", "Médias"])

            plotting.direct_labels(
                ax,
                {m: (xs[m], float(v)) for m, v in points.items()},
                {m: f"{plotting.label(m)} {plotting.br_number(v)}" for m, v in points.items()},
                {m: plotting.SCHOOL_TEXT_COLORS.get(m, "#000000") for m in points.index},
                dx_points=9,
                text_x=max(xs.values(), default=0.0),
            )
            ens_present = [m for m in ens_styles if m in ens]
            plotting.direct_labels(
                ax,
                {m: (MEANS_X, float(ens[m])) for m in ens_present},
                {m: f"{plotting.label(m)} {plotting.br_number(ens[m])}" for m in ens_present},
                {m: plotting.PALETTE["text"] for m in ens_present},
                dx_points=9,
            )
            if realized is not None:
                ax.annotate(
                    f"Realizado {plotting.br_number(realized)}",
                    xy=(1, realized),
                    xycoords=ax.get_yaxis_transform(),
                    xytext=(0, 3),
                    textcoords="offset points",
                    ha="right",
                    va="bottom",
                    fontsize=8.5,
                    fontweight="bold",
                    color=plotting.PALETTE["text"],
                )
            printed.append(
                pd.Series({**points.to_dict(), **ens.to_dict(), "realized": realized}, name=target)
            )

        if misses:
            _, target, ref, lo, hi, realized, n = max(misses, key=lambda r: r[0])
            verb = "superestimaram" if lo > realized else "subestimaram"
            who = "Todas as escolas" if n == len(SCHOOLS) else f"As {n} escolas com previsão"
            headline = (
                f"{who} {verb} {plotting.TARGET_NAMES[target]} de "
                f"{plotting.br_period(ref, target)}: previram de {plotting.br_number(lo)}% a "
                f"{plotting.br_number(hi)}%, e o realizado foi {plotting.br_number(realized)}%"
            )
        elif ranges:
            spread_pp, target, ref = max(ranges, key=lambda r: r[0])
            headline = (
                f"Escolas divergiram em até {plotting.br_number(spread_pp)} p.p. sobre "
                f"{plotting.TARGET_NAMES[target]} de {plotting.br_period(ref, target)}"
            )
        else:
            headline = "Dispersão entre as escolas"
        when = (
            f"feitas em {plotting.br_date(next(iter(origins)))}"
            if len(origins) == 1
            else "na última origem de cada painel"
        )
        plotting.header_footer(
            fig,
            headline,
            f"Previsões das escolas {when}, 12 meses à frente (PIB: 4 trimestres), "
            "contra o valor realizado (linha preta)",
            plotting.SOURCE + "\nBarra cinza: amplitude entre as escolas. Médias simples, "
            "sem pesos; a média com referências inclui os modelos estatísticos e o Focus.\n"
            + plotting.school_status_note(),
            left=0.045,
        )
        fig.savefig(path, dpi=300)
        plt.close(fig)
    if printed:
        print(pd.DataFrame(printed).round(2).to_string())


def build_ensembles_and_report(
    validation_end: date = date.fromisoformat(config.VALIDATION_END),
    write: bool = True,
) -> dict:
    obs = load_observations()
    raw = read_forecasts()
    latest = latest_per_model(raw, until=validation_end)
    # Full-window weights are for use after the window; scoring inside it uses
    # only what each origin knew.
    weights = compute_weights(latest, obs, validation_end=validation_end)
    ens = build_ensembles(latest, expanding_weights(latest, obs))
    if ens.empty:
        raise RuntimeError("no ensemble forecasts produced")

    rw_focus = latest[latest["model_id"].isin(["random_walk", "focus_consensus"])]
    eval_fc = pd.concat([ens, rw_focus], ignore_index=True)
    ev = evaluate(eval_fc, obs, validation_end=validation_end)
    ens_ev = ev[ev["model_id"].isin(ENSEMBLE_IDS)].copy()
    ens_ev["method"] = np.where(
        ens_ev["model_id"].str.endswith("_perf"), "expanding-window", "equal"
    )
    dis = disagreement(latest)

    if write:
        config.EVAL.mkdir(parents=True, exist_ok=True)
        config.REPORTS.mkdir(parents=True, exist_ok=True)
        ens.to_parquet(config.EVAL / "ensemble_forecasts.parquet", index=False)
        ens_ev.to_csv(config.EVAL / "ensemble_scoreboard.csv", index=False)
        dis.to_csv(config.REPORTS / "disagreement.csv", index=False)
        weights_path = config.EVAL / "ensemble_weights.json"
        # The lockbox was run with these; once it is sealed they never change.
        if not (weights_path.exists() and (config.REGISTRY / "lockbox.json").exists()):
            weights_path.write_text(
                json.dumps(
                    {"validation_end": str(validation_end), "weights": weights},
                    indent=2,
                )
            )
        _fan_chart(latest, ens, config.REPORTS / "fan_chart.png", obs)

        lines = [
            "# Ensemble and disagreement — validation window",
            "",
            f"Validation end: {validation_end}. Performance rows use expanding-window",
            "weights from outcomes published by each origin. The weights listed below",
            "are fitted on the whole window, for use after it.",
            "",
            "## Ensemble scoreboard",
            "",
            ens_ev[
                ["model_id", "method", "target", "horizon", "n", "rmse", "theil_u", "mz_slope_p", "focus_ratio"]
            ].round(3).to_markdown(index=False),
            "",
            "## School weights fitted on the whole window",
            "",
        ]
        for key, w in weights.items():
            if key.startswith("school:"):
                lines.append(f"- **{key}**: " + ", ".join(f"{m}={v:.3f}" for m, v in w.items()))
        lines += [
            "",
            "## Disagreement (school dispersion)",
            "",
            dis.groupby(["target", "horizon"])["std"].mean().reset_index().round(3).to_markdown(index=False),
            "",
            school_summary(
                {
                    m: json.loads(path.read_text())["terminal"]
                    for m in SCHOOLS
                    if (path := config.SPECS / f"{m}.decision.json").exists()
                }
            ),
            "The ensemble is a diagnostic synthesis, not a validated forecast.",
            "",
        ]
        (config.REPORTS / "ensemble_report.md").write_text("\n".join(lines))
    return {
        "weights": weights,
        "n_ensemble_rows": int(len(ens)),
        "scoreboard": ens_ev,
        "disagreement": dis,
    }
