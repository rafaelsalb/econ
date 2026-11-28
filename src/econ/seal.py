"""The one-time lockbox rule, enforced where outputs are written.

Once `registry/lockbox.json` exists, anything that saves or scores a window
reaching the lockbox is refused unless the caller gives a reason, which is
appended to `registry/lockbox_overrides.jsonl`.

Exempt: `econ report`. It issues forward forecasts from the latest data, writes
nothing to the registry and joins no realised outcome, so it cannot inform
model selection. Unsaved (`save=False`) backtests are exempt for the same reason.
"""

from __future__ import annotations

import json
from datetime import date, datetime

from . import config


class LockboxSealed(RuntimeError):
    pass


def require_open_window(end: date, *, action: str, reason: str | None = None) -> None:
    if end < date.fromisoformat(config.LOCKBOX_START):
        return
    if not (config.REGISTRY / "lockbox.json").exists():
        return
    reason = (reason or "").strip()
    if not reason:
        raise LockboxSealed(
            f"{action} through {end} reaches the sealed lockbox "
            f"({config.LOCKBOX_START} onwards); pass --unseal-reason to record why"
        )
    entry = {
        "at": datetime.now().isoformat(timespec="seconds"),
        "action": action,
        "end": str(end),
        "reason": reason,
    }
    with (config.REGISTRY / "lockbox_overrides.jsonl").open("a") as fh:
        fh.write(json.dumps(entry) + "\n")
