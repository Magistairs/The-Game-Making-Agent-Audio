import array
import math
import wave

import pytest

import audio_files
import measure
import tools

RATE = 48000
MUSIC = measure.load_targets()["categories"]["music"]
# A 1 kHz mono sine of amplitude a measures 20*log10(a) - 3 LUFS.
ON_TARGET = 10 ** ((MUSIC["loudness_lufs"] + 3.01) / 20)
MINUS_3_DB = 10 ** (-3 / 20)


@pytest.fixture(autouse=True)
def ffmpeg():
    tools.require("ffmpeg")  # a missing tool fails every test, with its name and install line


def sine(amplitude, seconds, freq=1000):
    return [amplitude * math.sin(2 * math.pi * freq * i / RATE) for i in range(round(seconds * RATE))]


def write_wav(path, samples):
    data = array.array("h", (round(max(-1.0, min(1.0, s)) * 32767) for s in samples))
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes(data.tobytes())
    return str(path)


def test_reports_every_measure(tmp_path, capsys):
    silence = [0.0] * (RATE // 5)
    path = write_wav(tmp_path / "a.wav", silence + sine(0.5, 2) + silence[: RATE // 10])

    measure.main([path, "--category", "music", "--loop"])
    report = dict(line.split(": ", 1) for line in capsys.readouterr().out.splitlines())

    expected = {
        "duration": 2.3,
        "sample peak": -6.0,
        "true peak": -6.0,
        "integrated loudness": -9.0,
        "leading silence": 0.2,
        "trailing silence": 0.1,
        "clipped runs": 0,
        "dc offset": 0.0,
        "longest inner silence": 0.0,
        "loop seam jump": 0.0,
    }
    for name, value in expected.items():
        assert float(report[name].split()[0]) == pytest.approx(value, abs=0.5), name


def test_music_reports_how_far_the_side_is_under_the_mid(tmp_path, capsys):
    tone = sine(0.5, 1)
    path = tmp_path / "stereo.wav"
    warned = "14.0 dB (warning: close to mono, more than 12 dB under)"
    # Left at full level, right at half: mid is 0.75 of the tone, side 0.25 (9.5 dB under).
    for amplitude, right, expected in ((0.18, 0.5, "9.5 dB"), (0.15, 2 / 3, warned)):
        with wave.open(str(path), "wb") as out:
            out.setnchannels(2)
            out.setsampwidth(2)
            out.setframerate(RATE)
            frames = (round(v * 32767 * gain) for v in sine(amplitude, 1) for gain in (1, right))
            out.writeframes(array.array("h", frames).tobytes())

        assert measure.main([str(path), "--category", "music"]) == 0  # a warning fails nothing
        lines = capsys.readouterr().out.splitlines()
        assert dict(line.split(": ", 1) for line in lines)["side under mid"] == expected

    mono = write_wav(tmp_path / "mono.wav", tone)
    measure.main([mono, "--category", "music"])
    assert "side under mid: n/a (mono or silent)" in capsys.readouterr().out.splitlines()
    measure.main([mono, "--category", "impact"])
    assert "side under mid" not in capsys.readouterr().out


def ebur128_frames(levels):
    """A fake ebur128 log: one frame line every second, with these short-term levels."""
    return "\n".join(
        f"[Parsed_ebur128_0 @ 0x55d] t: {second + 0.999979:<10} TARGET:-23 LUFS    M: -18.0 S:{level:6.1f}"
        f"     I: -18.0 LUFS       LRA:   0.0 LU  FTPK: -6.0 -6.0 dBFS  TPK: -6.0 -6.0 dBFS"
        for second, level in enumerate(levels)
    )


def test_quietest_passage_is_the_lowest_whole_window_under_the_integrated_loudness():
    # The first two frames hold less than 3 s: their level is not that of a passage.
    log = ebur128_frames([-120.7, -40.0, -18.5, -17.0, -21.7, -19.0])
    depth, start, end = measure.quietest_passage(log, -18.0)
    assert (round(depth, 1), round(start, 1), round(end, 1)) == (3.7, 2.0, 5.0)


def test_no_quietest_passage_under_one_whole_window_or_without_a_loudness():
    assert measure.quietest_passage(ebur128_frames([-120.7, -40.0]), -18.0) is None
    assert measure.quietest_passage(ebur128_frames([-18.0] * 5), None) is None


def test_music_prints_its_quietest_passage_and_never_fails_on_it(tmp_path, capsys):
    # 4 s at the level of the music target, then 4 s 12 dB lower: a hollow second half.
    hollow = write_wav(tmp_path / "hollow.wav", sine(0.18, 4) + sine(0.045, 4))
    measure.main([hollow, "--category", "music"])
    out = capsys.readouterr().out.splitlines()
    line = dict(line.split(": ", 1) for line in out if ": " in line)["quietest passage"]
    depth = float(line.split()[0])
    # The first window that lies whole in the quiet half.
    assert 8 < depth < 12 and line.endswith("from 4.0 s to 7.0 s")
    assert not [line for line in out if line.startswith("FAIL quietest")]

    short = write_wav(tmp_path / "short.wav", sine(0.18, 2))
    measure.main([short, "--category", "music"])
    assert "quietest passage" not in capsys.readouterr().out
    measure.main([hollow, "--category", "impact"])
    assert "quietest passage" not in capsys.readouterr().out


def describe(capsys, path):
    """Exit code and output lines of a measure with and without --describe."""
    runs = []
    for extra in ([], ["--describe"]):
        code = measure.main([path, "--category", "impact"] + extra)
        runs.append((code, capsys.readouterr().out.splitlines()))
    (code, usual), (described_code, lines) = runs
    assert described_code == code
    assert lines[: len(usual)] == usual
    return lines[len(usual) :]


def values(lines):
    return {name: float(value.split()[0]) for name, value in (line.split(": ") for line in lines)}


def test_describe_tone_has_its_centre_and_energy_at_its_pitch(tmp_path, capsys):
    path = write_wav(tmp_path / "a.wav", sine(0.5, 1, freq=440))

    report = values(describe(capsys, path))

    assert list(report) == [
        "attack",
        "ring",
        "centre",
        "low band (under 250 Hz)",
        "middle band (250 to 4000 Hz)",
        "high band (from 4000 Hz)",
    ]
    assert report["centre"] == pytest.approx(440, abs=5)
    assert report["middle band (250 to 4000 Hz)"] == pytest.approx(100, abs=1)


def test_describe_click_has_a_short_attack_and_its_ring_time(tmp_path, capsys):
    decay = 0.2  # seconds for the amplitude to fall by e: 40 dB down after decay * ln(100)
    click = [s * math.exp(-i / RATE / decay) for i, s in enumerate(sine(0.8, 2))]
    path = write_wav(tmp_path / "a.wav", [0.0] * (RATE // 5) + click)

    lines = describe(capsys, path)

    report = values(lines)
    assert report["attack"] <= 0.02
    assert report["ring"] == pytest.approx(decay * math.log(100), abs=0.02)
    assert describe(capsys, path) == lines


@pytest.mark.parametrize(
    "samples, line",
    [
        pytest.param(
            sine(0.5, 10.1), "describe: refused, longer than 10 s (it is for sound effects)", id="long"
        ),
        pytest.param([0.0] * RATE, "describe: n/a (no sound above -60 dBFS)", id="silent"),
    ],
)
def test_describe_says_in_one_line_why_it_gives_no_values(tmp_path, capsys, samples, line):
    path = write_wav(tmp_path / "a.wav", samples)

    assert describe(capsys, path) == [line]


@pytest.mark.parametrize(
    "category, loop, metric, failures",
    [
        ("impact", False, "max momentary loudness", []),
        ("impact", True, "integrated loudness", ["loudness"]),
        ("music", False, "integrated loudness", []),
    ],
)
def test_short_burst_is_levelled_on_its_loudest_moment(tmp_path, capsys, category, loop, metric, failures):
    # A blow and its decay: the loudest 400 ms are at -16 LUFS, the whole sound is near -19.5 LUFS.
    path = write_wav(tmp_path / "a.wav", sine(0.385, 0.1) + sine(0.135, 1.0))

    measure.main([path, "--category", category] + (["--loop"] if loop else []))

    lines = capsys.readouterr().out.splitlines()
    report = dict(line.split(": ", 1) for line in lines if not line.startswith("FAIL "))
    assert [name for name in report if "loudness" in name] == [metric]
    if not loop and category == "impact":
        assert float(report[metric].split()[0]) == pytest.approx(-16, abs=0.5)
    assert [line.split(":")[0] for line in lines if "FAIL loudness" in line] == ["FAIL " + f for f in failures]


def loudness_line(capsys, path, category, *options):
    code = measure.main([path, "--category", category, *options])
    lines = capsys.readouterr().out.splitlines()
    return code, next(line for line in lines if "loudness:" in line)


def test_short_sound_has_a_loudness_only_in_a_category_that_pads_it(tmp_path, capsys):
    # 0.2 s at -21 LUFS fills half of the 400 ms window: 3 LU less, -24 LUFS, the repeated target.
    short = write_wav(tmp_path / "short.wav", sine(0.126, 0.2))
    long = write_wav(tmp_path / "long.wav", sine(0.126, 0.6))

    assert loudness_line(capsys, short, "impact") == (0, "max momentary loudness: n/a (shorter than 0.4 s)")
    code, line = loudness_line(capsys, short, "repeated")
    assert code == 0
    assert float(line.split()[-2]) == pytest.approx(-24, abs=0.5)
    # The silence is added for the measurement only, and never to a sound long enough or to a loop.
    assert measure.measure(short, False, measure.load_targets(), category="repeated")[0]["duration"] == 0.2
    assert float(loudness_line(capsys, long, "repeated")[1].split()[-2]) == pytest.approx(-21, abs=0.5)
    assert loudness_line(capsys, short, "repeated", "--loop")[1] == "integrated loudness: n/a (shorter than 0.4 s)"


def test_all_names_outliers_and_what_is_not_measured(tmp_path, capsys, monkeypatch):
    # Each level passes the impact target of -16, but c is 3.8 LU from the median of the three.
    levels = {"a.wav": -17.9, "b.wav": -17.9, "c.wav": -14.1}
    looped = []

    def fake_measure(path, loop, targets, category):
        looped.append(loop)
        loudness = levels[path.name]
        result = {"duration": 1.0, "true peak": -6.0, "leading silence": 0.0, "trailing silence": 0.0}
        result |= {"clipped runs": 0, "dc offset": 0.0, "longest inner silence": 0.0}
        return result | {"integrated loudness": loudness, "max momentary loudness": loudness}, False

    monkeypatch.setattr(measure, "measure", fake_measure)
    for name in levels:
        (tmp_path / name).touch()
        audio_files.add(tmp_path, name, "sfx", "test", category="impact", loop=name == "b.wav")
    audio_files.add(tmp_path, "gm.sf2", "soundfont", "test")

    assert measure.main(["--all", str(tmp_path)]) == 1
    lines = capsys.readouterr().out.splitlines()
    assert lines[2].split() == ["b.wav", "impact", "1.000", "s", "-17.9", "LUFS", "-6.0", "dBTP", "none"]
    assert lines[-1] == "impact: 3 files, loudness -17.9 to -14.1 LUFS, outlier: c.wav"
    assert looped == [False, True, False]

    levels["c.wav"] = -17.9
    audio_files.add(tmp_path, "old.wav", "sfx", "test")
    assert measure.main(["--all", str(tmp_path)]) == 0
    assert "old.wav: not measured: no category" in capsys.readouterr().out.splitlines()

    audio_files.add(tmp_path, "gone.wav", "sfx", "test", category="impact")
    assert measure.main(["--all", str(tmp_path)]) == 1
    lines = capsys.readouterr().out.splitlines()
    assert "gone.wav: not measured: file missing" in lines
    assert lines[-1] == "impact: 3 files, loudness -17.9 to -17.9 LUFS"


def test_a_layer_may_rest_but_not_clip_or_be_offset(tmp_path):
    # Clipped, then 2 s of rest, then a shifted part.
    path = write_wav(tmp_path / "a.wav", sine(2.0, 1) + [0.0] * (RATE * 2) + [0.1] * RATE)

    found = measure.defects(*measure.measure(path, False, measure.load_targets()))

    assert [line.split(":")[0] for line in found] == ["true peak", "clipped runs", "dc offset"]
    silent = {"true peak": -90, "clipped runs": 0, "dc offset": 0, "duration": 1, "leading silence": 1}
    assert list(measure.defects(silent, False)) == ["silence: the whole file is silent"]


def test_each_channel_is_checked_on_its_own():
    stereo = array.array("h", [1000, -1000, 32767, 0, 32767, 0, 32767, 0])
    text = measure.as_text(stereo)
    assert measure.clipped_runs(stereo, 2, text) == 1
    assert abs(measure.dc_offset(stereo, 2)) == pytest.approx((1000 + 3 * 32767) / 4 / 32768)
    opposite = array.array("h", [1000, -1000] * 1000)  # the two offsets do not cancel out
    assert abs(measure.dc_offset(opposite, 2)) == pytest.approx(1000 / 32768)


@pytest.mark.parametrize(
    "samples, failures",
    [
        pytest.param(sine(ON_TARGET, 2), [], id="clean loop"),
        # Under the 400 ms block of ebur128: far louder than the target, but not checked.
        pytest.param(sine(MINUS_3_DB, 0.1), [], id="short sound"),
        pytest.param(
            sine(ON_TARGET, 1) + [0.0] * (RATE * 3 // 2) + sine(ON_TARGET, 1),
            ["longest inner silence"],
            id="hole",
        ),
        # A bright loop has large steps between neighbours: not a click.
        pytest.param(sine(ON_TARGET * 0.7, 2, freq=8000), [], id="bright loop"),
        pytest.param(sine(2.0, 2), ["true peak", "clipped runs", "loudness"], id="clipped sine"),
        pytest.param(sine(ON_TARGET / 2, 2), ["loudness"], id="too quiet"),
        pytest.param([0.0] * RATE + sine(ON_TARGET, 2), ["leading silence"], id="late start"),
        pytest.param(sine(ON_TARGET, 2) + [0.0] * RATE, ["trailing silence"], id="long tail"),
        # Cut a quarter period early: the last sample sits at the crest, the first at zero.
        pytest.param(sine(ON_TARGET, 2)[:-35], ["loop seam"], id="seam jump"),
    ],
)
@pytest.mark.parametrize("flags", [["--loop"], []], ids=["loop", "piece"])
def test_exit_code_and_failures(tmp_path, capsys, samples, failures, flags):
    path = write_wav(tmp_path / "a.wav", samples)
    if not flags:  # a piece has no seam; all the other checks are the same
        failures = [name for name in failures if name != "loop seam"]

    code = measure.main([path, "--category", "music", *flags])

    lines = capsys.readouterr().out.splitlines()
    failed = [line.removeprefix("FAIL ").split(":")[0] for line in lines if line.startswith("FAIL ")]
    assert failed == failures
    not_measured = "integrated loudness: n/a (shorter than 0.4 s)" in lines
    assert not_measured == (len(samples) < 0.4 * RATE)
    assert code == (1 if failures else 0)
