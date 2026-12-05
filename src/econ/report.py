from __future__ import annotations

from datetime import date

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from . import config, plotting
from .backtest import model_registry
from .ingest import load_observations
from .models.base import Forecast
from .narrative import school_summary
from .utils import last_weekday
from .vintage import Panel

def _terminal_variant(model_id: str) -> str:
    """The rung each school's recorded decision ended on (R1 if none)."""
    import json

    path = config.SPECS / f"{model_id}.decision.json"
    if path.exists():
        return json.loads(path.read_text()).get("terminal", {}).get("variant", "R1")
    return "R1"


def _instances():
    from .backtest import SCHOOL_MODELS

    out = {}
    for name, cls in model_registry().items():
        if name.endswith("_restricted"):
            continue
        out[name] = cls(variant=_terminal_variant(name)) if name in SCHOOL_MODELS else cls()
    return out


def _latest_origin(obs: pd.DataFrame) -> date:
    last = pd.Timestamp(obs["ref_date"].max()).date()
    current = pd.Period(date.today(), "M")
    origin_month = current - 1 if pd.Period(last, "M") >= current else pd.Period(last, "M")
    return last_weekday(origin_month.end_time.date())


def collect_latest(obs: pd.DataFrame | None = None, origin: date | None = None):
    obs = obs if obs is not None else load_observations()
    origin = origin or _latest_origin(obs)
    panel = Panel.build(origin, obs)
    rows: list[dict] = []
    failures = []
    for name, model in _instances().items():
        try:
            fcs: list[Forecast] = model.forecast(panel)
        except Exception as exc:  # noqa: BLE001
            failures.append({"model": name, "error": f"{type(exc).__name__}: {exc}"})
            continue
        for f in fcs:
            rows.append(
                {
                    "model_id": name,
                    "target": f.target,
                    "horizon": f.horizon,
                    "ref_date": f.ref_date,
                    "point": f.point,
                }
            )
    return origin, pd.DataFrame(rows), failures


def _table(df: pd.DataFrame, target: str, horizons: list[int]) -> pd.DataFrame:
    sub = df[(df["target"] == target) & (df["horizon"].isin(horizons))]
    if sub.empty:
        return pd.DataFrame()
    return sub.pivot_table(index="model_id", columns="horizon", values="point")


PLOT_SPECS = [
    ("ipca_12m", [3, 6, 12]),
    ("gdp_qq", [0, 1, 2, 3, 4]),
    ("selic", [3, 6, 12]),
]


def _headline(df: pd.DataFrame) -> tuple[str, dict | None]:
    """The school furthest from the Focus consensus, in percentage points.

    Returns the title and the spot it cites, so the chart can label that spot.
    """
    best: dict | None = None
    for target, horizons in PLOT_SPECS:
        sub = df[(df["target"] == target) & (df["horizon"].isin(horizons))]
        wide = sub.pivot_table(index="horizon", columns="model_id", values="point")
        if "focus_consensus" not in wide:
            continue
        for school in [m for m in plotting.SCHOOLS if m in wide]:
            gap = (wide[school] - wide["focus_consensus"]).abs()
            if gap.notna().any() and (best is None or gap.max() > best["gap"]):
                h = int(gap.idxmax())
                best = {
                    "gap": float(gap.max()),
                    "school": school,
                    "target": target,
                    "horizon": h,
                    "value": float(wide.loc[h, school]),
                    "focus": float(wide.loc[h, "focus_consensus"]),
                    "ref": sub[sub["horizon"] == h]["ref_date"].iloc[0],
                }
    if best is None:
        return "Previsões mais recentes das escolas e das referências", None
    target = best["target"]
    text = (
        f"{plotting.label(best['school'])} é a escola mais distante do Focus: "
        f"{plotting.br_number(best['value'])}% contra {plotting.br_number(best['focus'])}% "
        f"{plotting.TARGET_IN[target]} {plotting.br_period(best['ref'], target)}"
    )
    return text, best


# A grey benchmark gets a direct label when its last point sits this far
# (as a share of the axis span) outside the range of the labelled lines.
OUTLIER_FRAC = 0.2


def _plot(df: pd.DataFrame, path, origin: date) -> None:
    """Small multiples of the latest forecasts: schools in colour against the Focus."""
    headline, spot = _headline(df)
    with plotting.style():
        fig, axes = plt.subplots(1, 3, figsize=(14, 5.6))
        fig.subplots_adjust(left=0.045, right=0.885, top=0.76, bottom=0.17, wspace=0.62)
        printed = []
        for (target, horizons), ax in zip(PLOT_SPECS, axes):
            plotting.panel_title(ax, plotting.TARGET_TITLES[target])
            sub = df[(df["target"] == target) & (df["horizon"].isin(horizons))]
            if sub.empty:
                ax.text(0.5, 0.5, "sem previsões", transform=ax.transAxes, ha="center",
                        color=plotting.PALETTE["muted"])
                continue
            focus_school = spot["school"] if spot and spot["target"] == target else None
            series = {m: g.sort_values("horizon") for m, g in sub.groupby("model_id")}
            context = [m for m in series
                       if m not in plotting.SCHOOL_COLORS and m != "focus_consensus"]
            for model in context:
                g = series[model]
                ax.plot(g["horizon"], g["point"], color=plotting.PALETTE["context"],
                        lw=1.1, zorder=1)
            if "focus_consensus" in series:
                g = series["focus_consensus"]
                ax.plot(g["horizon"], g["point"], color=plotting.PALETTE["text"], lw=1.8,
                        ls=(0, (4, 2)), zorder=3)
            for school, color in plotting.SCHOOL_COLORS.items():
                if school in series:
                    g = series[school]
                    lw = 3.2 if school == focus_school else 1.9
                    ax.plot(g["horizon"], g["point"], color=color, lw=lw,
                            zorder=6 if school == focus_school else 4)
                    ax.scatter(g["horizon"].iloc[-1:], g["point"].iloc[-1:], color=color,
                               s=22, zorder=7)
            if target == "gdp_qq":
                ax.axhline(0, color=plotting.PALETTE["context_dark"], lw=0.8, zorder=0)
            ax.yaxis.grid(True, zorder=0)
            ax.set_axisbelow(True)
            ax.yaxis.set_major_formatter(plotting.br_formatter(1))
            ref_dates = sub.groupby("horizon")["ref_date"].first().reindex(horizons).dropna()
            ax.set_xticks(list(ref_dates.index))
            ax.set_xticklabels([plotting.br_period(r, target, short=True) for r in ref_dates])
            ax.set_xlim(min(horizons) - 0.3, max(horizons) + 0.3)

            focal = [m for m in [*plotting.SCHOOL_COLORS, "focus_consensus"] if m in series]
            ends = {m: (float(series[m]["horizon"].iloc[-1]), float(series[m]["point"].iloc[-1]))
                    for m in [*focal, *context]}
            lo, hi = ax.get_ylim()
            focal_y = [ends[m][1] for m in focal] or [ends[m][1] for m in context]
            outliers = [
                m for m in context
                if ends[m][1] > max(focal_y) + OUTLIER_FRAC * (hi - lo)
                or ends[m][1] < min(focal_y) - OUTLIER_FRAC * (hi - lo)
            ]
            labelled = [*focal, *outliers]
            plotting.direct_labels(
                ax,
                {m: ends[m] for m in labelled},
                {m: f"{plotting.label(m)} {plotting.br_number(ends[m][1])}" for m in labelled},
                {m: plotting.SCHOOL_TEXT_COLORS.get(
                    m, plotting.PALETTE["text"] if m == "focus_consensus"
                    else plotting.PALETTE["muted"]) for m in labelled},
                bold={"focus_consensus", *([focus_school] if focus_school else [])},
            )
            if focus_school and spot["horizon"] != max(horizons):
                _mark_gap(ax, spot)
            last = sub[sub["horizon"] == max(horizons)]
            printed.append(last.assign(target=target)[["target", "horizon", "model_id", "point"]])

        plotting.header_footer(
            fig,
            headline,
            f"Previsões pontuais feitas em {plotting.br_date(origin)}. Escolas em cor; "
            "Focus (consenso de mercado) tracejado; referências estatísticas em cinza",
            plotting.SOURCE + "\nReferências em cinza: passeio aleatório, sazonal ingênuo, AR, "
            "BVAR e ponte IBC-Br. " + plotting.school_status_note(),
            left=0.045,
        )
        fig.savefig(path, dpi=300)
        plt.close(fig)
    if printed:
        print(pd.concat(printed).round(2).to_string(index=False))


def _mark_gap(ax, spot: dict) -> None:
    """Label the two values the title compares, where the end labels do not reach."""
    x, value, focus = spot["horizon"], spot["value"], spot["focus"]
    ax.vlines(x, min(value, focus), max(value, focus), color=plotting.PALETTE["context_dark"],
              lw=0.9, ls=(0, (1, 2)), zorder=2)
    ax.scatter([x], [focus], s=22, color=plotting.PALETTE["text"], zorder=7)
    ax.scatter([x], [value], s=22, color=plotting.SCHOOL_COLORS[spot["school"]], zorder=7)
    up = value > focus
    lo, hi = ax.get_ylim()
    room = 0.08 * (hi - lo)  # space for the outer label inside the axes
    ax.set_ylim(min(lo, min(value, focus) - room), max(hi, max(value, focus) + room))
    for y, text, color, above in [
        (value, plotting.br_number(value), plotting.SCHOOL_TEXT_COLORS[spot["school"]], up),
        (focus, f"Focus {plotting.br_number(focus)}", plotting.PALETTE["text"], not up),
    ]:
        ax.annotate(text, xy=(x, y), xytext=(6, 5 if above else -5), textcoords="offset points",
                    ha="left", va="bottom" if above else "top", fontsize=8.5,
                    fontweight="bold", color=color, zorder=8,
                    bbox=dict(fc="white", ec="none", pad=0.4))


def build_report() -> dict:
    obs = load_observations()
    origin, df, failures = collect_latest(obs)
    config.REPORTS.mkdir(parents=True, exist_ok=True)
    df.to_csv(config.REPORTS / "forecasts_latest.csv", index=False)
    _plot(df, config.REPORTS / "latest_forecasts.png", origin)

    score = pd.read_csv(config.EVAL / "scoreboard.csv") if (config.EVAL / "scoreboard.csv").exists() else pd.DataFrame()
    decisions = []
    for model_id in ["new_keynesian", "monetarist", "fiscal_ftpl", "pk_sfc"]:
        dec_path = config.SPECS / f"{model_id}.decision.json"
        if dec_path.exists():
            import json

            decisions.append(json.loads(dec_path.read_text()))

    lines = [
        "# Brazil macro model hub — monthly report",
        "",
        f"Origin: **{origin}** · data vintage: pseudo-real-time (release dates, no revision history)",
        "",
        "## Latest forecasts",
        "",
    ]
    for target, horizons, title in [
        ("ipca_12m", [3, 6, 12], "IPCA 12-month accumulated (%)"),
        ("gdp_qq", [0, 1, 2, 3, 4], "GDP q/q (%)"),
        ("selic", [3, 6, 12], "Selic target (%)"),
    ]:
        tab = _table(df, target, horizons)
        lines.append(f"### {title}")
        lines.append("")
        if tab.empty:
            lines.append("_No forecasts._")
        else:
            lines.append(tab.round(2).to_markdown())
        lines.append("")

    lines += ["## Validation scoreboard (primary cells)", ""]
    if score.empty:
        lines.append("_Run `econ score` first._")
    else:
        p = score[score["primary"]][
            ["model_id", "target", "horizon", "n", "rmse", "theil_u", "dm_p", "mz_slope_p", "rank"]
        ].copy()
        lines.append(p.round(3).to_markdown(index=False))
    lines.append("")

    lines += ["## School model status", ""]
    if decisions:
        for decision in decisions:
            t = decision["terminal"]
            lines.append(
                f"- **{decision['model_id']}**: `{t['status']}` after {t['round']} rounds "
                f"(variant {t['variant']}, run `{t['run_id']}`)."
            )
            lines.append(f"  - Reason: {t.get('reason', '')}.")
            if t["status"] == "REJECTED":
                lines.append(
                    "  - Shown for reference only; this is not a validated school forecast."
                )
    else:
        lines.append("_No loop decisions recorded yet._")
    lines.append("")
    terminals = {d["model_id"]: d["terminal"] for d in decisions}
    lines.append(
        f"{school_summary(terminals)} See `reports/final_report.md` for the "
        "cross-school ensemble, disagreement and lockbox."
    )
    lines.append("")

    lines += [
        "## Data and method notes",
        "",
        "- Vintage: observations are filtered by `release_date <= origin`; revision history is not available for most series, so this is pseudo-real-time.",
        "- Evaluation: final-vintage outcomes, joined only in the evaluator.",
        "- Lockbox 2020-01..2026-10 is sealed for model selection; see the one-time lockbox report.",
        "- The 12-month IPCA forecast is derived by compounding the monthly path.",
        f"- New Keynesian {terminals.get('new_keynesian', {}).get('variant', '—')} is the terminal variant; the Phase 2 schools are Monetarist, Fiscal/FTPL and PK-SFC.",
        "",
    ]
    if failures:
        lines += ["## Model failures at this origin", ""]
        for f in failures:
            lines.append(f"- `{f['model']}`: {f['error']}")
        lines.append("")

    (config.REPORTS / "monthly_report.md").write_text("\n".join(lines))
    return {"origin": str(origin), "rows": len(df), "failures": failures}
