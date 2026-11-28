"""Unit-safe interest and inflation rates (improvement plan A2).

Naming convention for derived columns, in every model:

  `_ann`  percent per year
  `_q`    percent per quarter
  `_m`    percent per month

Rates are converted by compounding, never by multiplying or dividing by 12.
A real rate is built only from two rates in the same unit; `real_rate` checks
the declared units, so subtracting a monthly inflation rate from an annual
policy rate (the FTPL v1.0 defect) raises instead of producing a number.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

PERIODS = {"ann": 1, "q": 4, "m": 12}


def _periods(unit: str) -> int:
    if unit not in PERIODS:
        raise ValueError(f"unknown rate unit {unit!r}; use one of {sorted(PERIODS)}")
    return PERIODS[unit]


def convert(rate, from_unit: str, to_unit: str):
    """Convert a percent rate between per-year, per-quarter and per-month."""
    power = _periods(from_unit) / _periods(to_unit)
    if isinstance(rate, (list, tuple)):
        rate = np.asarray(rate, dtype=float)
    return ((1.0 + rate / 100.0) ** power - 1.0) * 100.0


def annualise(monthly):
    return convert(monthly, "m", "ann")


def annualise_q(quarterly):
    return convert(quarterly, "q", "ann")


def to_monthly(annual):
    return convert(annual, "ann", "m")


def to_quarterly(annual):
    return convert(annual, "ann", "q")


def real_rate(nominal, inflation, nominal_unit: str = "ann", inflation_unit: str = "ann"):
    """Exact Fisher real rate, in the inputs' common unit.

    Both inputs must carry the same declared unit; a mismatch is an error, not
    a silent conversion, so a card's equation and its code cannot disagree.
    """
    if nominal_unit != inflation_unit:
        raise ValueError(
            f"real rate from mismatched units: nominal {nominal_unit!r}, inflation {inflation_unit!r}"
        )
    _periods(nominal_unit)
    return ((1.0 + nominal / 100.0) / (1.0 + inflation / 100.0) - 1.0) * 100.0


def unit_of(column: str) -> str | None:
    """The unit a column name declares by its suffix, if any."""
    for unit in ("ann", "q", "m"):
        if column.endswith(f"_{unit}"):
            return unit
    return None
