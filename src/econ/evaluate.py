from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats

from . import config
from .config import EPISODES
from .targets import (
    PRIMARY_HORIZONS,
    compound,
    monthly_inflation_series,
    quarterly_gdp_series,
    selic_monthly_series,
)


def realized_table(obs: pd.DataFrame) -> pd.DataFrame:
    rows = []
    pi = monthly_inflation_series(obs)
    for m, v in pi.items():
        rows.append({"target": "ipca_m", "ref_date": m.end_time.date(), "realized": float(v)})
    for m in pi.index:
        window = pd.period_range(m - 11, m, freq="M")
        if all(p in pi.index for p in window):
            rows.append(
                {
                    "target": "ipca_12m",
                    "ref_date": m.end_time.date(),
                    "realized": compound(pi.loc[window]),
                }
            )
    for q, v in quarterly_gdp_series(obs).items():
        rows.append({"target": "gdp_qq", "ref_date": q.end_time.date(), "realized": float(v)})
    for m, v in selic_monthly_series(obs).items():
        rows.append({"target": "selic", "ref_date": m.end_time.date(), "realized": float(v)})
    df = pd.DataFrame(rows)
    df["ref_date"] = pd.to_datetime(df["ref_date"]).dt.date
    return df


def attach_realized(forecasts: pd.DataFrame, obs: pd.DataFrame) -> pd.DataFrame:
    rt = realized_table(obs)
    fc = forecasts.copy()
    fc["ref_date"] = pd.to_datetime(fc["ref_date"]).dt.date
    fc["origin_date"] = pd.to_datetime(fc["origin_date"]).dt.date
    out = fc.merge(rt, on=["target", "ref_date"], how="left")
    out["error"] = out["point"] - out["realized"]
    return out


def overlap_steps(target: str, horizon: int) -> int:
    """Forecast length in origin steps: errors `k - 1` origins apart still overlap.

    Origins are monthly. A monthly target at horizon `h` is `h + 1` steps ahead
    (the nowcast is one step); a quarterly target spans three origins a quarter.
    """
    steps = horizon + 1
    return 3 * steps if target == "gdp_qq" else steps


# Fewer than this many non-overlapping blocks and no p-value is reported.
MIN_BLOCKS = 4


def _testable(n: int, steps: int) -> bool:
    return n >= 8 and n >= MIN_BLOCKS * steps


def dm_test(e1: np.ndarray, e2: np.ndarray, steps: int) -> tuple[float, float]:
    """Diebold-Mariano with the Harvey-Leybourne-Newbold correction.

    The long-run variance uses an unweighted window over the `steps - 1`
    autocovariances the overlap implies, falling back to Bartlett weights when
    that estimate is not positive.
    """
    d = np.asarray(e1, float) ** 2 - np.asarray(e2, float) ** 2
    n = len(d)
    if not _testable(n, steps):
        return np.nan, np.nan
    dbar = float(np.mean(d))
    lag = steps - 1
    gamma = [float(np.sum((d[j:] - dbar) * (d[: n - j] - dbar)) / n) for j in range(lag + 1)]
    var = gamma[0] + 2.0 * sum(gamma[1:])
    if var <= 0:
        var = gamma[0] + 2.0 * sum(
            (1.0 - j / (lag + 1)) * gamma[j] for j in range(1, lag + 1)
        )
    if var <= 0:
        return np.nan, np.nan
    stat = dbar / np.sqrt(var / n)
    stat *= np.sqrt((n + 1 - 2 * steps + steps * (steps - 1) / n) / n)
    p = 2 * (1 - stats.t.cdf(abs(stat), df=n - 1))
    return float(stat), float(p)


def _hac_mean_t(d: np.ndarray, steps: int) -> float:
    """t statistic of mean(d) with the same overlap-aware variance as `dm_test`."""
    n = len(d)
    dbar = float(np.mean(d))
    lag = steps - 1
    gamma = [float(np.sum((d[j:] - dbar) * (d[: n - j] - dbar)) / n) for j in range(lag + 1)]
    var = gamma[0] + 2.0 * sum(gamma[1:])
    if var <= 0:
        var = gamma[0] + 2.0 * sum(
            (1.0 - j / (lag + 1)) * gamma[j] for j in range(1, lag + 1)
        )
    if var <= 0:
        return float("nan")
    return dbar / np.sqrt(var / n)


def clark_west(
    e_restricted: np.ndarray,
    e_full: np.ndarray,
    f_restricted: np.ndarray,
    f_full: np.ndarray,
    steps: int,
) -> tuple[float, float]:
    """Clark-West (2007) test that the larger of two nested models is more accurate.

    Adjusts the loss difference for the noise the larger model adds by
    estimating parameters that are zero under the null; one-sided, normal
    critical values. Returns (statistic, p-value); positive favours `full`.
    """
    e1 = np.asarray(e_restricted, float)
    e2 = np.asarray(e_full, float)
    gap = np.asarray(f_restricted, float) - np.asarray(f_full, float)
    adj = e1**2 - (e2**2 - gap**2)
    if not _testable(len(adj), steps):
        return np.nan, np.nan
    stat = _hac_mean_t(adj, steps)
    if not np.isfinite(stat):
        return np.nan, np.nan
    return float(stat), float(stats.norm.sf(stat))


def encompassing_test(e_base: np.ndarray, e_model: np.ndarray, steps: int) -> tuple[float, float]:
    """Harvey-Leybourne-Newbold (1998): does `base` fail to encompass `model`?

    d_t = (e_base - e_model) * e_base. A positive mean says a weight on the
    model's forecast would lower the base forecast's error. One-sided p-value
    with the HLN small-sample correction and t critical values.
    """
    eb = np.asarray(e_base, float)
    em = np.asarray(e_model, float)
    d = (eb - em) * eb
    n = len(d)
    if not _testable(n, steps):
        return np.nan, np.nan
    stat = _hac_mean_t(d, steps)
    if not np.isfinite(stat):
        return np.nan, np.nan
    stat *= np.sqrt((n + 1 - 2 * steps + steps * (steps - 1) / n) / n)
    return float(stat), float(stats.t.sf(stat, df=n - 1))


# A combination weight is estimated only from outcomes published by the origin,
# and only once this many are available.
COMBINATION_MIN_PAST = 12
# A realised value is treated as public this long after its reference date
# (IPCA is out about 10 days after the month; GDP about 66 after the quarter).
OUTCOME_PUBLICATION_DAYS = {"gdp_qq": 70}
OUTCOME_PUBLICATION_DEFAULT = 15


def realtime_combination(joint: pd.DataFrame, target: str) -> pd.DataFrame:
    """Errors of a real-time Focus/model combination.

    `joint` has one row per origin with `origin_date`, `ref_date`, `error`
    (model) and `error_focus`. At each origin the model weight minimises the
    squared error of past pairs whose outcomes were already public, clipped to
    [0, 1] (Bates and Granger, 1969). Origins with too little history are
    dropped, so the score covers only genuine combinations.
    """
    lag = pd.Timedelta(days=OUTCOME_PUBLICATION_DAYS.get(target, OUTCOME_PUBLICATION_DEFAULT))
    df = joint.sort_values("origin_date").reset_index(drop=True)
    public = pd.to_datetime(df["ref_date"]) + lag
    rows = []
    for _, row in df.iterrows():
        past = df[public <= pd.Timestamp(row["origin_date"])]
        if len(past) < COMBINATION_MIN_PAST:
            continue
        diff = past["error_focus"] - past["error"]
        denom = float((diff**2).sum())
        w = float((past["error_focus"] * diff).sum() / denom) if denom > 0 else 0.0
        w = min(max(w, 0.0), 1.0)
        rows.append(
            {
                "origin_date": row["origin_date"],
                "weight": w,
                "error_combo": w * row["error"] + (1 - w) * row["error_focus"],
                "error_focus": row["error_focus"],
            }
        )
    return pd.DataFrame(rows, columns=["origin_date", "weight", "error_combo", "error_focus"])


def focus_value_added(joint: pd.DataFrame, target: str, horizon: int) -> dict:
    """Encompassing and combination scores of a model against Focus (plan A5)."""
    steps = overlap_steps(target, int(horizon))
    out = {"enc_focus_stat": np.nan, "enc_focus_p": np.nan, "combo_focus_ratio": np.nan,
           "combo_weight": np.nan, "combo_n": 0}
    if len(joint) < 8:
        return out
    out["enc_focus_stat"], out["enc_focus_p"] = encompassing_test(
        joint["error_focus"].to_numpy(), joint["error"].to_numpy(), steps
    )
    combo = realtime_combination(joint, target)
    if len(combo) >= 8:
        focus = float(np.sqrt(np.mean(combo["error_focus"] ** 2)))
        if focus > 0:
            out["combo_focus_ratio"] = float(np.sqrt(np.mean(combo["error_combo"] ** 2))) / focus
        out["combo_weight"] = float(combo["weight"].mean())
        out["combo_n"] = int(len(combo))
    return out


def nested_metrics(
    forecasts: pd.DataFrame,
    obs: pd.DataFrame,
    model_id: str,
    restricted_id: str,
    validation_end: date | None = None,
) -> pd.DataFrame:
    """The school's model against the same model without its variables (plan A4)."""
    fc = attach_realized(forecasts, obs).dropna(subset=["realized", "point"])
    if validation_end is not None:
        fc = fc[pd.to_datetime(fc["ref_date"]).dt.date <= validation_end]
    rows = []
    full = fc[fc["model_id"] == model_id]
    restricted = fc[fc["model_id"] == restricted_id]
    for (target, horizon), g in full.groupby(["target", "horizon"]):
        r = restricted[(restricted["target"] == target) & (restricted["horizon"] == horizon)]
        joint = g.merge(
            r[["origin_date", "error", "point"]], on="origin_date", suffixes=("", "_restricted")
        )
        steps = overlap_steps(target, int(horizon))
        if len(joint) < 8:
            continue
        rmse_full = float(np.sqrt(np.mean(joint["error"] ** 2)))
        rmse_r = float(np.sqrt(np.mean(joint["error_restricted"] ** 2)))
        cw_stat, cw_p = clark_west(
            joint["error_restricted"].to_numpy(),
            joint["error"].to_numpy(),
            joint["point_restricted"].to_numpy(),
            joint["point"].to_numpy(),
            steps,
        )
        rows.append(
            {
                "model_id": model_id,
                "restricted_id": restricted_id,
                "target": target,
                "horizon": int(horizon),
                "n": int(len(joint)),
                "rmse_ratio": rmse_full / rmse_r if rmse_r > 0 else np.nan,
                "cw_stat": cw_stat,
                "cw_p": cw_p,
            }
        )
    return pd.DataFrame(
        rows,
        columns=["model_id", "restricted_id", "target", "horizon", "n", "rmse_ratio", "cw_stat", "cw_p"],
    )


def _cosine_hac(X: np.ndarray, resid: np.ndarray, df: int) -> np.ndarray:
    """Equal-weighted cosine (EWC) covariance of OLS coefficients."""
    n = len(resid)
    scores = X * resid[:, None]
    t = np.arange(1, n + 1) - 0.5
    basis = np.sqrt(2.0 / n) * np.cos(np.pi * np.outer(np.arange(1, df + 1), t) / n)
    projected = basis @ scores
    omega = projected.T @ projected / df
    bread = np.linalg.inv(X.T @ X / n)
    return bread @ omega @ bread / n


def mz_test(y: np.ndarray, fc: np.ndarray, steps: int) -> dict:
    """Mincer-Zarnowitz regression with overlap-aware standard errors.

    Newey-West at the overlap lag still rejects a calibrated forecast about 20%
    of the time at long horizons, so the covariance is the EWC estimator with
    t critical values and fewer cosine terms as the overlap grows
    (Lazarus, Lewis, Stock and Watson, 2018).
    """
    y = np.asarray(y, float)
    fc = np.asarray(fc, float)
    out = {
        "mz_slope": np.nan,
        "mz_slope_p": np.nan,
        "mz_intercept": np.nan,
        "mz_intercept_p": np.nan,
        "mz_r2": np.nan,
    }
    n = len(y)
    if n < 8 or np.std(fc) < 1e-10 or np.std(y) < 1e-10:
        return out
    X = sm.add_constant(fc)
    if np.linalg.matrix_rank(X) < 2:
        return out
    model = sm.OLS(y, X).fit()
    a, b = float(model.params[0]), float(model.params[1])
    out.update(mz_slope=b, mz_intercept=a, mz_r2=float(model.rsquared))
    if not _testable(n, steps):
        return out
    df = max(3, min(int(0.4 * n ** (2 / 3)), n // (2 * steps)))
    se = np.sqrt(np.diag(_cosine_hac(X, y - X @ model.params, df)))
    out["mz_slope_p"] = float(2 * stats.t.sf(abs((b - 1) / se[1]), df=df))
    out["mz_intercept_p"] = float(2 * stats.t.sf(abs(a / se[0]), df=df))
    return out


def evaluate(
    forecasts: pd.DataFrame,
    obs: pd.DataFrame,
    validation_end: date | None = None,
) -> pd.DataFrame:
    fc = attach_realized(forecasts, obs)
    fc = fc.dropna(subset=["realized", "point"])
    fc = fc[~((fc["target"] == "selic") & (fc["horizon"] == 0))]
    if validation_end is not None:
        fc = fc[pd.to_datetime(fc["ref_date"]).dt.date <= validation_end]
    rw = fc[fc["model_id"] == "random_walk"]
    focus = fc[fc["model_id"] == "focus_consensus"]

    out = []
    groups = fc.groupby(["model_id", "school", "target", "horizon"], dropna=False)
    for (model_id, school, target, horizon), g in groups:
        g = g.sort_values("origin_date")
        err = g["error"].to_numpy()
        y = g["realized"].to_numpy()
        p = g["point"].to_numpy()
        n = len(g)
        rmse = float(np.sqrt(np.mean(err**2)))
        mae = float(np.mean(np.abs(err)))
        bias = float(np.mean(err))
        steps = overlap_steps(target, int(horizon))
        satellite = bool(
            g["notes"].fillna("").astype(str).str.contains("satellite").any()
        )

        rwg = rw[(rw["target"] == target) & (rw["horizon"] == horizon)]
        joint = g.merge(
            rwg[["origin_date", "error", "point", "realized"]],
            on="origin_date",
            suffixes=("", "_rw"),
            how="inner",
        )
        if len(joint) >= 8:
            theil = float(
                np.sqrt(np.mean(joint["error"] ** 2))
                / np.sqrt(np.mean(joint["error_rw"] ** 2))
            )
            dm_stat, dm_p = dm_test(
                joint["error"].to_numpy(), joint["error_rw"].to_numpy(), steps
            )
        else:
            theil, dm_stat, dm_p = np.nan, np.nan, np.nan

        fg = focus[(focus["target"] == target) & (focus["horizon"] == horizon)]
        jf = g.merge(
            fg[["origin_date", "error"]],
            on="origin_date",
            suffixes=("", "_focus"),
            how="inner",
        )
        added = (
            focus_value_added(jf, target, int(horizon))
            if model_id != "focus_consensus"
            else focus_value_added(jf.iloc[0:0], target, int(horizon))
        )
        if len(jf) >= 8 and model_id != "focus_consensus":
            rmse_joint = float(np.sqrt(np.mean(jf["error"] ** 2)))
            rmse_focus = float(np.sqrt(np.mean(jf["error_focus"] ** 2)))
            focus_ratio = rmse_joint / rmse_focus if rmse_focus > 0 else np.nan
            dm_focus_stat, dm_focus_p = dm_test(
                jf["error"].to_numpy(), jf["error_focus"].to_numpy(), steps
            )
        else:
            focus_ratio, dm_focus_stat, dm_focus_p = np.nan, np.nan, np.nan

        mz = mz_test(y, p, steps)
        dir_mask = g["anchor"].notna()
        if dir_mask.sum() > 0:
            da = float(
                np.mean(
                    np.sign(g.loc[dir_mask, "point"] - g.loc[dir_mask, "anchor"])
                    == np.sign(g.loc[dir_mask, "realized"] - g.loc[dir_mask, "anchor"])
                )
            )
        else:
            da = np.nan

        out.append(
            {
                "model_id": model_id,
                "school": school,
                "target": target,
                "horizon": int(horizon),
                "n": n,
                "rmse": rmse,
                "mae": mae,
                "bias": bias,
                "theil_u": theil,
                "dm_stat": dm_stat,
                "dm_p": dm_p,
                "focus_ratio": focus_ratio,
                "dm_focus_stat": dm_focus_stat,
                "dm_focus_p": dm_focus_p,
                **added,
                **mz,
                "direction": da,
                "satellite": satellite,
                "max_ref_date": g["ref_date"].max(),
                "primary": int(horizon) in PRIMARY_HORIZONS.get(target, []),
                "first_origin": g["origin_date"].min(),
                "last_origin": g["origin_date"].max(),
            }
        )
    metrics = pd.DataFrame(out)
    metrics["rank"] = (
        metrics.groupby(["target", "horizon"])["rmse"].rank(method="min").astype("Int64")
    )
    return metrics.sort_values(["target", "horizon", "rmse"]).reset_index(drop=True)


def episode_metrics(
    forecasts: pd.DataFrame,
    obs: pd.DataFrame,
    validation_end: date | None = None,
) -> pd.DataFrame:
    fc = attach_realized(forecasts, obs).dropna(subset=["realized", "point"])
    fc = fc[~((fc["target"] == "selic") & (fc["horizon"] == 0))]
    if validation_end is not None:
        fc = fc[pd.to_datetime(fc["ref_date"]).dt.date <= validation_end]
    rows = []
    for name, (lo, hi) in EPISODES.items():
        lo_d, hi_d = date.fromisoformat(lo), date.fromisoformat(hi)
        sub = fc[(fc["origin_date"] >= lo_d) & (fc["origin_date"] <= hi_d)]
        if sub.empty:
            continue
        rw = sub[sub["model_id"] == "random_walk"]
        for (model_id, target, horizon), g in sub.groupby(
            ["model_id", "target", "horizon"]
        ):
            rmse = float(np.sqrt(np.mean(g["error"] ** 2)))
            rwg = rw[(rw["target"] == target) & (rw["horizon"] == horizon)]
            joint = g.merge(rwg[["origin_date", "error"]], on="origin_date", suffixes=("", "_rw"))
            theil = (
                float(
                    np.sqrt(np.mean(joint["error"] ** 2))
                    / np.sqrt(np.mean(joint["error_rw"] ** 2))
                )
                if len(joint) >= 5
                else np.nan
            )
            rows.append(
                {
                    "episode": name,
                    "model_id": model_id,
                    "target": target,
                    "horizon": int(horizon),
                    "n": len(g),
                    "rmse": rmse,
                    "theil_u": theil,
                }
            )
    return pd.DataFrame(rows)


def write_outputs(metrics: pd.DataFrame, episodes: pd.DataFrame) -> None:
    config.EVAL.mkdir(parents=True, exist_ok=True)
    metrics.to_csv(config.EVAL / "scoreboard.csv", index=False)
    episodes.to_csv(config.EVAL / "episodes.csv", index=False)

    lines = ["# Brazil macro model hub — scoreboard", ""]
    lines.append(f"Generated from registry run(s). {len(metrics)} model-target-horizon rows.")
    lines.append("")
    for target in ["ipca_m", "ipca_12m", "gdp_qq", "selic"]:
        sub = metrics[metrics["target"] == target]
        if sub.empty:
            continue
        lines.append(f"## {target}")
        lines.append("")
        lines.append(
            "| model | h | n | RMSE | Theil U | DM p | MZ slope | MZ p(b=1) | Dir. |"
        )
        lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
        for _, r in sub.iterrows():
            def fmt(v, d=3):
                return "—" if pd.isna(v) else f"{v:.{d}f}"

            lines.append(
                f"| {r['model_id']} | {int(r['horizon'])} | {int(r['n'])} | "
                f"{fmt(r['rmse'])} | {fmt(r['theil_u'])} | {fmt(r['dm_p'])} | "
                f"{fmt(r['mz_slope'])} | {fmt(r['mz_slope_p'])} | {fmt(r['direction'], 2)} |"
            )
        lines.append("")

    if not episodes.empty:
        lines.append("## Episode scorecard (RMSE / Theil U)")
        lines.append("")
        for ep in episodes["episode"].unique():
            sub = episodes[episodes["episode"] == ep]
            lines.append(f"### {ep}")
            lines.append("")
            lines.append("| model | target | h | n | RMSE | Theil U |")
            lines.append("|---|---|---:|---:|---:|---:|")
            for _, r in sub.iterrows():
                trials = "—" if pd.isna(r["theil_u"]) else f"{r['theil_u']:.3f}"
                lines.append(
                    f"| {r['model_id']} | {r['target']} | {int(r['horizon'])} | "
                    f"{int(r['n'])} | {r['rmse']:.3f} | {trials} |"
                )
            lines.append("")

    (config.EVAL / "scoreboard.md").write_text("\n".join(lines))


def summary_by_model(metrics: pd.DataFrame) -> pd.DataFrame:
    sub = metrics[metrics["primary"] & ~metrics["satellite"]]
    return (
        sub.groupby(["model_id", "school"])
        .agg(
            mean_rank=("rank", "mean"),
            mean_theil=("theil_u", "mean"),
            n_cells=("rmse", "size"),
        )
        .sort_values("mean_rank")
        .reset_index()
    )
