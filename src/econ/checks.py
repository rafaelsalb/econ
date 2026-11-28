from __future__ import annotations

import json
from datetime import date

import pandas as pd

from . import config
from .config import load_catalog
from .ingest import apply_release_lags, load_observations
from .registry import DataHashMismatch, verify_data_hash
from .utils import monthly_origins
from .vintage import Panel


def _runs() -> list[dict]:
    path = config.REGISTRY / "runs.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


LEAK_ORIGINS = (date(2015, 6, 30), date(2019, 12, 31))


def _forecasts(panel: Panel) -> dict[str, list[tuple]]:
    from .backtest import model_registry

    out = {}
    for model_id, cls in sorted(model_registry().items()):
        try:
            rows = cls().forecast(panel)
        except Exception as exc:  # noqa: BLE001
            out[model_id] = [("error", type(exc).__name__)]
            continue
        out[model_id] = [(r.target, r.horizon, round(float(r.point), 10)) for r in rows]
    return out


def leak_check(obs: pd.DataFrame, origins: tuple[date, ...] | list[date] = LEAK_ORIGINS) -> dict:
    """Change everything released after an origin; nothing visible may move.

    This goes through `Panel.build` and every model, and also checks that each
    release date agrees with its period end and catalog lag.
    """
    detail: dict = {}
    misdated = int(
        (apply_release_lags(obs, load_catalog())["release_date"] != obs["release_date"]).sum()
    )
    detail["misdated_rows"] = misdated
    ok = misdated == 0
    for origin in origins:
        perturbed = obs.copy()
        future = perturbed["release_date"] > origin
        perturbed.loc[future, "value"] = perturbed.loc[future, "value"] * -3.0 + 7.0
        before = Panel.build(origin, obs)
        after = Panel.build(origin, perturbed)
        same_view = before.obs.reset_index(drop=True).equals(after.obs.reset_index(drop=True))
        was, now = _forecasts(before), _forecasts(after)
        moved = sorted(m for m in was if was[m] != now[m])
        detail[str(origin)] = {
            "perturbed_rows": int(future.sum()),
            "panel_unchanged": bool(same_view),
            "models_moved": moved,
        }
        ok = ok and same_view and not moved and bool(future.any())
    return {"check": "release-date leak test", "ok": bool(ok), "detail": detail}


def run_checks() -> list[dict]:
    checks = []
    obs = load_observations()

    expected = {
        "ipca_m",
        "ibc_br",
        "selic_target",
        "fx_usdbrl",
        "gdp_qq",
        "focus_ipca_12m",
        "focus_ipca_annual",
    }
    present = set(obs["series_id"].unique())
    checks.append(
        {
            "check": "catalog coverage",
            "ok": expected <= present,
            "detail": f"missing={sorted(expected - present)}",
        }
    )

    runs = _runs()
    benchmark_ids = {"random_walk", "seasonal_naive", "ar", "bvar", "focus_consensus"}
    benchmark_runs = [
        r
        for r in runs
        if benchmark_ids.issubset(set(r.get("models", [])))
        and r.get("config", {}).get("start")
        and not r.get("config", {}).get("model_kwargs")
    ]
    best = None
    for r in benchmark_runs:
        lo = date.fromisoformat(r["config"]["start"])
        hi = date.fromisoformat(r["config"]["end"])
        n = len(monthly_origins(lo, hi))
        bench_failures = [
            f for f in r.get("failures", []) if f.get("model") in benchmark_ids
        ]
        if best is None or n >= best["n"]:
            best = {"n": n, "run": r, "bench_failures": bench_failures}
    checks.append(
        {
            "check": "benchmark backtest >=120 origins",
            "ok": best is not None and best["n"] >= 120 and not best["bench_failures"],
            "detail": "no qualifying run"
            if best is None
            else f"{best['n']} origins, run={best['run']['run_id']}, "
            f"benchmark failures={len(best['bench_failures'])}",
        }
    )

    purge_ok = False
    purge_detail = "no qualifying run"
    if best is not None:
        run_id = best["run"]["run_id"]
        part = config.REGISTRY / "forecasts" / f"run_id={run_id}" / "part.parquet"
        run_end = date.fromisoformat(best["run"]["config"]["end"])
        if part.exists():
            run_fc = pd.read_parquet(part)
            max_ref = pd.to_datetime(run_fc["ref_date"]).max().date()
            declared = best["run"]["config"].get("embargo_until")
            purge_ok = max_ref <= run_end and declared == str(run_end)
            purge_detail = {
                "run": run_id,
                "max_ref_date": str(max_ref),
                "validation_end": str(run_end),
                "embargo_until": declared,
            }
    checks.append(
        {
            "check": "validation targets purged at window end",
            "ok": purge_ok,
            "detail": purge_detail,
        }
    )

    checks.append(leak_check(obs))

    score_path = config.EVAL / "scoreboard.csv"
    if score_path.exists():
        score = pd.read_csv(score_path)
        has_focus = {
            t: bool(
                ((score["model_id"] == "focus_consensus") & (score["target"] == t)).any()
            )
            for t in ["ipca_12m", "selic"]
        }
    else:
        has_focus = {"ipca_12m": False, "selic": False}
    checks.append(
        {
            "check": "Focus benchmark for IPCA and Selic",
            "ok": all(has_focus.values()),
            "detail": has_focus,
        }
    )

    try:
        hash_ok, hash_detail = True, verify_data_hash()
    except (DataHashMismatch, OSError, KeyError, ValueError) as exc:
        hash_ok, hash_detail = False, str(exc)
    checks.append(
        {
            "check": "curated data hash matches",
            "ok": hash_ok,
            "detail": hash_detail,
        }
    )

    manifest = config.SPECS / "new_keynesian.decision.json"
    checks.append(
        {
            "check": "Phase 1 loop decision recorded",
            "ok": manifest.exists(),
            "detail": "specs/new_keynesian.decision.json" if manifest.exists() else "missing",
        }
    )

    for model_id in ["new_keynesian", "monetarist", "fiscal_ftpl", "pk_sfc"]:
        path = config.SPECS / f"{model_id}.decision.json"
        status = "missing"
        if path.exists():
            try:
                status = json.loads(path.read_text())["terminal"]["status"]
            except Exception:
                status = "unreadable"
        checks.append(
            {
                "check": f"school terminal state: {model_id}",
                "ok": path.exists(),
                "detail": status,
            }
        )

    checks.append(
        {
            "check": "ensemble scoreboard and fan chart",
            "ok": (config.EVAL / "ensemble_scoreboard.csv").exists()
            and (config.REPORTS / "fan_chart.png").exists(),
            "detail": f"{config.EVAL / 'ensemble_scoreboard.csv'}, {config.REPORTS / 'fan_chart.png'}",
        }
    )
    checks.append(
        {
            "check": "one-time lockbox ledger",
            "ok": (config.REGISTRY / "lockbox.json").exists(),
            "detail": str(config.REGISTRY / "lockbox.json"),
        }
    )
    checks.append(
        {
            "check": "final report",
            "ok": (config.REPORTS / "final_report.md").exists(),
            "detail": str(config.REPORTS / "final_report.md"),
        }
    )
    from .forward import verify as verify_forward

    ledger = verify_forward()
    checks.append(
        {
            "check": "forward ledger chain intact",
            "ok": ledger["ok"],
            "detail": f"{ledger['entries']} entries" + (f"; {ledger['problems'][:2]}" if ledger["problems"] else ""),
        }
    )
    return checks


def print_checks() -> bool:
    checks = run_checks()
    ok = all(c["ok"] for c in checks)
    for c in checks:
        print(f"[{'PASS' if c['ok'] else 'FAIL'}] {c['check']}: {c['detail']}")
    print(f"\n{'ALL CHECKS PASS' if ok else 'CHECKS FAILED'}")
    return ok
