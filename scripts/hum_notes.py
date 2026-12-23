"""Print the notes of a recording of one voice (hummed or sung), found with YIN.

Format and limits: docs/hum-notes.md. Exit code: 0 the notes are printed, 2 there are none.
"""

import argparse
import array
import itertools
import math
import operator
import re
import statistics
import subprocess
import sys
from pathlib import Path

import tools

RATE = 8000
MAX_SECONDS = 60
WINDOW = RATE // 20  # 50 ms
HOP = RATE // 50  # 20 ms
# The range of pitches looked for: about C2 to B5.
MIN_HZ, MAX_HZ = 65, 1000
MIN_LAG, MAX_LAG = RATE // MAX_HZ, RATE // MIN_HZ
# A frame has a clear pitch when the normalised difference of YIN goes under this.
CLEAR_PITCH = 0.15
# A frame this much quieter than the loudest one (-30 dB), or under -50 dBFS, is a silence.
QUIET_RATIO = 0.03
QUIET_RMS = 100
# Frames of the median that evens out a vibrato.
SMOOTH_FRAMES = 9
# A note goes on while the pitch stays this close to it, in semitones.
SAME_NOTE = 0.7
# A frame or two without a pitch do not cut a note in two.
BRIDGED_FRAMES = 2
# A legato repeat: the loudness falls under this share (-4.4 dB) of its level just before and
# just after, within so many frames (200 ms). The tremolo that comes with a vibrato is smaller.
DIP_RATIO = 0.6
DIP_FRAMES = 10
# A glide: a note of 400 ms at most that leaves the pitch it was attacked on while it fades, to
# less than this share of its loudest frame. Under 260 ms, a vibrato looks the same: the pitch
# of the note stays the median.
MIN_GLIDE_FRAMES, MAX_GLIDE_FRAMES = 13, 20
FADE_RATIO = 0.8
# The attack is read on its steadiest frames, so many of them (60 ms).
ATTACK_FRAMES = 3
# What follows an attack is a note, not the end of a glide, when its pitch stays within this range,
# in semitones, for a sixteenth (80 ms at least, longer than a glide stays at its top), or when most
# of the change of pitch takes 60 ms: a glide is slower.
HELD_RANGE = 0.1
MIN_HELD_FRAMES = 4
STEP_FRAMES = 3
STEP_SHARE = 0.75
NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")

# The correction (--correct).
# An octave error: a leap of about an octave, away then back, in semitones. The least is above a
# major sixth (9) whose two notes are badly sung.
MIN_OCTAVE_LEAP, MAX_OCTAVE_LEAP = 10, 15
# A note outside the key is meant when it is this close to its semitone and this long.
CLEAR_NOTE = 0.2
HELD_SIXTEENTHS = 3
# The keys tried, spelled as a song accepts them.
KEYS = ("C", "Db", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B")
KEYS += ("Cm", "C#m", "Dm", "Ebm", "Em", "Fm", "F#m", "Gm", "G#m", "Am", "Bbm", "Bm")
# The major and natural minor scales, and how much a note speaks for a key: its tonic, the rest
# of the tonic chord, the rest of the scale. A note outside the scale counts for nothing.
MAJOR, MINOR = (0, 2, 4, 5, 7, 9, 11), (0, 2, 3, 5, 7, 8, 10)
TONIC_WEIGHT, CHORD_WEIGHT, SCALE_WEIGHT = 4, 3, 2


def decode(path):
    """The recording as 16-bit mono samples at RATE, read through a pipe: no file is written."""
    if not Path(path).is_file():
        raise ValueError(f"{path}: no such file")
    command = [tools.require("ffmpeg"), "-nostdin", "-hide_banner", "-loglevel", "error"]
    command += ["-i", "file:" + str(path), "-map", "0:a:0", "-t", str(MAX_SECONDS + 1)]
    command += ["-ac", "1", "-ar", str(RATE), "-f", "s16le", "pipe:1"]
    result = subprocess.run(command, capture_output=True)
    if result.returncode:
        first = result.stderr.decode("utf-8", "replace").strip().partition("\n")[0]
        raise ValueError(f"{path}: ffmpeg finds no readable audio in it ({first})")
    samples = array.array("h", result.stdout)
    if len(samples) > MAX_SECONDS * RATE:
        raise ValueError(f"{path} is longer than {MAX_SECONDS} s: cut it to the melody")
    return samples


def frame_pitch(frame):
    """The pitch of WINDOW + MAX_LAG + 1 samples in Hz, or None (de Cheveigné and Kawahara, 2002)."""
    head = frame[:WINDOW]
    squares = [0, *itertools.accumulate(map(operator.mul, frame, frame))]
    total, normalised = 0, [1.0]
    for lag in range(1, MAX_LAG + 2):
        product = sum(map(operator.mul, head, frame[lag : lag + WINDOW]))
        difference = squares[WINDOW] + squares[lag + WINDOW] - squares[lag] - 2 * product
        total += difference
        normalised.append(difference * lag / total if total else 1.0)
        # The first dip under the threshold, followed down to its bottom.
        best = lag - 1
        if best >= 2 and normalised[best] < CLEAR_PITCH and normalised[lag] >= normalised[best]:
            if best < MIN_LAG:
                return None  # above MAX_HZ: a later dip would read it an octave or more too low
            before, at, after = normalised[best - 1 : best + 2]
            curve = before - 2 * at + after
            return RATE / (best + ((before - after) / (2 * curve) if curve else 0))
    return None


def pitches(samples):
    """The pitch and the loudness (RMS) of each HOP.

    A pitch is a fractional MIDI number, or None for a silence or no clear pitch.
    """
    # Frame i has its middle on samples[i * HOP:][:HOP].
    front = (WINDOW - HOP) // 2
    padded = array.array("h", bytes(2 * front)) + samples
    padded += array.array("h", bytes(2 * (WINDOW + MAX_LAG + 1)))
    count = math.ceil(len(samples) / HOP)
    levels = []
    for i in range(count):
        middle = samples[i * HOP : (i + 1) * HOP]
        levels.append(math.sqrt(sum(map(operator.mul, middle, middle)) / len(middle)))
    quiet = max(QUIET_RMS, QUIET_RATIO * max(levels, default=0))
    found = []
    for i, level in enumerate(levels):
        frequency = None
        if level >= quiet:
            frequency = frame_pitch(padded[i * HOP : i * HOP + WINDOW + MAX_LAG + 1])
        found.append(69 + 12 * math.log2(frequency / 440) if frequency else None)
    return found, levels


def smooth(found):
    """The median of each pitch and its neighbours, without crossing a frame that has none."""
    result = []
    for voiced, group in itertools.groupby(found, lambda pitch: pitch is not None):
        run = list(group)
        if voiced:
            half = SMOOTH_FRAMES // 2
            run = [statistics.median(run[max(0, i - half) : i + half + 1]) for i in range(len(run))]
        result += run
    return result


def dips(levels, start, end, shortest):
    """The frames where a note is sung again: the loudness dips and rises, `shortest` apart."""
    reach = min(DIP_FRAMES, shortest)
    cuts = []
    for i in range(start + shortest, end - shortest + 1):
        before, after = levels[i - reach : i], levels[i + 1 : min(end, i + reach + 1)]
        if (
            after
            and levels[i] <= min(before + after)
            and levels[i] < DIP_RATIO * min(max(before), max(after))
            and (not cuts or i - cuts[-1] >= shortest)
        ):
            cuts.append(i)
    return cuts


def spread(values):
    return max(values) - min(values)


def is_sung_note(before, after, held):
    """Whether the pitches `after` are a note of their own, not the end of a glide."""
    if len(after) < held:
        return False
    steady = max(MIN_HELD_FRAMES, held)
    if any(spread(after[i : i + steady]) <= HELD_RANGE for i in range(len(after) - steady + 1)):
        return True
    # Around the change of note only: a voice often drops at the very end of a glide.
    around = before[-STEP_FRAMES - 1 :] + after[: STEP_FRAMES + 1]
    step = max(abs(b - a) for a, b in zip(around, around[STEP_FRAMES:]))
    return step >= STEP_SHARE * spread(before + after)


def join_glides(segments, raw, levels, held):
    """The segments, the end of a glide joined to its attack; `held` frames make a note."""
    joined = []
    for start, end, run in segments:
        if joined:
            first, last, attack = joined[-1]
            before = [pitch for pitch in raw[first:last] if pitch is not None]
            after = [pitch for pitch in raw[start:end] if pitch is not None]
            if (
                start - last <= BRIDGED_FRAMES
                and end - first <= MAX_GLIDE_FRAMES
                and len(attack) >= ATTACK_FRAMES
                and statistics.median(levels[start:end]) < FADE_RATIO * max(levels[first:last])
                and not is_sung_note(before, after, held)
            ):
                joined[-1][1] = end
                continue
        joined.append([start, end, run])
    return joined


def attack_pitch(raw, levels, start, end):
    """The pitch a note was attacked on when it is a glide, None when it is not."""
    if not MIN_GLIDE_FRAMES <= end - start <= MAX_GLIDE_FRAMES:
        return None
    middle = (start + end) // 2
    early = [pitch for pitch in raw[start:middle] if pitch is not None]
    late = [pitch for pitch in raw[middle:end] if pitch is not None]
    if not early or not late:
        return None
    loudest = max(range(start, end), key=levels.__getitem__)
    loud = FADE_RATIO * levels[loudest]
    if (
        abs(statistics.median(late) - statistics.median(early)) <= SAME_NOTE
        or loudest >= middle
        or statistics.median(levels[middle:end]) >= loud
    ):
        return None
    # The loud frames only: a quiet scoop up to the note is not its attack.
    attack = [
        pitch
        for pitch, level in zip(raw[start:middle], levels[start:middle])
        if pitch is not None and level >= loud
    ]
    windows = [
        attack[i : i + ATTACK_FRAMES] for i in range(max(1, len(attack) - ATTACK_FRAMES + 1))
    ]
    steadiest = min(windows, key=spread) if attack else early
    return statistics.median(steadiest)


def notes(raw, levels, sixteenth):
    """The notes as (first frame, end frame, fractional MIDI number), none under a sixteenth."""
    found = smooth(raw)
    segments = []  # a segment is [first frame, end frame, pitches]
    for i, pitch in enumerate(found):
        if pitch is None:
            continue
        current = segments[-1] if segments else None
        if (
            current
            and i - current[1] <= BRIDGED_FRAMES
            and abs(pitch - statistics.median(current[2])) <= SAME_NOTE
        ):
            current[1] = i + 1
            current[2].append(pitch)
        else:
            segments.append([i, i + 1, [pitch]])
    hop = HOP / RATE
    kept = []
    # One frame less than a sixteenth: the first frame of a legato note still hears the one before.
    held = max(ATTACK_FRAMES, round(sixteenth / hop) - 1)
    for start, end, run in join_glides(segments, raw, levels, held):
        # One frame of tolerance: the edges of a note are measured no better.
        if (end - start) * hop < sixteenth - hop:
            continue
        pitch = attack_pitch(raw, levels, start, end) or statistics.median(run)
        if kept and round(kept[-1][2]) == round(pitch):
            between = found[kept[-1][1] : start]
            if len(between) <= BRIDGED_FRAMES or None not in between:
                kept[-1][1] = end
                continue
        kept.append([start, end, pitch])
    shortest = max(1, math.ceil(sixteenth / hop - 1))
    result = []
    for start, end, pitch in kept:
        cuts = dips(levels, start, end, shortest)
        if not cuts:
            result.append((start, end, pitch))
            continue
        for first, last in itertools.pairwise([start, *cuts, end]):
            part = [value for value in found[first:last] if value is not None]
            attack = attack_pitch(raw, levels, first, last)
            result.append((first, last, attack or statistics.median(part or [pitch])))
    return result


def melody(found, levels, tempo, transpose=0):
    """The melody as (fractional MIDI number, or None for a rest, and sixteenths) entries.

    The first note starts on the first beat.
    """
    sixteenth = 60 / tempo / 4
    heard = notes(found, levels, sixteenth)
    if not heard:
        return []
    hop = HOP / RATE
    origin = heard[0][0]

    def step(frame):
        return math.floor((frame - origin) * hop / sixteenth + 0.5)

    result, position = [], 0
    for i, (first, last, pitch) in enumerate(heard):
        following = heard[i + 1][0] if i + 1 < len(heard) else None
        # A gap shorter than a sixteenth (a slide, a breath) belongs to the note before it.
        if following is not None and (following - last) * hop < sixteenth:
            last = following
        start = max(step(first), position)
        end = max(step(last), start + 1)
        if start > position:
            result.append((None, start - position))
        result.append((pitch + transpose, end - start))
        position = end
    return result


def note_name(pitch):
    number = round(pitch)
    if not 0 <= number <= 127:
        raise ValueError("a note is outside the MIDI range 0..127: change --transpose")
    return f"{NAMES[number % 12]}{number // 12 - 1}"


def pattern(entries):
    """The melody as a pattern of docs/score-format.md, a beat being four sixteenths."""
    written = []
    for pitch, steps in entries:
        beats = steps // 4 if steps % 4 == 0 else steps / 4
        name = "None" if pitch is None else f'"{note_name(pitch)}"'
        written.append(f"({name}, {beats})")
    return f"[{', '.join(written)}]"


def scale(key):
    """The scale of a key such as "Bbm" as pitch classes, the tonic first."""
    tonic = NAMES.index(key[0]) + key.count("#") - key.count("b")
    return [(tonic + step) % 12 for step in (MINOR if key.endswith("m") else MAJOR)]


def estimate_key(entries):
    """The key that fits the notes best, each counted by its duration."""
    weights = [0.0] * 12
    for pitch, steps in entries:
        if pitch is not None:
            # A note between two semitones counts for both, more for the nearer one.
            below = math.floor(pitch)
            weights[below % 12] += steps * (below + 1 - pitch)
            weights[(below + 1) % 12] += steps * (pitch - below)

    def fit(key):
        tonic, second, third, fourth, fifth, *others = (weights[note] for note in scale(key))
        chord = CHORD_WEIGHT * (third + fifth)
        return TONIC_WEIGHT * tonic + chord + SCALE_WEIGHT * sum((second, fourth, *others))

    return max(KEYS, key=fit)


def fold_octaves(sung):
    """The pitches, with each run that leaps about an octave away and back brought back."""
    sung = list(sung)
    while True:
        leaps = [
            i
            for i in range(1, len(sung))
            if MIN_OCTAVE_LEAP <= abs(sung[i] - sung[i - 1]) <= MAX_OCTAVE_LEAP
        ]
        # A run longer than all the rest is where the melody stays: it is not an error.
        runs = [
            (end - start, start, end)
            for start, end in itertools.pairwise(leaps)
            if (sung[start] > sung[start - 1]) != (sung[end] > sung[end - 1])
            and 2 * (end - start) <= len(sung)
        ]
        if not runs:
            return sung
        _, start, end = min(runs)  # the shortest first
        shift = -12 if sung[start] > sung[start - 1] else 12
        sung[start:end] = [pitch + shift for pitch in sung[start:end]]


def correct(entries, key=None):
    """The entries corrected, the key assumed, and one line for each note changed."""
    line = [list(entry) for entry in entries]
    sung = [i for i, (pitch, _) in enumerate(line) if pitch is not None]
    position = {i: count for count, i in enumerate(sung, 1)}
    reasons = {i: [] for i in sung}
    for i, pitch in zip(sung, fold_octaves(line[i][0] for i in sung)):
        if pitch != line[i][0]:
            line[i][0] = pitch
            reasons[i].append("about an octave away from its neighbours")
    key = key or estimate_key(line)
    in_key = scale(key)

    merged = {}
    for i in sung:
        pitch, steps = line[i]
        around = [n for n in (i - 1, i + 1) if n in position and line[n][1] > 1]
        if steps == 1 and len(around) == 2 and round(pitch) % 12 not in in_key:
            into = min(around, key=lambda n: abs(line[n][0] - pitch))
            line[into][1] += 1
            merged[i] = into
            reasons[i].append(f"a slide outside {key} between two longer notes")

    # A repeated note stays repeated: its notes move together. Two semitones next to each other
    # are never both outside a scale, so no rise turns into a fall, nor a fall into a rise.
    left = [i for i in sung if i not in merged]
    for number, group in itertools.groupby(left, key=lambda i: round(line[i][0])):
        group = list(group)
        if number % 12 in in_key or any(
            line[i][1] >= HELD_SIXTEENTHS and abs(line[i][0] - number) <= CLEAR_NOTE for i in group
        ):
            continue
        offset = sum((line[i][0] - number) * line[i][1] for i in group)
        for i in group:
            line[i][0] = number + (1 if offset > 0 else -1)
            reasons[i].append(f"outside {key}, and not both clear and held")

    changes = []
    for i in sung:
        if reasons[i]:
            after = note_name(line[i][0])
            if i in merged:
                after = f"merged into note {position[merged[i]]}"
            before = note_name(entries[i][0])
            changes.append(f"note {position[i]}: {before} -> {after} ({'; '.join(reasons[i])})")
    return [tuple(entry) for i, entry in enumerate(line) if i not in merged], key, changes


def positive_tempo(text):
    tempo = float(text)
    if not 0 < tempo < math.inf:
        raise argparse.ArgumentTypeError("the tempo must be a positive number")
    return tempo


def key_name(text):
    if not re.fullmatch("[A-G][#b]?m?", text):
        raise argparse.ArgumentTypeError('write the key as "C", "F#", "Bb", with "m" for minor')
    return text


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("recording", help="audio file of one voice, 60 s at most")
    parser.add_argument("--tempo", type=positive_tempo, required=True, help="beats per minute")
    parser.add_argument("--transpose", type=int, default=0, help="semitones to shift every note")
    parser.add_argument(
        "--correct", action="store_true", help="also print the notes corrected to the key"
    )
    parser.add_argument(
        "--key", type=key_name, help="with --correct, the key of the printed notes, such as Am"
    )
    args = parser.parse_args(argv)
    if args.key and not args.correct:
        parser.error("--key needs --correct")
    try:
        found, levels = pitches(decode(args.recording))
        raw = melody(found, levels, args.tempo, args.transpose)
        if not raw:
            raise ValueError(
                f"{args.recording}: no note found, the recording is silent or has no clear pitch"
            )
        lines = [pattern(raw)]
        if args.correct:
            corrected, key, changes = correct(raw, args.key)
            lines = [f"raw: {lines[0]}", f"corrected: {pattern(corrected)}"]
            lines.append(f"key: {key} ({'given' if args.key else 'estimated'})")
            lines += changes or ["no note changed"]
    except (tools.MissingTool, ValueError, OSError) as error:
        print(error, file=sys.stderr)
        return 2
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
