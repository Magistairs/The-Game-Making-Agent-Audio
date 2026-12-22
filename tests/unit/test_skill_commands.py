"""The commands of the process skills put every song, set, recipe and output path between double quotes."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILLS = ("music-soundfont", "music-adaptive", "sfx-plinkfx", "sfx-layers")
# A placeholder (but <sound>, a catalogue name), a path with a folder or a file name.
PATH = re.compile(r"<(?!sound>)[^>]*>|\S*/\S*|\S+\.(?:py|json|ogg|wav)\b")


def commands(text):
    """The command lines of a skill: those of its sh blocks and its inline commands."""
    for block in re.findall(r"```sh\n(.*?)```", text, flags=re.S):
        yield from re.sub(r"\\\n\s*", "", block).splitlines()
    yield from re.findall(r"`((?:python3?|ffmpeg|ffplay|node|direction\.py) [^`\n]*)`", text)


def unquoted_paths(text):
    # The first word is the program (`direction.py`), not an argument.
    arguments = (re.sub(r'"[^"]*"', '""', command).split()[1:] for command in commands(text))
    return [path for words in arguments for path in PATH.findall(" ".join(words))]


def test_the_excerpt_command_takes_source_licence_and_credit_from_a_file():
    """A pack's author writes these three: in a command, the shell would expand them."""
    text = (ROOT / "skills" / "sfx-layers" / "SKILL.md").read_text(encoding="utf-8")
    [excerpt] = [command for command in commands(text) if 'sfx_layers.py" excerpt' in command]
    assert '--credits "<credits file>"' in excerpt
    assert not re.search("--source|--licence|--attribution", text)
    for rule in ('"source"', '"licence"', '"attribution"', "editing tool", "never in a command"):
        assert rule in text, rule


def test_skill_commands_quote_every_path():
    assert unquoted_paths("`ffplay <file>`\n```sh\nrender \\\n    -o assets/theme.ogg\n```\n") == [
        "assets/theme.ogg",
        "<file>",
    ]
    for skill in SKILLS:
        text = (ROOT / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")
        assert list(commands(text)), skill
        assert unquoted_paths(text) == [], skill
