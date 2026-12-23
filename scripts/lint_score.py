"""Warn about faults of writing that can be seen in the notes of a song, before rendering.

Exit code: 0 no finding, 1 findings (0 with --report), 2 the song cannot be loaded.
"""

import argparse
import itertools
import sys

import score
import tools

# Share of the note time of an instrument that may lie outside the scale of the key.
MAX_OUT_OF_KEY_SHARE = 0.10
# Melodic instruments above this number of notes are reported when none of them changes velocity.
MAX_FLAT_VELOCITY_NOTES = 32
# Notes sounding together under this pitch are a low chord, unless they are a root and fifth.
LOW_CHORD_PITCH = "C3"
# Times in a row a melodic instrument may play the same bar.
MAX_REPEATED_BARS = 4
# The same for the drum kit, which may hold one pattern for 16 bars.
MAX_REPEATED_DRUM_BARS = 16
# Share of the note time of an instrument at or above this pitch from which it is reported, a
# starting point: some instruments sound shrill up there, and the user decides.
HIGH_PITCH = "G5"
MAX_HIGH_SHARE = 0.25
# Bars in a row a drum kit may rest (a break) before the rest is reported, a starting point: it
# can be a hole or a wanted silence, and the user decides.
MAX_SILENT_DRUM_BARS = 2

# Semitones above the tonic of the major and of the natural minor scale.
MAJOR = (0, 2, 4, 5, 7, 9, 11)
MINOR = (0, 2, 3, 5, 7, 8, 10)
# Semitones between the two notes of a power chord (root and fifth).
PERFECT_FIFTH = 7


def notes_of(track):
    """(start, end, pitch, velocity) of every note of a MIDI track, in ticks, sorted."""
    tick, sounding, notes = 0, {}, []
    for message in track:
        tick += message.time
        if message.type == "note_on":
            sounding.setdefault(message.note, []).append((tick, message.velocity))
        elif message.type == "note_off":
            start, velocity = sounding[message.note].pop()
            notes.append((start, tick, message.note, velocity))
    return sorted(notes)


def section_spans(song):
    """(start, end, name) in ticks of every section of the form, in playing order."""
    lengths = score.section_lengths(song)
    spans, start = [], 0
    for name in song["form"]:
        end = start + lengths[name]
        spans.append(
            (round(start * score.TICKS_PER_BEAT), round(end * score.TICKS_PER_BEAT), name)
        )
        start = end
    return spans


def where(spans, times):
    """The sections that overlap any of the (start, end) times, as "(section a)"."""
    names = dict.fromkeys(
        name
        for start, end, name in spans
        if any(first < end and last > start for first, last in times)
    )
    return f"({'section' if len(names) == 1 else 'sections'} {', '.join(names)})"


def out_of_key(instrument, notes, spans, key):
    tonic = key.removesuffix("m")
    minor = tonic != key
    root = score.SEMITONES[tonic[0]] + score.ACCIDENTALS[tonic[1:]]
    scale = {(root + step) % 12 for step in (MINOR if minor else MAJOR)}
    outside = [(start, end) for start, end, pitch, _ in notes if pitch % 12 not in scale]
    total = sum(end - start for start, end, *_ in notes)
    share = sum(end - start for start, end in outside) / total
    if share > MAX_OUT_OF_KEY_SHARE:
        yield (
            f"out of key: {share * 100:.0f} % of the note time of `{instrument}` is outside "
            f"{tonic} {'minor' if minor else 'major'} {where(spans, outside)}"
        )


def high_register(instrument, notes, spans):
    limit = score.note_number(HIGH_PITCH)
    high = [(start, end) for start, end, pitch, _ in notes if pitch >= limit]
    share = sum(end - start for start, end in high) / sum(end - start for start, end, *_ in notes)
    if share > MAX_HIGH_SHARE:
        yield (
            f"high register: {share * 100:.0f} % of the note time of `{instrument}` is at or "
            f"above {HIGH_PITCH} {where(spans, high)}"
        )


def silent_drums(instrument, notes, spans, length):
    """length is that of a bar, in ticks; the song ends with its last section, then loops."""
    played = {bar for start, end, *_ in notes for bar in range(start // length, (end - 1) // length + 1)}
    bars = -(-spans[-1][1] // length)
    rests, first = [], 0
    for silent, group in itertools.groupby(bar not in played for bar in range(bars)):
        count = len(list(group))
        if silent:
            rests.append((first, count))
        first += count
    # The song loops: a rest at its end goes on into the rest at its start.
    across = None
    if len(rests) > 1 and rests[0][0] == 0 and sum(rests[-1]) == bars:
        across = (rests.pop(), rests.pop(0))
    for first, count in rests:
        if count > MAX_SILENT_DRUM_BARS:
            time = (first * length, (first + count) * length)
            yield (
                f"silent drums: `{instrument}` plays nothing for {count} bars in a row, "
                f"bars {first + 1} to {first + count} {where(spans, [time])}"
            )
    if across and across[0][1] + across[1][1] > MAX_SILENT_DRUM_BARS:
        (last, ending), (_, opening) = across
        times = [(last * length, bars * length), (0, opening * length)]
        yield (
            f"silent drums: `{instrument}` plays nothing for {ending + opening} bars in a row "
            f"across the loop point, bars {last + 1} to {bars} then 1 to {opening} "
            f"{where(spans, times)}"
        )


def flat_velocity(melodic, spans):
    """One finding for the song, from the notes of every instrument but the drum kit."""
    long = {name: notes for name, notes in melodic.items() if len(notes) > MAX_FLAT_VELOCITY_NOTES}
    if long and all(len({velocity for *_, velocity in notes}) == 1 for notes in long.values()):
        names = ", ".join(
            f"`{name}` ({len(notes)} notes at {notes[0][3]})" for name, notes in long.items()
        )
        times = [note[:2] for notes in long.values() for note in notes]
        yield (
            f"flat velocity: every instrument with more than {MAX_FLAT_VELOCITY_NOTES} notes "
            f"has one single velocity: {names} {where(spans, times)}"
        )


def low_chords(instrument, notes, spans):
    # The notes of an instrument only sound together in a chord: they start together.
    limit = score.note_number(LOW_CHORD_PITCH)
    low = {}
    for start, end, pitch, _ in notes:
        if pitch < limit:
            low.setdefault((start, end), set()).add(pitch)
    chords = [
        time
        for time, pitches in low.items()
        if len(pitches) > 2 or (len(pitches) == 2 and max(pitches) - min(pitches) != PERFECT_FIFTH)
    ]
    for name in dict.fromkeys(name for *_, name in spans):
        here = [
            start
            for start, _ in chords
            if any(first <= start < last for first, last, other in spans if other == name)
        ]
        if here:
            yield (
                f"low chords: `{instrument}` has notes together under {LOW_CHORD_PITCH} in "
                f"{len(here)} of its chords (section {name})"
            )


def repeats(instrument, notes, spans, limit, length):
    """length is that of a bar, in ticks."""
    bars = {}
    for start, end, pitch, velocity in notes:
        # A note held over a bar line is in both bars, with a start before the second one.
        for bar in range(start // length, (end - 1) // length + 1):
            origin = bar * length
            bars.setdefault(bar, []).append((start - origin, end - origin, pitch, velocity))
    first = 0
    for content, group in itertools.groupby(bars.get(bar) for bar in range(max(bars) + 1)):
        count = len(list(group))
        if content and count > limit:  # silent bars are no repeat
            time = (first * length, (first + count) * length)
            yield (
                f"repeat: `{instrument}` plays the same bar {count} times in a row, "
                f"bars {first + 1} to {first + count} {where(spans, [time])}"
            )
        first += count


def lint(song, midi):
    """Return the findings of a song and its MIDI file, one line each."""
    _, kits = score.instrument_specs(song["instruments"])
    spans = section_spans(song)
    metre = song.get("metre", score.DEFAULT_METRE)
    bar = int(score.bar_beats(metre, "SONG['metre']") * score.TICKS_PER_BEAT)
    findings, melodic = [], {}
    for instrument, track in zip(song["instruments"], midi.tracks):
        notes = notes_of(track)
        if not notes:
            findings.append(
                f"unused instrument: `{instrument}` plays no note in any section of the form"
            )
            continue
        drums = instrument in kits
        if not drums:  # the numbers of a drum kit are sounds, not pitches
            findings += out_of_key(instrument, notes, spans, song["key"])
            findings += low_chords(instrument, notes, spans)
            findings += high_register(instrument, notes, spans)
            melodic[instrument] = notes
        limit = MAX_REPEATED_DRUM_BARS if drums else MAX_REPEATED_BARS
        findings += repeats(instrument, notes, spans, limit, bar)
        if drums:
            findings += silent_drums(instrument, notes, spans, bar)
    findings += flat_velocity(melodic, spans)
    return findings


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("song", help="Python file that defines SONG")
    parser.add_argument("--report", action="store_true", help="exit 0 even with findings")
    args = parser.parse_args(argv)
    try:
        song, midi = score.load_song(args.song)
    except tools.MissingTool as error:
        print(error, file=sys.stderr)
        return 2
    except ValueError as error:
        print(f"{args.song}: {' '.join(str(error).splitlines())}", file=sys.stderr)
        return 2
    findings = lint(song, midi)
    for finding in findings:
        print(finding)
    return 1 if findings and not args.report else 0


if __name__ == "__main__":
    sys.exit(main())
