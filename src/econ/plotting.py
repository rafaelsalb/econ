"""Shared chart style for the report figures.

Storytelling-with-data conventions: grey for context, a fixed Okabe-Ito colour
per school so a model keeps its colour in every panel and every chart, direct
labels instead of legends, and pt-BR text and number formatting.
"""

from __future__ import annotations

import json
import textwrap
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter

from . import config

PALETTE: dict[str, str] = {
    "text": "#222222",
    "muted": "#6E6E6E",
    "context": "#C7C7C7",
    "context_dark": "#8C8C8C",
    "spine": "#A6A6A6",
    "grid": "#E6E6E6",
}

SCHOOLS = ["new_keynesian", "monetarist", "fiscal_ftpl", "pk_sfc"]

# One colour per school, fixed by name; never by position in a groupby.
SCHOOL_COLORS: dict[str, str] = {
    "new_keynesian": "#0072B2",
    "monetarist": "#E69F00",
    "fiscal_ftpl": "#009E73",
    "pk_sfc": "#D55E00",
}

# Darker shades for label text: each passes WCAG AA (>= 4,5:1) on white.
SCHOOL_TEXT_COLORS: dict[str, str] = {
    "new_keynesian": "#0072B2",
    "monetarist": "#9C6C00",
    "fiscal_ftpl": "#008460",
    "pk_sfc": "#BF5400",
}

LABELS: dict[str, str] = {
    "new_keynesian": "Novo-keynesiana",
    "monetarist": "Monetarista",
    "fiscal_ftpl": "Fiscal (FTPL)",
    "pk_sfc": "Pós-keynesiana",
    "focus_consensus": "Focus",
    "random_walk": "Passeio aleatório",
    "seasonal_naive": "Sazonal ingênuo",
    "ar": "AR",
    "bvar": "BVAR",
    "ibc_bridge": "Ponte IBC-Br",
    "ensemble_school_equal": "Média das escolas",
    "ensemble_combined_equal": "Média c/ referências",
}

TARGET_TITLES: dict[str, str] = {
    "ipca_12m": "IPCA em 12 meses (%)",
    "gdp_qq": "PIB, variação trimestral (%)",
    "selic": "Selic (% a.a.)",
}

TARGET_NAMES: dict[str, str] = {
    "ipca_12m": "o IPCA em 12 meses",
    "gdp_qq": "o PIB trimestral",
    "selic": "a Selic",
}

# "... no PIB do 4º tri/26": the target with the preposition its period takes.
TARGET_IN: dict[str, str] = {
    "ipca_12m": "no IPCA em 12 meses de",
    "gdp_qq": "no PIB do",
    "selic": "na Selic de",
}

MONTHS = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]

SOURCE = (
    "Fonte: BCB e IBGE; previsões do hub de modelos. Pseudo-vintages: data de "
    "divulgação = fim do período + defasagem do catálogo, sem histórico de revisões."
)

RC: dict[str, object] = {
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "axes.edgecolor": PALETTE["spine"],
    "axes.linewidth": 0.8,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": False,
    "grid.color": PALETTE["grid"],
    "grid.linewidth": 0.7,
    "font.family": "sans-serif",
    "font.sans-serif": ["DejaVu Sans", "Liberation Sans", "Arial"],
    "font.size": 9.5,
    "text.color": PALETTE["text"],
    "axes.labelcolor": PALETTE["muted"],
    "xtick.color": PALETTE["muted"],
    "ytick.color": PALETTE["muted"],
    "xtick.major.size": 0,
    "ytick.major.size": 0,
    "legend.frameon": False,
    "savefig.dpi": 300,
    "savefig.facecolor": "white",
}


@contextmanager
def style() -> Iterator[None]:
    """The chart style, scoped so it does not leak into other matplotlib users."""
    with plt.rc_context(RC):
        yield


def br_number(value: float, decimals: int = 1) -> str:
    """pt-BR number: decimal comma, thousands dot, true minus sign, no "-0,0"."""
    text = f"{value:,.{decimals}f}"
    if text.startswith("-") and not any(c in "123456789" for c in text):
        text = text[1:]
    text = text.replace(",", "_").replace(".", ",").replace("_", ".")
    return "−" + text[1:] if text.startswith("-") else text


def br_formatter(decimals: int = 1) -> FuncFormatter:
    return FuncFormatter(lambda x, _: br_number(x, decimals))


def br_date(d: date | str | pd.Timestamp) -> str:
    return pd.Timestamp(d).strftime("%d/%m/%Y")


def br_period(d: date | str | pd.Timestamp, target: str, short: bool = False) -> str:
    """`dez/19` for monthly targets; `4º tri/19` (or `4T19` when short) for GDP."""
    ts = pd.Timestamp(d)
    yy = f"{ts.year % 100:02d}"
    if target == "gdp_qq":
        return f"{ts.quarter}T{yy}" if short else f"{ts.quarter}º tri/{yy}"
    return f"{MONTHS[ts.month - 1]}/{yy}"


def label(model_id: str) -> str:
    return LABELS.get(model_id, model_id)


def spread(values: dict[str, float], min_gap: float) -> dict[str, float]:
    """Label positions at least `min_gap` apart, each cluster centred on its data."""
    clusters: list[tuple[list[str], list[float]]] = []
    for key, y in sorted(values.items(), key=lambda kv: kv[1]):
        clusters.append(([key], [y]))
        while len(clusters) > 1:
            (ka, va), (kb, vb) = clusters[-2], clusters[-1]
            top_a = sum(va) / len(va) + min_gap * (len(va) - 1) / 2
            bottom_b = sum(vb) / len(vb) - min_gap * (len(vb) - 1) / 2
            if bottom_b - top_a >= min_gap:
                break
            clusters[-2:] = [(ka + kb, va + vb)]
    out: dict[str, float] = {}
    for keys, vals in clusters:
        start = sum(vals) / len(vals) - min_gap * (len(keys) - 1) / 2
        for i, key in enumerate(keys):
            out[key] = start + i * min_gap
    return out


def direct_labels(
    ax: Axes,
    points: dict[str, tuple[float, float]],
    texts: dict[str, str],
    colors: dict[str, str],
    dx_points: float = 8,
    gap_frac: float = 0.075,
    bold: set[str] | None = None,
    text_x: float | None = None,
) -> None:
    """Label each point to its right; labels that had to move get a leader line.

    With `text_x`, every label starts at that x (for markers dodged sideways).
    """
    lo, hi = ax.get_ylim()
    gap = (hi - lo) * gap_frac
    ys = spread({k: y for k, (_, y) in points.items()}, gap)
    for key, (x, y) in points.items():
        moved = abs(ys[key] - y) > gap * 0.05 or (text_x is not None and text_x != x)
        ax.annotate(
            texts[key],
            xy=(x, y),
            xytext=(x if text_x is None else text_x, ys[key]),
            textcoords=_offset_x(ax, dx_points),
            ha="left",
            va="center",
            fontsize=8.5,
            fontweight="bold" if bold and key in bold else "normal",
            color=colors[key],
            annotation_clip=False,
            bbox=dict(fc="white", ec="none", pad=0.4),
            arrowprops=(
                dict(
                    arrowstyle="-",
                    color=PALETTE["context_dark"],
                    lw=0.6,
                    relpos=(0.0, 0.5),
                    shrinkA=1,
                    shrinkB=3,
                )
                if moved
                else None
            ),
        )


def _offset_x(ax: Axes, dx_points: float):
    """Data y, data x shifted right by `dx_points`."""
    from matplotlib.transforms import ScaledTranslation, blended_transform_factory

    shifted = ax.transData + ScaledTranslation(dx_points / 72, 0, ax.figure.dpi_scale_trans)
    return blended_transform_factory(shifted, ax.transData)


def header_footer(fig: Figure, title: str, subtitle: str, footer: str, left: float) -> None:
    """Left-aligned title and subtitle on top, source footnote bottom-left."""
    title = textwrap.fill(title, 118)
    fig.text(left, 0.975, title, fontsize=13.5, fontweight="bold", ha="left", va="top",
             color=PALETTE["text"])
    fig.text(left, 0.905, subtitle, fontsize=10, ha="left", va="top", color=PALETTE["muted"])
    fig.text(left, 0.015, footer, fontsize=8, ha="left", va="bottom", color=PALETTE["muted"],
             linespacing=1.4)


def panel_title(ax: Axes, text: str) -> None:
    ax.set_title(text, loc="left", fontsize=10, fontweight="bold", color=PALETTE["text"], pad=10)


STATUS_PT: dict[str, tuple[str, str]] = {
    "REJECTED": ("foi rejeitada", "foram rejeitadas"),
    "UNESTIMABLE": ("não pôde ser estimada", "não puderam ser estimadas"),
    "PASS": ("foi aprovada", "foram aprovadas"),
}


def school_status_note() -> str:
    """What the decision files say about the schools, for the footnote."""
    statuses: dict[str, str] = {}
    for model_id in SCHOOLS:
        path = config.SPECS / f"{model_id}.decision.json"
        if path.exists():
            status = json.loads(path.read_text()).get("terminal", {}).get("status")
            statuses[model_id] = str(status)
    if not statuses:
        return "Nota: nenhuma decisão de validação registrada para as escolas."
    groups: dict[str, list[str]] = {}
    for model_id, status in statuses.items():
        groups.setdefault(status, []).append(model_id)
    parts = []
    for status, models in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        one, many = STATUS_PT.get(status, (f"ficou {status}", f"ficaram {status}"))
        if len(models) == len(statuses):
            parts.append(f"as {len(models)} escolas {many}")
        elif len(models) == 1:
            parts.append(f"a {label(models[0])} {one}")
        else:
            parts.append(f"{len(models)} escolas {many}")
    note = parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " e " + parts[-1]
    if "PASS" not in groups:
        note += "; as previsões aqui são apenas ilustrativas"
    return f"Nota: na validação 2010–2019, {note}."
