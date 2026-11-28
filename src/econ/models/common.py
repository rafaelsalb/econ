from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd
from statsmodels.stats.diagnostic import acorr_ljungbox

from ..targets import compound, inflation_12m_from_path, month_of, quarter_of
from .base import Forecast


def ipca_rows(
    path: pd.Series,
    known: pd.Series,
    origin: date,
    horizons_12m: tuple[int, ...] = (3, 6, 12),
) -> list[Forecast]:
    """Expand a monthly IPCA path (origin month .. +12) into registry rows."""
    m0 = month_of(origin)
    required = pd.period_range(m0, m0 + 12, freq="M")
    missing = [p for p in required if p not in path.index]
    if missing:
        raise ValueError(f"IPCA path missing months: {missing}")
    anchor_m = float(known.iloc[-1])
    anchor_12 = compound(known.loc[m0 - 12 : m0 - 1])
    full = pd.concat([known, path]).sort_index()
    full = full[~full.index.duplicated(keep="last")]

    rows: list[Forecast] = []
    for h in range(0, 13):
        p = m0 + h
        rows.append(
            Forecast(
                target="ipca_m",
                horizon=h,
                ref_date=p.end_time.date(),
                point=float(path.loc[p]),
                anchor=anchor_m,
            )
        )
    for h in horizons_12m:
        p = m0 + h
        rows.append(
            Forecast(
                target="ipca_12m",
                horizon=h,
                ref_date=p.end_time.date(),
                point=float(inflation_12m_from_path(full, p)),
                anchor=anchor_12,
            )
        )
    return rows


def gdp_rows(values: dict[int, float], origin: date, anchor: float) -> list[Forecast]:
    q0 = quarter_of(origin)
    rows = []
    for h in range(0, 5):
        q = q0 + h
        rows.append(
            Forecast(
                target="gdp_qq",
                horizon=h,
                ref_date=q.end_time.date(),
                point=float(values[h]),
                anchor=float(anchor),
            )
        )
    return rows


def selic_rows(
    path: pd.Series,
    origin: date,
    anchor: float,
    horizons: tuple[int, ...] = (0, 3, 6, 12),
) -> list[Forecast]:
    m0 = month_of(origin)
    rows = []
    for h in horizons:
        p = m0 + h
        if p not in path.index:
            raise ValueError(f"Selic path missing {p}")
        rows.append(
            Forecast(
                target="selic",
                horizon=h,
                ref_date=p.end_time.date(),
                point=float(path.loc[p]),
                anchor=float(anchor),
            )
        )
    return rows


def fit_ar(y: np.ndarray, max_p: int) -> tuple[int, np.ndarray]:
    """OLS AR(p) with BIC selection and a constant."""
    y = np.asarray(y, dtype=float)
    y = y[np.isfinite(y)]
    best_bic = np.inf
    best = (1, np.array([float(np.mean(y))]))
    for p in range(1, max_p + 1):
        n = len(y) - p
        if n < 20:
            break
        X = np.column_stack([np.ones(n)] + [y[p - l : len(y) - l] for l in range(1, p + 1)])
        target = y[p:]
        beta, *_ = np.linalg.lstsq(X, target, rcond=None)
        resid = target - X @ beta
        sse = float(resid @ resid)
        if sse <= 0:
            continue
        bic = n * np.log(sse / n) + p * np.log(n)
        if bic < best_bic:
            best_bic = bic
            best = (p, beta)
    return best


def forecast_ar(y: np.ndarray, p: int, beta: np.ndarray, steps: int) -> np.ndarray:
    hist = list(np.asarray(y, dtype=float)[-p:])
    out = []
    for _ in range(steps):
        x = np.array([1.0] + hist[::-1][:p])
        val = float(x @ beta)
        out.append(val)
        hist.append(val)
        hist = hist[-p:]
    return np.array(out)


class MinnesotaBVAR:
    """Bayesian VAR with a diagonal Minnesota prior (posterior mean).

    `prior_means` sets each variable's own-first-lag prior mean (default
    `delta` for all). `lam_grid` chooses the overall tightness by the marginal
    likelihood of the conjugate prior with each equation's residual variance
    fixed (Giannone, Lenza and Primiceri, 2015, in its simplest form).
    """

    def __init__(
        self,
        p: int = 2,
        lam: float = 0.2,
        delta: float = 0.5,
        prior_means: list[float] | None = None,
        lam_grid: list[float] | None = None,
        sum_coef: float | None = None,
    ):
        self.p = p
        self.lam = lam
        self.delta = delta
        self.prior_means = prior_means
        self.lam_grid = lam_grid
        # Sum-of-coefficients dummies (Doan, Litterman and Sims, 1984) with
        # tightness mu = sum_coef * lambda (Banbura, Giannone and Reichlin, 2010).
        self.sum_coef = sum_coef

    def _design(self, Y: np.ndarray):
        T, n = Y.shape
        p = self.p
        X = np.ones((T - p, 1 + n * p))
        for l in range(1, p + 1):
            X[:, 1 + (l - 1) * n : 1 + l * n] = Y[p - l : T - l]
        return X, Y[p:]

    def _dummies(self, Y: np.ndarray, lam: float) -> tuple[np.ndarray, np.ndarray]:
        """One row per variable: its initial mean on every own lag, zero constant."""
        n = Y.shape[1]
        mu = self.sum_coef * lam
        ybar = Y[: self.p].mean(axis=0)
        Xd = np.zeros((n, 1 + n * self.p))
        Yd = np.zeros((n, n))
        for j in range(n):
            Yd[j, j] = ybar[j] / mu
            for l in range(1, self.p + 1):
                Xd[j, 1 + (l - 1) * n + j] = ybar[j] / mu
        return Xd, Yd

    def _fit_once(self, Y: np.ndarray, lam: float):
        T, n = Y.shape
        X, Yy = self._design(Y)
        X_data = X
        if self.sum_coef is not None:
            Xd, Yd = self._dummies(Y, lam)
            X, Yy = np.vstack([X, Xd]), np.vstack([Yy, Yd])
        k = X.shape[1]
        s = np.empty(n)
        for i in range(n):
            yi = Y[:, i]
            a = np.column_stack([np.ones(len(yi) - 1), yi[:-1]])
            b, *_ = np.linalg.lstsq(a, yi[1:], rcond=None)
            s[i] = max(float(np.std(yi[1:] - a @ b)), 1e-12)
        sd = np.maximum(np.std(Y, axis=0), 1e-12)

        B = np.zeros((n, k))
        post_sd = np.zeros((n, k))
        XtX = X.T @ X
        logml = 0.0
        for i in range(n):
            b_prior, v_prior = self._prior(i, n, k, lam, s, sd)
            Vi = np.diag(1.0 / v_prior)
            # The prior variance carries s_i, so the likelihood must too.
            precision = XtX / s[i] ** 2 + Vi
            moment = X.T @ Yy[:, i] / s[i] ** 2 + Vi @ b_prior
            # Solve on a unit-diagonal system so units do not cost precision.
            d = 1.0 / np.sqrt(np.diag(precision))
            scaled = precision * np.outer(d, d)
            B[i] = d * np.linalg.solve(scaled, moment * d)
            post_sd[i] = d * np.sqrt(np.maximum(np.diag(np.linalg.inv(scaled)), 0.0))
            if self.lam_grid is not None:
                # Evidence of the observed rows only (the dummies are prior).
                logml += self._log_marginal(X_data, Yy[: len(X_data), i], b_prior, v_prior, s[i])

        resid = Yy[: len(X_data)] - X_data @ B.T
        Sigma = (resid.T @ resid) / max(len(X_data) - k, 1)
        self._post_sd = post_sd
        self._logml = logml
        return B, Sigma

    def _prior(self, i: int, n: int, k: int, lam: float, s: np.ndarray, sd: np.ndarray):
        b_prior = np.zeros(k)
        v_prior = np.zeros(k)
        for j in range(n):
            for l in range(1, self.p + 1):
                idx = 1 + (l - 1) * n + j
                if i == j and l == 1:
                    b_prior[idx] = self.delta if self.prior_means is None else self.prior_means[i]
                v_prior[idx] = (lam * s[i] / (l * sd[j])) ** 2
        # Loose, in the equation's own units.
        v_prior[0] = (1e3 * s[i]) ** 2
        return b_prior, v_prior

    @staticmethod
    def _log_marginal(X, y, b_prior, v_prior, s_i) -> float:
        """log N(y; X b0, s^2 I + X V X'), the evidence for one equation.

        The loose constant is left out of the evidence (its prior is
        effectively flat and would dominate the comparison across lambdas).
        """
        cols = slice(1, None)
        mean = X @ b_prior
        Xs = X[:, cols]
        cov = s_i**2 * np.eye(len(y)) + (Xs * v_prior[cols]) @ Xs.T
        try:
            chol = np.linalg.cholesky(cov)
        except np.linalg.LinAlgError:
            return -np.inf
        resid = np.linalg.solve(chol, y - mean - np.mean(y - mean))
        return float(-0.5 * resid @ resid - np.log(np.diag(chol)).sum() - 0.5 * len(y) * np.log(2 * np.pi))

    def _stable(self, B: np.ndarray) -> bool:
        n = B.shape[0]
        p = self.p
        A = np.zeros((n * p, n * p))
        A[:n, :] = B[:, 1:]
        if p > 1:
            A[n:, :-n] = np.eye(n * (p - 1))
        eig = np.max(np.abs(np.linalg.eigvals(A)))
        return np.isfinite(eig) and eig < 0.999

    def fit(self, Y: np.ndarray) -> "MinnesotaBVAR":
        Y = np.asarray(Y, dtype=float)
        self.Y = Y
        lam = self.lam
        if self.lam_grid is not None:
            evidence = {}
            for candidate in self.lam_grid:
                self._fit_once(Y, candidate)
                evidence[candidate] = self._logml
            lam = max(evidence, key=evidence.get)
            self.evidence = evidence
        for _ in range(4):
            B, Sigma = self._fit_once(Y, lam)
            self.stable = bool(self._stable(B))
            if self.stable:
                break
            lam *= 0.5
        self.B = B
        self.Sigma = Sigma
        self.post_sd = self._post_sd
        # The last tighter prior's lambda, or the unused next one if unstable;
        # an unstable system is kept and flagged in `stable`.
        self.lam_used = lam
        return self

    def simulate(self, steps: int, draws: int, seed: int = 7,
                 fixed: dict[int, np.ndarray] | None = None) -> np.ndarray:
        """Predictive paths: coefficient draws from the posterior and shock draws.

        Coefficients are drawn equation by equation from their Normal posterior
        (mean B, standard deviation post_sd, independent across coefficients,
        the same approximation the posterior uses); shocks from N(0, Sigma).
        Returns an array (draws, steps, n). Seeded, so runs are reproducible.
        """
        rng = np.random.default_rng(seed)
        n = self.B.shape[0]
        chol = np.linalg.cholesky(self.Sigma + 1e-10 * np.eye(n))
        out = np.empty((draws, steps, n))
        for d in range(draws):
            B = self.B + rng.standard_normal(self.B.shape) * self.post_sd
            hist = self.Y[-self.p :].copy()
            for step in range(steps):
                x = np.concatenate([[1.0], hist[::-1].ravel()])
                y = B @ x + chol @ rng.standard_normal(n)
                for j, path in (fixed or {}).items():
                    if step < len(path) and np.isfinite(path[step]):
                        y[j] = path[step]
                out[d, step] = y
                hist = np.vstack([hist[1:], y])
        return out

    def coefficient(self, equation: int, variable: int, lag: int = 1) -> tuple[float, float]:
        """Posterior mean and its t ratio (mean / posterior sd) for one lag."""
        n = self.B.shape[0]
        idx = 1 + (lag - 1) * n + variable
        mean = float(self.B[equation, idx])
        sd = float(self.post_sd[equation, idx])
        return mean, (mean / sd if sd > 0 else float("nan"))

    def forecast(self, steps: int, fixed: dict[int, np.ndarray] | None = None) -> np.ndarray:
        """Iterated forecasts; `fixed` imposes a path on some variables.

        `fixed[j]` gives variable j's value at each step (NaN leaves it free).
        Imposed values replace the forecast before the next step, so the other
        variables respond to them (conditioning by substitution, not the
        Waggoner-Zha shock-based conditional forecast).
        """
        hist = self.Y[-self.p :].copy()
        out = []
        for step in range(steps):
            x = np.concatenate([[1.0], hist[::-1].ravel()])
            y = self.B @ x
            for j, path in (fixed or {}).items():
                if step < len(path) and np.isfinite(path[step]):
                    y[j] = path[step]
            out.append(y)
            hist = np.vstack([hist[1:], y])
        return np.vstack(out)


def lb_p(resid: pd.Series, lags: int = 12) -> float:
    """Ljung-Box p-value, or NaN when the residual series is too short."""
    resid = resid.dropna()
    if len(resid) < lags + 5:
        return float("nan")
    return float(acorr_ljungbox(resid, lags=[lags], return_df=True)["lb_pvalue"].iloc[0])


def coef(params: pd.Series, name: str) -> float:
    """A fitted coefficient, or zero when the regressor was not included."""
    return float(params[name]) if name in params.index else 0.0


def scaled_condition(X) -> float:
    """Condition number of the centred, unit-variance regressors.

    Constant columns are dropped, so units and levels cannot raise it.
    """
    x = np.asarray(X, dtype=float)
    sd = x.std(axis=0)
    keep = sd > 1e-12 * np.maximum(np.abs(x).max(axis=0), 1.0)
    if keep.sum() < 2:
        return 1.0
    return float(np.linalg.cond((x[:, keep] - x[:, keep].mean(axis=0)) / sd[keep]))


def calendar_forecast(
    bvar: MinnesotaBVAR,
    last: pd.Period,
    through: pd.Period,
    fixed: dict[int, pd.Series] | None = None,
) -> pd.DataFrame:
    """Forecast from the sample's last month to `through`, indexed by month.

    Release lags can leave the sample ending before `m0 - 1`, so a step number
    is not a calendar month. `fixed` maps a variable to a monthly path to impose.
    """
    steps = (through - last).n
    index = pd.period_range(last + 1, through, freq="M")
    paths = None
    if fixed:
        paths = {j: s.reindex(index).to_numpy(dtype=float) for j, s in fixed.items()}
    if paths is None:
        return pd.DataFrame(bvar.forecast(steps), index=index)
    return pd.DataFrame(bvar.forecast(steps, paths), index=index)


def nowcast_level(level: pd.Series, through: pd.Period, max_p: int = 3) -> pd.Series:
    """Extend a monthly level to `through` with an AR on its log growth.

    Fills the ragged edge of a series published later than the others; observed
    months are never changed.
    """
    if level.index[-1] >= through:
        return level
    growth = (100 * np.log(level).diff()).dropna().to_numpy()
    p, beta = fit_ar(growth, max_p)
    index = pd.period_range(level.index[-1] + 1, through, freq="M")
    ahead = forecast_ar(growth, p, beta, len(index))
    values = float(level.iloc[-1]) * np.exp(np.cumsum(ahead) / 100.0)
    return pd.concat([level, pd.Series(values, index=index)])


def focus_annual(panel, series_id: str) -> dict[int, float]:
    g = panel.obs[panel.obs["series_id"] == series_id]
    if g.empty:
        return {}
    latest = g["ref_date"].max()
    g = g[g["ref_date"] == latest]
    out: dict[int, float] = {}
    for _, row in g.sort_values("ref_date").iterrows():
        extra = str(row["extra"]).strip()
        if not extra or extra.lower() == "nan":
            continue
        try:
            out[int(float(extra))] = float(row["value"])
        except ValueError:
            continue
    return out
