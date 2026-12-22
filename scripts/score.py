"""Render a song module to MIDI, one track per instrument. Format: docs/score-format.md."""

import argparse
import math
import numbers
import re
import runpy
import sys
from fractions import Fraction

import tools

mido = tools.module("mido")

REQUIRED_KEYS = ("tempo", "key", "instruments", "sections", "form")
TICKS_PER_BEAT = 480
DEFAULT_VELOCITY = 80
# Beats per bar and the note that counts as one, for a song without a "metre".
DEFAULT_METRE = (4, 4)
# Channel 10 (index 9) is percussion in General MIDI: only the drum kit uses it.
DRUM_CHANNEL = 9
CHANNELS = [channel for channel in range(16) if channel != DRUM_CHANNEL]
# General MIDI percussion numbers. Keep docs/score-format.md in step.
DRUMS = {
    "kick": 36,
    "rimshot": 37,
    "snare": 38,
    "clap": 39,
    "hihat": 42,
    "pedal_hihat": 44,
    "open_hihat": 46,
    "low_tom": 45,
    "mid_tom": 47,
    "high_tom": 50,
    "crash": 49,
    "ride": 51,
    "tambourine": 54,
    "cowbell": 56,
}
SEMITONES = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
ACCIDENTALS = {"": 0, "#": 1, "b": -1}


def note_number(name):
    """MIDI number of a note name such as "F#3"; "C4" (middle C) is 60."""
    match = re.fullmatch(r"([A-G])([#b]?)(-?\d)", name)
    if not match:
        raise ValueError(f"bad note name {name!r}")
    letter, accidental, octave = match.groups()
    return (int(octave) + 1) * 12 + SEMITONES[letter] + ACCIDENTALS[accidental]


def drum_number(name):
    """MIDI number of a percussion sound, named as in DRUMS or by its note name."""
    if name in DRUMS:
        return DRUMS[name]
    try:
        return note_number(name)
    except ValueError:
        known = ", ".join(DRUMS)
        raise ValueError(f"unknown drum sound {name!r}: use a note name or {known}") from None


def exact(beats):
    """Beats as a fraction, so that three triplets of 1/3 make exactly one beat."""
    value = Fraction(beats).limit_denominator(TICKS_PER_BEAT)
    if value <= 0:
        raise ValueError(f"a duration must be a positive number of beats, not {beats!r}")
    return value


def check_velocity(velocity, where):
    if not (isinstance(velocity, int) and 1 <= velocity <= 127):
        raise ValueError(f"{where}: velocity must be a whole number from 1 to 127, not {velocity!r}")


def check_program(program, where):
    whole = isinstance(program, numbers.Integral) and not isinstance(program, bool)
    if not (whole and 0 <= program <= 127):
        raise ValueError(f"{where}: program must be a whole number from 0 to 127, not {program!r}")


def check_key(key, where):
    """Return the MIDI key signature of a key such as "Am"."""
    try:
        message = mido.MetaMessage("key_signature", key=key)
        message.bytes()  # mido rejects an unknown key only here.
    except (KeyError, TypeError, ValueError):
        raise ValueError(
            f'{where}: unknown key {key!r}, use "C", "F#", "Bb", with "m" for minor'
        ) from None
    return message


def bar_beats(metre, where):
    """Length of a bar of a metre such as (3, 4), in beats of the tempo (quarter notes)."""
    if not (
        isinstance(metre, (list, tuple))
        and len(metre) == 2
        and all(isinstance(number, int) for number in metre)
        and metre[0] > 0
        and metre[1] in (1, 2, 4, 8, 16)
    ):
        raise ValueError(f"{where}: metre must be a time signature such as (3, 4), not {metre!r}")
    return Fraction(metre[0] * 4, metre[1])


def instrument_specs(instruments):
    """Return every instrument as a dictionary and the names of the drum kits.

    A melodic instrument is declared as its program or {"program": program}, a drum kit as
    {"kit": program}; both dictionaries may also set a "velocity". Refuses more instruments than
    the format holds.
    """
    specs = {
        name: spec if isinstance(spec, dict) else {"program": spec}
        for name, spec in instruments.items()
    }
    kits = [name for name, spec in specs.items() if "kit" in spec]
    if len(kits) > 1:
        raise ValueError(f"at most one drum kit, got {kits}")
    if len(specs) - len(kits) > len(CHANNELS):
        raise ValueError(f"at most {len(CHANNELS)} instruments besides the drum kit")
    return specs, kits


def check_structure(song):
    """Refuse a SONG whose keys cannot be read, naming the key or the value to fix."""
    if not isinstance(song, dict):
        raise ValueError(f"SONG must be a dictionary, not {type(song).__name__}")
    missing = [repr(key) for key in REQUIRED_KEYS if key not in song]
    if missing:
        raise ValueError(f"SONG is missing: {', '.join(missing)}")
    tempo = song["tempo"]
    if not (isinstance(tempo, numbers.Real) and 0 < tempo < math.inf):
        raise ValueError(
            f"SONG['tempo'] must be a positive number of beats per minute, not {tempo!r}"
        )
    bar_beats(song.get("metre", DEFAULT_METRE), "SONG['metre']")
    for key in ("instruments", "sections"):
        if not (isinstance(song[key], dict) and song[key]):
            raise ValueError(f"SONG[{key!r}] must be a non-empty dictionary")
    if not (isinstance(song["form"], (list, tuple)) and song["form"]):
        raise ValueError("SONG['form'] must be a non-empty list of section names")
    names = list(song["sections"])  # a list: a nested list in the form cannot be hashed
    for name in song["form"]:
        if name not in names:
            known = ", ".join(map(repr, names))
            raise ValueError(f"SONG['form']: unknown section {name!r}, the sections are {known}")


def section_lengths(song):
    lengths = {}
    for name, patterns in song["sections"].items():
        unknown = patterns.keys() - song["instruments"].keys()
        if unknown:
            raise ValueError(f"section {name!r}: unknown instruments {sorted(unknown)}")
        found = {i: sum(exact(b) for _, b, *_ in p) for i, p in patterns.items()}
        if len(set(found.values())) != 1:
            beats = {instrument: str(total) for instrument, total in found.items()}
            raise ValueError(f"section {name!r}: patterns must have the same length, got {beats}")
        lengths[name] = next(iter(found.values()))
    return lengths


def check_layers(layers, instruments):
    """Refuse a LAYERS entry that names an unknown instrument or one already in a layer."""
    owners = {}
    for layer, names in layers.items():
        for name in names:
            if name not in instruments:
                raise ValueError(f"LAYERS: layer {layer!r} names an unknown instrument {name!r}")
            if name in owners:
                raise ValueError(
                    f"LAYERS: instrument {name!r} is listed twice, "
                    f"in layer {owners[name]!r} and in layer {layer!r}"
                )
            owners[name] = layer


def render(song, tempo_factor=1.0, transpose=0):
    """Return the mido.MidiFile of a song. The same input gives the same file.

    `transpose` shifts every note but the drum kit's by that many semitones.
    """
    if not tempo_factor > 0:
        raise ValueError("the tempo factor must be positive")
    check_structure(song)
    instruments, kits = instrument_specs(song["instruments"])
    lengths = section_lengths(song)
    tempo = mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(song["tempo"] * tempo_factor))
    key = check_key(song["key"], "SONG['key']")  # fails before a file is written

    midi = mido.MidiFile(ticks_per_beat=TICKS_PER_BEAT)
    melodic_channels = iter(CHANNELS)
    for instrument, spec in instruments.items():
        if instrument in kits:
            channel, program, number = DRUM_CHANNEL, spec["kit"], drum_number
            shift = 0
        else:
            channel, program, number = next(melodic_channels), spec["program"], note_number
            shift = transpose
        check_program(program, f"instrument {instrument!r}")
        default_velocity = spec.get("velocity", DEFAULT_VELOCITY)
        check_velocity(default_velocity, f"instrument {instrument!r}")
        track = midi.add_track(instrument)
        if len(midi.tracks) == 1:
            track.extend([tempo, key])
        track.append(mido.Message("program_change", channel=channel, program=program))
        last_tick = 0

        def add(kind, beat, note, velocity):
            nonlocal last_tick
            tick = round(beat * TICKS_PER_BEAT)
            track.append(
                mido.Message(
                    kind, channel=channel, note=note, velocity=velocity, time=tick - last_tick
                )
            )
            last_tick = tick

        section_start = Fraction(0)
        for name in song["form"]:
            start = section_start
            for pitch, beats, *override in song["sections"][name].get(instrument, []):
                [velocity] = override or [default_velocity]
                check_velocity(velocity, f"section {name!r}, instrument {instrument!r}")
                end = start + exact(beats)
                if pitch is not None:
                    names = [pitch] if isinstance(pitch, str) else pitch
                    notes = [number(n) + shift for n in names]
                    if not all(0 <= note <= 127 for note in notes):
                        raise ValueError(
                            f"section {name!r}, instrument {instrument!r}: "
                            f"a note is outside the MIDI range 0..127 (transposed by {shift})"
                        )
                    for note in notes:
                        add("note_on", start, note, velocity)
                    for note in notes:
                        add("note_off", end, note, velocity)
                start = end
            section_start += lengths[name]
        # The end of the track keeps the final rests, so that the song loops in time.
        end_tick = round(section_start * TICKS_PER_BEAT)
        track.append(mido.MetaMessage("end_of_track", time=end_tick - last_tick))
    return midi


def load_song(path, tempo_factor=1.0, transpose=0):
    """Run a song file and return its SONG and MIDI file; a mistake is a ValueError."""
    # Opened apart from the run: an OSError of the song's own code keeps its traceback.
    try:
        open(path, "rb").close()
    except OSError as error:
        raise ValueError(f"cannot read the song file ({error.strerror})") from None
    module = runpy.run_path(path)
    if "SONG" not in module:
        raise ValueError("defines no SONG")
    midi = render(module["SONG"], tempo_factor, transpose)
    check_layers(module.get("LAYERS", {}), module["SONG"]["instruments"])
    return module["SONG"], midi


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("song", help="Python file that defines SONG")
    parser.add_argument("-o", "--output", required=True, help="MIDI file to write")
    parser.add_argument("--tempo-factor", type=float, default=1.0, help="multiply the tempo")
    parser.add_argument(
        "--transpose", type=int, default=0, help="semitones to shift every note but the drums"
    )
    args = parser.parse_args(argv)
    try:
        _, midi = load_song(args.song, args.tempo_factor, args.transpose)
    except tools.MissingTool as error:
        print(error, file=sys.stderr)
        return 2
    except ValueError as error:
        print(f"{args.song}: {' '.join(str(error).splitlines())}", file=sys.stderr)
        return 2
    midi.save(args.output)


if __name__ == "__main__":
    sys.exit(main())
