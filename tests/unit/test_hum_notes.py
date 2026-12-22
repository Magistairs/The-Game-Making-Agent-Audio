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
    assert hum_notes.melody([60] * 4 + [None] + [60] * 4, 120) == [("C4", 1)]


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
