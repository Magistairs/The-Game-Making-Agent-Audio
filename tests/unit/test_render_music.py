"""The music render pipeline, with fakes for FluidSynth, ffmpeg and the measurement.

The tests that use `real_ffmpeg` run the real ffmpeg.
"""

import array
import json
import math
import re
import shlex
import struct
import threading
import time
import wave
from pathlib import Path

import mido
import pytest

import audio_files
import render_music
import tools

SONG = """
SONG = {
    "tempo": 120,
    "key": "C",
    "instruments": {"lead": 73, "bass": 33},
    "sections": {"a": {"lead": [("C5", 4)], "bass": [("C2", 4)]}},
    "form": ["a"],
}
MIX = {"bass": -6}
"""
ARGS = ["song.py", "--soundfont", "font.sf2", "-o", "assets/audio/loop.ogg"]


@pytest.fixture
def commands(monkeypatch, tmp_path):
    """Run in a sample project; record each external command and write its output file."""
    (tmp_path / "song.py").write_text(SONG, encoding="utf-8")
    (tmp_path / "font.sf2").touch()
    monkeypatch.chdir(tmp_path)
    ran, rendered = [], []

    def run(command, **kwargs):
        ran.append(command)
        if command[0] == "fluidsynth":
            stem = mido.MidiFile(command[-1])
            rendered.extend(t.name for t in stem.tracks[1:])
            Path(command[command.index("-F") + 1]).touch()
        else:
            Path(command[-1]).touch()
        return render_music.subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(render_music.tools, "require", lambda name: name)
    monkeypatch.setattr(render_music.subprocess, "run", run)
    levels = {"integrated loudness": -30.0, "sample peak": -math.inf}
    monkeypatch.setattr(render_music.measure, "measure", lambda *a: (levels, False))
    return ran, rendered


REVERB = 'REVERB = {"send": {"lead": 0.5}, "size": 0.9}\n'


def reverbs(ran):
    """The -o settings of each FluidSynth command."""
    stems = [c for c in ran if c[0] == "fluidsynth"]
    return [[c[i + 1] for i, a in enumerate(c) if a == "-o"] for c in stems]


WET = ["synth.reverb.room-size=0.900000", "synth.reverb.level=0.900000", "synth.reverb.width=1.000000"]
DRY = ["synth.reverb.active=0"]


def test_the_skill_preview_is_written_outside_the_assets_and_not_recorded(
    monkeypatch, tmp_path, commands
):
    guide = Path(__file__).resolve().parents[2] / "skills/music-soundfont/melody.md"
    text = re.sub(r"\\\n\s*", "", guide.read_text(encoding="utf-8"))
    (line,) = [l for l in text.splitlines() if "render_music.py" in l and "--preview" in l]
    args = shlex.split(line)[2:]
    args = [{"<project folder>": ".", "<name of the SoundFont>": "font.sf2"}.get(a, a) for a in args]
    melody = next(a for a in args if a.endswith(".py"))
    (tmp_path / melody).parent.mkdir(parents=True)
    (tmp_path / melody).write_text(track_song(1), encoding="utf-8")
    monkeypatch.setattr(render_music.measure, "main", lambda argv: pytest.fail("not a loop"))
    peaky = {"integrated loudness": -30.0, "true peak": -6.0}
    monkeypatch.setattr(render_music.measure, "measure", lambda *a: (peaky, False))

    assert render_music.main(args) == 0

    assert (tmp_path / args[args.index("-o") + 1]).is_file()
    assert audio_files.check(tmp_path) == []  # no audio file in the game's folders without an entry
    assert not (tmp_path / audio_files.MANIFEST).exists()
    encode = commands[0][-1]  # -30 LUFS asks for +12 dB, the true peak only leaves 4.5
    assert encode[encode.index("-af") + 1] == "volume=4.50dB"


def arrangement_command(option, project):
    """The arguments of the command of the arrangement guide that has this option."""
    guide = Path(__file__).resolve().parents[2] / "skills/music-soundfont/arrangement.md"
    text = re.sub(r"\\\n\s*", "", guide.read_text(encoding="utf-8"))
    [line] = [l for l in text.splitlines() if "render_music.py" in l and option in l]
    values = {
        "<project folder>": str(project),
        "<song file>": "song.py",
        "<name of the SoundFont>": "font.sf2",
        "<output file>": "assets/audio/loop.ogg",
        "<lead instrument>": "lead",
    }
    return [values.get(a, a) for a in shlex.split(line)[2:]]


def soundfont(*presets):
    """The bytes of a SoundFont that holds only its preset headers: (name, number, bank)."""

    def chunk(name, data):
        return name + struct.pack("<I", len(data)) + data + b"\0" * (len(data) % 2)

    records = [struct.pack("<20sHH14x", *p) for p in (*presets, (b"EOP", 0, 0))]
    info = chunk(b"LIST", b"INFO" + chunk(b"INAM", b"odd"))
    samples = chunk(b"LIST", b"sdta" + chunk(b"smpl", b"phdr!"))
    headers = chunk(b"LIST", b"pdta" + chunk(b"phdr", b"".join(records)))
    return chunk(b"RIFF", b"sfbk" + info + samples + headers)


def test_the_guide_lists_the_bank_0_presets_and_leaves_no_file(tmp_path, capsys):
    font = tmp_path / "font.sf2"
    font.write_bytes(
        soundfont(
            (b"Slow\nViolin\0junk", 40, 0), (b"Standard", 0, 128), (b"Grand", 0, 0), (b"Other", 1, 8)
        )
    )

    assert render_music.main(arrangement_command("--presets", tmp_path)) == 0

    assert capsys.readouterr().out == "0 Grand\n40 Slow?Violin\n"
    assert list(tmp_path.iterdir()) == [font]

    for broken in (b"", b"not a SoundFont", soundfont()[:-20]):
        font.write_bytes(broken)
        assert render_music.main(arrangement_command("--presets", tmp_path)) == 2
        assert f"{font}: cannot read its presets" in capsys.readouterr().err


def test_the_guide_prints_each_level_in_the_mix_against_the_lead(tmp_path, capsys, real_ffmpeg):
    """Real ffmpeg; FluidSynth is faked by one tone for all, so the levels are those of the mix."""
    rendered = []

    def same_tone(midi):
        rendered.append(midi.tracks[1].name)
        return [0] * 240000 if rendered[-1] == "drums" else swelling_tone("bass")

    # The bass is louder than the lead: information, so the render still passes.
    declarations = 'MIX = {"bass": 6}\nPAN = {"bass": -1}\nLAYERS = {}\n'
    real_ffmpeg(LAYERED + declarations, same_tone)

    assert render_music.main(arrangement_command("--lead", tmp_path)) == 0, capsys.readouterr().out

    lines = capsys.readouterr().out.splitlines()
    levels = lines[lines.index("levels in the mix, against 'lead':") + 1 :]
    # In amplitude, the left side is 1 (lead) + 2 (bass), the right side 1, for -18 LUFS in all.
    [bass] = re.findall(r"^  'bass': (\S+) LUFS, (\S+) LU$", levels[0])
    [lead] = re.findall(r"^  'lead': (\S+) LUFS$", levels[1])
    assert float(bass[0]) == pytest.approx(-22, abs=0.2)
    assert float(bass[1]) == pytest.approx(3, abs=0.11)
    assert float(lead) == pytest.approx(-25, abs=0.2)
    assert levels[2:] == ["  'drums': silent"]
    assert sorted(rendered) == ["bass", "drums", "lead"]  # from the stems of the same render


@pytest.mark.parametrize(
    "args, message",
    [
        ([*ARGS, "--lead", "oboe"], "--lead: unknown instrument 'oboe', the song has ['lead', 'bass']"),
        (["set.py", *ARGS[1:-1], "a.json", "--lead", "lead"], "--lead: give the song file of one track"),
    ],
)
def test_refuses_a_lead_it_cannot_compare(tmp_path, capsys, commands, args, message):
    (tmp_path / "set.py").write_text(
        'SET = {"tempo": 120, "tracks": {"a": "song.py"}}', encoding="utf-8"
    )

    assert render_music.main([".", *args]) == 2

    assert message in capsys.readouterr().err
    assert commands == ([], [])


@pytest.mark.parametrize("measured", [0, 1])
def test_commands_and_outputs(monkeypatch, tmp_path, commands, measured):
    audio_files.add(tmp_path, "font.sf2", "soundfont", "a package")
    checked = []
    monkeypatch.setattr(render_music.measure, "main", lambda argv: checked.append(argv) or measured)

    assert render_music.main([".", *ARGS]) == measured

    ran, rendered = commands
    assert sorted(rendered) == ["bass", "lead"]  # one stem per instrument
    *stems, mix, encode = ran
    assert [c[:3] for c in stems] == [["fluidsynth", "-ni", "-F"]] * 2
    wavs = sorted(c[3] for c in stems)  # the stems run in parallel: any order
    assert len(set(wavs)) == 2 and all(w.endswith(".wav") for w in wavs)
    assert [c[c.index("-O") + 1] for c in stems] == ["float"] * 2
    assert not [c for c in stems if "-o" in c]  # no REVERB: FluidSynth's own settings
    assert [c[-2] for c in stems] == [str(tmp_path / "font.sf2")] * 2
    assert [mix[i + 1] for i, a in enumerate(mix) if a == "-i"] == wavs
    graph = mix[mix.index("-filter_complex") + 1]
    # The whole graph: a change to it changes the bytes of every loop. 96000 samples are 4 beats
    # at 120 BPM, at 48 kHz.
    assert graph.split(";") == [
        "[0:a]aformat=sample_fmts=flt,volume=0dB[s0]",
        "[1:a]aformat=sample_fmts=flt,volume=-6dB[s1]",
        "[s0][s1]amix=inputs=2:duration=longest:normalize=0,asplit=2[a][b1]",
        "[a]atrim=end_sample=96000[head]",
        "[b1]atrim=start_sample=96000,asetpts=PTS-STARTPTS[tail1]",
        "[head][tail1]amix=inputs=2:duration=first:normalize=0[out]",
    ]
    assert encode[encode.index("-c:a") + 1] == "libvorbis"
    assert encode[encode.index("-af") + 1] == "volume=12.00dB"  # -30 LUFS to the target of -18
    assert checked == [[encode[-1], "--category", "music", "--loop"]]

    # A loop that fails the measurement is neither written nor recorded.
    assert (tmp_path / "assets/audio/loop.ogg").is_file() == (measured == 0)
    entries = {e["path"]: e for e in audio_files.load(tmp_path)}
    assert ("assets/audio/loop.ogg" in entries) == (measured == 0)
    if measured == 0:
        assert entries["assets/audio/loop.ogg"] == {
            "path": "assets/audio/loop.ogg",
            "kind": "music",
            "source": "song.py",
            "soundfonts": ["font.sf2"],
            "category": "music",
            "loop": True,
        }


def midi_of(count):
    """A MIDI file with one short track per instrument."""
    midi = mido.MidiFile()
    for number in range(count):
        tempo = mido.MetaMessage("set_tempo", tempo=500000)
        name = mido.MetaMessage("track_name", name=f"part{number}")
        midi.tracks.append(mido.MidiTrack([name, tempo, mido.MetaMessage("end_of_track")]))
    return midi


def fake_fluidsynth(monkeypatch, cpus, render):
    """Run render_stems with `render(number, wav)` as FluidSynth; it returns (code, stderr)."""

    def run(command, **kwargs):
        wav = Path(command[command.index("-F") + 1])
        code, error = render(int(wav.stem.removeprefix("stem")), wav)
        return render_music.subprocess.CompletedProcess(command, code, "", error)

    monkeypatch.setattr(render_music.tools, "require", lambda name: name)
    monkeypatch.setattr(render_music.subprocess, "run", run)
    monkeypatch.setattr(render_music.os, "cpu_count", lambda: cpus)


@pytest.mark.parametrize("cpus, workers", [(8, 4), (2, 2), (None, 1)])
def test_stems_render_concurrently_within_the_bound(monkeypatch, tmp_path, cpus, workers):
    together = threading.Barrier(workers, timeout=5)  # breaks if fewer run at once
    lock, running, peaks = threading.Lock(), set(), []

    def render(number, wav):
        with lock:
            running.add(number)
            peaks.append(len(running))
        together.wait()
        time.sleep(0.05)  # leaves a worker over the bound the time to show up
        with lock:
            running.remove(number)
        wav.touch()
        return 0, ""

    fake_fluidsynth(monkeypatch, cpus, render)

    render_music.render_stems(midi_of(8), "font.sf2", tmp_path)

    assert max(peaks) == workers


def test_stems_come_back_in_track_order(monkeypatch, tmp_path):
    done = [threading.Event() for _ in range(3)]
    finished = []

    def render(number, wav):
        if number < 2:
            assert done[number + 1].wait(timeout=5)  # the last track ends first
        wav.touch()
        finished.append(number)
        done[number].set()
        return 0, ""

    fake_fluidsynth(monkeypatch, 4, render)

    stems = render_music.render_stems(midi_of(3), "font.sf2", tmp_path)

    assert finished == [2, 1, 0]
    assert stems == [tmp_path / f"stem{number}.wav" for number in range(3)]


@pytest.mark.parametrize(
    "code, message",
    [
        (0, "fluidsynth wrote no audio for the instrument 'part0'"),
        (1, "fluidsynth failed:\nboom"),
    ],
)
def test_a_failing_stem_raises_after_the_others_end(monkeypatch, tmp_path, code, message):
    all_started = threading.Barrier(3, timeout=5)
    ended = []

    def render(number, wav):
        all_started.wait()
        if number == 0:
            return code, "boom"  # and no file
        time.sleep(0.1)  # still running when the first one fails
        wav.touch()
        ended.append(number)
        return 0, ""

    fake_fluidsynth(monkeypatch, 4, render)

    with pytest.raises(ValueError) as error:
        render_music.render_stems(midi_of(3), "font.sf2", tmp_path)

    assert str(error.value) == message
    assert sorted(ended) == [1, 2]


LAYERED = """
SONG = {
    "tempo": 120,
    "key": "C",
    "instruments": {"lead": 73, "bass": 33, "drums": {"kit": 0}},
    "sections": {"a": {"lead": [("C5", 4)], "bass": [("C2", 4)], "drums": [("kick", 4)]}},
    "form": ["a"],
}
MIX = {"bass": -6, "drums": -3}
LAYERS = {"base": ["bass", "drums"], "lead": ["lead"]}
PAN = {"bass": -0.5, "lead": 0.4}
"""


@pytest.fixture
def real_ffmpeg(monkeypatch, tmp_path):
    """Set up a project for the real ffmpeg; only FluidSynth is faked.

    Call it with the song text and `samples(midi)`, the stereo 16-bit samples of one stem.
    """

    def set_up(song, samples):
        (tmp_path / "song.py").write_text(song, encoding="utf-8")
        (tmp_path / "font.sf2").touch()
        real_run, real_require = render_music.run, tools.require

        def run(command):
            if command[0] != "fluidsynth":
                return real_run(command)
            with wave.open(command[command.index("-F") + 1], "wb") as out:
                out.setnchannels(2)
                out.setsampwidth(2)
                out.setframerate(48000)
                out.writeframes(array.array("h", samples(mido.MidiFile(command[-1]))).tobytes())

        monkeypatch.setattr(render_music, "run", run)
        monkeypatch.setattr(
            tools, "require", lambda name: name if name == "fluidsynth" else real_require(name)
        )

    return set_up


def swelling_tone(track):
    """A swelling tone over the loop of 2 s, then a shorter one that is wrapped onto its start.

    Smooth tones keep the Vorbis coding noise under -50 dBFS: real renders are above it (about
    -35 dBFS). So this checks the gains, the alignment and the wrap, not the codec.
    """
    hertz = {"lead": 3000, "bass": 1000, "drums": 2000}[track]
    swells = [math.sin(math.pi * i / 96000) ** 2 for i in range(96000)]
    swells += [math.sin(math.pi * i / 24000) ** 2 for i in range(24000)]  # the tail
    values = (0.3 * s * math.sin(2 * math.pi * hertz * i / 48000) for i, s in enumerate(swells))
    return (round(v * 32767) for v in values for _ in "LR")  # as FluidSynth: the same on both sides


def decode(ogg):
    wav = ogg.with_suffix(".wav")
    render_music.run([tools.require("ffmpeg"), "-v", "error", "-i", str(ogg), str(wav)])
    with wave.open(str(wav), "rb") as audio:
        return array.array("h", audio.readframes(audio.getnframes()))


def test_the_layers_sum_back_to_the_full_loop(tmp_path, real_ffmpeg):
    """Real ffmpeg, so a missing one fails here by its name; only FluidSynth is faked."""
    real_ffmpeg(LAYERED, lambda midi: swelling_tone(midi.tracks[1].name))
    audio_files.add(tmp_path, "font.sf2", "soundfont", "a package")

    assert render_music.main([str(tmp_path), *ARGS]) == 0

    names = ["loop.ogg", "loop-base.ogg", "loop-lead.ogg"]
    entries = {e["path"]: e.get("category") for e in audio_files.load(tmp_path)}
    # The layers have no loudness target, so measure.py --all leaves them out.
    assert entries == {"font.sf2": None, **{f"assets/audio/{name}": None for name in names},
                       "assets/audio/loop.ogg": "music"}
    full, *layers = (decode(tmp_path / "assets/audio" / name) for name in names)
    assert [len(samples) for samples in (full, *layers)] == [192000] * 3  # stereo: one loop each
    errors = [abs(sum(parts) - whole) for whole, *parts in zip(full, *layers)]
    peak = 20 * math.log10(max(errors) / 32768 or 1e-9)
    assert peak < -50, f"{peak:.1f} dBFS at sample {errors.index(max(errors))}"
    # The lead sits at 0.4: the left channel keeps 0.6 of it, the right one all of it.
    left, right = (sum(abs(s) for s in layers[1][side::2]) for side in (0, 1))
    assert right / left == pytest.approx(1 / 0.6, rel=0.05)


def test_a_long_reverb_is_wrapped_over_every_turn_and_a_cut_one_is_named(
    tmp_path, capsys, real_ffmpeg
):
    """Real ffmpeg; FluidSynth is faked by tones that sound late in the tail of a 2 s loop."""
    # Seconds: the lead is back in the second half of the loop, 3 turns later; the bass never stops.
    sounding = {"lead": [(0, 0.5), (7, 8)], "bass": [(0, 60)], "drums": [(0, 1)]}

    def late_tones(midi):
        spans = sounding[midi.tracks[1].name]
        tone = [round(1000 * math.sin(2 * math.pi * i / 48)) for i in range(48)]
        for second in range(0, round(midi.length * 2)):
            on = any(start <= second / 2 < end for start, end in spans)
            yield from [v for v in tone for _ in "LR"] * 500 if on else [0] * 48000

    real_ffmpeg(LAYERED + 'REVERB = {"send": {"lead": 1, "bass": 1}, "size": 1}\n', late_tones)

    assert render_music.main([str(tmp_path), *ARGS]) == 0, capsys.readouterr().out

    cut = [line for line in capsys.readouterr().out.splitlines() if line.startswith("REVERB")]
    assert cut == ["REVERB: 'bass' still rings 30 s after the end of the loop: the rest is cut"]
    lead = decode(tmp_path / "assets/audio/loop-lead.ogg")[1::2]
    early, gap, late = (max(map(abs, lead[a:b])) for a, b in ((5000, 20000), (30000, 44000), (52000, 92000)))
    assert late == pytest.approx(early, rel=0.1) and gap < early / 20


@pytest.mark.parametrize(
    "decay, seconds",
    [
        (7.5, 6.9),  # falls by 8 dB per second from about -11 dBFS: silent about 6.1 s later
        (1000, 32.0),  # hardly any decay: faded out at the end of the render
    ],
)
def test_a_piece_keeps_its_tail_and_ends_in_silence(tmp_path, capsys, real_ffmpeg, decay, seconds):
    """Real ffmpeg; FluidSynth is faked by a note that starts at 0.4 s and rings on."""

    def decaying_note(midi):
        note = (
            round(9000 * 10 ** (-3 * i / 48000 / decay) * math.sin(2 * math.pi * 440 * i / 48000))
            for i in range(round(midi.length * 48000) - 19200)
        )
        yield from [0] * 38400
        yield from (v for v in note for _ in "LR")

    real_ffmpeg(SONG, decaying_note)  # 2 s long

    assert render_music.main([str(tmp_path), *ARGS, "--piece"]) == 0, capsys.readouterr().out

    assert "loop seam" not in capsys.readouterr().out  # measured without --loop
    left = decode(tmp_path / "assets/audio/loop.ogg")[::2]
    assert len(left) / 48000 == pytest.approx(seconds, abs=0.5)
    silence = 32768 * 10 ** (-60 / 20)
    assert max(map(abs, left[:16000])) < silence  # nothing of the tail is back on the start
    assert max(map(abs, left[-4800:])) < silence
    # No click: near the end no step is larger than those of the 440 Hz tone at its level there.
    ending = left[-48000:]
    steps = [abs(b - a) for a, b in zip(ending, ending[1:])]
    assert max(steps) <= 2 * math.pi * 440 / 48000 * max(map(abs, ending)) + 8
    entry = next(e for e in audio_files.load(tmp_path) if e["kind"] == "music")
    assert not entry.get("loop", False) and entry["category"] == "music"


@pytest.mark.parametrize(
    "source, output, named",
    [
        (LAYERED, "a.ogg", "LAYERS"),
        (SONG + 'VARIANTS = {"low": {"transpose": -3}}', "a.ogg", "VARIANTS"),
        ('SET = {"tempo": 120, "tracks": {"a": "song.py"}}', "a.json", "SET"),
    ],
)
def test_a_piece_is_refused_for_adaptive_music(tmp_path, capsys, commands, source, output, named):
    (tmp_path / "song.py").write_text(source, encoding="utf-8")

    assert render_music.main([".", *ARGS[:-1], output, "--piece"]) == 2

    assert capsys.readouterr().err.startswith(f"song.py: defines {named}, which are loops: --piece")
    assert commands == ([], [])


VARIED = LAYERED +'VARIANTS = {"fast": {"tempo_factor": 1.25}, "low": {"transpose": -3}}\n'


def test_each_variant_is_measured_as_its_own_loop_and_every_file_is_recorded(
    monkeypatch, tmp_path, commands
):
    audio_files.add(tmp_path, "font.sf2", "soundfont", "a package")
    (tmp_path / "song.py").write_text(VARIED + REVERB, encoding="utf-8")
    loops, layers, notes = [], [], []
    render_stems = render_music.render_stems

    def spy(midi, *args):
        notes.append([next(m.note for m in t if m.type == "note_on") for t in midi.tracks])
        return render_stems(midi, *args)

    def measured(path, loop, targets):
        if loop:  # only a layer is measured through measure.measure as a loop
            layers.append(Path(path).name)
            clean = {"true peak": -3.0, "leading silence": 0.0, "duration": 2.0}
            return clean | {"clipped runs": 0, "dc offset": 0.0}, False
        return {"integrated loudness": -30.0, "sample peak": -math.inf}, False

    monkeypatch.setattr(render_music, "render_stems", spy)
    monkeypatch.setattr(render_music.measure, "measure", measured)
    monkeypatch.setattr(render_music.measure, "main", lambda argv: loops.append(argv) or 0)

    assert render_music.main([".", *ARGS]) == 0

    assert [argv[1:] for argv in loops] == [["--category", "music", "--loop"]] * 3
    assert len(layers) == 2
    assert notes == [[72, 36, 36], [72, 36, 36], [69, 33, 36]]  # lead, bass, drums untouched
    ran, _ = commands
    assert sorted(reverbs(ran)) == sorted([WET, DRY, DRY] * 3)  # the loop and each variant
    graphs = [c[c.index("-filter_complex") + 1] for c in ran if "-filter_complex" in c]
    assert "atrim=end_sample=76800" in graphs[-2]  # "fast": 2 s / 1.25, at 48 kHz

    files = [f"assets/audio/loop{s}.ogg" for s in ("", "-base", "-lead", "-fast", "-low")]
    assert all((tmp_path / file).is_file() for file in files)
    entries = {e["path"]: e for e in audio_files.load(tmp_path)}
    assert entries.keys() == {"font.sf2", *files}
    assert all(entries[file]["soundfonts"] == ["font.sf2"] for file in files)
    assert audio_files.check(tmp_path) == []


@pytest.mark.parametrize("failing", ["layer", "variant"])
def test_a_failing_layer_or_variant_leaves_the_project_unchanged(
    monkeypatch, tmp_path, capsys, commands, failing
):
    audio_files.add(tmp_path, "font.sf2", "soundfont", "a package")
    (tmp_path / "song.py").write_text(VARIED, encoding="utf-8")
    manifest = (tmp_path / audio_files.MANIFEST).read_bytes()
    bad = failing == "layer"
    layer = {"true peak": 0.0 if bad else -3.0, "leading silence": 2.0 if bad else 0.0}
    layer |= {"duration": 2.0, "clipped runs": 0, "dc offset": 0.0}
    codes = iter([0, 0, 1])  # the full loop and the first variant pass, the last one fails
    monkeypatch.setattr(render_music.measure, "main", lambda argv: next(codes))
    monkeypatch.setattr(
        render_music.measure,
        "measure",
        lambda path, loop, targets: (
            (layer, bad) if loop else ({"integrated loudness": -30.0}, False)
        ),
    )

    assert render_music.main([".", *ARGS]) == 1

    out = capsys.readouterr().out
    defects = ("true peak", "whole file is silent", "loop seam") if bad else ("variant low",)
    for defect in defects:
        assert defect in out
    assert not (tmp_path / "assets").exists()
    assert (tmp_path / audio_files.MANIFEST).read_bytes() == manifest


@pytest.mark.parametrize(
    "layers, message",
    [
        ('{"base": ["bass", "drums"]}', "instruments in no layer: ['lead']"),
        ('{"base": ["bass", "drums", "lead"], "empty": []}', "layer 'empty' has no instrument"),
        ('{"../x": ["bass", "drums", "lead"]}', "layer name '../x'"),
        ('{"base": ["bass", "drums", "lead", "oboe"]}', "unknown instrument 'oboe'"),
        ('{"base": ["bass", "drums", "lead"]}\nVARIANTS = {"base": {}}', "also a layer name"),
        ('{}\nVARIANTS = {"../x": {}}', "variant name '../x'"),
    ],
)
def test_refuses_layers_and_variants_it_cannot_write(tmp_path, capsys, commands, layers, message):
    audio_files.add(tmp_path, "font.sf2", "soundfont", "a package")
    (tmp_path / "song.py").write_text(f"{LAYERED}LAYERS = {layers}\n", encoding="utf-8")

    assert render_music.main([".", *ARGS]) == 2

    assert message in capsys.readouterr().err
    assert commands == ([], [])
    assert not (tmp_path / "assets").exists()


@pytest.mark.parametrize(
    "declaration, message",
    [
        ('PAN = {"oboe": 0.5}', "PAN: unknown instruments ['oboe']"),
        ('PAN = {"lead": 1.5}', "PAN: 'lead': 1.5 is outside -1 (left) to 1 (right)"),
        ('PAN = {"lead": "left"}', "PAN: 'lead': 'left' is not a number"),
        ('REVERB = {"send": {"oboe": 0.5}}', "REVERB: unknown instruments ['oboe']"),
        ('REVERB = {"send": {}, "damp": 1}', "REVERB: unknown keys ['damp']"),
        ('REVERB = {"size": 1}', "REVERB: 'send' must be a dictionary"),
        ('REVERB = {"send": {"lead": 1.5}}', "REVERB: 'lead': 1.5 is outside 0 to 1"),
        ('REVERB = {"send": {"lead": "wet"}}', "REVERB: 'lead': 'wet' is not a number"),
        ('REVERB = {"send": {}, "size": -1}', "REVERB: 'size': -1 is outside 0 to 1"),
        ('REVERB = {"send": {}, "level": True}', "REVERB: 'level': True is not a number"),
    ],
)
def test_refuses_a_position_or_a_reverb_it_cannot_apply(
    tmp_path, capsys, commands, declaration, message
):
    audio_files.add(tmp_path, "font.sf2", "soundfont", "a package")
    (tmp_path / "song.py").write_text(f"{SONG}{declaration}\n", encoding="utf-8")

    assert render_music.main([".", *ARGS]) == 2

    assert message in capsys.readouterr().err
    assert commands == ([], [])


def test_missing_song_names_the_full_path(tmp_path, capsys, commands):
    audio_files.add(tmp_path, "font.sf2", "soundfont", "a package")

    assert render_music.main([".", "audio/missing.py", *ARGS[1:]]) == 2

    assert f"{tmp_path / 'audio/missing.py'}: no such song file" in capsys.readouterr().err


@pytest.mark.parametrize(
    "source, message",
    [
        ("SONG = []", "song.py: SONG must be a dictionary, not list"),
        ("TUNE = {}", "song.py: defines no SONG"),
        ("SONG = missing", "song.py: cannot load the song (NameError("),
        ('TUNE = {}\nVARIANTS = {"a": {}}', "song.py: defines no SONG"),
        (
            SONG + 'VARIANTS = {"high": {"transpose": 100}}',
            "song.py: variant high: section 'a', instrument 'lead': a note is outside",
        ),
    ],
)
def test_a_bad_song_is_reported_with_its_sentence(tmp_path, capsys, commands, source, message):
    audio_files.add(tmp_path, "font.sf2", "soundfont", "a package")
    (tmp_path / "song.py").write_text(source, encoding="utf-8")

    assert render_music.main([".", *ARGS]) == 2

    assert capsys.readouterr().err.startswith(message)
    assert commands == ([], [])


def track_song(bars, tempo=130, key="C", metre=None, extra_beats=0):
    """A track of a set: whole notes over `bars` bars of 4/4, plus `extra_beats`."""
    pattern = [("C5", 4)] * bars + ([("C5", extra_beats)] if extra_beats else [])
    song = {"tempo": tempo, "key": key, "instruments": {"lead": 73}}
    song |= {"sections": {"a": {"lead": pattern}}, "form": ["a"]}
    if metre:
        song["metre"] = metre
    return f"SONG = {song!r}\n"


def write_set(folder, tracks, **declared):
    """Write set.py and its tracks, one song file each, in `folder`."""
    folder.mkdir(exist_ok=True)
    for name, source in tracks.items():
        (folder / f"{name}.py").write_text(source, encoding="utf-8")
    declared = {"tempo": 130, "tracks": {n: f"{n}.py" for n in tracks}} | declared
    (folder / "set.py").write_text(f"SET = {declared!r}\n", encoding="utf-8")


SET_ARGS = ["audio/set.py", "--soundfont", "font.sf2", "-o", "assets/audio/run.json"]


@pytest.mark.parametrize("every", [None, 2])
def test_a_track_set_gives_one_loop_per_track_and_a_manifest_on_the_bar_grid(
    monkeypatch, tmp_path, commands, every
):
    audio_files.add(tmp_path, "font.sf2", "soundfont", "a package")
    # A key and a reverb per track.
    tracks = {"stage": track_song(2), "boss": track_song(3, key="Am") + REVERB}
    write_set(tmp_path / "audio", tracks, **({"switch_bars": every} if every else {}))
    checked = []
    monkeypatch.setattr(render_music.measure, "main", lambda argv: checked.append(argv) or 0)

    assert render_music.main([".", *SET_ARGS]) == 0

    assert [argv[1:] for argv in checked] == [["--category", "music", "--loop"]] * 2
    manifest = json.loads((tmp_path / "assets/audio/run.json").read_text(encoding="utf-8"))
    assert manifest["sample_rate"] == 48000
    bar = 4 * 461538 / 1e6 * 48000  # 4 beats of 130 BPM as MIDI stores it: not whole samples
    points = {"stage": [0, 88615], "boss": [0, 88615, 177231]}
    if every:
        points = {"stage": [0], "boss": [0, 177231]}
    lengths = {"stage": 177231, "boss": 265846}
    assert manifest["tracks"] == {
        name: {
            "file": f"run-{name}.ogg",
            "loop_samples": lengths[name],
            "tempo": 130,
            "switch_points": points[name],
        }
        for name in tracks
    }
    ran, _ = commands
    assert reverbs(ran) == [[], WET]
    graphs = [c[c.index("-filter_complex") + 1] for c in ran if "-filter_complex" in c]
    for graph, length in zip(graphs, lengths.values()):
        assert f"atrim=end_sample={length}" in graph  # the manifest says what was cut
    every_point = [p for track in manifest["tracks"].values() for p in track["switch_points"]]
    for position in every_point + [t["loop_samples"] for t in manifest["tracks"].values()]:
        assert abs(position - round(position / bar) * bar) <= 0.5  # a bar line of the grid

    files = [f"assets/audio/run-{name}.ogg" for name in tracks]
    assert all((tmp_path / file).is_file() for file in files)
    entries = {e["path"]: e for e in audio_files.load(tmp_path)}
    assert entries.keys() == {"font.sf2", *files}
    assert all(entries[file]["soundfonts"] == ["font.sf2"] for file in files)
    assert all(entries[file]["source"] == "audio/set.py" for file in files)
    assert audio_files.check(tmp_path) == []


@pytest.mark.parametrize(
    "boss, declared, message",
    [
        (track_song(2, tempo=140), {}, "track 'boss': tempo is 140, the set says 130"),
        (track_song(2, metre=(3, 4)), {}, "track 'boss': metre is 3/4, the set says 4/4"),
        (track_song(2, extra_beats=2), {}, "track 'boss': bar length: the loop lasts 10 beats"),
        (track_song(2, key="Am"), {"key": "C"}, "track 'boss': key is 'Am', the set says 'C'"),
        (track_song(2) + "LAYERS = {'a': ['lead']}", {}, "track 'boss': LAYERS"),
        (track_song(2), {"switch_bar": 2}, "SET: unknown keys ['switch_bar']"),
    ],
)
def test_a_set_that_disagrees_is_refused_before_anything_is_written(
    tmp_path, capsys, commands, boss, declared, message
):
    audio_files.add(tmp_path, "font.sf2", "soundfont", "a package")
    write_set(tmp_path / "audio", {"stage": track_song(2), "boss": boss}, **declared)

    assert render_music.main([".", *SET_ARGS]) == 2

    (line,) = capsys.readouterr().err.splitlines()
    assert line.startswith(f"audio/set.py: {message}")
    assert commands == ([], [])
    assert not (tmp_path / "assets").exists()


@pytest.fixture
def fonts(monkeypatch, tmp_path, commands):
    """Two empty folders standing in for the SoundFont folders, and a render that passes."""
    folders = [tmp_path / "system", tmp_path / "home"]
    for folder in folders:
        folder.mkdir()
    monkeypatch.setattr(render_music.setup_check, "SOUNDFONT_DIRS", folders)
    monkeypatch.setattr(render_music.measure, "main", lambda argv: 0)
    return folders


def used_soundfonts(commands):
    return {command[-2] for command in commands[0] if command[0] == "fluidsynth"}


@pytest.mark.parametrize("name", ["gm.sf3", "gm"])
@pytest.mark.parametrize("folder", ["system", "audio", "assets/audio"])
def test_finds_a_soundfont_by_name(tmp_path, commands, fonts, name, folder):
    font = tmp_path / folder / "pack" / "gm.sf3"
    font.parent.mkdir(parents=True)
    font.touch()
    (fonts[1] / "gm.sf3").symlink_to(font)  # the same file twice is one match
    audio_files.add(tmp_path, font, "soundfont", "a package")

    assert render_music.main([".", "song.py", "--soundfont", name, *ARGS[3:]]) == 0

    assert used_soundfonts(commands) == {str(font)}


def test_an_unknown_name_lists_the_folders_and_the_soundfonts(tmp_path, capsys, commands, fonts):
    (fonts[0] / "other.sf2").touch()

    assert render_music.main([".", "song.py", "--soundfont", "gm", *ARGS[3:]]) == 2

    (line,) = capsys.readouterr().err.splitlines()
    searched = [tmp_path / "assets/audio", tmp_path / "audio", *fonts, fonts[0] / "other.sf2"]
    assert all(str(path) in line for path in searched)
    assert commands == ([], [])


def test_a_name_that_matches_two_files_lists_them(capsys, commands, fonts):
    matches = [fonts[0] / "gm.sf2", fonts[1] / "gm.sf3"]
    for font in matches:
        font.touch()

    assert render_music.main([".", "song.py", "--soundfont", "gm", *ARGS[3:]]) == 2

    (line,) = capsys.readouterr().err.splitlines()
    assert all(str(font) in line for font in matches)
    assert commands == ([], [])


@pytest.mark.parametrize("recorded", ["system/gm.sf2", "audio/gm.sf2", "font.sf2"])
def test_uses_the_only_soundfont_when_omitted(tmp_path, capsys, commands, fonts, recorded):
    font = tmp_path / recorded
    font.parent.mkdir(exist_ok=True)
    font.touch()
    audio_files.add(tmp_path, font, "soundfont", "a package")

    assert render_music.main([".", "song.py", *ARGS[3:]]) == 0

    assert used_soundfonts(commands) == {str(font)}
    assert str(font) in capsys.readouterr().out


@pytest.mark.parametrize("names", [[], ["one.sf2", "two.sf2"]])
def test_an_omitted_soundfont_needs_exactly_one_entry(tmp_path, capsys, commands, fonts, names):
    for name in names:
        audio_files.add(tmp_path, name, "soundfont", "a package")

    assert render_music.main([".", "song.py", *ARGS[3:]]) == 2

    error = capsys.readouterr().err
    assert "--soundfont" in error
    assert all(name in error for name in names)
    assert commands == ([], [])


@pytest.mark.parametrize("manifest", ["{}", '{"files": [1]}'])
def test_stops_on_a_broken_manifest(tmp_path, capsys, commands, manifest):
    (tmp_path / audio_files.MANIFEST).write_text(manifest, encoding="utf-8")

    assert render_music.main([".", *ARGS]) == 2

    (line,) = capsys.readouterr().err.splitlines()
    assert line.startswith(f"{audio_files.MANIFEST}: ")
    assert commands == ([], [])
    assert not (tmp_path / "assets").exists()


@pytest.mark.parametrize("stated", [False, True])
def test_the_soundfont_gets_an_entry_only_when_it_has_none(monkeypatch, tmp_path, commands, stated):
    monkeypatch.setattr(render_music.measure, "main", lambda argv: 0)
    if stated:  # an existing entry is left as it is
        audio_files.add(tmp_path, "font.sf2", "soundfont", "a package")

    assert render_music.main([".", *ARGS]) == 0

    entries = {e["path"]: e for e in audio_files.load(tmp_path)}
    assert entries["font.sf2"]["kind"] == "soundfont"
    assert entries["font.sf2"]["source"] == ("a package" if stated else "")
    assert entries["assets/audio/loop.ogg"]["soundfonts"] == ["font.sf2"]


def test_a_failed_render_without_a_soundfont_entry_leaves_the_project_unchanged(
    monkeypatch, tmp_path, commands
):
    monkeypatch.setattr(render_music.measure, "main", lambda argv: 1)

    assert render_music.main([".", *ARGS]) == 1

    assert not (tmp_path / audio_files.MANIFEST).exists()


def test_a_track_set_adds_the_missing_soundfont_entry(monkeypatch, tmp_path, commands):
    monkeypatch.setattr(render_music.measure, "main", lambda argv: 0)
    (tmp_path / "set.py").write_text(
        'SET = {"tempo": 120, "tracks": {"a": "song.py"}}\n', encoding="utf-8"
    )

    assert render_music.main([".", "set.py", "--soundfont", "font.sf2", "-o", "set.json"]) == 0

    entries = {e["path"]: e for e in audio_files.load(tmp_path)}
    assert entries["font.sf2"]["kind"] == "soundfont" and entries["set-a.ogg"]["soundfonts"] == ["font.sf2"]
