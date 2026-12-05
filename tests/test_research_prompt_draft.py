import re

from econ import config

PROMPT_DIR = config.ROOT / "config" / "prompts"
# Early-draft rule: write a draft right after reading the inputs, then overwrite it.
DRAFT_RULE = re.compile(
    r"right after reading .*?draft of `/workspace/out/result\.json`.*?overwrite",
    re.IGNORECASE | re.DOTALL,
)


def test_every_research_prompt_writes_an_early_draft():
    prompts = sorted(PROMPT_DIR.glob("*.md"))
    assert prompts
    for path in prompts:
        assert DRAFT_RULE.search(path.read_text()), f"{path.stem} lacks the early-draft rule"
