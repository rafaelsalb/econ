"""Deterministic data provenance notes from the curated manifest and series catalog.

Read-only: no network, no model, no writes. Every series is a pseudo-vintage because
release_date = period_end + catalog release_lag_days, not a revision archive.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from . import config
from .config import SeriesSpec, load_catalog

HEADER = (
    "# Data provenance: pseudo-vintages, not a revision archive",
    "release_date = period_end + catalog release_lag_days (calendar approximation, docs/DATA.md)",
)
SINGLE_VINTAGE_GAP = "single pseudo-vintage, no revision history"
NOT_ASSESSED = "completeness not assessed"
NONE_BY_COUNT = "none found by row count"
DAILY_TOLERANCE_DAYS = 31


def _ordinal(iso: str, freq: str) -> int:
    d = date.fromisoformat(iso)
    return d.year * 12 + d.month - 1 if freq == "M" else d.year * 4 + (d.month - 1) // 3


def _late_start(first: str, want: str, freq: str) -> bool:
    if freq == "D":  # business-day offsets (e.g. 03-01 -> 03-05) are natural, not gaps
        return (date.fromisoformat(first) - date.fromisoformat(want)).days > DAILY_TOLERANCE_DAYS
    return _ordinal(first, freq) > _ordinal(want, freq)


def _gaps(m: dict | None, spec: SeriesSpec | None) -> list[str]:
    if spec is None:
        return ["not in catalog"]
    if m is None:
        return ["not in manifest"]
    gaps = []
    if len(m["vintages"]) == 1:
        gaps.append(SINGLE_VINTAGE_GAP)
    if _late_start(m["min_ref"], spec.start, spec.freq):
        gaps.append(f"history starts {m['min_ref']}, catalog start {spec.start}")
    # Period-count checks apply to calendar M/Q series only; daily and Focus series
    # carry several rows per reference date, so a row count proves nothing there.
    # Even for M/Q a matching count is not proof: a duplicate can hide a hole.
    if spec.freq in ("M", "Q"):
        expected = _ordinal(m["max_ref"], spec.freq) - _ordinal(m["min_ref"], spec.freq) + 1
        if m["rows"] != expected:
            gaps.append(f"rows {m['rows']} != {expected} periods")
    else:
        gaps.append(NOT_ASSESSED)
    return gaps


def render(manifest: dict, catalog: dict[str, SeriesSpec]) -> str:
    lines = [*HEADER]
    lines.append(
        f"manifest: {manifest['file']} sha256={manifest['sha256']} rows={manifest['rows']}"
    )
    lines.append("")
    for sid in sorted(set(manifest["series"]) | set(catalog)):
        m = manifest["series"].get(sid)
        spec = catalog.get(sid)
        source = (m or {}).get("source") or (spec.source if spec else "?")
        freq = spec.freq if spec else "?"
        lag = f"{spec.release_lag_days}d" if spec else "?"
        if m:
            coverage = f"{m['min_ref']}..{m['max_ref']} rows={m['rows']}"
            vintages = str(len(m["vintages"]))
        else:
            coverage, vintages = "n/a", "n/a"
        gaps = "; ".join(_gaps(m, spec)) or NONE_BY_COUNT
        lines.append(
            f"{sid} | {source} | {freq} | lag={lag} | {coverage} | "
            f"pseudo-vintages={vintages} | gaps: {gaps}"
        )
    return "\n".join(lines)


def provenance_text(manifest_path: Path | None = None, catalog_path: Path | None = None) -> str:
    manifest = json.loads((manifest_path or config.CURATED / "manifest.json").read_text())
    return render(manifest, load_catalog(catalog_path))
