"""The research roster after the modeler was retired (DEV-0032)."""

from __future__ import annotations

from econ.agents import agents, load_config


def test_research_roster_is_exact():
    names = {a.name for a in agents(load_config())}
    assert names == {"theorist", "critic_fidelity", "critic_adequacy", "librarian"}
