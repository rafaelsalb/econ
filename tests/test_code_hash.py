from __future__ import annotations

import shutil

import pytest

from econ import config
from econ.utils import FORECAST_CODE, code_hash


@pytest.fixture
def tree(tmp_path):
    shutil.copytree(config.ROOT / "src", tmp_path / "src")
    return tmp_path


def _touch(tree, relative):
    with (tree / "src" / "econ" / relative).open("a") as fh:
        fh.write("\n# edited\n")


@pytest.mark.parametrize("module", ["web.py", "dev/gates.py", "cli.py", "report.py"])
def test_unrelated_edits_keep_the_hash(tree, module):
    before = code_hash(tree)
    _touch(tree, module)
    assert code_hash(tree) == before


@pytest.mark.parametrize(
    "module", ["vintage.py", "models/monetarist.py", "models/bridge.py", "targets.py"]
)
def test_forecast_code_edits_change_the_hash(tree, module):
    before = code_hash(tree)
    _touch(tree, module)
    assert code_hash(tree) != before


@pytest.mark.parametrize(
    "statement",
    ["from ..web import app", "from .. import report", "import econ.evaluate",
     "def f():\n    from ..registry import read_forecasts"],
)
def test_a_model_importing_unlisted_code_fails(tree, statement):
    with (tree / "src" / "econ" / "models" / "common.py").open("a") as fh:
        fh.write(f"\n{statement}\n")
    with pytest.raises(RuntimeError, match="FORECAST_CODE"):
        code_hash(tree)


def test_every_listed_module_exists():
    for pattern in FORECAST_CODE:
        assert list((config.ROOT / "src" / "econ").glob(pattern)), pattern
