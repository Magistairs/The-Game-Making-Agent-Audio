"""Each process renders into an empty sample project, with the real tools and SoundFont."""

import array
import wave

import audio_files
import measure
import render_music
import score
import setup_check
import sfx_plinkfx
import tools

SOUND = "coin"  # passes the ui targets; some catalogue sounds do not (docs/design/stack.md)


def require_tools(folder):
    """Return the test SoundFont; a missing tool or SoundFont fails here, by its name."""
    for name in ("plinkfx", "fluidsynth", "ffmpeg"):
        tools.require(name)
    soundfonts = setup_check.installed_soundfonts(folder)
    fluid = [f for f in soundfonts if f.name == "FluidR3_GM.sf2"]
    assert fluid, f"test SoundFont missing. Install it with: {tools.install_line('soundfont')}"
    return fluid[0]


def test_catalogue_filters_match_the_pinned_tool(capsys):
    tools.require("plinkfx")
    skill = (tools.PLUGIN_ROOT / "skills/sfx-plinkfx/SKILL.md").read_text(encoding="utf-8")
    assert sfx_plinkfx.main(["--list"]) == 0
    rows = [line.split(maxsplit=2) for line in capsys.readouterr().out.splitlines()]
    categories = sorted({row[1] for row in rows})
    assert "`" + " ".join(categories) + "`" in skill
    assert sfx_plinkfx.main(["--list", "pickup"]) == 0
    filtered = [line.split(maxsplit=2) for line in capsys.readouterr().out.splitlines()]
    assert filtered == [row for row in rows if row[1] == "pickup"]
    assert SOUND in {row[0] for row in filtered}


def render_sound(project):
    assert sfx_plinkfx.main([str(project), SOUND, "--category", "ui"]) == 0


def render_loop(project, soundfont, declarations="", output="assets/audio/loop.ogg", flags=()):
    audio_files.add(project, soundfont, "soundfont", "fluid-soundfont-gm")
    song = (tools.PLUGIN_ROOT / "examples" / "night_walk.py").read_text(encoding="utf-8")
    (project / "song.py").write_text(song + declarations, encoding="utf-8")
    args = [str(project), "song.py", "--soundfont", str(soundfont), "-o", output, *flags]
    assert render_music.main(args) == 0


def two_projects(folder):
    projects = folder / "first", folder / "second"
    for project in projects:
        project.mkdir()
    return projects


def assert_same_render(first, second, files):
    for file in files:
        same = (first / file).read_bytes() == (second / file).read_bytes()
        assert same, f"{file}: the two renders differ"  # not the bytes: unreadable in a report
    assert audio_files.load(first) == audio_files.load(second)


def test_each_process_renders_a_measured_and_recorded_output(tmp_path):
    fluid = require_tools(tmp_path)

    render_sound(tmp_path)
    render_loop(tmp_path, fluid)

    audio = tmp_path / "assets" / "audio"
    for suffix in (".wav", ".ogg"):
        assert measure.main([str(audio / (SOUND + suffix)), "--category", "ui"]) == 0
    loop = audio / "loop.ogg"
    assert measure.main([str(loop), "--category", "music", "--loop"]) == 0
    assert measure.measure(loop, False, measure.load_targets())[0]["duration"] >= 8
    assert audio_files.main(["check", str(tmp_path)]) == 0


def test_one_song_renders_measured_and_recorded_layers_and_variants(tmp_path):
    fluid = require_tools(tmp_path)

    render_loop(
        tmp_path,
        fluid,
        'LAYERS = {"base": ["keys", "bass"], "percussion": ["drums"], "lead": ["lead"]}\n'
        # "plain" is the control of "low": encoded like it, without the transposition.
        'VARIANTS = {"fast": {"tempo_factor": 1.25}, "low": {"transpose": -3}, "plain": {}}\n',
    )

    audio = tmp_path / "assets" / "audio"
    loop = audio / "loop.ogg"
    layers = [audio / f"loop-{name}.ogg" for name in ("base", "percussion", "lead")]
    fast, low = audio / "loop-fast.ogg", audio / "loop-low.ogg"
    for file in (loop, fast, low):
        assert measure.main([str(file), "--category", "music", "--loop"]) == 0

    targets = measure.load_targets()
    measured = {file: measure.measure(file, True, targets) for file in (loop, *layers, fast, low)}
    for file in layers:  # no target: a layer is not checked for loudness
        assert not list(measure.defects(*measured[file])), file.name
    # The duration is the decoded sample count over the one sample rate of the renders.
    durations = {file: result["duration"] for file, (result, _) in measured.items()}
    assert [durations[file] for file in layers] == [durations[loop]] * len(layers)
    assert durations[fast] < durations[loop]
    same = low.read_bytes() == (audio / "loop-plain.ogg").read_bytes()
    assert not same, "the transposed variant is not transposed"

    assert audio_files.main(["check", str(tmp_path)]) == 0
    named = {entry["path"]: entry.get("soundfonts") for entry in audio_files.load(tmp_path)}
    for file in (*layers, fast, low):
        assert named[file.relative_to(tmp_path).as_posix()] == [fluid.name], file.name


def test_a_full_send_rings_longer_after_a_short_note_than_none(tmp_path):
    fluid = require_tools(tmp_path)
    note = {"lead": [("C5", 0.5), (None, 7.5)]}  # 0.25 s, then 3.75 s of rest
    song = {"tempo": 120, "key": "C", "instruments": {"lead": 73}, "sections": {"a": note}}
    midi = score.render(song | {"form": ["a"]})
    energy = []
    for send in (0, 1):
        reverb = {"send": {"lead": send}}
        [stem] = render_music.render_stems(midi, fluid, tmp_path, reverb=reverb)
        after = tmp_path / "after.wav"
        command = [tools.require("ffmpeg"), "-v", "error", "-y", "-ss", "0.6", "-i", str(stem)]
        render_music.run([*command, "-c:a", "pcm_s16le", str(after)])
        with wave.open(str(after), "rb") as audio:
            samples = array.array("h", audio.readframes(audio.getnframes()))
        energy.append(sum(s * s for s in samples))
    dry, wet = energy
    assert wet > 1000 and wet > 10 * dry


def test_a_long_reverb_passes_every_check_of_a_loop_its_layers_its_variants_and_a_piece(tmp_path):
    fluid = require_tools(tmp_path)
    reverb = 'REVERB = {"send": {"keys": 0.6, "lead": 1}, "size": 1, "level": 1}\n'
    parts = 'LAYERS = {"base": ["keys", "bass", "drums"], "lead": ["lead"]}\n'
    variants = 'VARIANTS = {"fast": {"tempo_factor": 1.25}}\n'
    render_loop(tmp_path, fluid, reverb + parts + variants)  # fails on a seam that clicks
    render_loop(tmp_path, fluid, reverb, "assets/audio/piece.ogg", ["--piece"])


def test_a_sound_effect_rendered_twice_gives_the_same_bytes(tmp_path):
    require_tools(tmp_path)
    first, second = two_projects(tmp_path)
    for project in (first, second):
        render_sound(project)
    assert_same_render(first, second, [f"assets/audio/{SOUND}{suffix}" for suffix in (".wav", ".ogg")])


def test_a_music_loop_rendered_twice_gives_the_same_bytes(tmp_path):
    fluid = require_tools(tmp_path)
    first, second = two_projects(tmp_path)
    for project in (first, second):
        render_loop(project, fluid)
    assert_same_render(first, second, ["assets/audio/loop.ogg"])
