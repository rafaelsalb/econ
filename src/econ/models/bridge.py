"""The IBC-Br to GDP satellite bridge shared by the models and the benchmark."""

from __future__ import annotations

import numpy as np
import pandas as pd


def fit_bridge(
    ibc: pd.Series,
    gdp: pd.Series,
    *,
    est_start: str | None,
    min_obs: int,
    label: str,
) -> tuple[np.ndarray, int]:
    """GDP q/q on current and lagged IBC-Br growth, from complete quarters only."""
    grouped = ibc.groupby(ibc.index.asfreq("Q"))
    qlevel = grouped.mean()[grouped.count() == 3]
    df = pd.concat(
        [gdp.rename("gdp"), (100 * np.log(qlevel).diff()).rename("ibc")],
        axis=1,
        join="inner",
    )
    df["ibc_lag"] = df["ibc"].shift(1)
    df = df.dropna()
    if est_start is not None:
        df = df[df.index >= pd.Period(est_start, "Q")]
    if len(df) < min_obs:
        raise ValueError(f"{label}: insufficient history")
    X = np.column_stack([np.ones(len(df)), df["ibc"].to_numpy(), df["ibc_lag"].to_numpy()])
    beta, *_ = np.linalg.lstsq(X, df["gdp"].to_numpy(), rcond=None)
    return beta, int(len(df))


def splice(observed: pd.Series, projected: pd.Series) -> pd.Series:
    """Observed months where they exist, projected months elsewhere."""
    return pd.concat([observed, projected[~projected.index.isin(observed.index)]])


def bridge_forecast(beta: np.ndarray, path: pd.Series, q0: pd.Period) -> dict[int, float]:
    """GDP growth for q0 .. q0 + 4 from a monthly activity path."""

    def level(q: pd.Period) -> float:
        months = pd.period_range(q.start_time, q.end_time, freq="M")
        return float(np.mean([float(path.loc[m]) for m in months]))

    levels = {q: level(q) for q in pd.period_range(q0 - 2, q0 + 4, freq="Q")}
    growth = {
        q: 100 * np.log(levels[q] / levels[q - 1])
        for q in pd.period_range(q0 - 1, q0 + 4, freq="Q")
    }
    return {
        h: float(beta[0] + beta[1] * growth[q0 + h] + beta[2] * growth[q0 + h - 1])
        for h in range(5)
    }
