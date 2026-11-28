from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from . import config
from .config import load_catalog
from .sources import dump_raw, fetch
from .utils import month_end, quarter_end, sha256_file


def _period_end(ref: date, freq: str) -> date:
    if freq == "M":
        return month_end(ref)
    if freq == "Q":
        return quarter_end(ref)
    if freq == "A":
        return date(ref.year, 12, 31)
    return ref


def _release_date(period_end: date, lag_days: int) -> date:
    return period_end + timedelta(days=lag_days)


def apply_release_lags(obs: pd.DataFrame, specs: dict) -> pd.DataFrame:
    """Recompute release dates from the catalog, leaving values untouched."""
    out = obs.copy()
    out["release_date"] = [
        _release_date(end, specs[sid].release_lag_days)
        for sid, end in zip(out["series_id"], out["period_end"])
    ]
    return out


def rebuild_releases() -> dict:
    """Rewrite release dates in the curated file after a catalog lag change."""
    obs = load_observations()
    apply_release_lags(obs, load_catalog()).to_parquet(config.OBSERVATIONS, index=False)
    return write_manifest(obs)


COLUMNS = [
    "series_id",
    "ref_date",
    "period_end",
    "release_date",
    "vintage_date",
    "value",
    "source",
    "unit",
    "freq",
    "sa_flag",
    "extra",
]


def curate(sid: str, spec, df: pd.DataFrame, today: date) -> pd.DataFrame:
    """Attach the catalog metadata and pseudo-vintage dates to fetched rows."""
    if df.empty:
        raise RuntimeError(f"{sid}: no observations returned")
    df = df.copy()
    df["series_id"] = sid
    df["source"] = spec.source
    df["unit"] = spec.unit
    df["freq"] = spec.freq
    df["sa_flag"] = spec.sa == "official"
    df["vintage_date"] = today
    df["period_end"] = df["ref_date"].map(lambda d: _period_end(d, spec.freq))
    df["release_date"] = df["period_end"].map(
        lambda d: _release_date(d, spec.release_lag_days)
    )
    if "extra" not in df:
        df["extra"] = ""
    df["extra"] = df["extra"].fillna("")
    return df


def _finish(frames: list[pd.DataFrame]) -> pd.DataFrame:
    obs = pd.concat(frames, ignore_index=True)
    obs = obs.sort_values(["series_id", "ref_date", "extra"]).reset_index(drop=True)
    dup = obs.duplicated(subset=["series_id", "ref_date", "extra"]).sum()
    if dup:
        raise RuntimeError(f"duplicate observations: {dup}")
    return obs[COLUMNS]


def build() -> pd.DataFrame:
    specs = load_catalog()
    today = date.today()
    config.RAW.mkdir(parents=True, exist_ok=True)
    frames = []
    for sid, spec in specs.items():
        print(f"fetching {sid} ({spec.source})")
        df = curate(sid, spec, fetch(spec, today), today)
        dump_raw(spec, df, config.RAW / f"{sid}.json")
        frames.append(df)

    obs = _finish(frames)
    config.CURATED.mkdir(parents=True, exist_ok=True)
    obs.to_parquet(config.OBSERVATIONS, index=False)
    print(f"wrote {config.OBSERVATIONS} ({len(obs)} rows)")
    return obs


def add_series(series_ids: list[str], fetcher=fetch) -> pd.DataFrame:
    """Fetch only catalog series that the curated file does not have yet.

    Existing rows are left byte-for-byte as they were: a full `build` would
    re-pull every series and silently replace history with later revisions.
    """
    specs = load_catalog()
    obs = load_observations()
    present = set(obs["series_id"].unique())
    unknown = [s for s in series_ids if s not in specs]
    if unknown:
        raise ValueError(f"not in the catalog: {unknown}")
    already = [s for s in series_ids if s in present]
    if already:
        raise ValueError(f"already curated (use a full ingest to refresh): {already}")
    today = date.today()
    config.RAW.mkdir(parents=True, exist_ok=True)
    frames = [obs]
    for sid in series_ids:
        spec = specs[sid]
        print(f"fetching {sid} ({spec.source})")
        df = curate(sid, spec, fetcher(spec, today), today)
        dump_raw(spec, df, config.RAW / f"{sid}.json")
        frames.append(df)
    out = _finish(frames)
    out.to_parquet(config.OBSERVATIONS, index=False)
    print(f"wrote {config.OBSERVATIONS} ({len(out)} rows, +{len(out) - len(obs)})")
    return out


def append_new(fetcher=fetch, series_ids: list[str] | None = None) -> pd.DataFrame:
    """Add observations for periods the curated file does not have yet.

    For the forward ledger: a month-end filing needs data through the origin,
    but a full `build` would replace history with later revisions. Rows whose
    (series, period, reference year) already exist are never changed, so a
    revised past value is ignored and the historical record stays as filed.
    """
    specs = load_catalog()
    obs = load_observations()
    today = date.today()
    keys = set(zip(obs["series_id"], obs["ref_date"], obs["extra"].astype(str)))
    frames = [obs]
    for sid in series_ids or list(specs):
        spec = specs[sid]
        print(f"fetching {sid} ({spec.source})")
        df = curate(sid, spec, fetcher(spec, today), today)
        new = df[[(sid, r, str(e)) not in keys for r, e in zip(df["ref_date"], df["extra"])]]
        if not new.empty:
            frames.append(new)
    out = _finish(frames)
    out.to_parquet(config.OBSERVATIONS, index=False)
    print(f"wrote {config.OBSERVATIONS} ({len(out)} rows, +{len(out) - len(obs)})")
    return out


def missing_series() -> list[str]:
    """Catalog series that are not in the curated file."""
    present = set(load_observations()["series_id"].unique())
    return [sid for sid in load_catalog() if sid not in present]


def write_manifest(obs: pd.DataFrame) -> dict:
    manifest = {
        "file": str(config.OBSERVATIONS.name),
        "sha256": sha256_file(config.OBSERVATIONS),
        "rows": int(len(obs)),
        "series": {},
    }
    for sid, g in obs.groupby("series_id"):
        manifest["series"][sid] = {
            "rows": int(len(g)),
            "min_ref": str(g["ref_date"].min()),
            "max_ref": str(g["ref_date"].max()),
            "vintages": sorted({str(v) for v in g["vintage_date"].unique()}),
            "source": str(g["source"].iloc[0]),
        }
    config.CURATED.mkdir(parents=True, exist_ok=True)
    path = config.CURATED / "manifest.json"
    import json

    path.write_text(json.dumps(manifest, indent=2))
    return manifest


def load_observations(path: Path | None = None) -> pd.DataFrame:
    path = path or config.OBSERVATIONS
    df = pd.read_parquet(path)
    for col in ("ref_date", "period_end", "release_date", "vintage_date"):
        df[col] = pd.to_datetime(df[col]).dt.date
    return df


def main() -> None:
    obs = build()
    manifest = write_manifest(obs)
    print(f"data hash: {manifest['sha256']}")


if __name__ == "__main__":
    main()
