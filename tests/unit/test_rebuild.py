from pathlib import Path

import pytest

import audio_files
import measure
import rebuild
import render_music
import sfx_plinkfx

VALUES = {"duration": 1.0, "true peak": -6.0, "max momentary loudness": -16.0}


def fake_render(monkeypatch, content=b"new"):
    """Fake sfx_plinkfx.make and the measurement; return the sounds rendered."""
    rendered = []

    def make(project, sound, category, replace, suffixes, takes, destination):
        rendered.append((sound, takes))
        stem = Path(sound).stem if takes == [None] else f"{Path(sound).stem}-{takes[0]}"
        file = destination / "assets" / "audio" / (stem + suffixes[0])
        file.parent.mkdir(parents=True)
        file.write_bytes(content)
        audio_files.add(destination, file, "sfx", "as rendered", category=category)
        return 0

    monkeypatch.setattr(sfx_plinkfx, "make", make)
    monkeypatch.setattr(measure, "measure", lambda path, loop, targets, category: (dict(VALUES), False))
    return rendered


def add_sound(project, name, source="plinkfx sound coin", category="ui", content=b"old"):
    file = project / "assets" / "audio" / name
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes(content)
    audio_files.add(project, file, "sfx", source, category=category)
    return file


def snapshot(project):
    return {path: path.read_bytes() for path in project.rglob("*") if path.is_file()}


def test_check_changes_nothing_and_a_run_replaces_the_changed_file(tmp_path, monkeypatch, capsys):
    fake_render(monkeypatch)
    sound = add_sound(tmp_path, "coin.ogg")
    before = snapshot(tmp_path)

    assert rebuild.main([str(tmp_path), "--check"]) == 1
    assert snapshot(tmp_path) == before
    assert capsys.readouterr().out.startswith("assets/audio/coin.ogg: changed (before: duration 1.000 s")

    assert rebuild.main([str(tmp_path)]) == 0  # a successful rebuild, even one that replaced a file
    assert sound.read_bytes() == b"new"
    capsys.readouterr()
    assert rebuild.main([str(tmp_path), "--check"]) == 0
    assert capsys.readouterr().out == "assets/audio/coin.ogg: same\n"


@pytest.mark.parametrize("loop", [True, False])
def test_a_song_is_rebuilt_with_its_soundfont_as_a_loop_or_a_piece(tmp_path, monkeypatch, capsys, loop):
    (tmp_path / "song.py").write_text("", encoding="utf-8")
    file = "assets/audio/loop.ogg"
    audio_files.add(tmp_path, "font.sf2", "soundfont", "")
    audio_files.add(tmp_path, file, "music", "song.py", ["font.sf2"], "music", loop)
    seen = []

    def render(project, song, soundfont, output, destination, piece):
        seen.append((song, soundfont, output, piece))
        (destination / output).parent.mkdir(parents=True)
        (destination / output).write_bytes(b"new")
        audio_files.add(destination, output, "music", song, [soundfont], "music", not piece)
        return 0

    monkeypatch.setattr(render_music, "render", render)
    monkeypatch.setattr(measure, "measure", lambda path, loop, targets, category: (dict(VALUES), False))
    monkeypatch.setitem(VALUES, "integrated loudness", -18.0)

    assert rebuild.main([str(tmp_path), "--check"]) == 1

    assert seen == [("song.py", "font.sf2", file, not loop)]
    assert capsys.readouterr().out.startswith(f"{file}: changed")


def test_a_loop_of_a_track_set_is_skipped(tmp_path, capsys):
    (tmp_path / "set.py").write_text("SET = {}", encoding="utf-8")
    (tmp_path / "font.sf2").touch()
    audio_files.add(tmp_path, "font.sf2", "soundfont", "a package")
    file = "assets/audio/run-boss.ogg"
    audio_files.add(tmp_path, file, "music", "set.py", ["font.sf2"], "music", True)

    assert rebuild.main([str(tmp_path)]) == 0

    assert capsys.readouterr().out == f"{file}: skipped: adaptive music sets are not rebuilt\n"


def test_an_entry_missing_a_key_is_skipped_and_only_limits_the_run(tmp_path, monkeypatch, capsys):
    rendered = fake_render(monkeypatch)
    add_sound(tmp_path, "coin-2.ogg", content=b"new")
    add_sound(tmp_path, "no-category.ogg", category=None)
    add_sound(tmp_path, "no-source.ogg", source="")
    audio_files.add(tmp_path, "assets/audio/loop.ogg", "music", "song.py", category="music")

    # Unchanged and skipped files only: nothing to report in the exit code.
    assert rebuild.main([str(tmp_path), "--check"]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "assets/audio/coin-2.ogg: same",
        "assets/audio/loop.ogg: skipped: no soundfonts",
        "assets/audio/no-category.ogg: skipped: no category",
        "assets/audio/no-source.ogg: skipped: no source",
    ]
    assert rendered == [("coin", [2])]

    assert rebuild.main([str(tmp_path), "--check", "--only", "*/coin-*"]) == 0
    assert capsys.readouterr().out == "assets/audio/coin-2.ogg: same\n"
    assert rebuild.main([str(tmp_path), "--only", "assets/audio/gone.ogg"]) == 2
    capsys.readouterr()

    # A file that fails to render does count.
    monkeypatch.setattr(sfx_plinkfx, "make", lambda *args, **kwargs: 1)
    assert rebuild.main([str(tmp_path)]) == 1
    assert "assets/audio/coin-2.ogg: skipped: the render has a defect" in capsys.readouterr().out
