from __future__ import annotations

import math
from datetime import date

import numpy as np
import pandas as pd

from .config import EPISODES
from .diagnostics import Defect


def _num(params: dict, block: str, key: str) -> float:
    return float(params.get(block, {}).get(key, float("nan")))


def _sig(params: dict, key: str, block: str = "nkpc") -> float:
    return _num(params, block, key)


def check_refutations(diag: dict, card: dict) -> list[Defect]:
    """Evaluate the card's machine-readable refutation tests.

    A test states the condition the estimate must satisfy to be admissible.
    If the condition fails, the model's own pre-registered falsification rule
    fires and the returned defect carries the declared severity.
    """
    out: list[Defect] = []
    for test in card.get("refutation_tests", []) or []:
        block = test["block"]
        key = test["key"]
        stat = test.get("stat", "coef")
        source = diag["tstats"] if stat == "tstat" else diag["params"]
        val = float(source.get(block, {}).get(key, float("nan")))
        op = test["op"]
        threshold = float(test["threshold"])
        ok = False
        if math.isfinite(val):
            if op == "gt":
                ok = val > threshold
            elif op == "lt":
                ok = val < threshold
            elif op == "abs_ge":
                ok = abs(val) >= threshold
        if not ok:
            out.append(
                Defect(
                    test.get("code", "D1"),
                    test.get("severity", "high"),
                    test["message"],
                    {
                        "test": test.get("id", ""),
                        "block": block,
                        "key": key,
                        "stat": stat,
                        "value": val,
                        "threshold": threshold,
                    },
                )
            )
    return out


def fidelity_critique(diag: dict, irf: dict, card: dict) -> list[Defect]:
    p = diag["params"]
    t = diag["tstats"]
    defects: list[Defect] = []

    checks = [
        ("rr", "is", -1, "Real-rate coefficient in the IS curve must be negative"),
        ("gap_1", "nkpc", 1, "Output-gap coefficient in the NKPC must be positive"),
        ("i_lag", "taylor", 1, "Policy smoothing coefficient must lie in (0,1)"),
        ("pi_gap", "taylor", 1, "Inflation response in the Taylor rule must be positive"),
        ("gap_1", "taylor", 1, "Gap response in the Taylor rule must be positive"),
    ]
    for key, block, expected, msg in checks:
        val = _num(p, block, key)
        if not math.isfinite(val):
            defects.append(Defect("D7", "high", f"{msg}; coefficient missing", {"block": block, "key": key}))
            continue
        if expected > 0 and val <= 0:
            defects.append(Defect("D7", "high", msg, {"block": block, "key": key, "value": val}))
        if expected < 0 and val >= 0:
            defects.append(Defect("D7", "high", msg, {"block": block, "key": key, "value": val}))

    rho = _num(p, "taylor", "i_lag")
    if not (0 < rho < 1):
        defects.append(Defect("D7", "high", "Taylor-rule smoothing outside (0,1)", {"rho": rho}))
    elif rho > 0.98:
        defects.append(
            Defect(
                "D7",
                "medium",
                "Policy inertia is near a unit root; the rate path may respond too slowly",
                {"rho": rho},
            )
        )

    # Long-run neutrality is imposed by construction. It is a restriction, not
    # an estimated test; the unrestricted alternative is not fitted here.
    fx_coef = _sig(p, "dfx_1")
    # The sign restriction is evaluated by the card's refutation tests below.
    # Keep a fallback for cards that predate the machine-readable tests.
    if not card.get("refutation_tests") and math.isfinite(fx_coef) and fx_coef <= 0:
        defects.append(
            Defect(
                "D7",
                "high",
                "FX pass-through coefficient is non-positive; the external channel is not identified",
                {"fx_coef": fx_coef},
            )
        )

    for key, block, label in [
        ("rr", "is", "real-rate"),
        ("pi_gap", "taylor", "inflation-response"),
    ]:
        tval = _num(t, block, key)
        if math.isfinite(tval) and abs(tval) < 1.65:
            defects.append(
                Defect(
                    "D1",
                    "medium",
                    f"{label} coefficient is not precisely estimated (|t| < 1.65)",
                    {"block": block, "key": key, "tstat": tval},
                )
            )

    if card.get("observables", {}).get("expectations", {}).get("series") != "focus_ipca_12m":
        defects.append(
            Defect("D1", "high", "Expectations are not mapped to the survey series declared in the card")
        )

    for name, sign in irf.items():
        if name == "real_rate_to_gap" and sign >= 0:
            defects.append(Defect("D7", "high", "Monetary transmission sign wrong: real rate does not lower the gap"))
        if name == "gap_to_inflation" and sign <= 0:
            defects.append(Defect("D7", "high", "Monetary transmission sign wrong: gap does not raise inflation"))

    defects.extend(check_refutations(diag, card))
    return defects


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


def value_added(errors: pd.DataFrame, model_id: str) -> tuple[bool, dict]:
    """Whether the model beats Focus anywhere the rule counts.

    `errors` has one row per model, target, horizon and origin with `error`.
    """
    checked: dict[str, float] = {}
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
    return won, {"focus_ratios": checked}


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
