import json
import subprocess
from pathlib import Path

import pytest

import licences
import measure
import sfx_layers
import tools

CLEAN = {
    "duration": 0.34,
    "true peak": -6.0,
    "integrated loudness": -24.0,
    "max momentary loudness": -24.0,
    "leading silence": 0.0,
    "trailing silence": 0.0,
    "clipped runs": 0,
    "dc offset": 0.0,
    "longest inner silence": 0.0,
}
RECORDING = {"type": "recording", "file": "audio/recordings/shot.wav", "decay": 0.05}
RECIPE = {
    "duration": 0.4,
    "drive_db": 4,
    "layers": [
        {**RECORDING, "rate": 0.75, "highpass": 70, "lowpass": 1600, "delay": 0.004, "gain_db": -1},
        {"type": "thump", "from": 195, "to": 75, "decay": 0.06, "gain_db": -8},
        {"type": "noise", "highpass": 300, "lowpass": 2400, "decay": 0.08, "seed": 7},
    ],
}


def project(tmp_path, recipe=RECIPE, licence="CC0-1.0", attribution=""):
    """A project with one recording and one recipe; return the path of the recipe in it."""
    recording = tmp_path / "audio" / "recordings" / "shot.wav"
    recording.parent.mkdir(parents=True)
    recording.write_bytes(b"audio")
    if licence is not None:
        licences.add(tmp_path, recording, "recording", "a pack", licence, attribution)
    (tmp_path / "audio" / "sfx").mkdir()
    (tmp_path / "audio" / "sfx" / "shotgun.layers.json").write_text(json.dumps(recipe), encoding="utf-8")
    return "audio/sfx/shotgun.layers.json"


def fake_tools(monkeypatch, measured=CLEAN):
    """Fake ffmpeg and the measurement; return the commands that ran."""
    commands = []

    def command(args, cwd, **kwargs):
        commands.append(args)
        (Path(cwd) / args[-1]).write_bytes(b"audio")
        return subprocess.CompletedProcess(args, 0, stdout="", stderr="")

    monkeypatch.setattr(tools, "require", lambda name: name)
    monkeypatch.setattr(subprocess, "run", command)
    monkeypatch.setattr(measure, "measure", lambda *args, **kwargs: (dict(measured), False))
    monkeypatch.setattr(measure, "main", lambda argv: 0)
    return commands


def test_the_mix_has_one_chain_per_layer_then_saturation_cut_and_fade(tmp_path):
    project(tmp_path)

    command, recordings = sfx_layers.mix_command(tmp_path.resolve(), RECIPE, "out.wav")

    assert recordings == ["audio/recordings/shot.wav"]
    assert command[-1] == "out.wav" and command.count("-i") == 3
    chains = command[command.index("-filter_complex") + 1].split(";")
    assert chains[0] == (
        "[0:a]aformat=channel_layouts=mono,aresample=48000,asetrate=36000,aresample=48000,"
        "highpass=f=70,lowpass=f=1600,asetnsamples=64,volume='exp(-max(0,t-0.0)/0.05)':eval=frame,"
        "volume=-1dB,adelay=4[l0]"
    )
    assert chains[1] == "[1:a]anull,volume=-8dB,adelay=0[l1]"
    assert chains[2].count("lowpass=f=2400") == 2  # steeper on noise
    assert chains[3] == (
        "[l0][l1][l2]amix=inputs=3:normalize=0:duration=longest,highpass=f=60,volume=4dB,"
        "asoftclip=type=tanh,atrim=0:0.4,afade=t=out:st=0.180000:d=0.220000:curve=qsin[out]"
    )
    assert "anoisesrc=c=pink:r=48000:a=1:seed=7" in command


@pytest.mark.parametrize(
    "change, message",
    [
        ({"duration": "0.4:x"}, "duration is not a number"),
        ({"duration": 60}, "duration is 60"),
        ({"layers": []}, "layers is not a list of layers"),
        ({"layers": [{**RECORDING, "decay": "1';x"}]}, "layer 1: decay is not a number"),
        ({"layers": [{**RECORDING, "rate": 9}]}, "layer 1: rate is 9"),
        ({"layers": [{"type": "recording", "file": "audio/recordings/shot.wav"}]}, "layer 1: decay is missing"),
        ({"layers": [{**RECORDING, "file": "../shot.wav"}]}, "layer 1: ../shot.wav: the file is outside"),
        ({"layers": [{**RECORDING, "file": "audio/none.wav"}]}, "layer 1: audio/none.wav: file missing"),
        ({"layers": [{"type": "saw"}]}, "layer 1: type is not one of recording, thump, noise"),
        ({"layers": [{"type": "noise", "decay": 0.1, "seed": "7"}]}, "layer 1: seed is not a whole number"),
        ({"layers": [{"type": "thump", "from": 195, "to": 75, "decay": 0.06}]}, "no recording layer"),
    ],
)
def test_a_recipe_that_cannot_be_mixed_is_refused_with_its_layer(tmp_path, change, message):
    project(tmp_path)
    (tmp_path.parent / "shot.wav").write_bytes(b"audio")

    with pytest.raises(ValueError, match=message):
        sfx_layers.mix_command(tmp_path.resolve(), {**RECIPE, **change}, "out.wav")


def test_a_sound_is_levelled_measured_and_recorded_with_the_licence_of_its_recordings(tmp_path, monkeypatch, capsys):
    recipe = project(tmp_path, attribution="Shot by A. Tester")
    commands = fake_tools(monkeypatch)

    assert sfx_layers.main(["render", str(tmp_path), recipe, "--category", "repeated"]) == 0

    # the mix, the gain, then the OGG: nothing to trim on a clean sound
    assert [args[0] for args in commands] == ["ffmpeg"] * 3
    assert "volume=+0.00dB" in commands[1] or "volume=0.00dB" in commands[1]
    entries = {entry["path"]: entry for entry in licences.load(tmp_path)}
    for name in ("shotgun.wav", "shotgun.ogg"):
        assert (tmp_path / "assets" / "audio" / name).is_file()
        entry = entries[f"assets/audio/{name}"]
        assert (entry["kind"], entry["source"], entry["category"]) == ("sfx", recipe, "repeated")
        assert (entry["licence"], entry["attribution"]) == ("CC0-1.0", "Shot by A. Tester")
    assert licences.check(tmp_path) == []
    assert "added" in capsys.readouterr().out


def test_a_sound_with_a_defect_is_not_written(tmp_path, monkeypatch):
    recipe = project(tmp_path)
    fake_tools(monkeypatch)
    monkeypatch.setattr(measure, "main", lambda argv: 1)

    assert sfx_layers.main(["render", str(tmp_path), recipe, "--category", "repeated"]) == 1

    assert not (tmp_path / "assets").exists()
    assert [entry["path"] for entry in licences.load(tmp_path)] == ["audio/recordings/shot.wav"]


@pytest.mark.parametrize("licence", [None, ""])
def test_a_recording_without_a_licence_stops_the_render(tmp_path, monkeypatch, capsys, licence):
    recipe = project(tmp_path, licence=licence)
    commands = fake_tools(monkeypatch)

    assert sfx_layers.main(["render", str(tmp_path), recipe, "--category", "repeated"]) == 2

    assert commands == [] and not (tmp_path / "assets").exists()
    assert "audio/recordings/shot.wav: no licence in audio-licences.json" in capsys.readouterr().err


def test_a_sound_carries_every_licence_and_credit_of_its_recordings(tmp_path):
    for name, licence, credit in (("a", "CC0-1.0", ""), ("b", "CC-BY-4.0", "B by Someone"), ("c", "CC0-1.0", "")):
        file = tmp_path / "audio" / "recordings" / f"{name}.wav"
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(b"audio")
        licences.add(tmp_path, file, "recording", "a pack", licence, credit)

    used = [f"audio/recordings/{name}.wav" for name in "abc"]

    assert sfx_layers.licence_of(tmp_path, used) == ("CC-BY-4.0 AND CC0-1.0", "B by Someone")


@pytest.mark.parametrize("name", ["shotgun.json", "my sound.layers.json", "-x.layers.json"])
def test_a_recipe_needs_a_plain_name_and_its_own_suffix(tmp_path, monkeypatch, capsys, name):
    project(tmp_path)
    (tmp_path / "audio" / "sfx" / name).write_text(json.dumps(RECIPE), encoding="utf-8")
    commands = fake_tools(monkeypatch)

    assert sfx_layers.main(["render", str(tmp_path), f"audio/sfx/{name}", "--category", "ui"]) == 2

    assert commands == [] and "name the recipe <name>.layers.json" in capsys.readouterr().err


def credits_file(folder, content):
    file = folder / "credits.json"
    file.write_text(json.dumps(content), encoding="utf-8")
    return ["--credits", str(file)]


def test_an_excerpt_is_cut_into_the_project_and_recorded(tmp_path, monkeypatch, capsys):
    source = tmp_path.parent / "pack" / "Gun 12.wav"
    source.parent.mkdir(exist_ok=True)
    source.write_bytes(b"audio")
    commands = fake_tools(monkeypatch)
    cut = ["excerpt", str(tmp_path), str(source), "gun", "--start", "0.9", "--length", "1"]
    credit = 'Shot by $(id) `id` "Ann" \\ é'  # written by a stranger: kept as it is
    content = {"source": "Some pack, https://example.org", "licence": "CC-BY-4.0", "attribution": credit}
    stated = credits_file(tmp_path, content)

    assert sfx_layers.main(cut + stated) == 0

    assert commands[0][commands[0].index("-ss") + 1:][:3] == ["0.9", "-t", "1.0"]
    assert "aformat=channel_layouts=mono,aresample=48000" in commands[0]
    assert (tmp_path / "audio" / "recordings" / "gun.wav").is_file()
    assert licences.load(tmp_path) == [
        {
            "path": "audio/recordings/gun.wav",
            "kind": "recording",
            "source": "Some pack, https://example.org",
            "licence": "CC-BY-4.0",
            "attribution": credit,
        }
    ]
    assert licences.check(tmp_path) == []
    # a second cut under the same name is refused without --replace
    assert sfx_layers.main(cut + stated) == 2
    assert "already exists" in capsys.readouterr().err
    assert sfx_layers.main(cut + stated + ["--replace"]) == 0


@pytest.mark.parametrize(
    "content, message",
    [
        ({"source": "a pack", "licence": " "}, "source and licence cannot be empty"),
        ({"source": "a pack", "licence": "CC-BY-4.0", "credit": "Ann"}, "not a JSON object of texts"),
    ],
)
def test_an_excerpt_without_a_stated_licence_is_refused(tmp_path, monkeypatch, capsys, content, message):
    source = tmp_path / "gun.wav"
    source.write_bytes(b"audio")
    commands = fake_tools(monkeypatch)

    code = sfx_layers.main(["excerpt", str(tmp_path), str(source), "gun", *credits_file(tmp_path, content)])

    assert code == 2 and commands == []
    assert message in capsys.readouterr().err
