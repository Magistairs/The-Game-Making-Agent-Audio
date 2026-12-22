import json
import subprocess
from pathlib import Path

import pytest

import measure
import sfx_plinkfx
import tools

# A sound on the impact target, with nothing to trim.
CLEAN = {
    "duration": 1.0,
    "true peak": -6.0,
    "integrated loudness": -16.0,
    "max momentary loudness": -16.0,
    "leading silence": 0.0,
    "trailing silence": 0.0,
    "clipped runs": 0,
    "dc offset": 0.0,
    "longest inner silence": 0.0,
}


def fake_tools(monkeypatch, measured, loop=False):
    """Fake plinkfx, ffmpeg and the measurement; return the commands that ran."""
    commands = []

    def command(args, cwd, **kwargs):
        commands.append(args)
        if args[1] == "show":
            return subprocess.CompletedProcess(args, 0, stdout=json.dumps({"loop": loop}), stderr="")
        (Path(cwd) / (args[args.index("-o") + 1] if args[0] == "plinkfx" else args[-1])).write_bytes(b"audio")
        return subprocess.CompletedProcess(args, 0, stdout="", stderr="")

    monkeypatch.setattr(tools, "require", lambda name: name)
    monkeypatch.setattr(subprocess, "run", command)
    monkeypatch.setattr(measure, "measure", lambda *args, **kwargs: (dict(measured), False))
    return commands


@pytest.mark.parametrize("measured", [0, 1])
def test_pipeline_order_and_failed_measurement(tmp_path, monkeypatch, measured):
    commands = fake_tools(monkeypatch, CLEAN)
    checked = []

    def measurement(argv):
        assert not (tmp_path / "audio-licences.json").exists()
        checked.append((Path(argv[0]).suffix, len(commands)))
        return measured

    monkeypatch.setattr(measure, "main", measurement)

    code = sfx_plinkfx.main([str(tmp_path), "coin", "--category", "impact", "--variants", "1"])

    assert [args[0] for args in commands] == ["plinkfx", "plinkfx", "ffmpeg", "ffmpeg"]
    assert not any("--variant" in args for args in commands)  # one variant is a single sound
    outputs = sorted(path.name for path in tmp_path.rglob("*") if path.is_file())
    assert code == measured
    if measured:
        assert checked == [(".wav", 4)]
        assert outputs == []
    else:
        assert checked == [(".wav", 4), (".ogg", 4)]
        assert outputs == ["audio-licences.json", "coin.ogg", "coin.wav"]
        entries = json.loads((tmp_path / "audio-licences.json").read_text())["files"]
        assert [(e["path"], e["licence"], e["category"], e.get("loop")) for e in entries] == [
            ("assets/audio/coin.ogg", "CC0-1.0", "impact", None),
            ("assets/audio/coin.wav", "CC0-1.0", "impact", None),
        ]


def test_the_shape_of_each_take_is_printed_once(tmp_path, monkeypatch):
    fake_tools(monkeypatch, CLEAN)
    checked = []
    monkeypatch.setattr(measure, "main", lambda argv: checked.append((Path(argv[0]).name, argv[1:])) or 0)

    assert sfx_plinkfx.main([str(tmp_path), "coin", "--category", "repeated", "--variants", "2"]) == 0

    assert checked == [
        ("coin-1.wav", ["--category", "repeated", "--describe"]),
        ("coin-1.ogg", ["--category", "repeated"]),
        ("coin-2.wav", ["--category", "repeated", "--describe"]),
        ("coin-2.ogg", ["--category", "repeated"]),
    ]
    entries = json.loads((tmp_path / "audio-licences.json").read_text())["files"]
    assert {entry["category"] for entry in entries} == {"repeated"}


def test_a_short_repeated_sound_is_levelled_on_its_padded_loudness(tmp_path, monkeypatch):
    asked = []

    def measurement(path, loop, targets, describe, logs, category):
        asked.append(category)
        return CLEAN | {"duration": 0.2, "max momentary loudness": -18.0}, False

    commands = fake_tools(monkeypatch, CLEAN)
    monkeypatch.setattr(measure, "measure", measurement)
    monkeypatch.setattr(measure, "main", lambda argv: 0)

    assert sfx_plinkfx.main([str(tmp_path), "coin", "--category", "repeated", "--format", "wav"]) == 0

    assert set(asked) == {"repeated"}  # the category decides whether a short sound has a loudness
    assert "volume=-6.00dB" in commands[2]


@pytest.mark.parametrize("options, suffixes", [([], ("ogg", "wav")), (["--format", "ogg"], ("ogg",))])
def test_variants_are_written_as_takes(tmp_path, monkeypatch, options, suffixes):
    commands = fake_tools(monkeypatch, CLEAN)
    measured = []
    monkeypatch.setattr(measure, "main", lambda argv: measured.append(Path(argv[0]).name) or 0)

    assert sfx_plinkfx.main([str(tmp_path), "coin", "--category", "impact", "--variants", "3", *options]) == 0

    renders = [args for args in commands if args[1] == "render"]
    assert [args[args.index("--variant") + 1] for args in renders] == ["0", "1", "2"]
    names = [f"coin-{n}.{suffix}" for n in (1, 2, 3) for suffix in suffixes]
    assert sorted(measured) == names
    assert len([args for args in commands if "-af" in args]) == 3  # the gain of each take
    assert sorted(path.name for path in (tmp_path / "assets" / "audio").iterdir()) == names
    entries = json.loads((tmp_path / "audio-licences.json").read_text())["files"]
    assert [(e["path"], e["source"], e["licence"], e["attribution"]) for e in entries] == [
        (f"assets/audio/{name}", "plinkfx sound coin", "CC0-1.0", "") for name in names
    ]


def test_a_failed_variant_writes_nothing(tmp_path, monkeypatch, capsys):
    fake_tools(monkeypatch, CLEAN)
    monkeypatch.setattr(measure, "main", lambda argv: int(Path(argv[0]).stem == "coin-2"))

    assert sfx_plinkfx.main([str(tmp_path), "coin", "--category", "impact", "--variants", "3"]) == 1

    assert "variant coin-2 failed" in capsys.readouterr().out
    assert list(tmp_path.iterdir()) == []


def test_each_variant_name_is_checked_for_overwrite(tmp_path, monkeypatch, capsys):
    commands = fake_tools(monkeypatch, CLEAN)
    monkeypatch.setattr(measure, "main", lambda argv: 0)
    (tmp_path / "coin-2.json").write_text('{"layers":[{}]}')
    assert sfx_plinkfx.main([str(tmp_path), "coin-2.json", "--category", "impact"]) == 0
    ran = len(commands)

    assert sfx_plinkfx.main([str(tmp_path), "coin", "--category", "impact", "--variants", "2"]) == 2

    assert "coin-2.json" in capsys.readouterr().err
    assert len(commands) == ran


def test_recipe_of_the_project(tmp_path, monkeypatch):
    commands = fake_tools(monkeypatch, CLEAN)
    monkeypatch.setattr(measure, "main", lambda argv: 0)
    recipe = tmp_path / "audio" / "sfx" / "sword-clash.json"
    recipe.parent.mkdir(parents=True)
    recipe.write_text('{"layers":[{}]}')

    assert sfx_plinkfx.main([str(tmp_path), "audio/sfx/sword-clash.json", "--category", "impact"]) == 0

    # plinkfx gets a copy in the temporary folder, never a path of the project.
    assert [args[1:3] for args in commands[:2]] == [["show", "sword-clash.json"], ["render", "sword-clash.json"]]
    entries = json.loads((tmp_path / "audio-licences.json").read_text())["files"]
    assert [(e["path"], e["source"], e["licence"]) for e in entries] == [
        (f"assets/audio/sword-clash.{suffix}", "audio/sfx/sword-clash.json", "CC0-1.0") for suffix in ("ogg", "wav")
    ]


def test_sound_of_another_source_is_only_replaced_on_request(tmp_path, monkeypatch, capsys):
    commands = fake_tools(monkeypatch, CLEAN)
    monkeypatch.setattr(measure, "main", lambda argv: 0)
    (tmp_path / "coin.json").write_text('{"layers":[{}]}')
    catalogue = [str(tmp_path), "coin", "--category", "impact"]
    recipe = [str(tmp_path), "coin.json", "--category", "impact"]
    manifest = tmp_path / "audio-licences.json"

    assert sfx_plinkfx.main(catalogue) == 0
    assert sfx_plinkfx.main(catalogue) == 0  # the same sound again
    before, ran = manifest.read_text(), len(commands)

    assert sfx_plinkfx.main(recipe) == 2
    assert "plinkfx sound coin" in capsys.readouterr().err
    assert (manifest.read_text(), len(commands)) == (before, ran)

    assert sfx_plinkfx.main(recipe + ["--replace"]) == 0
    assert [e["source"] for e in json.loads(manifest.read_text())["files"]] == ["coin.json", "coin.json"]

    for text in ("{}", '{"files": [1]}'):
        manifest.write_text(text)
        assert sfx_plinkfx.main(catalogue) == 2
        (line,) = capsys.readouterr().err.splitlines()
        assert line.startswith("audio-licences.json: ")


@pytest.mark.parametrize(
    "value, written", [("ogg", ["ogg"]), ("wav", ["wav"]), ("both", ["wav", "ogg"])]
)
def test_format_writes_measures_and_records_only_its_files(tmp_path, monkeypatch, value, written):
    fake_tools(monkeypatch, CLEAN)
    measured = []
    monkeypatch.setattr(measure, "main", lambda argv: measured.append(Path(argv[0]).suffix[1:]) or 0)

    assert sfx_plinkfx.main([str(tmp_path), "coin", "--category", "impact", "--format", value]) == 0

    assert measured == written
    assert sorted(path.name for path in (tmp_path / "assets" / "audio").iterdir()) == sorted(
        f"coin.{suffix}" for suffix in written
    )
    entries = json.loads((tmp_path / "audio-licences.json").read_text())["files"]
    assert [e["path"] for e in entries] == sorted(f"assets/audio/coin.{suffix}" for suffix in written)


@pytest.mark.parametrize("value, other", [("ogg", "wav"), ("wav", "ogg")])
def test_format_leaves_the_other_file(tmp_path, monkeypatch, value, other):
    fake_tools(monkeypatch, CLEAN)
    monkeypatch.setattr(measure, "main", lambda argv: 0)
    (tmp_path / "coin.json").write_text('{"layers":[{}]}')
    catalogue = [str(tmp_path), "coin", "--category", "impact"]
    recipe = [str(tmp_path), "coin.json", "--category", "impact"]
    left = tmp_path / "assets" / "audio" / f"coin.{other}"

    def sources():
        entries = json.loads((tmp_path / "audio-licences.json").read_text())["files"]
        return {e["path"].rsplit(".", 1)[1]: e["source"] for e in entries}

    assert sfx_plinkfx.main(catalogue) == 0
    left.write_bytes(b"earlier")

    assert sfx_plinkfx.main(catalogue + ["--format", value]) == 0
    assert left.read_bytes() == b"earlier"
    assert sources() == {"wav": "plinkfx sound coin", "ogg": "plinkfx sound coin"}

    # Another source: only the files to be written are checked.
    assert sfx_plinkfx.main(recipe + ["--format", value]) == 2
    (tmp_path / "assets" / "audio" / f"coin.{value}").unlink()
    assert sfx_plinkfx.main(recipe + ["--format", value]) == 0
    assert left.read_bytes() == b"earlier"
    assert sources() == {value: "coin.json", other: "plinkfx sound coin"}


def test_recipe_outside_the_project_is_refused(tmp_path, monkeypatch, capsys):
    commands = fake_tools(monkeypatch, CLEAN)
    project = tmp_path / "game"
    project.mkdir()
    (tmp_path / "outside.json").write_text('{"layers":[{}]}')

    assert sfx_plinkfx.main([str(project), "../outside.json", "--category", "impact"]) == 2

    assert "outside the project" in capsys.readouterr().err
    assert commands == []
    assert list(project.iterdir()) == []


@pytest.mark.parametrize("loop", [False, True])
def test_gain_and_trim_before_the_ogg(tmp_path, monkeypatch, loop):
    measured = CLEAN | {
        "true peak": -5.4, "integrated loudness": -19.0, "max momentary loudness": -18.5,
        "leading silence": 0.2, "trailing silence": 0.3,
    }
    commands = fake_tools(monkeypatch, measured, loop)
    monkeypatch.setattr(measure, "main", lambda argv: 0)

    assert sfx_plinkfx.main([str(tmp_path), "coin", "--category", "impact"]) == 0

    filters = [args[args.index("-af") + 1] for args in commands if "-af" in args]
    trim = (
        "atrim=start=0.150000:end=0.750000,asetpts=PTS-STARTPTS,"
        "afade=t=in:d=0.01,afade=t=out:st=0.590000:d=0.01"
    )
    # A loop is levelled on its integrated loudness, another effect on its maximum momentary loudness.
    assert filters == (["volume=3.00dB"] if loop else ["volume=2.50dB", trim])
    assert "libvorbis" in commands[-1]
    assert [e.get("loop", False) for e in json.loads((tmp_path / "audio-licences.json").read_text())["files"]] == [loop] * 2


def test_peak_limit_blocks_the_target(tmp_path, monkeypatch, capsys):
    commands = fake_tools(monkeypatch, CLEAN | {"true peak": -1.2, "max momentary loudness": -21.3})

    assert sfx_plinkfx.main([str(tmp_path), "explosion", "--category", "impact"]) == 1

    assert "volume=-0.30dB" in commands[2]
    assert "FAIL loudness" in capsys.readouterr().out
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("doubtful", [1, 3])  # the second measurement of the gain, then of the trim
def test_a_doubtful_measurement_writes_nothing(tmp_path, monkeypatch, capsys, doubtful):
    fake_tools(monkeypatch, CLEAN)
    calls = []

    def measurement(path, loop, targets, describe, logs, category):
        calls.append(path)
        logs.append(f"log {len(calls)}")
        return CLEAN | ({"max momentary loudness": -24.0} if len(calls) == doubtful + 1 else {}), False

    monkeypatch.setattr(measure, "measure", measurement)

    assert sfx_plinkfx.main([str(tmp_path), "coin", "--category", "impact"]) == 2

    error = capsys.readouterr().err
    kept = tmp_path / sfx_plinkfx.MISMATCH_DIR / "coin"
    assert "two measurements" in error
    assert str(kept) in error
    # The evidence outlives the temporary folder: the raw render, both results, both ffmpeg logs.
    assert sorted(path.name for path in kept.iterdir()) == [
        "coin.wav", "ebur128-1.log", "ebur128-2.log", "measurements.json",
    ]
    assert (kept / "coin.wav").read_bytes() == b"audio"
    assert len(json.loads((kept / "measurements.json").read_text())) == 2
    assert not (tmp_path / "assets").exists()


def test_the_evidence_stays_in_the_project_when_the_destination_is_elsewhere(tmp_path, monkeypatch):
    fake_tools(monkeypatch, CLEAN)
    calls = []

    def measurement(path, loop, targets, describe, logs, category):
        calls.append(path)
        return CLEAN | ({"max momentary loudness": -24.0} if len(calls) == 2 else {}), False

    monkeypatch.setattr(measure, "measure", measurement)
    project, elsewhere = tmp_path / "project", tmp_path / "elsewhere"
    project.mkdir()
    elsewhere.mkdir()

    with pytest.raises(ValueError):
        sfx_plinkfx.make(str(project), "coin", "impact", destination=str(elsewhere))

    assert (project / sfx_plinkfx.MISMATCH_DIR / "coin" / "coin.wav").exists()
    assert list(elsewhere.iterdir()) == []


@pytest.mark.parametrize(
    "argv, expected",
    [
        (["--list"], ["plinkfx", "list"]),
        (["--list", "ui"], ["plinkfx", "list", "ui"]),
        (["--show", "coin"], ["plinkfx", "show", "coin"]),
    ],
)
def test_list_and_show_print_what_plinkfx_prints(monkeypatch, capsys, argv, expected):
    commands = []

    def command(args, cwd, **kwargs):
        commands.append((args, cwd))
        return subprocess.CompletedProcess(args, 0, stdout="coin  ui  a coin\n", stderr="")

    monkeypatch.setattr(tools, "require", lambda name: name)
    monkeypatch.setattr(subprocess, "run", command)

    assert sfx_plinkfx.main(argv) == 0
    assert capsys.readouterr().out == "coin  ui  a coin\n"
    [(args, cwd)] = commands
    assert args == expected
    assert cwd != str(Path.cwd())  # never the current folder: the Windows shim would run a node.exe from it


@pytest.mark.parametrize("argv", [["--list"], ["--show", "coin"]])
def test_list_and_show_without_plinkfx_give_the_install_line(monkeypatch, capsys, argv):
    def missing(name):
        if name != "plinkfx":
            return name
        raise tools.MissingTool(f"{name} is not available. Install it with: npm ci")

    monkeypatch.setattr(tools, "require", missing)

    assert sfx_plinkfx.main(argv) == 2
    assert "Install it with" in capsys.readouterr().err


def test_show_of_a_sound_plinkfx_does_not_know_gives_its_message(monkeypatch, capsys):
    def command(args, **kwargs):
        return subprocess.CompletedProcess(args, 1, stdout="", stderr="unknown sound: nosuch\n")

    monkeypatch.setattr(tools, "require", lambda name: name)
    monkeypatch.setattr(subprocess, "run", command)

    assert sfx_plinkfx.main(["--show", "nosuch"]) == 2
    captured = capsys.readouterr()
    assert (captured.out, captured.err) == ("", "plinkfx failed: unknown sound: nosuch\n")


def test_node_is_checked_before_plinkfx(tmp_path, monkeypatch, capsys):
    path, plinkfx = tmp_path / "path", tmp_path / "plinkfx"
    for folder in (path, plinkfx):
        folder.mkdir()
    (plinkfx / "plinkfx").touch(mode=0o755)
    monkeypatch.setenv("PATH", str(path))
    monkeypatch.setattr(tools.sys, "platform", "linux")
    monkeypatch.setattr(tools, "PLINKFX_DIR", plinkfx)
    commands = []

    def command(args, cwd, **kwargs):
        commands.append(args)
        return subprocess.CompletedProcess(args, 0, stdout="", stderr="")

    monkeypatch.setattr(subprocess, "run", command)

    assert sfx_plinkfx.main(["--list"]) == 2
    assert capsys.readouterr().err == "node is not available. Install it with: sudo apt install nodejs npm\n"
    assert commands == []

    (path / "node").touch(mode=0o755)
    assert sfx_plinkfx.main(["--list"]) == 0
    assert commands == [[str(plinkfx / "plinkfx"), "list"]]


@pytest.mark.parametrize(
    "argv",
    [
        [],
        ["project"],
        ["project", "coin"],
        ["--list", "--category", "ui"],
        ["--list", "Bad;name"],
        ["project", "coin", "--category", "ui", "--variants", "5"],
        ["--show"],
        ["--show", "Bad;name"],
        ["--show", "recipe.json"],
        ["--show", "coin", "--list"],
        ["--show", "coin", "--category", "ui"],
        ["project", "--show", "coin"],
    ],
)
def test_arguments_rejected(tmp_path, argv):
    with pytest.raises(SystemExit) as exit:
        sfx_plinkfx.main(argv)
    assert exit.value.code == 2
