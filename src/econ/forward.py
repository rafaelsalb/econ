"""The forward ledger (improvement plan A7): forecasts filed before outcomes exist.

The 2020-2026 lockbox has been read, so the only clean test left for a card
designed after it is time itself. On each month-end origin every model files
its forecasts here, from data visible at the origin, before any outcome is
published. Entries are append-only and hash-chained: each records the hash of
its forecasts file and of the previous entry, so a rewritten or back-dated
filing breaks `verify`.

One filing per origin. An origin more than `GRACE_DAYS` old needs a recorded
reason and is marked late; a future origin, or one inside the lockbox, is
refused. Scoring joins only outcomes after the lockbox.
"""

from __future__ import annotations

import json
import shutil
import tempfile
from datetime import date, datetime
from pathlib import Path

import pandas as pd

from . import config
from .ingest import load_observations
from .registry import FORECAST_COLUMNS, verify_data_hash
from .utils import code_hash, json_default, last_weekday, month_end, sha256_file, sha256_obj
from .vintage import Panel

GRACE_DAYS = 3
# A filing needs daily data (Selic, Focus) this close to the origin.
FRESHNESS_DAYS = 4
BENCHMARKS = ("random_walk", "seasonal_naive", "ar", "bvar", "ibc_bridge", "focus_consensus")


class ForwardError(RuntimeError):
    pass


def forward_dir() -> Path:
    return config.REGISTRY / "forward"


def ledger_path() -> Path:
    return forward_dir() / "ledger.jsonl"


def entries() -> list[dict]:
    path = ledger_path()
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def _terminal_variant(model_id: str) -> str:
    path = config.SPECS / f"{model_id}.decision.json"
    if path.exists():
        return json.loads(path.read_text()).get("terminal", {}).get("variant", "R1")
    return "R1"


def forward_models() -> dict[str, dict]:
    """Every benchmark, and each school with its restricted twin at the terminal rung."""
    from .backtest import EXTRA_CARDS, SCHOOL_MODELS

    out = {m: {} for m in BENCHMARKS}
    for school in SCHOOL_MODELS + EXTRA_CARDS:
        variant = _terminal_variant(school)
        out[school] = {"variant": variant}
        out[f"{school}_restricted"] = {"variant": variant}
    return out


def default_origin(today: date) -> date:
    """This month's origin if it has passed, else last month's."""
    this = last_weekday(month_end(today))
    if today >= this:
        return this
    first = today.replace(day=1)
    return last_weekday(month_end(date.fromordinal(first.toordinal() - 1)))


def _entry_hash(entry: dict) -> str:
    return sha256_obj({k: v for k, v in entry.items() if k != "entry_hash"})


def file(origin: date | None = None, today: date | None = None, late_reason: str | None = None) -> dict:
    """File every forward model's forecasts for one origin."""
    from .backtest import model_registry

    today = today or date.today()
    origin = origin or default_origin(today)
    if origin <= date.fromisoformat(config.LOCKBOX_END):
        raise ForwardError(f"{origin} is inside the read lockbox; the ledger starts after {config.LOCKBOX_END}")
    if origin > today:
        raise ForwardError(f"{origin} is in the future; file on or after the origin")
    if origin != last_weekday(month_end(origin)):
        raise ForwardError(f"{origin} is not a month-end origin (last weekday of the month)")
    previous = entries()
    if any(e["origin"] == str(origin) for e in previous):
        raise ForwardError(f"{origin} is already filed; the ledger is append-only")
    if previous and str(origin) < previous[-1]["origin"]:
        raise ForwardError(f"{origin} is earlier than the last filing {previous[-1]['origin']}")
    late = (today - origin).days > GRACE_DAYS
    reason = (late_reason or "").strip()
    if late and not reason:
        raise ForwardError(
            f"{origin} is {(today - origin).days} days old; pass a late reason to file it anyway"
        )

    data_hash = verify_data_hash()
    obs = load_observations()
    panel = Panel.build(origin, obs)
    selic_last = panel.daily("selic_target").index[-1].date()
    if (origin - selic_last).days > FRESHNESS_DAYS:
        raise ForwardError(
            f"daily data end {selic_last}, before {origin}; refresh with `econ ingest --append-new`"
        )

    registry = model_registry()
    filed_at = datetime.now().isoformat(timespec="seconds")
    rows, failures = [], []
    vintage = max(panel.obs["vintage_date"])
    run_id = f"forward-{origin}"
    code = code_hash(config.ROOT)
    from .registry import spec_hash

    for model_id, kwargs in forward_models().items():
        try:
            model = registry[model_id](**kwargs)
            forecasts = model.forecast(panel)
        except Exception as exc:  # noqa: BLE001
            failures.append({"model": model_id, "error": f"{type(exc).__name__}: {exc}"})
            continue
        base = model_id.removesuffix("_restricted")
        for f in forecasts:
            row = {
                "model_id": model_id,
                "school": getattr(model, "school", "unknown"),
                "target": f.target,
                "horizon": int(f.horizon),
                "origin_date": origin,
                "ref_date": f.ref_date,
                "vintage_date": vintage,
                "point": float(f.point),
                "anchor": None if f.anchor is None else float(f.anchor),
                "spec_hash": spec_hash(base),
                "code_hash": code,
                "seed": 7,
                "run_id": run_id,
                "produced_at": filed_at,
                "notes": f.notes,
            }
            for q in ("q05", "q10", "q25", "q50", "q75", "q90", "q95"):
                row[q] = None if not f.quantiles else f.quantiles.get(q)
            rows.append(row)
    if not rows:
        raise ForwardError(f"no forecasts produced: {failures[:3]}")
    df = pd.DataFrame(rows)
    for col in FORECAST_COLUMNS:
        if col not in df:
            df[col] = None
    df = df[FORECAST_COLUMNS]

    target = forward_dir() / f"origin={origin}"
    target.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=".tmp-", dir=target.parent))
    try:
        df.to_parquet(staging / "part.parquet", index=False)
        staging.chmod(0o755)
        staging.rename(target)
    finally:
        shutil.rmtree(staging, ignore_errors=True)

    entry = {
        "origin": str(origin),
        "filed_at": filed_at,
        "late": late,
        "late_reason": reason or None,
        "data_hash": data_hash,
        "code_hash": code,
        "models": {m: kw.get("variant") for m, kw in forward_models().items()},
        "spec_hashes": {m: spec_hash(m) for m in forward_models() if not m.endswith("_restricted")
                        and (config.SPECS / f"{m}.yaml").exists()},
        "n_forecasts": int(len(df)),
        "failures": failures,
        "forecasts_sha256": sha256_file(target / "part.parquet"),
        "prev_hash": previous[-1]["entry_hash"] if previous else None,
    }
    entry["entry_hash"] = _entry_hash(entry)
    with ledger_path().open("a") as fh:
        fh.write(json.dumps(entry, default=json_default) + "\n")
    return entry


def verify() -> dict:
    """Recompute the chain: every entry's hash, link and forecasts file."""
    problems = []
    prev = None
    last_origin = ""
    for i, entry in enumerate(entries()):
        if entry.get("entry_hash") != _entry_hash(entry):
            problems.append(f"entry {i} ({entry.get('origin')}): hash does not match its content")
        if entry.get("prev_hash") != prev:
            problems.append(f"entry {i} ({entry.get('origin')}): broken link to the previous entry")
        if entry["origin"] <= last_origin:
            problems.append(f"entry {i}: origin {entry['origin']} is not after {last_origin}")
        if entry["filed_at"][:10] < entry["origin"]:
            problems.append(f"entry {i}: filed {entry['filed_at']} before its origin")
        part = forward_dir() / f"origin={entry['origin']}" / "part.parquet"
        if not part.exists():
            problems.append(f"entry {i}: forecasts file missing")
        elif sha256_file(part) != entry["forecasts_sha256"]:
            problems.append(f"entry {i}: forecasts file changed after filing")
        prev = entry.get("entry_hash")
        last_origin = entry["origin"]
    return {"ok": not problems, "entries": len(entries()), "problems": problems}


def read() -> pd.DataFrame:
    files = sorted(forward_dir().glob("origin=*/part.parquet"))
    if not files:
        return pd.DataFrame(columns=FORECAST_COLUMNS)
    df = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
    df["origin_date"] = pd.to_datetime(df["origin_date"]).dt.date
    df["ref_date"] = pd.to_datetime(df["ref_date"]).dt.date
    return df


def score(obs: pd.DataFrame | None = None) -> pd.DataFrame:
    """Evaluate filed forecasts whose outcomes are now published.

    Only outcomes after the lockbox can appear: every origin is after it.
    """
    from .evaluate import attach_realized, evaluate

    check = verify()
    if not check["ok"]:
        raise ForwardError(f"ledger does not verify: {check['problems'][:3]}")
    fc = read()
    if fc.empty:
        return pd.DataFrame()
    obs = obs if obs is not None else load_observations()
    lockbox_end = date.fromisoformat(config.LOCKBOX_END)
    assert (fc["ref_date"] > lockbox_end).all()
    scored = attach_realized(fc, obs).dropna(subset=["realized"])
    if scored.empty:
        return pd.DataFrame()
    return evaluate(fc[fc.index.isin(scored.index)], obs)


def status() -> dict:
    found = entries()
    return {
        "entries": len(found),
        "first": found[0]["origin"] if found else None,
        "last": found[-1]["origin"] if found else None,
        "late": sum(1 for e in found if e.get("late")),
        "verify": verify(),
    }
