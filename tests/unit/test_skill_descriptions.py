"""Skill descriptions lead with the use case shown in the skill list."""

import re

import tools


def test_descriptions_lead_with_the_trigger():
    for skill in (tools.PLUGIN_ROOT / "skills").glob("*/SKILL.md"):
        header = skill.read_text(encoding="utf-8").split("---\n", 2)[1]
        # Check only the opening words, allowing quoted and block scalars.
        assert re.search(r"""^description:\s*(?:[>|][+-]?\s+|["']?)Use when\s+\S""", header, re.M), skill
