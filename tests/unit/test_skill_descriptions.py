"""Skill descriptions lead with the use case shown in the skill list, and stay short."""

import re

import tools

# Every session loads every description, used or not. The longest is 200 characters.
MAX_LENGTH = 220


def headers():
    for skill in (tools.PLUGIN_ROOT / "skills").glob("*/SKILL.md"):
        yield skill, skill.read_text(encoding="utf-8").split("---\n", 2)[1]


def test_descriptions_lead_with_the_trigger():
    for skill, header in headers():
        # Check only the opening words, allowing quoted and block scalars.
        assert re.search(r"""^description:\s*(?:[>|][+-]?\s+|["']?)Use when\s+\S""", header, re.M), skill


def test_descriptions_stay_short():
    for skill, header in headers():
        # All that follows `description:` in the header: a block scalar counts its lines too.
        description = " ".join(re.split(r"^description:", header, flags=re.M)[1].split())
        assert 0 < len(description) <= MAX_LENGTH, (skill, len(description))
