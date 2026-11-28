from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

import pandas as pd

from .ingest import load_observations


@dataclass
class Panel:
    """As-of view of the curated data at a forecast origin.

    Only observations whose `release_date` is on or before `origin` are visible.
    Series are exposed as pandas objects indexed by period end:
      monthly -> PeriodIndex freq 'M'
      quarterly -> PeriodIndex freq 'Q'
      daily -> DatetimeIndex
    """

    origin: date
    obs: pd.DataFrame
    _cache: dict = field(default_factory=dict, repr=False)

    @classmethod
    def build(cls, origin: date, obs: pd.DataFrame | None = None) -> "Panel":
        if obs is None:
            obs = load_observations()
        visible = obs[obs["release_date"] <= origin].copy()
        return cls(origin=origin, obs=visible)

    def is_as_of(self) -> bool:
        """No visible row was released after the origin, or before its period ended."""
        return bool(
            (self.obs["release_date"] <= self.origin).all()
            and (self.obs["release_date"] >= self.obs["period_end"]).all()
        )

    def _rows(self, series_id: str) -> pd.DataFrame:
        return self.obs[self.obs["series_id"] == series_id]

    @staticmethod
    def _by_year(rows: pd.DataFrame) -> bool:
        if "extra" not in rows:
            return False
        extra = rows["extra"].fillna("").astype(str).str.strip()
        return extra[extra != ""].nunique() > 1

    def has_reference_years(self, series_id: str) -> bool:
        """Several values per survey date, one for each reference year."""
        return self._by_year(self._rows(series_id))

    def latest_by_year(self, series_id: str) -> tuple[pd.Timestamp, dict[int, float]]:
        """The newest visible survey of an annual series, by reference year."""
        g = self.obs[self.obs["series_id"] == series_id]
        if g.empty:
            raise KeyError(f"series {series_id} not available at {self.origin}")
        survey = g["ref_date"].max()
        g = g[g["ref_date"] == survey].sort_values("vintage_date")
        values = {
            int(float(extra)): float(value)
            for extra, value in zip(g["extra"], g["value"])
            if str(extra).strip() not in {"", "nan"}
        }
        return pd.Timestamp(survey), values

    def _raw(self, series_id: str) -> pd.DataFrame:
        if series_id not in self._cache:
            g = self._rows(series_id)
            if g.empty:
                raise KeyError(f"series {series_id} not available at {self.origin}")
            if self._by_year(g):
                raise ValueError(
                    f"{series_id} has one value per reference year; use latest_by_year"
                )
            g = g.sort_values(["ref_date", "vintage_date"])
            g = g.groupby("ref_date", as_index=False).tail(1)
            self._cache[series_id] = g
        return self._cache[series_id]

    def _converted(self, kind: str, series_id: str, build) -> pd.Series:
        """Convert once per panel; callers get their own copy."""
        key = (kind, series_id)
        if key not in self._cache:
            self._cache[key] = build(series_id)
        return self._cache[key].copy()

    def monthly(self, series_id: str) -> pd.Series:
        return self._converted("monthly", series_id, self._monthly)

    def quarterly(self, series_id: str) -> pd.Series:
        return self._converted("quarterly", series_id, self._quarterly)

    def annual(self, series_id: str) -> pd.Series:
        return self._converted("annual", series_id, self._annual)

    def daily(self, series_id: str) -> pd.Series:
        return self._converted("daily", series_id, self._daily)

    def _monthly(self, series_id: str) -> pd.Series:
        g = self._raw(series_id)
        freq = str(g["freq"].iloc[0])
        if freq == "D":
            idx = pd.DatetimeIndex(pd.to_datetime(g["ref_date"]))
            s = pd.Series(g["value"].to_numpy(), index=idx).sort_index()
            s = s.groupby(s.index.to_period("M")).last()
        elif freq == "M":
            idx = pd.PeriodIndex(pd.to_datetime(g["ref_date"]), freq="M")
            s = pd.Series(g["value"].to_numpy(), index=idx).sort_index()
        else:
            raise ValueError(f"{series_id}: freq {freq} is not monthly")
        s.index.name = "month"
        return s.astype(float)

    def _quarterly(self, series_id: str) -> pd.Series:
        g = self._raw(series_id)
        freq = str(g["freq"].iloc[0])
        if freq != "Q":
            raise ValueError(f"{series_id}: freq {freq} is not quarterly")
        idx = pd.PeriodIndex(pd.to_datetime(g["ref_date"]), freq="Q")
        s = pd.Series(g["value"].to_numpy(), index=idx).sort_index()
        s.index.name = "quarter"
        return s.astype(float)

    def _annual(self, series_id: str) -> pd.Series:
        g = self._raw(series_id)
        freq = str(g["freq"].iloc[0])
        if freq != "A":
            raise ValueError(f"{series_id}: freq {freq} is not annual")
        idx = pd.PeriodIndex(pd.to_datetime(g["ref_date"]), freq="Y")
        s = pd.Series(g["value"].to_numpy(), index=idx).sort_index()
        s.index.name = "year"
        return s.astype(float)

    def _daily(self, series_id: str) -> pd.Series:
        g = self._raw(series_id)
        idx = pd.DatetimeIndex(pd.to_datetime(g["ref_date"]))
        s = pd.Series(g["value"].to_numpy(), index=idx).sort_index()
        s.index.name = "date"
        return s.astype(float)

    def latest(self, series_id: str) -> tuple[pd.Period | pd.Timestamp, float]:
        g = self._raw(series_id)
        row = g.iloc[-1]
        freq = str(g["freq"].iloc[0])
        if freq == "M":
            return pd.Period(pd.Timestamp(row["ref_date"]), "M"), float(row["value"])
        if freq == "Q":
            return pd.Period(pd.Timestamp(row["ref_date"]), "Q"), float(row["value"])
        return pd.Timestamp(row["ref_date"]), float(row["value"])


def common_monthly(panel: Panel, series_ids: list[str]) -> pd.DataFrame:
    cols = {sid: panel.monthly(sid) for sid in series_ids}
    df = pd.DataFrame(cols).sort_index()
    return df
