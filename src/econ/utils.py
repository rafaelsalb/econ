from __future__ import annotations

import ast
import hashlib
import json
from calendar import monthrange
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pandas as pd


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_obj(obj: Any) -> str:
    payload = json.dumps(obj, sort_keys=True, default=str).encode()
    return hashlib.sha256(payload).hexdigest()


# The code that can change a forecast, relative to src/econ. Editing anything
# else (web, controller, reports, scoring) leaves run ids alone.
FORECAST_CODE = (
    "models/*.py",
    "backtest.py",
    "config.py",
    "ingest.py",
    "sources.py",
    "targets.py",
    "utils.py",
    "vintage.py",
)


def _local_imports(path: Path, package: Path) -> set[Path]:
    """Files of this package that `path` imports, at any depth of the file."""
    found: set[Path] = set()

    def add(parts: list[str]) -> None:
        target = package.joinpath(*parts)
        if target.with_suffix(".py").is_file():
            found.add(target.with_suffix(".py"))
        elif parts and target.is_dir():
            found.add(target / "__init__.py")

    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.startswith(f"{package.name}."):
                    add(alias.name.split(".")[1:])
        elif isinstance(node, ast.ImportFrom):
            module = node.module.split(".") if node.module else []
            if node.level:
                base = list(path.parent.relative_to(package).parts)
                base = base[: len(base) - (node.level - 1)]
            elif module[:1] == [package.name]:
                base, module = [], module[1:]
            else:
                continue
            add(base + module)
            for alias in node.names:  # `from .. import web`
                add(base + module + [alias.name])
    return found


def code_hash(root: Path) -> str:
    package = root / "src" / "econ"
    listed = {path for pattern in FORECAST_CODE for path in package.glob(pattern)}
    # A model may only reach listed code, or the hash would miss a change.
    queue = sorted(package.glob("models/*.py")) + [package / "vintage.py"]
    seen: set[Path] = set()
    while queue:
        path = queue.pop()
        if path in seen:
            continue
        seen.add(path)
        for imported in _local_imports(path, package):
            if imported.name == "__init__.py":
                continue
            if imported not in listed:
                raise RuntimeError(
                    f"{path.relative_to(root)} imports {imported.relative_to(root)}, "
                    "which is not in FORECAST_CODE"
                )
            queue.append(imported)
    h = hashlib.sha256()
    for path in sorted(listed):
        h.update(path.relative_to(root).as_posix().encode())
        h.update(path.read_bytes())
    return h.hexdigest()


def month_end(d: date) -> date:
    return date(d.year, d.month, monthrange(d.year, d.month)[1])


def quarter_end(d: date) -> date:
    q = (d.month - 1) // 3
    month = q * 3 + 3
    return month_end(date(d.year, month, 1))


def quarter_start(d: date) -> date:
    month = ((d.month - 1) // 3) * 3 + 1
    return date(d.year, month, 1)


def last_weekday(d: date) -> date:
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d


def monthly_origins(start: date, end: date) -> list[date]:
    origins = []
    cur = date(start.year, start.month, 1)
    while cur <= end:
        origins.append(last_weekday(month_end(cur)))
        cur = (pd.Timestamp(cur) + pd.offsets.MonthBegin(1)).date()
    return [o for o in origins if start <= o <= end]


def json_default(value: Any) -> Any:
    if isinstance(value, (date, pd.Timestamp)):
        return value.isoformat()
    if hasattr(value, "item"):
        return value.item()
    raise TypeError(f"not serializable: {type(value)}")
