"""Skill descriptions lead with the use case shown in the skill list; they and the skills stay short."""

import re

import tools

# Every session loads every description, used or not. The longest is 200 characters.
MAX_LENGTH = 220
# After a compaction, Claude Code attaches again only the first 5,000 tokens of a skill.
MAX_SKILL_LENGTH = 20_000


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


def test_skills_survive_a_compaction():
    lengths = {skill.parent.name: len(skill.read_text(encoding="utf-8")) for skill, _ in headers()}
    assert {name: length for name, length in lengths.items() if length > MAX_SKILL_LENGTH} == {}
