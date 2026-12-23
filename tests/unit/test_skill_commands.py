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


def test_the_excerpt_command_takes_the_source_from_a_file():
    """A pack's author writes it: in a command, the shell would expand it."""
    text = (ROOT / "skills" / "sfx-layers" / "SKILL.md").read_text(encoding="utf-8")
    [excerpt] = [command for command in commands(text) if 'sfx_layers.py" excerpt' in command]
    assert '--source-file "<source file>"' in excerpt
    assert not re.search(r"--source(?!-file)", text)
    for rule in ("editing tool", "never in a command"):
        assert rule in text, rule


def test_sound_effect_guides_refuse_unsafe_input_file_names():
    """A sound pack's author names the files: in a command, the shell would expand them."""
    for guide in ("sfx-plinkfx/SKILL.md", "audio/sound-design.md"):
        text = (ROOT / "skills" / guide).read_text(encoding="utf-8")
        [rule] = [part for part in text.split("\n\n") if part.startswith("**File names in commands.**")]
        rule = " ".join(rule.split())
        for words in (
            "any file or folder name",
            "input files included",
            "`--candidate`, `--current` and `--music`",
            "control character",
            '``$ ` " \\ ; & | < > ( )``',
            "never put it in a shell command",
        ):
            assert words in rule, (guide, words)


def test_the_hand_over_sends_the_ogg_itself_and_keeps_its_rules():
    for skill in SKILLS:
        text = (ROOT / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")
        words = " ".join(text.split())
        assert not re.search(r"m4a|aac|listening_copy|cannot read OGG", words, flags=re.I), skill
        if skill == "music-adaptive":  # its hand-over is that of music-soundfont
            continue
        assert "put the file itself in the conversation with the session's tool that sends files" in words, skill
        assert "give it alone only when the session has no such tool" in words, skill
        assert "Never play a sound unasked" in words, skill
        assert "never say that it sounds good" in words, skill
        assert ("offer to play it" in words) == (skill != "sfx-layers"), skill
        assert ("or the OGG when there is only an OGG" in words) == (skill != "music-soundfont"), skill


def test_a_hummed_melody_is_read_with_the_correction():
    text = (ROOT / "skills" / "music-soundfont" / "melody.md").read_text(encoding="utf-8")
    [reading] = [command for command in commands(text) if "hum_notes.py" in command]
    assert reading.endswith(" --correct")


def test_skill_commands_quote_every_path():
    assert unquoted_paths("`ffplay <file>`\n```sh\nrender \\\n    -o assets/theme.ogg\n```\n") == [
        "assets/theme.ogg",
        "<file>",
    ]
    for skill in SKILLS:
        text = (ROOT / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")
        assert list(commands(text)), skill
        assert unquoted_paths(text) == [], skill
    for guide in ("arrangement.md", "melody.md"):
        text = (ROOT / "skills" / "music-soundfont" / guide).read_text(encoding="utf-8")
        assert unquoted_paths(text) == [], guide
