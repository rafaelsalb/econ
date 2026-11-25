import re

from econ import config
from econ.agents import render_all

METHOD = config.ROOT / "docs" / "METHOD.md"
# A prompt asks for defect codes if it names one (D1-D7) or the "D-code" slot.
CODE_MENTION = re.compile(r"\bD[1-7]\b|D-code")
ASKS_FOR_CODES = {"critic_adequacy", "critic_fidelity", "librarian", "modeler"}


def _taxonomy_rows() -> dict[str, str]:
    lines = re.findall(r"^\| D[1-7] \|.*$", METHOD.read_text(), re.M)
    return {line.split("|")[1].strip(): line for line in lines}


def test_taxonomy_has_seven_codes():
    assert list(_taxonomy_rows()) == [f"D{i}" for i in range(1, 8)]


def test_rendered_prompts_define_every_code():
    rows = _taxonomy_rows()
    rendered = {
        path.stem.removeprefix("econ-"): text
        for path, text in render_all().items()
        if CODE_MENTION.search(text)
    }
    assert ASKS_FOR_CODES <= set(rendered)
    for name in ASKS_FOR_CODES:
        for code, row in rows.items():
            assert row in rendered[name], f"{name} does not define {code}"
