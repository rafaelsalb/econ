from __future__ import annotations

import math
from datetime import date

import numpy as np
import pandas as pd

from .config import EPISODES
from .diagnostics import Defect
from .evaluate import focus_value_added
from .targets import ref_date_for


def _num(params: dict, block: str, key: str) -> float:
    return float(params.get(block, {}).get(key, float("nan")))


def _sig(params: dict, key: str, block: str = "nkpc") -> float:
    return _num(params, block, key)


# Operators a refutation test may use. Each test states the condition the
# estimate must satisfy; the defect fires when it does not hold or cannot be
# computed. Multi-term operators name their coefficients in `terms`.
SINGLE_OPS = {"gt", "lt", "abs_ge", "between"}
GROUP_OPS = {"sum_gt", "sum_lt", "ratio_gt", "ratio_lt", "product_gt", "wald_p_lt"}
REFUTATION_OPS = SINGLE_OPS | GROUP_OPS


def _terms(test: dict) -> list[tuple[str, str]]:
    if "terms" in test:
        return [(t.get("block", test.get("block")), t["key"]) for t in test["terms"]]
    return [(test["block"], test["key"])]


def _cov(diag: dict, a: tuple[str, str], b: tuple[str, str]) -> float:
    """Covariance of two estimates; zero across separately estimated blocks."""
    if a[0] != b[0]:
        return 0.0
    try:
        return float(diag["cov"][a[0]][a[1]][b[1]])
    except (KeyError, TypeError):
        return float("nan")


def refutation_value(diag: dict, test: dict) -> float:
    """The statistic a refutation test compares with its threshold."""
    op = test["op"]
    stat = test.get("stat", "coef")
    params = diag.get("params", {})
    if op in SINGLE_OPS:
        source = diag.get("tstats", {}) if stat == "tstat" else params
        return float(source.get(test["block"], {}).get(test["key"], float("nan")))

    terms = _terms(test)
    coefs = np.array([float(params.get(b, {}).get(k, float("nan"))) for b, k in terms])
    if op in {"sum_gt", "sum_lt"}:
        total = float(coefs.sum())
        if stat != "tstat":
            return total
        var = sum(_cov(diag, a, b) for a in terms for b in terms)
        return total / math.sqrt(var) if var > 0 else float("nan")
    if op in {"ratio_gt", "ratio_lt"}:
        # Long-run response: sum(numerator) / (1 - sum(persistence terms)).
        persistence = [(t.get("block", test.get("block")), t["key"]) for t in test.get("persistence", [])]
        rho = sum(float(params.get(b, {}).get(k, float("nan"))) for b, k in persistence)
        denom = 1.0 - rho
        if not math.isfinite(denom) or denom <= 0:
            return float("nan")
        return float(coefs.sum()) / denom
    if op == "product_gt":
        product = float(np.prod(coefs))
        if stat != "tstat":
            return product
        # Sobel (first-order delta method) standard error; blocks independent.
        var = 0.0
        for i, term in enumerate(terms):
            others = float(np.prod(np.delete(coefs, i)))
            var += others**2 * _cov(diag, term, term)
        return product / math.sqrt(var) if var > 0 else float("nan")
    if op == "wald_p_lt":
        blocks = {b for b, _ in terms}
        if len(blocks) != 1:
            return float("nan")
        V = np.array([[_cov(diag, a, b) for b in terms] for a in terms])
        if not np.all(np.isfinite(V)):
            return float("nan")
        try:
            chi2 = float(coefs @ np.linalg.solve(V, coefs))
        except np.linalg.LinAlgError:
            return float("nan")
        from scipy import stats

        return float(stats.chi2.sf(chi2, df=len(terms)))
    raise ValueError(f"unknown refutation operator {op!r}")


def refutation_holds(test: dict, value: float) -> bool:
    op = test["op"]
    if not math.isfinite(value):
        return False
    if op == "between":
        return float(test["lower"]) < value < float(test["upper"])
    threshold = float(test["threshold"])
    if op in {"gt", "sum_gt", "ratio_gt", "product_gt"}:
        return value > threshold
    if op in {"lt", "sum_lt", "ratio_lt", "wald_p_lt"}:
        return value < threshold
    if op == "abs_ge":
        return abs(value) >= threshold
    raise ValueError(f"unknown refutation operator {op!r}")


def check_refutations(diag: dict, card: dict) -> list[Defect]:
    """Evaluate the card's machine-readable refutation tests.

    A test states the condition the estimate must satisfy to be admissible.
    If the condition fails, the model's own pre-registered falsification rule
    fires and the returned defect carries the declared severity.
    """
    out: list[Defect] = []
    for test in card.get("refutation_tests", []) or []:
        val = refutation_value(diag, test)
        if not refutation_holds(test, val):
            evidence = {
                "test": test.get("id", ""),
                "op": test["op"],
                "stat": test.get("stat", "coef"),
                "value": val,
            }
            if "terms" in test:
                evidence["terms"] = [f"{b}.{k}" for b, k in _terms(test)]
            else:
                evidence.update(block=test["block"], key=test["key"])
            if test["op"] == "between":
                evidence.update(lower=test["lower"], upper=test["upper"])
            else:
                evidence["threshold"] = float(test["threshold"])
            if test.get("source"):
                evidence["source"] = test["source"]
            if test.get("terminal"):
                evidence["terminal"] = test["terminal"]
            out.append(
                Defect(
                    test.get("code", "D1"),
                    test.get("severity", "high"),
                    test["message"],
                    evidence,
                )
            )
    return out


# The targets each card's `core_rule` and `auxiliary_rule` cover. Only a D5
# defect tagged with one of these rules can block; the rest are limitations.
CORE_CELLS = {("ipca_12m", 6), ("ipca_12m", 12)}
AUXILIARY_CELLS = {
    "pk_sfc": {("gdp_qq", 1), ("gdp_qq", 4)},
    "default": {("selic", 12)},
}

# Value added over the Focus consensus, written down before any model was re-run:
# at a core horizon, RMSE at least 5% below Focus over the whole validation
# window, or at least 10% below it over 12 or more common origins inside one of
# the validation episodes.
VALUE_ADDED_RATIO = 0.95
VALUE_ADDED_EPISODE_RATIO = 0.90
VALUE_ADDED_EPISODE_MIN_ORIGINS = 12
VALUE_ADDED_EPISODES = ("recession_2015_16", "truckers_2018")


# Value added through information rather than head-to-head accuracy, written
# down on 2026-11-28 before any v1.1 card was estimated (plan A5): at a core
# horizon, the Harvey-Leybourne-Newbold test rejects "Focus encompasses the
# model" at 5% (one-sided) AND a real-time Focus/model combination is at least
# 3% more accurate than Focus on the same origins. Both, so that neither a
# significant but negligible gain nor a large but noisy one counts.
ENCOMPASSING_P = 0.05
COMBINATION_RATIO = 0.97


def value_added(errors: pd.DataFrame, model_id: str) -> tuple[bool, dict]:
    """Whether the model beats Focus, or adds to it, anywhere the rule counts.

    `errors` has one row per model, target, horizon and origin with `error`.
    """
    checked: dict[str, float] = {}
    encompassing: dict[str, dict] = {}
    won = False
    for target, horizon in sorted(CORE_CELLS):
        cell = errors[(errors["target"] == target) & (errors["horizon"] == horizon)]
        joint = cell[cell["model_id"] == model_id].merge(
            cell[cell["model_id"] == "focus_consensus"][["origin_date", "error"]],
            on="origin_date",
            suffixes=("", "_focus"),
        )
        windows = [("validation", joint, 1, VALUE_ADDED_RATIO)]
        for name in VALUE_ADDED_EPISODES:
            lo, hi = (date.fromisoformat(d) for d in EPISODES[name])
            inside = joint[(joint["origin_date"] >= lo) & (joint["origin_date"] <= hi)]
            windows.append(
                (name, inside, VALUE_ADDED_EPISODE_MIN_ORIGINS, VALUE_ADDED_EPISODE_RATIO)
            )
        for name, rows, minimum, limit in windows:
            if len(rows) < minimum:
                continue
            focus = float((rows["error_focus"] ** 2).mean() ** 0.5)
            if focus <= 0:
                continue
            ratio = float((rows["error"] ** 2).mean() ** 0.5) / focus
            checked[f"{target} h={horizon} {name}"] = round(ratio, 4)
            won = won or ratio <= limit

        if joint.empty:
            continue
        if "ref_date" not in joint:
            joint = joint.assign(
                ref_date=[ref_date_for(target, o, int(horizon)) for o in joint["origin_date"]]
            )
        added = focus_value_added(joint, target, int(horizon))
        p, combo = added["enc_focus_p"], added["combo_focus_ratio"]
        passes = bool(
            pd.notna(p) and p < ENCOMPASSING_P and pd.notna(combo) and combo <= COMBINATION_RATIO
        )
        encompassing[f"{target} h={horizon}"] = {
            "enc_focus_p": None if pd.isna(p) else round(float(p), 4),
            "combo_focus_ratio": None if pd.isna(combo) else round(float(combo), 4),
            "combo_n": added["combo_n"],
            "passes": passes,
        }
        won = won or passes
    return won, {"focus_ratios": checked, "encompassing": encompassing}


def nested_defects(nested: pd.DataFrame, card: dict) -> list[Defect]:
    """The card's nested comparison (plan A4) as a gate.

    The school's variables must improve on the restricted model at one of the
    named cells (Clark-West one-sided p below `alpha`). Reported always; it
    blocks only when the card says `blocking: true`.
    """
    spec = card.get("nested_test")
    if not spec:
        return []
    alpha = float(spec.get("alpha", 0.10))
    cells = [(str(t), int(h)) for t, h in spec.get("cells", [])]
    found = {}
    for target, horizon in cells:
        row = nested[(nested["target"] == target) & (nested["horizon"] == horizon)]
        if row.empty:
            found[f"{target} h={horizon}"] = None
            continue
        found[f"{target} h={horizon}"] = {
            "cw_p": None if pd.isna(row["cw_p"].iloc[0]) else round(float(row["cw_p"].iloc[0]), 4),
            "rmse_ratio": round(float(row["rmse_ratio"].iloc[0]), 4),
        }
    ok = any(v is not None and v["cw_p"] is not None and v["cw_p"] < alpha for v in found.values())
    if ok:
        return []
    blocking = bool(spec.get("blocking", False))
    target, horizon = cells[0] if cells else ("ipca_12m", 12)
    return [
        Defect(
            "D5",
            "high" if blocking else "medium",
            f"The school's variables do not improve on the restricted model "
            f"({spec.get('restricted_model')}) at any named cell (Clark-West p >= {alpha})",
            {"target": target, "horizon": horizon, "rule": "nested" if blocking else None,
             "test": "nested", "cells": found, "restricted_model": spec.get("restricted_model")},
        )
    ]


def _forecast_defects(row: pd.Series, model_id: str) -> list[Defect]:
    target, horizon = row["target"], int(row["horizon"])
    cell = (target, horizon)
    if cell in CORE_CELLS:
        rule, severity = "core", "high"
    elif cell in AUXILIARY_CELLS.get(model_id, AUXILIARY_CELLS["default"]):
        rule, severity = "aux", "medium"
    else:
        rule, severity = None, "medium"
    name = f"{target} h={horizon}"
    out: list[Defect] = []

    def add(level: str, message: str, breaks: str | None, **evidence) -> None:
        tag = {"rule": breaks} if breaks else {}
        out.append(
            Defect("D5", level, message,
                   {"target": target, "horizon": horizon, **tag, **evidence})
        )

    theil = row["theil_u"]
    if pd.notna(theil) and theil > 1.05:
        add(severity, f"{name} loses to random walk (Theil U={theil:.3f})", rule,
            theil_u=float(theil))
    elif pd.isna(theil) and rule:
        add(severity, f"{name} has no random-walk comparison", rule)
    mz = row["mz_slope_p"]
    if pd.notna(mz) and mz < 0.05:
        add(severity, f"{name} fails Mincer-Zarnowitz calibration (p={mz:.4f})", rule,
            mz_p=float(mz))
    elif pd.isna(mz) and rule:
        add(severity, f"{name} calibration cannot be assessed", rule)

    ratio = row.get("focus_ratio", float("nan"))
    if pd.notna(ratio) and ratio > 1.0:
        p = row.get("dm_focus_p", float("nan"))
        # The card passes a cell when DM p >= 0.10 or the ratio is <= 1.05.
        lost = ratio > 1.05 and not (pd.notna(p) and p >= 0.10)
        level = ("high" if rule == "core" else "medium") if lost else "low"
        add(level,
            f"{name} does not improve on the Focus consensus "
            f"(RMSE ratio {ratio:.3f}, DM p={p:.3f})",
            "core" if lost and rule == "core" else None,
            focus_ratio=float(ratio), dm_focus_p=float(p) if pd.notna(p) else None)
    if row["n"] < 30:
        add("low", f"{name} has only {int(row['n'])} evaluation origins", None, n=int(row["n"]))
    if pd.notna(row["direction"]) and row["direction"] < 0.45:
        add("low", f"{name} directional accuracy below 45%", None,
            direction=float(row["direction"]))
    return out


def adequacy_critique(
    diag: dict,
    metrics: pd.DataFrame,
    stability: dict | None = None,
    card: dict | None = None,
    model_id: str = "new_keynesian",
) -> list[Defect]:
    defects: list[Defect] = []

    if diag.get("leak_ok") is False:
        defects.append(
            Defect("D3", "high", "As-of slice contains observations released after the origin",
                   {"max_release": diag.get("max_release")})
        )

    if card:
        declared = card.get("estimation", {}).get("start")
        if declared:
            try:
                declared_start = pd.Period(str(declared), "M")
            except ValueError:
                declared_start = pd.Period(str(declared), "Q").asfreq("M", how="start")
            try:
                actual_start = pd.Period(str(diag["sample_start"]), "M")
            except ValueError:
                actual_start = pd.Period(str(diag["sample_start"]), "Q").asfreq("M", how="start")
            if actual_start < declared_start:
                defects.append(
                    Defect(
                        "D3",
                        "high",
                        f"Estimation sample starts {actual_start}, before the card's declared {declared_start}",
                        {"card_start": str(declared_start), "actual_start": str(actual_start)},
                    )
                )

    for block, pval in diag["ljung_box_p"].items():
        if not math.isfinite(pval):
            continue
        if pval < 0.01:
            defects.append(
                Defect("D4", "medium", f"Residual autocorrelation in {block} equation (Ljung-Box p={pval:.4f})",
                       {"equation": block, "pvalue": pval})
            )
        elif pval < 0.05:
            defects.append(
                Defect("D4", "low", f"Weak residual autocorrelation in {block} equation (p={pval:.4f})",
                       {"equation": block, "pvalue": pval})
            )

    # Condition number of standardized regressors (Belsley's 30 and 10).
    # Collinearity is a limitation, never blocking.
    for block, cond in diag["condition"].items():
        if cond > 10:
            severity = "medium" if cond > 30 else "low"
            defects.append(Defect("D4", severity, f"Multicollinearity in {block} (cond={cond:.1f})",
                                  {"equation": block, "condition": cond}))

    for block, r2 in diag["rsquared"].items():
        if block == "nkpc" and r2 < 0.10:
            defects.append(Defect("D4", "low", f"NKPC fit is weak (R2={r2:.3f})", {"r2": r2}))

    if stability:
        for block, info in stability.items():
            flips = info.get("_sign_flips", 0)
            if flips >= 2:
                defects.append(Defect("D4", "medium", f"{flips} sign flips in {block} across sub-samples",
                                      {"equation": block, "flips": flips}))
            elif flips == 1:
                defects.append(Defect("D4", "low", f"One sign flip in {block} across sub-samples",
                                      {"equation": block, "flips": flips}))

    if card:
        validation_end = card.get("validation_end")
        if validation_end and "max_ref_date" in metrics.columns:
            latest = pd.to_datetime(metrics["max_ref_date"]).max()
            if pd.notna(latest) and latest > pd.Timestamp(validation_end):
                defects.append(
                    Defect(
                        "D3",
                        "high",
                        "Validation targets extend beyond the declared validation end; the lockbox is contaminated",
                        {"max_ref_date": str(latest.date()), "validation_end": str(validation_end)},
                    )
                )

    sub = metrics[(metrics["model_id"] == model_id) & (metrics["primary"])]
    for _, row in sub.iterrows():
        if bool(row.get("satellite", False)):
            continue
        defects.extend(_forecast_defects(row, model_id))

    nonfinite = [
        f"{block}.{k}"
        for block, vals in diag["params"].items()
        for k, v in vals.items()
        if not math.isfinite(v)
    ]
    if nonfinite:
        defects.append(Defect("D6", "high", "Non-finite parameter estimates", {"params": nonfinite}))
    return defects
