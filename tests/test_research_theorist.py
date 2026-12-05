from __future__ import annotations

import re

from econ.agents import agents, load_config

THEORIST = next(a for a in agents(load_config()) if a.name == "theorist")


def test_description_covers_only_drafting_before_freeze():
    desc = THEORIST.description.lower()
    assert "draft" in desc and "before it is frozen" in desc
    assert not re.search(r"\brung", desc)


def test_prompt_drafts_before_freeze_and_never_picks_a_rung():
    text = THEORIST.prompt_path.read_text()
    assert "Draft a new model card and its revision ladder before the card is frozen" in text
    assert not re.search(r"\brung", text, re.IGNORECASE)


def test_output_shape_has_no_rung_field():
    text = THEORIST.prompt_path.read_text()
    keys = re.findall(r'^\s*"(\w+)":', text, re.MULTILINE)
    assert keys == ["role", "diagnosis", "action", "rationale", "card_patch"]
