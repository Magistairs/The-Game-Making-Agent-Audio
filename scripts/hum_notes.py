"""Print the notes of a recording of one voice (hummed or sung), found with YIN.

Format and limits: docs/hum-notes.md. Exit code: 0 the notes are printed, 2 there are none.
"""

import argparse
import array
import itertools
import math
import operator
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
NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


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
    """One pitch per HOP, as a fractional MIDI number, or None for a silence or no clear pitch."""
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
    return found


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


def notes(found, sixteenth):
    """The notes as [first frame, end frame, MIDI number], none shorter than a sixteenth."""
    found = smooth(found)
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
    for start, end, run in segments:
        # One frame of tolerance: the edges of a note are measured no better.
        if (end - start) * hop < sixteenth - hop:
            continue
        number = round(statistics.median(run))
        if kept and kept[-1][2] == number:
            between = found[kept[-1][1] : start]
            if len(between) <= BRIDGED_FRAMES or None not in between:
                kept[-1][1] = end
                continue
        kept.append([start, end, number])
    return kept


def melody(found, tempo, transpose=0):
    """The (name or None, sixteenths) of the melody; the first note starts on the first beat."""
    sixteenth = 60 / tempo / 4
    heard = notes(found, sixteenth)
    if not heard:
        return []
    hop = HOP / RATE
    origin = heard[0][0]

    def step(frame):
        return math.floor((frame - origin) * hop / sixteenth + 0.5)

    result, position = [], 0
    for i, (first, last, number) in enumerate(heard):
        following = heard[i + 1][0] if i + 1 < len(heard) else None
        # A gap shorter than a sixteenth (a slide, a breath) belongs to the note before it.
        if following is not None and (following - last) * hop < sixteenth:
            last = following
        start = max(step(first), position)
        end = max(step(last), start + 1)
        if start > position:
            result.append((None, start - position))
        number += transpose
        if not 0 <= number <= 127:
            raise ValueError(f"a note is outside the MIDI range 0..127 (transposed by {transpose})")
        result.append((f"{NAMES[number % 12]}{number // 12 - 1}", end - start))
        position = end
    return result


def pattern(result):
    """The melody as a pattern of docs/score-format.md, a beat being four sixteenths."""
    entries = []
    for name, steps in result:
        beats = steps // 4 if steps % 4 == 0 else steps / 4
        pitch = f'"{name}"' if name else "None"
        entries.append(f"({pitch}, {beats})")
    return f"[{', '.join(entries)}]"


def positive_tempo(text):
    tempo = float(text)
    if not 0 < tempo < math.inf:
        raise argparse.ArgumentTypeError("the tempo must be a positive number")
    return tempo


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("recording", help="audio file of one voice, 60 s at most")
    parser.add_argument("--tempo", type=positive_tempo, required=True, help="beats per minute")
    parser.add_argument("--transpose", type=int, default=0, help="semitones to shift every note")
    args = parser.parse_args(argv)
    try:
        result = melody(pitches(decode(args.recording)), args.tempo, args.transpose)
        if not result:
            raise ValueError(
                f"{args.recording}: no note found, the recording is silent or has no clear pitch"
            )
    except (tools.MissingTool, ValueError, OSError) as error:
        print(error, file=sys.stderr)
        return 2
    print(pattern(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
