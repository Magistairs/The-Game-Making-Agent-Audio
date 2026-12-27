import json
import runpy
import sys
from collections import namedtuple

import pytest

import audio_files
import setup_check
import tools


# Minimal fake version_info: only major and minor are read by the version check.
_VersionInfo = namedtuple("VersionInfo", "major minor micro")


def test_lists_every_item_and_fails_with_install_lines_when_one_is_missing(monkeypatch, tmp_path, capsys):
    path, plinkfx, fonts, game = (tmp_path / name for name in ("path", "plinkfx", "fonts", "game"))
    for folder in (path, plinkfx, fonts, game):
        folder.mkdir()
    for tool in (path / "fluidsynth", path / "ffmpeg", path / "node", plinkfx / "plinkfx"):
        tool.touch(mode=0o755)
    monkeypatch.setenv("PATH", str(path))
    monkeypatch.setattr(tools.sys, "platform", "linux")
    monkeypatch.setattr(tools, "PLINKFX_DIR", plinkfx)
    monkeypatch.setattr(setup_check, "SOUNDFONT_DIRS", [fonts])
    monkeypatch.setattr(setup_check.importlib.util, "find_spec", lambda name: object())
    items = ("fluidsynth", "ffmpeg", "node", "plinkfx", "mido", "soundfont")

    # No SoundFont installed: the install lines.
    assert setup_check.main([str(game)]) == 1
    out = capsys.readouterr().out
    assert "soundfont: missing" in out
    assert all(line in out for line in tools.INSTALL_LINES["soundfont"])

    # An installed SoundFont is ok at once, with no manifest entry and no record command.
    (fonts / "gm.sf2").touch()
    assert setup_check.main([str(game)]) == 0
    assert capsys.readouterr().out.splitlines() == [f"{item}: ok" for item in items] + [f"  {fonts / 'gm.sf2'}"]

    (path / "ffmpeg").unlink()
    assert setup_check.main([str(game)]) == 1
    out = capsys.readouterr().out
    assert "ffmpeg: missing" in out
    assert all(line in out for line in tools.INSTALL_LINES["ffmpeg"])
    assert out.count(": ok") == len(items) - 1
    (path / "ffmpeg").touch(mode=0o755)

    # plinkfx is installed but cannot run without Node.js.
    (path / "node").unlink()
    assert setup_check.main([str(game)]) == 1
    lines = capsys.readouterr().out.splitlines()
    assert lines[2:6] == [
        "node: missing",
        "  Linux: sudo apt install nodejs npm",
        "  Windows: winget install OpenJS.NodeJS.LTS",
        "plinkfx: needs Node.js",
    ]
    (path / "node").touch(mode=0o755)

    for text in ("{", "{}", '{"files": [1]}'):
        (game / audio_files.MANIFEST).write_text(text, encoding="utf-8")
        assert setup_check.main([str(game)]) == 1
        out = capsys.readouterr().out
        assert f"cannot be read ({audio_files.MANIFEST}: " in out
        assert "plinkfx: ok" in out
    (game / audio_files.MANIFEST).unlink()

    # The plugin's declaration of its render scripts: missing, unusable, then without one script.
    declaration = tmp_path / "runnable-scripts.json"
    monkeypatch.setattr(setup_check, "RUNNABLE_SCRIPTS", declaration)
    both = "does not list scripts/render_music.py, scripts/sfx_plinkfx.py:"
    for text, reported in (
        (None, both),
        ("{", both),
        ("[]", both),
        ('{"scripts": ["scripts/render_music.py"]}', "does not list scripts/sfx_plinkfx.py:"),
    ):
        if text is not None:
            declaration.write_text(text, encoding="utf-8")
        assert setup_check.main([str(game)]) == 1
        assert f"{declaration}: missing or incomplete, {reported}" in capsys.readouterr().out


def test_lists_a_soundfont_once_when_a_symlink_points_to_it(monkeypatch, tmp_path, capsys):
    fonts, game = tmp_path / "fonts", tmp_path / "game"
    for folder in (fonts, game):
        folder.mkdir()
    (fonts / "gm.sf2").touch()
    (fonts / "default-GM.sf2").symlink_to(fonts / "gm.sf2")
    monkeypatch.setattr(setup_check, "SOUNDFONT_DIRS", [fonts])

    assert setup_check.installed_soundfonts(game) == [fonts / "gm.sf2"]


@pytest.mark.skipif(sys.platform == "win32", reason="Windows forbids a newline or a colon in a file name")
def test_skips_a_soundfont_whose_name_is_unsafe_in_a_shell_command(monkeypatch, tmp_path, capsys):
    fonts, game = tmp_path / "fonts", tmp_path / "game"
    for folder in (fonts, game):
        folder.mkdir()
    for name in ("$(touch x).sf2", "a\nsoundfont: ok.sf2", "plain.sf2"):
        (fonts / name).touch()
    monkeypatch.setattr(setup_check, "SOUNDFONT_DIRS", [fonts])

    setup_check.main([str(game)])
    lines = capsys.readouterr().out.splitlines()

    skipped = [line for line in lines if line.startswith(f"skipped a SoundFont in {fonts} because of its name, rename it")]
    assert len(skipped) == 2
    assert not any("$(" in line for line in lines)
    assert setup_check.installed_soundfonts(game) == [fonts / "plain.sf2"]


def test_python_version_check_exits_on_old_version(monkeypatch, capsys):
    monkeypatch.setattr(sys, "version_info", _VersionInfo(3, 11, 0))
    script_path = str(setup_check.__file__)
    with pytest.raises(SystemExit) as exc_info:
        runpy.run_path(script_path, run_name="__main__")
    assert exc_info.value.code == 1
    err = capsys.readouterr().err
    assert "python: too old (3.11, needs 3.12)" in err


def test_tgma_config_marks_runnable_scripts_as_sensitive():
    config = json.loads((tools.PLUGIN_ROOT / ".tgma" / "config.json").read_text(encoding="utf-8"))
    assert isinstance(config.get("sensitivePaths"), list)
    assert "runnable-scripts.json" in config["sensitivePaths"]


def test_runnable_scripts_lists_only_the_two_render_scripts():
    data = json.loads(setup_check.RUNNABLE_SCRIPTS.read_text(encoding="utf-8"))
    assert data == {"scripts": ["scripts/render_music.py", "scripts/sfx_plinkfx.py"]}
