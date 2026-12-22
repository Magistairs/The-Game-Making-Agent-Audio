"""Without mido, the music scripts still start, and give its install line when they need it."""

import runpy
import sys
from pathlib import Path

import pytest

import direction
import audio_files
import lint_score
import rebuild
import render_music
import score
import tools
from test_rebuild import add_sound, fake_render

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
MUSIC_SCRIPTS = ["score.py", "render_music.py", "lint_score.py", "direction.py", "rebuild.py"]
SONG = """
SONG = {
    "tempo": 120,
    "key": "C",
    "instruments": {"lead": 73},
    "sections": {"a": {"lead": [("C5", 4)]}},
    "form": ["a"],
}
"""
DIRECTION = """
{"styles": {"one": {
    "soundfont": "font.sf2",
    "instruments": {"lead": 73},
    "moods": {"slow": {"tempo": [100, 140], "key": "C"}}
}}}
"""


def line():
    return f"mido is not available. Install it with: {tools.install_line('mido')}"


def test_module_returns_the_module_or_a_stand_in_that_names_the_install_line(monkeypatch):
    assert tools.module("json") is sys.modules["json"]

    monkeypatch.setitem(sys.modules, "mido", None)  # an import of mido now fails
    stand_in = tools.module("mido")

    assert not hasattr(stand_in, "__wrapped__")  # looking at it is not a use
    with pytest.raises(tools.MissingTool) as error:
        stand_in.MidiFile()
    assert str(error.value) == line()


@pytest.mark.parametrize("script", MUSIC_SCRIPTS)
def test_script_starts_and_prints_its_help_without_mido(monkeypatch, capsys, script):
    monkeypatch.setitem(sys.modules, "mido", None)
    for name in ("score", "render_music"):  # loaded again without mido, put back after the test
        monkeypatch.delitem(sys.modules, name)

    main = runpy.run_path(str(SCRIPTS / script))["main"]
    with pytest.raises(SystemExit) as stop:
        main(["--help"])

    assert stop.value.code == 0
    assert capsys.readouterr().out.startswith("usage:")


@pytest.fixture
def project(monkeypatch, tmp_path):
    """A project with a song, its direction file and a SoundFont, on a machine without mido."""
    (tmp_path / "song.py").write_text(SONG, encoding="utf-8")
    (tmp_path / "audio").mkdir()
    (tmp_path / "audio" / "audio-direction.json").write_text(DIRECTION, encoding="utf-8")
    (tmp_path / "font.sf2").touch()
    audio_files.add(tmp_path, "font.sf2", "soundfont", "a package")
    monkeypatch.chdir(tmp_path)
    for script in (score, render_music):
        monkeypatch.setattr(script, "mido", tools.MissingModule("mido"))
    monkeypatch.setattr(tools, "require", lambda name: name)
    return tmp_path


@pytest.mark.parametrize(
    "main, argv",
    [
        (score.main, ["song.py", "-o", "song.mid"]),
        (lint_score.main, ["song.py"]),
        (direction.main, ["check", "."]),
        (direction.main, ["song", ".", "song.py", "--style", "one", "--mood", "slow"]),
        (render_music.main, [".", "song.py", "--soundfont", "font.sf2", "-o", "audio/loop.ogg"]),
    ],
)
def test_script_gives_the_install_line_of_mido_and_writes_nothing(project, capsys, main, argv):
    before = sorted(project.rglob("*"))

    assert main(argv) == 2

    captured = capsys.readouterr()
    assert (captured.out, captured.err) == ("", line() + "\n")
    assert sorted(project.rglob("*")) == before


def test_rebuild_renders_the_sounds_and_gives_the_install_line_for_a_song(project, monkeypatch, capsys):
    fake_render(monkeypatch)
    sound = add_sound(project, "coin.ogg")
    audio_files.add(project, "assets/audio/loop.ogg", "music", "song.py", ["font.sf2"], "music", True)
    assert (rebuild.main([str(project)]), sound.read_bytes()) == (1, b"new")
    assert capsys.readouterr().out.splitlines()[1] == f"assets/audio/loop.ogg: skipped: {line()}"
