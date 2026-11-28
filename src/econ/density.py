"""Density forecasts and their scores (improvement plan A6).

Quantiles come from each model's own recent errors at the same target and
horizon, using only errors whose outcomes were public by the origin (Knüppel,
2014). The method needs no change to any model, so every model, Focus
included, is treated the same way, and it is real-time by construction.

Scores: the quantile score averaged over the seven levels approximates the
CRPS (Gneiting and Ranjan, 2011); the log score uses a normal density matched
to the median and the 5-95 range; calibration is the coverage of the 50% and
90% intervals and a test that the PIT values are uniform (Diebold, Gunther
and Tay, 1998).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from .evaluate import OUTCOME_PUBLICATION_DAYS, OUTCOME_PUBLICATION_DEFAULT, attach_realized

LEVELS = {"q05": 0.05, "q10": 0.10, "q25": 0.25, "q50": 0.50, "q75": 0.75, "q90": 0.90, "q95": 0.95}
MIN_PAST_ERRORS = 24
WINDOW = 60  # the most recent public errors used for the quantiles


def attach_quantiles(forecasts: pd.DataFrame, obs: pd.DataFrame) -> pd.DataFrame:
    """Forecast rows with real-time quantiles and their realised outcome."""
    fc = attach_realized(forecasts, obs)
    out = []
    for (model, target, horizon), g in fc.groupby(["model_id", "target", "horizon"]):
        g = g.sort_values("origin_date").copy()
        lag = pd.Timedelta(days=OUTCOME_PUBLICATION_DAYS.get(target, OUTCOME_PUBLICATION_DEFAULT))
        public = pd.to_datetime(g["ref_date"]) + lag
        origin = pd.to_datetime(g["origin_date"])
        errors = g["error"]
        for q in LEVELS:
            g[q] = np.nan
        for i in range(len(g)):
            past = errors[(public <= origin.iloc[i]).to_numpy() & errors.notna().to_numpy()].iloc[-WINDOW:]
            if len(past) < MIN_PAST_ERRORS:
                continue
            # error = point - realised, so the outcome is point - error.
            outcome = g["point"].iloc[i] - past.to_numpy()
            g.iloc[i, [g.columns.get_loc(q) for q in LEVELS]] = np.quantile(outcome, list(LEVELS.values()))
        out.append(g)
    return pd.concat(out, ignore_index=True) if out else fc


def _pit(row: pd.Series) -> float:
    """CDF at the outcome, linear between the quantiles, flat tails clipped."""
    qs = np.array([row[q] for q in LEVELS], dtype=float)
    ps = np.array(list(LEVELS.values()))
    y = float(row["realized"])
    qs = np.maximum.accumulate(qs)
    if y <= qs[0]:
        return 0.025
    if y >= qs[-1]:
        return 0.975
    return float(np.interp(y, qs, ps))


def _crps_rows(d: pd.DataFrame) -> np.ndarray:
    y = d["realized"].to_numpy()
    qs = np.column_stack([d[q].to_numpy() for q in LEVELS])
    taus = np.array(list(LEVELS.values()))
    return 2 * np.mean(np.maximum(taus * (y[:, None] - qs), (taus - 1) * (y[:, None] - qs)), axis=1)


def density_scores(dq: pd.DataFrame) -> pd.DataFrame:
    """CRPS approximation, log score, coverage and PIT uniformity by cell."""
    dq = dq.copy()
    # Registry quantile columns are nullable objects; score them as numbers.
    dq[list(LEVELS)] = dq[list(LEVELS)].apply(pd.to_numeric, errors="coerce")
    d = dq.dropna(subset=list(LEVELS) + ["realized"]).copy()
    d["crps_row"] = _crps_rows(d) if len(d) else []
    rows = []
    for (model, target, horizon), g in d.groupby(["model_id", "target", "horizon"]):
        y = g["realized"].to_numpy()
        qs = np.column_stack([g[q].to_numpy() for q in LEVELS])
        taus = np.array(list(LEVELS.values()))
        pinball = np.mean(np.maximum(taus * (y[:, None] - qs), (taus - 1) * (y[:, None] - qs)), axis=1)
        crps = float(2 * pinball.mean())
        sd = np.maximum((g["q95"] - g["q05"]).to_numpy() / (2 * 1.6449), 1e-6)
        logscore = float(np.mean(stats.norm.logpdf(y, loc=g["q50"].to_numpy(), scale=sd)))
        cover50 = float(np.mean((y >= g["q25"]) & (y <= g["q75"])))
        cover90 = float(np.mean((y >= g["q05"]) & (y <= g["q95"])))
        pit = np.array([_pit(r) for _, r in g.iterrows()])
        # Coarse bins match the quantile grid: [0, .05, .25, .5, .75, .95, 1].
        edges = np.array([0, 0.05, 0.25, 0.5, 0.75, 0.95, 1.0])
        counts, _ = np.histogram(pit, bins=edges)
        expected = np.diff(edges) * len(pit)
        chi2 = float(((counts - expected) ** 2 / expected).sum())
        rows.append(
            {
                "model_id": model,
                "target": target,
                "horizon": int(horizon),
                "n": int(len(g)),
                "crps": crps,
                "log_score": logscore,
                "cover50": cover50,
                "cover90": cover90,
                # Overlapping errors make this p-value optimistic; read it as a guide.
                "pit_chi2_p": float(stats.chi2.sf(chi2, df=len(counts) - 1)),
            }
        )
    out = pd.DataFrame(rows)
    if out.empty:
        return out
    # Ratio to Focus on the origins both have, like the RMSE ratios.
    focus = d[d["model_id"] == "focus_consensus"][["target", "horizon", "origin_date", "crps_row"]]
    joint = d.merge(focus, on=["target", "horizon", "origin_date"], suffixes=("", "_focus"))
    ratio = (
        joint.groupby(["model_id", "target", "horizon"])
        .apply(lambda g: g["crps_row"].mean() / g["crps_row_focus"].mean(), include_groups=False)
        .rename("crps_focus_ratio")
        .reset_index()
    )
    out = out.merge(ratio, on=["model_id", "target", "horizon"], how="left")
    return out.sort_values(["target", "horizon", "crps"]).reset_index(drop=True)
