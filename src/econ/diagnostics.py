from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

import numpy as np
import pandas as pd



def stability(before: dict, after: dict) -> dict:
    out = {}
    blocks = sorted(set(before.get("params", {})) | set(after.get("params", {})))
    for block in blocks:
        b = before["params"].get(block)
        a = after["params"].get(block)
        if b is None or a is None:
            continue
        keys = sorted(set(b) & set(a))
        out[block] = {
            k: {
                "before": float(b[k]),
                "after": float(a[k]),
                "sign_flip": bool(np.sign(b[k]) != np.sign(a[k])),
                "abs_change": float(abs(a[k] - b[k])),
            }
            for k in keys
        }
        out[block]["_sign_flips"] = int(
            sum(1 for k in keys if np.sign(b[k]) != np.sign(a[k]))
        )
    return out


def forecast_sanity(rows: list) -> dict:
    checks = {}
    for target, lo, hi in [
        ("ipca_m", -5.0, 5.0),
        ("ipca_12m", -5.0, 40.0),
        ("gdp_qq", -15.0, 15.0),
        ("selic", 0.0, 40.0),
    ]:
        vals = [r.point for r in rows if r.target == target]
        checks[target] = {
            "min": float(min(vals)) if vals else None,
            "max": float(max(vals)) if vals else None,
            "finite": bool(all(np.isfinite(vals))),
            "in_range": bool(vals and min(vals) >= lo and max(vals) <= hi),
        }
    return checks


@dataclass
class Defect:
    code: str
    severity: str
    message: str
    evidence: dict = field(default_factory=dict)
    owner: str = "modeler"

    def to_dict(self) -> dict:
        return {
            "code": self.code,
            "severity": self.severity,
            "message": self.message,
            "evidence": self.evidence,
            "owner": self.owner,
        }
