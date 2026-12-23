import wave
from pathlib import Path

import listening_copy


def test_makes_an_m4a_copy_in_a_temporary_folder_and_links_the_original(tmp_path, monkeypatch, capsys):
    temp, game = tmp_path / "temp", tmp_path / "my game"
    temp.mkdir()
    game.mkdir()
    with wave.open(str(game / "theme.wav"), "wb") as sound:
        sound.setparams((1, 2, 44100, 0, "NONE", ""))
        sound.writeframes(bytes(8820))
    monkeypatch.setattr(listening_copy.tempfile, "tempdir", str(temp))
    monkeypatch.chdir(game)

    assert listening_copy.main(["theme.wav"]) == 0

    copy, link = capsys.readouterr().out.splitlines()
    assert Path(copy).name == "theme.m4a" and Path(copy).parent.parent == temp
    assert Path(copy).read_bytes()[4:8] == b"ftyp"  # an MP4 container
    assert link == f"[theme.wav]({(game / 'theme.wav').as_uri()})"
    assert listening_copy.main(["missing.ogg"]) == 2
