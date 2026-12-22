import json

import pytest

import audio_files


def touch(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.touch()
    return path


def add(project, file, kind, *soundfonts):
    args = ["add", str(project), str(file), "--kind", kind, "--source", "test"]
    for soundfont in soundfonts:
        args += ["--soundfont", str(soundfont)]
    assert audio_files.main(args) == 0


def test_check_passes_on_a_complete_project(tmp_path):
    project = tmp_path / "game"
    soundfont = touch(tmp_path / "system" / "gm.sf2")  # installed outside the project
    touch(project / "assets/audio/loop.ogg")
    touch(project / "audio/src/hit.WAV")
    add(project, "assets/audio/loop.ogg", "music", soundfont)
    add(project, project / "audio/src/hit.WAV", "sfx")
    add(project, soundfont, "soundfont")

    assert audio_files.main(["check", str(project)]) == 0


def test_add_records_the_category_and_the_loop_only_when_given(tmp_path):
    for name, options in (("a.wav", []), ("b.wav", ["--category", "ui", "--loop"])):
        touch(tmp_path / "assets/audio" / name)
        args = ["add", str(tmp_path), f"assets/audio/{name}", "--kind", "sfx", "--source", "test"]
        assert audio_files.main(args + options) == 0

    plain, measured = audio_files.load(tmp_path)
    assert "category" not in plain and "loop" not in plain
    assert (measured["category"], measured["loop"]) == ("ui", True)
    assert audio_files.main(["check", str(tmp_path)]) == 0


def test_add_writes_no_licence_and_keeps_those_of_the_other_entries(tmp_path):
    old = {"path": "gm.sf2", "kind": "soundfont", "source": "a pack", "licence": "MIT", "attribution": "Ann"}
    (tmp_path / audio_files.MANIFEST).write_text(json.dumps({"files": [old]}), encoding="utf-8")

    add(tmp_path, "assets/audio/hit.wav", "sfx")

    new, kept = audio_files.load(tmp_path)
    assert kept == old
    assert "licence" not in new and "attribution" not in new

    add(tmp_path, "gm.sf2", "soundfont")  # written again: what the user wrote stays

    assert audio_files.load(tmp_path)[1] == {**old, "source": "test"}


def test_the_first_write_renames_the_old_file_and_loses_nothing(tmp_path):
    old = tmp_path / "audio-licences.json"
    entries = [
        {"path": "gm.sf2", "kind": "soundfont", "source": "a pack", "licence": "MIT", "note": ["é", 1]},
        {
            "path": "assets/audio/loop.ogg", "kind": "music", "source": "loop.py",
            "soundfonts": ["gm.sf2"], "category": "music", "loop": True, "attribution": "Ann",
        },
    ]
    old.write_text(json.dumps({"files": entries}), encoding="utf-8")

    assert audio_files.load(tmp_path) == entries
    assert old.is_file() and not (tmp_path / "audio-files.json").exists()  # reading changes nothing

    add(tmp_path, "assets/audio/hit.wav", "sfx")

    assert not old.exists()
    written = json.loads((tmp_path / "audio-files.json").read_text(encoding="utf-8"))["files"]
    new = {"path": "assets/audio/hit.wav", "kind": "sfx", "source": "test"}
    assert written == [new, entries[1], entries[0]]


def test_with_both_files_the_old_one_is_left_alone_and_said_so_once(tmp_path, capsys):
    old = tmp_path / "audio-licences.json"
    old.write_text('{"files": [{"path": "old.sf2"}]}', encoding="utf-8")
    (tmp_path / "audio-files.json").write_text('{"files": []}', encoding="utf-8")

    add(tmp_path, "gm.sf2", "soundfont")

    assert [entry["path"] for entry in audio_files.load(tmp_path)] == ["gm.sf2"]
    assert old.read_text(encoding="utf-8") == '{"files": [{"path": "old.sf2"}]}'
    assert capsys.readouterr().err.splitlines() == [f"{old}: left alone, audio-files.json is used"]


def test_check_fails_on_a_missing_entry(tmp_path, capsys):
    touch(tmp_path / "assets/audio/hit.wav")
    assert audio_files.main(["check", str(tmp_path)]) == 1
    assert "assets/audio/hit.wav" in capsys.readouterr().err

    add(tmp_path, "assets/audio/hit.wav", "music", "/usr/share/sounds/sf2/gm.sf2")
    assert audio_files.main(["check", str(tmp_path)]) == 1
    assert "gm.sf2" in capsys.readouterr().err


def check_lines(project, manifest, capsys):
    """Write the manifest (a text, or the entries of "files") and return the lines of a failed check."""
    text = manifest if isinstance(manifest, str) else json.dumps({"files": manifest})
    (project / audio_files.MANIFEST).write_text(text, encoding="utf-8")
    assert audio_files.main(["check", str(project)]) == 1
    return capsys.readouterr().err.splitlines()


def entry(path, source="test", kind="sfx"):
    return {"path": path, "kind": kind, "source": source}


def test_check_reports_a_missing_file_except_for_a_soundfont(tmp_path, capsys):
    entries = [entry("assets/audio/gone.wav"), entry("gm.sf2", kind="soundfont")]

    assert check_lines(tmp_path, entries, capsys) == [
        "assets/audio/gone.wav: listed in audio-files.json, file missing"
    ]


def test_check_reports_a_missing_source_file_only(tmp_path, capsys):
    sources = [
        "audio/src/gone.json",
        "gone.py",
        "https://example.com/pack.json",
        "a pack, see readme.py",
        str(tmp_path / "gone.py"),
        "plinkfx sound coin",
        "kept.py",
    ]
    touch(tmp_path / "kept.py")
    entries = [entry(f"{number}.sf2", source, "soundfont") for number, source in enumerate(sources)]

    assert check_lines(tmp_path, entries, capsys) == [
        "0.sf2: source audio/src/gone.json missing",
        "1.sf2: source gone.py missing",
    ]


@pytest.mark.parametrize("manifest", ["{", "[]", "{}", '{"files": 1}'])
def test_check_reports_a_manifest_that_is_not_a_json_list(tmp_path, capsys, manifest):
    touch(tmp_path / "assets/audio/hit.wav")

    broken, unlisted = check_lines(tmp_path, manifest, capsys)

    assert broken.startswith("audio-files.json: ")
    assert unlisted == "assets/audio/hit.wav: no entry in audio-files.json"


def test_check_reports_each_broken_entry_and_goes_on(tmp_path, capsys):
    entries = [
        "hit.wav",
        {"kind": "sfx"},
        {"path": 3},
        {**entry("gm.sf3", kind="soundfont"), "soundfonts": 3},
    ]

    assert check_lines(tmp_path, entries, capsys) == [
        "audio-files.json: files[0]: not an object",
        "audio-files.json: files[1]: no path",
        "audio-files.json: files[2]: no path",
        "gm.sf3: soundfonts is not a list of paths",
    ]


def test_check_sorts_the_problems_by_path(tmp_path, capsys):
    touch(tmp_path / "assets/audio/b.wav")
    entries = [entry("assets/audio/c.wav"), entry("assets/audio/a.wav", "gone.py")]

    lines = check_lines(tmp_path, entries, capsys)

    assert [line.split(":")[0] for line in lines] == [
        "assets/audio/a.wav",
        "assets/audio/a.wav",
        "assets/audio/b.wav",
        "assets/audio/c.wav",
    ]
