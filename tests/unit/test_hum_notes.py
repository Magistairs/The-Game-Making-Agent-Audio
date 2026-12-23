"""The notes hum_notes.py reads in synthetic tones, with the real ffmpeg."""

import array
import ast
import math
import random
import wave

import hum_notes
import score

RATE = 44100  # not the rate of the detector, so that ffmpeg resamples


def tone(frequency, seconds, end_frequency=None, level=0.4):
    """A plain sine; with end_frequency, a slide from one pitch to the other."""
    count = round(seconds * RATE)
    phase, samples = 0.0, []
    for i in range(count):
        step = (end_frequency - frequency) * i / count if end_frequency else 0
        phase += 2 * math.pi * (frequency + step) / RATE
        samples.append(level * math.sin(phase))
    return samples


def vibrato(frequency, seconds, semitones=0.8, rate_hz=5.5):
    """A sine whose pitch swings around the note, as a held hum does."""
    phase, samples = 0.0, []
    for i in range(round(seconds * RATE)):
        swing = semitones * math.sin(2 * math.pi * rate_hz * i / RATE)
        phase += 2 * math.pi * frequency * 2 ** (swing / 12) / RATE
        samples.append(0.4 * math.sin(phase))
    return samples


def voice(numbers, seconds, levels):
    """A sine through evenly spaced MIDI numbers and levels, straight lines between them."""
    count = round(seconds * RATE)

    def at(values, i):
        place = i * (len(values) - 1) / count
        before = int(place)
        return values[before] + (values[before + 1] - values[before]) * (place - before)

    phase, samples = 0.0, []
    for i in range(count):
        phase += 2 * math.pi * 440 * 2 ** ((at(numbers, i) - 69) / 12) / RATE
        samples.append(at(levels, i) * math.sin(phase))
    return samples


def legato_repeat(samples):
    """The same sound with a dip of the loudness in its middle, over 120 ms, never silent."""
    middle, half = len(samples) / 2, 0.06 * RATE
    result = []
    for i, value in enumerate(samples):
        away = min(1, abs(i - middle) / half)
        result.append(value * (0.65 - 0.35 * math.cos(math.pi * away)))
    return result


def tremolo(samples, rate_hz=5.5):
    """The same sound, its loudness swinging by 15 % around its level."""
    return [
        value * (1 + 0.15 * math.sin(2 * math.pi * rate_hz * i / RATE))
        for i, value in enumerate(samples)
    ]


def rest(seconds):
    return [0.0] * round(seconds * RATE)


def breath(seconds):
    noise = random.Random(1)
    return [0.1 * noise.uniform(-1, 1) for _ in range(round(seconds * RATE))]


def pitch(name, cents=0):
    return 440 * 2 ** ((score.note_number(name) - 69 + cents / 100) / 12)


def recording(path, *parts):
    samples = array.array("h", (round(value * 32767) for part in parts for value in part))
    with wave.open(str(path), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(RATE)
        file.writeframes(samples.tobytes())  # little-endian on every supported machine
    return str(path)


def run(capsys, *args):
    code = hum_notes.main(list(args))
    out, err = capsys.readouterr()
    return code, out, err


def test_a_plain_tone_melody_gives_its_notes_back_no_claim_about_a_real_voice(tmp_path, capsys):
    """Synthetic sines only: this says nothing about how well a real voice is read."""
    # At 120 beats per minute a beat lasts 0.5 s. Some notes are a third of a semitone off.
    path = recording(
        tmp_path / "melody.wav",
        rest(0.7),
        tone(pitch("C4"), 0.5),
        tone(pitch("E4", 30), 0.5),
        tone(pitch("G4", -30), 0.25),
        tone(pitch("F4"), 0.25),
        rest(0.5),
        vibrato(pitch("A3"), 1.0),
        rest(0.25),
        tone(pitch("A3"), 0.5),
        rest(0.6),
    )

    code, out, err = run(capsys, path, "--tempo", "120")

    assert (code, err) == (0, "")
    notes = ast.literal_eval(out)
    assert notes == [
        ("C4", 1), ("E4", 1), ("G4", 0.5), ("F4", 0.5), (None, 1), ("A3", 2), (None, 0.5), ("A3", 1),
    ]
    score.render(
        {"tempo": 120, "key": "C", "instruments": {"lead": 73},
         "sections": {"a": {"lead": notes}}, "form": ["a"]}
    )
    assert run(capsys, path, "--tempo", "120") == (0, out, "")
    transposed = ast.literal_eval(run(capsys, path, "--tempo", "120", "--transpose", "-2")[1])
    assert [note for note, _ in transposed] == ["A#3", "D4", "F4", "D#4", None, "G3", None, "G3"]
    assert list(tmp_path.iterdir()) == [tmp_path / "melody.wav"]  # read, nothing written


def test_slides_breaths_and_short_blips_give_no_note(tmp_path, capsys):
    path = recording(
        tmp_path / "slide.wav",
        tone(pitch("C4"), 0.5),
        tone(pitch("C4"), 0.1, end_frequency=pitch("G4")),
        tone(pitch("G4"), 0.5),
        rest(0.25),
        breath(0.25),
        tone(pitch("D5"), 0.06),
        rest(0.44),
        tone(pitch("E4"), 0.5),
    )

    notes = ast.literal_eval(run(capsys, path, "--tempo", "120")[1])

    assert [note for note, _ in notes] == ["C4", "G4", None, "E4"]
    # One unclear frame does not lose a short note whose two halves are each too short.
    assert hum_notes.melody([60] * 4 + [None] + [60] * 4, [1] * 9, 120) == [(60, 1)]


def names(entries):
    return [note for note, _ in ast.literal_eval(hum_notes.pattern(entries))]


def test_correct_gets_the_intended_notes_of_a_detuned_tune_back(tmp_path, capsys):
    path = recording(
        tmp_path / "detuned.wav",
        tone(pitch("C4", 45), 0.5),
        tone(pitch("D4", -40), 0.5),
        tone(pitch("E4", 30), 0.25),
        tone(pitch("F4", 20), 0.25),
        tone(pitch("G4", 40), 0.5),
        tone(pitch("A5", -30), 0.5),  # an octave too high
        legato_repeat(tone(pitch("G4", 20), 1.0)),
        tone(pitch("F#4"), 0.125),  # a slide
        tone(pitch("E4", -25), 0.375),
        tone(pitch("D4", -45), 0.5),
        tone(pitch("C4", 35), 1.0),
    )

    raw = run(capsys, path, "--tempo", "120")[1]
    code, out, err = run(capsys, path, "--tempo", "120", "--correct")

    assert (code, err) == (0, "")
    lines = out.splitlines()
    assert lines[0] == f"raw: {raw.rstrip()}"
    assert ast.literal_eval(lines[1].removeprefix("corrected: ")) == [
        ("C4", 1), ("D4", 1), ("E4", 0.5), ("F4", 0.5), ("G4", 1), ("A4", 1),
        ("G4", 1), ("G4", 1.25), ("E4", 0.75), ("D4", 1), ("C4", 2),
    ]
    assert lines[2:] == [
        "key: C (estimated)",
        "note 6: A5 -> A4 (about an octave away from its neighbours)",
        "note 9: F#4 -> merged into note 8 (a slide outside C between two longer notes)",
    ]
    assert run(capsys, path, "--tempo", "120", "--correct") == (0, out, "")
    assert "key: Em (given)" in run(capsys, path, "--tempo", "120", "--correct", "--key", "Em")[1]


def test_a_loudness_dip_splits_a_legato_repeat_but_a_held_note_stays_one(tmp_path, capsys):
    for name, part, expected in (
        ("repeat", legato_repeat(tone(pitch("A3"), 1.0)), [("A3", 1), ("A3", 1)]),
        ("steady", tone(pitch("A3"), 1.0), [("A3", 2)]),
        ("vibrato", tremolo(vibrato(pitch("A3"), 1.0)), [("A3", 2)]),
    ):
        path = recording(tmp_path / f"{name}.wav", part)
        assert ast.literal_eval(run(capsys, path, "--tempo", "120")[1]) == expected, name
        corrected = run(capsys, path, "--tempo", "120", "--correct")[1].splitlines()[1]
        assert ast.literal_eval(corrected.removeprefix("corrected: ")) == expected, name


def test_a_short_note_that_glides_away_is_one_note_on_its_attack(tmp_path, capsys):
    fade = (0.4, 0.4, 0.4, 0.3, 0.2, 0.1)
    for name, parts, expected in (
        ("up", [voice((58, 58, 58, 58.5, 59, 59.5), 0.3, fade)], [("A#3", 0.75)]),
        ("down", [voice((58, 58, 58, 57.5, 57, 56.5), 0.3, fade)], [("A#3", 0.75)]),
        # A short quiet scoop, then the held pitch, which fades.
        ("scoop", [voice((56.5, 58, 58, 58, 58), 0.4, (0.1, 0.4, 0.4, 0.3, 0.2))], [("A#3", 1)]),
        # Two held sixteenths, a semitone apart, the second as loud or much quieter.
        ("legato", [tone(pitch("A#3"), 0.1), tone(pitch("B3"), 0.1)], [("A#3", 0.25), ("B3", 0.25)]),
        (
            "legato fading",
            [tone(pitch("A#3"), 0.1), tone(pitch("B3"), 0.1, level=0.2)],
            [("A#3", 0.25), ("B3", 0.25)],
        ),
    ):
        path = recording(tmp_path / f"{name}.wav", *parts)
        assert ast.literal_eval(run(capsys, path, "--tempo", "150")[1]) == expected, name


def test_the_gliding_top_notes_of_a_tune_give_its_key_and_keep_its_duration(tmp_path, capsys):
    # The top notes of a real recording, one pitch every 40 ms, the loudest near the attack.
    tops = (
        (46.4, 46.2, 46.9, 47.2, 47.7, 47.9, 47.5, 47.2),
        (46.2, 45.8, 45.9, 46.3, 46.9, 47.5, 47.3, 46.7),
        (47.2, 46.7, 46.3, 46.7, 47.2, 48.2, 48.3, 46.8),
        (46.3, 45.9, 46.3, 46.7, 47.4, 47.4, 46.8, 45.5),
    )
    phrases = (("D2", "F2", "A2"), ("F2", "G2", "A2"), ("D2", "E2", "G2"), ("A2", "F2", "D2"))
    parts, expected = [], []
    for phrase, top in zip(phrases, tops):
        for name in phrase:
            parts += [tone(pitch(name), 0.26), rest(0.04)]
            expected.append((name.replace("2", "4"), 0.75))
        parts += [voice(top, 0.3, (0.36, 0.4, 0.4, 0.34, 0.27, 0.2, 0.14, 0.08)), rest(0.3)]
        expected += [("A#4", 0.75), (None, 0.75)]
    path = recording(tmp_path / "tune.wav", *parts)

    out = run(capsys, path, "--tempo", "150", "--transpose", "24", "--correct")[1]

    raw, corrected, key = out.splitlines()[:3]
    assert ast.literal_eval(raw.removeprefix("raw: ")) == expected[:-1]
    assert ast.literal_eval(corrected.removeprefix("corrected: ")) == expected[:-1]
    assert key in ("key: Dm (estimated)", "key: F (estimated)")


def test_the_key_comes_from_the_longest_notes_or_is_imposed():
    # The same pitches, held or not: C major, then its relative A minor, then G major.
    for steps, expected in (((8, 1, 4, 1, 4, 1), "C"), ((4, 1, 4, 1, 1, 8), "Am")):
        assert hum_notes.estimate_key(list(zip((60, 62, 64, 65, 67, 69), steps))) == expected
    assert hum_notes.estimate_key([(67, 8), (66, 2), (69, 2), (71, 4), (62, 4), (60, 1)]) == "G"
    entries = [(60, 4), (61.55, 2), (63.55, 4)]
    assert names(hum_notes.correct(entries, "C")[0]) == ["C4", "D4", "E4"]
    corrected, key, _ = hum_notes.correct(entries, "Ab")
    assert (names(corrected), key) == (["C4", "C#4", "D#4"], "Ab")


def test_a_note_between_two_semitones_goes_to_the_key_and_a_clear_held_one_is_kept():
    tune = [(60, 4), (62.55, 2), (64.3, 4), (61.1, 4), (62.2, 2), (67, 4), (60, 8)]

    corrected, key, changes = hum_notes.correct(tune)

    assert key == "C"
    # The C# is meant: near its semitone and a beat long.
    assert names(corrected) == ["C4", "D4", "E4", "C#4", "D4", "G4", "C4"]
    assert changes == ["note 2: D#4 -> D4 (outside C, and not both clear and held)"]


def test_a_short_slide_is_merged_and_the_duration_kept():
    tune = [(60, 4), (61.3, 1), (62.1, 3), (None, 2), (66, 1), (67, 4)]

    corrected, _, changes = hum_notes.correct(tune, "C")

    # The first is nearer to the D after it; the F# after a rest is no slide between two notes.
    assert [(round(p) if p else p, steps) for p, steps in corrected] == [
        (60, 4), (62, 4), (None, 2), (65, 1), (67, 4),
    ]
    assert changes[0].startswith("note 2: C#4 -> merged into note 3 (a slide")


def test_an_octave_error_is_folded_but_a_sixth_and_a_lasting_octave_are_kept():
    for sung, expected in (
        ((60, 62.3, 75.8, 62, 60), (60, 62, 64, 62, 60)),  # one note
        ((67, 65, 52.2, 50, 48.1, 62, 64), (67, 65, 64, 62, 60, 62, 64)),  # a run
        ((60, 69.4, 60, 59.6, 69), (60, 69, 60, 60, 69)),  # sixths
        ((60, 62, 60, 72, 74, 76, 72), (60, 62, 60, 72, 74, 76, 72)),  # stays up
        ((60, 72, 74, 76, 77, 76, 64), (60, 72, 74, 76, 77, 76, 64)),  # mostly up, comes back
    ):
        corrected = hum_notes.correct([(pitch, 4) for pitch in sung], "C")[0]
        assert tuple(round(pitch) for pitch, _ in corrected) == expected


def test_the_correction_keeps_the_rises_and_falls():
    noise = random.Random(1)
    for key in hum_notes.KEYS:
        # Long notes, not one merged, on a range too small for an octave error.
        tune = [(noise.uniform(60, 69), noise.randint(2, 6)) for _ in range(200)]
        corrected = hum_notes.correct(tune, key)[0]
        before = [round(pitch) for pitch, _ in tune]
        after = [round(pitch) for pitch, _ in corrected]
        assert [steps for _, steps in corrected] == [steps for _, steps in tune]
        assert max(abs(a - b) for a, b in zip(after, before, strict=True)) == 1
        for i in range(1, len(tune)):
            assert (before[i] - before[i - 1]) * (after[i] - after[i - 1]) >= 0


def test_a_recording_without_a_note_is_one_error(tmp_path, capsys):
    # 1200 Hz is above the range: no note, rather than the octave below.
    for name, part in (("silent", rest(1)), ("noise", breath(1)), ("high", tone(1200, 1))):
        code, out, err = run(capsys, recording(tmp_path / f"{name}.wav", part), "--tempo", "120")
        assert (code, out) == (2, "")
        assert err.count("\n") == 1 and "no note" in err


def test_a_recording_longer_than_60_s_is_refused(tmp_path, capsys):
    path = recording(tmp_path / "long.wav", rest(60.5))

    code, out, err = run(capsys, path, "--tempo", "120")

    assert (code, out) == (2, "")
    assert err.count("\n") == 1 and "longer than 60 s" in err
