"""Report sentences derived from decision files and scoreboards."""

from __future__ import annotations

import pandas as pd

HEADLINE_CELLS = [("ipca_12m", 12, "IPCA 12m h=12"), ("selic", 12, "Selic h=12")]


def school_summary(decisions: dict[str, dict]) -> str:
    if not decisions:
        return "No loop decisions are recorded."
    if all(d["status"] == "REJECTED" for d in decisions.values()):
        return f"All {len(decisions)} school models are rejected on the validation window."
    parts = [f"`{m}` is `{d['status']}`" for m, d in sorted(decisions.items())]
    return "School states: " + ", ".join(parts) + "."


def rejection_reasons(decisions: dict[str, dict]) -> list[str]:
    out = []
    for model_id, terminal in decisions.items():
        messages = [b["message"] for b in terminal.get("blocking", [])][:2]
        if terminal["status"] == "REJECTED" and messages:
            out.append(f"- `{model_id}`: " + " ".join(m.rstrip(".") + "." for m in messages))
    return out


def _beats_focus(board: pd.DataFrame, window: str, who: str) -> list[str]:
    if board.empty or "focus_ratio" not in board:
        return []
    out = []
    for target, horizon, label in HEADLINE_CELLS:
        cell = board[(board["target"] == target) & (board["horizon"] == horizon)]
        cell = cell[cell["model_id"] != "focus_consensus"].dropna(subset=["focus_ratio"])
        if cell.empty:
            continue
        winners = cell[cell["focus_ratio"] < 1].sort_values("focus_ratio")
        if winners.empty:
            out.append(f"- No {who} beats Focus on {window} for {label}.")
        else:
            names = ", ".join(
                f"`{row.model_id}` ({row.focus_ratio:.3f})" for row in winners.itertuples()
            )
            verb = "beats" if len(winners) == 1 else "each beat"
            out.append(f"- {names} {verb} Focus on {window} for {label} (RMSE ratio).")
    return out


def interpretation(
    decisions: dict[str, dict],
    score: pd.DataFrame,
    ensemble: pd.DataFrame,
    lock: pd.DataFrame,
    lock_ensemble: pd.DataFrame,
) -> list[str]:
    return [
        f"- {school_summary(decisions)}",
        *rejection_reasons(decisions),
        *_beats_focus(score, "validation", "single model"),
        *_beats_focus(ensemble, "validation", "ensemble"),
        *_beats_focus(lock, "the lockbox", "single model"),
        *_beats_focus(lock_ensemble, "the lockbox", "ensemble"),
    ]
