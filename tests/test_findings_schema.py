import json

import pytest

from econ.agents import render_all
from econ.findings import DEFECT_FIELDS, validate_defect, validate_result

DEFECT = {
    "id": "adequacy-gdp-h1",
    "code": "D5",
    "severity": "high",
    "claim": "gdp_qq h=1 loses to the random walk.",
    "file": "in/diagnostics.json",
    "line": None,
    "check": "Theil U for gdp_qq at h=1 in in/diagnostics.json is above 1.",
}
RESULT = {
    "role": "critic_adequacy",
    "defects": [DEFECT],
    "recommendation": "revise",
    "reasoning": "One gate fails.",
}


def _with(**changes):
    return {**RESULT, "defects": [{**DEFECT, **changes}]}


def test_valid_result_has_no_problems():
    assert validate_result(RESULT) == []
    assert validate_result(json.dumps(RESULT)) == []
    assert validate_result({**RESULT, "defects": []}) == []


def test_code_defect_needs_a_line():
    problems = validate_result(_with(file="in/src/econ/loop.py"))
    assert problems == [
        "defects[0].line: null is only allowed for an input file "
        "(a path under in/ but not in/src/)"
    ]
    assert validate_result(_with(file="in/src/econ/loop.py", line=88)) == []
    # the null-line exception is decided on the normalized path
    assert validate_result(_with(file="in/../in/src/econ/loop.py", line=None)) == problems


@pytest.mark.parametrize(
    "file",
    [
        "src/econ/loop.py",
        "/in/diagnostics.json",
        "in/../src/econ/loop.py",
        "in/src/../../x",
        "in",
        "in/",
        "",
        None,
    ],
)
def test_file_must_be_a_relative_path_under_in(file):
    problems = validate_result(_with(file=file, line=88))
    assert problems == [f"defects[0].file: must be a relative path under in/, got {file!r}"]


@pytest.mark.parametrize("field", DEFECT_FIELDS)
def test_every_defect_field_is_required(field):
    defect = {k: v for k, v in DEFECT.items() if k != field}
    problems = validate_result({**RESULT, "defects": [defect]})
    assert f"defects[0]: missing field '{field}'" in problems


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"code": "D8"}, "code"),
        ({"code": "d1"}, "code"),
        ({"code": ["D1"]}, "code"),
        ({"severity": "critical"}, "severity"),
        ({"claim": "   "}, "claim"),
        ({"id": ""}, "id"),
        ({"check": None}, "check"),
        ({"file": 7}, "file"),
        ({"line": 0}, "line"),
        ({"line": "88"}, "line"),
        ({"line": True}, "line"),
        ({"line": 1.5}, "line"),
    ],
)
def test_bad_values_are_reported_with_their_field(change, field):
    problems = validate_result(_with(**change))
    assert any(p.startswith(f"defects[0].{field}") for p in problems), problems


def test_duplicate_ids_are_reported():
    problems = validate_result({**RESULT, "defects": [DEFECT, DEFECT]})
    assert problems == ["defects[1].id: duplicate id 'adequacy-gdp-h1'"]


def test_result_level_fields_are_checked():
    problems = validate_result({**RESULT, "recommendation": "maybe", "defects": "none"})
    assert any(p.startswith("result.recommendation") for p in problems)
    assert "result.defects: must be a list" in problems


def test_defect_must_be_an_object():
    assert validate_defect(None, "defects[0]") == [
        "defects[0]: expected an object, got NoneType"
    ]


@pytest.mark.parametrize(
    "payload",
    [
        None,
        42,
        [],
        "not json",
        "[1, 2",
        b"\xff\xfe",
        "NaN",
        "[" * 200_000,
        {"defects": [None, "D1", 3]},
        {
            "role": "x",
            "defects": [{"code": ["D1"], "line": {"n": 1}}],
            "recommendation": ["uphold"],
            "reasoning": "ok",
        },
    ],
)
def test_malformed_input_returns_problems_without_raising(payload):
    problems = validate_result(payload)
    assert problems
    assert all(isinstance(p, str) and p for p in problems)


@pytest.mark.parametrize("name", ["critic_adequacy", "critic_fidelity"])
def test_critic_prompts_ask_for_checkable_defects(name):
    text = next(t for p, t in render_all().items() if p.stem == f"econ-{name}")
    for field in DEFECT_FIELDS:
        assert f'"{field}"' in text, f"{name} does not ask for {field}"
