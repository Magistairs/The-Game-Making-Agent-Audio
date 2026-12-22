"""Measure an audio file, or every sound of a project, and fail on a technical defect.

Exit code: 0 the file passes, 1 it has a defect, 2 it could not be measured.
With --all: 0 every file passes, 1 a file has a defect, is an outlier of its category or cannot
be measured, 2 the project could not be measured.
"""

import argparse
import array
import cmath
import json
import math
import operator
import os
import re
import statistics
import subprocess
import sys
import tempfile
import wave
import zlib
from pathlib import Path

import audio_files
import tools

TARGETS_FILE = Path(__file__).with_name("measure_targets.json")
MAX_TRUE_PEAK_DBTP = -1.0
LOUDNESS_TOLERANCE_LU = 2.0
# ebur128 measures blocks of 400 ms: a shorter file has no loudness.
MIN_LOUDNESS_S = 0.4
# Silence added after a shorter sound of a category with "pad_short", so that it has a loudness.
PAD_S = 0.5
SHORT_TERM_S = 3.0  # the window of the short-term loudness (BS.1770)
# The steps between neighbouring samples this close to the seam say what is normal there.
SEAM_WINDOW_S = 0.01
# A track whose side is further under its mid is close to mono: those an owner refused as lacking
# stereo measured 13.1 to 18.1 dB, those they preferred 1.4 to 8.3 dB.
NEAR_MONO_DB = 12
# --describe is for sound effects (docs/describe.md).
MAX_DESCRIBE_S = 10
LEVEL_BLOCK_S = 0.01  # the level is the RMS of blocks this long
RING_DROP_DB = 40
BAND_LIMITS_HZ = (250, 4000)  # where the middle band starts and where the high band starts
# A clean peak touches full scale for one sample, two at most: three in a row is a flattened wave.
CLIP_MIN_RUN = 3
# 1 % of full scale (-40 dBFS): above it an offset eats headroom and clicks at start and stop.
MAX_DC_OFFSET = 0.01
# A shorter quiet stretch is a wave crossing zero, not silence.
MIN_SILENCE_S = 0.001
# The full-scale samples in the text of as_text(): 32767, -32768 and -32767.
FULL_SCALE = "翿耀老"
CLIPPED_RUN = re.compile(f"[{FULL_SCALE}]{{{CLIP_MIN_RUN},}}")
# Turns a signed byte into the unsigned byte 128 above it.
ABOVE_128 = bytes(byte ^ 0x80 for byte in range(256))


def load_targets():
    return json.loads(TARGETS_FILE.read_text(encoding="utf-8"))


def run_ffmpeg(path, decoded=None, pad_s=0):
    """Run ebur128 on the file, followed by pad_s of silence; return the ffmpeg log.

    With `decoded`, the file is also decoded there as 16-bit WAV, without the added silence.
    """
    source = "file:" + str(path)  # never read as an option or another protocol
    analysis = "ebur128=peak=sample+true:framelog=info"  # the momentary loudness is in the frame lines
    if pad_s:
        analysis = f"apad=pad_dur={pad_s},{analysis}"
    command = [tools.require("ffmpeg"), "-nostdin", "-hide_banner", "-nostats", "-i", source]
    command += ["-map", "0:a:0", "-af", analysis, "-f", "null", "-"]
    if decoded:
        command += ["-map", "0:a:0", "-c:a", "pcm_s16le", str(decoded)]
    result = subprocess.run(command, capture_output=True, encoding="utf-8", errors="replace")
    if result.returncode:
        raise ValueError(f"ffmpeg cannot read {path}:\n{result.stderr.strip()}")
    return result.stderr


def ebur128_value(summary, pattern):
    return float(re.search(pattern + r"\s+(\S+)", summary).group(1))


def max_momentary(log):
    """The loudest 400 ms window (BS.1770), from the frame lines ebur128 logs every 100 ms."""
    return max(float(value) for value in re.findall(r"Parsed_ebur128.*?\bM:\s*(\S+)", log))


def quietest_passage(log, integrated):
    """The quietest 3 s window: how far it is under `integrated` (LU), where it starts and ends.

    ebur128 logs the short-term loudness every 100 ms; a window is whole from 3 s on, so a
    shorter file has none. The windows do not wrap around the loop point.
    """
    frames = re.findall(r"Parsed_ebur128.*?\bt:\s*(\S+).*?\bS:\s*(\S+)", log)
    windows = [(float(level), float(end)) for end, level in frames]
    whole = [(level, end) for level, end in windows if end >= SHORT_TERM_S - 0.05 and level == level]
    if integrated is None or not whole:
        return None
    level, end = min(whole)
    return integrated - level, max(0.0, end - SHORT_TERM_S), end


def loudness_metric(category, loop):
    """One-shot sound effects are levelled on their loudest moment, the rest as a whole."""
    return "integrated loudness" if loop or category == "music" else "max momentary loudness"


def as_text(samples):
    """One character per 16-bit sample, so that the string and regex engines scan them at C speed.

    Two loud samples may merge into one character (a surrogate pair): never a full-scale or a
    silent one, so runs of those keep their length.
    """
    return samples.tobytes().decode("utf-16-le", "surrogatepass")


def clipped_runs(samples, channels, text):
    if not any(value in text for value in FULL_SCALE):  # much faster than reading each channel
        return 0
    return sum(len(CLIPPED_RUN.findall(as_text(samples[c::channels]))) for c in range(channels))


def sample_sum(samples):
    """sum(samples), many times faster: adler32 adds up to 256 bytes exactly (modulo 65521)."""
    data = samples.tobytes()
    low, high = data[0::2], data[1::2].translate(ABOVE_128)
    low_sum, high_sum = (
        sum((zlib.adler32(part[i:i + 256]) & 0xFFFF) - 1 for i in range(0, len(part), 256))
        for part in (low, high)
    )
    return low_sum + 256 * (high_sum - 128 * len(high))


def dc_offset(samples, channels):
    """The mean of the most shifted channel: opposite offsets must not cancel out."""
    means = (sample_sum(samples[c::channels]) / (len(samples) // channels) for c in range(channels))
    return max(means, key=abs) / 32768


def silences(text, channels, limit, shortest):
    """Frames of silence: before the first sound, after the last one, and the longest in between.

    A silence between them shorter than `shortest` frames counts as none.
    """
    quiet = int(limit)
    silent = "".join(chr(value & 0xFFFF) for value in range(-quiet, quiet + 1))
    leading = len(text) - len(text.lstrip(silent))
    trailing = len(text) - len(text.rstrip(silent))
    inner = text.strip(silent)
    # A run of 2 * step characters covers two neighbours of inner[::step]: look around those only.
    step = shortest * channels // 2
    one = f"[{re.escape(silent)}]"
    longest = 0
    for found in re.finditer(one + "{2,}", inner[::step]):
        around = inner[max(found.start() - 1, 0) * step:(found.end() + 1) * step]
        longest = max([longest, *map(len, re.findall(f"{one}{{{2 * step},}}", around))])
    return leading // channels, trailing // channels, longest // channels


def seam(samples, channels, window):
    """For each channel: the jump from last to first sample and the largest step around it."""
    for channel in range(channels):
        data = samples[channel::channels]
        steps = [
            abs(b - a)
            for part in (data[-window:], data[:window])
            for a, b in zip(part, part[1:])
        ]
        yield abs(data[0] - data[-1]) / 32768, max(steps, default=0) / 32768


def side_under_mid(samples, channels):
    """How far the side signal (L-R)/2 is under the mid signal (L+R)/2, in dB.

    None for a mono or a silent file, inf when both channels are identical.
    """
    if channels != 2:
        return None
    left, right = samples[0::2], samples[1::2]
    both = sum(map(operator.mul, left, right))
    # (L+R)^2 and (L-R)^2 summed, with the 1/2 of each signal left out: it cancels in the ratio.
    energy = sum(map(operator.mul, left, left)) + sum(map(operator.mul, right, right))
    mid, side = energy + 2 * both, energy - 2 * both
    if mid <= 0:
        return None
    return math.inf if side <= 0 else 10 * math.log10(mid / side)


def fft(values, turns):
    """Radix-2 FFT of a power-of-two number of values; turns holds exp(-2πik/n) for k < n/2."""
    if len(values) == 1:
        return values
    even = fft(values[::2], turns[::2])
    odd = list(map(operator.mul, fft(values[1::2], turns[::2]), turns))
    return list(map(operator.add, even, odd)) + list(map(operator.sub, even, odd))


def power_spectrum(samples, channels):
    """Energy of the whole sound in each frequency bin up to Nyquist, all channels added."""
    size = 1 << (len(samples) // channels - 1).bit_length()
    turns = [cmath.exp(-2j * math.pi * k / size) for k in range(size // 2)]
    power = [0.0] * (size // 2 + 1)
    for channel in range(channels):
        data = samples[channel::channels].tolist()
        bins = fft(data + [0] * (size - len(data)), turns)
        for k in range(len(power)):
            # Every bin but the first and the last also stands for its negative frequency.
            power[k] += abs(bins[k]) ** 2 * (1 if k in (0, size // 2) else 2)
    return power, size


def describe(samples, channels, rate, leading, threshold_dbfs):
    """The lines of --describe: the shape of a sound effect, in numbers.

    leading is the number of silent frames before the first sound.
    """
    if len(samples) / channels / rate > MAX_DESCRIBE_S:
        return [f"describe: refused, longer than {MAX_DESCRIBE_S} s (it is for sound effects)"]
    sound = samples[leading * channels :]
    if not sound:
        return [f"describe: n/a (no sound above {threshold_dbfs} dBFS)"]
    size = round(LEVEL_BLOCK_S * rate) * channels
    blocks = (sound[i : i + size] for i in range(0, len(sound), size))
    levels = [sum(s * s for s in block) / len(block) for block in blocks]  # mean square
    loudest = levels.index(max(levels))
    floor = levels[loudest] * 10 ** (-RING_DROP_DB / 10)
    last = max(i for i, level in enumerate(levels) if level > floor)
    attack = loudest * size / channels / rate
    ring = min((last + 1) * size, len(sound)) / channels / rate - attack

    power, bins = power_spectrum(samples, channels)
    total = sum(power)
    centre = sum(k * p for k, p in enumerate(power)) * rate / bins / total
    low, high = (math.ceil(limit * bins / rate) for limit in BAND_LIMITS_HZ)  # first bins
    low_hz, high_hz = BAND_LIMITS_HZ
    bands = {
        f"low band (under {low_hz} Hz)": power[:low],
        f"middle band ({low_hz} to {high_hz} Hz)": power[low:high],
        f"high band (from {high_hz} Hz)": power[high:],
    }
    lines = [f"attack: {attack:.3f} s", f"ring: {ring:.3f} s", f"centre: {centre:.0f} Hz"]
    return lines + [f"{name}: {100 * sum(band) / total:.1f} %" for name, band in bands.items()]


def measure(path, loop, targets, with_description=False, logs=None, category=None):
    """With a list as `logs`, the raw ffmpeg log of this measurement is appended to it.

    A one-shot sound shorter than the 400 ms window has no loudness, except in a `category`
    with "pad_short": there it is the loudness of the window that holds the whole sound.
    """
    with tempfile.TemporaryDirectory() as folder:
        decoded = Path(folder) / "decoded.wav"
        log = run_ffmpeg(path, decoded)
        if logs is not None:
            logs.append(log)
        with wave.open(str(decoded), "rb") as audio:
            channels, rate = audio.getnchannels(), audio.getframerate()
            samples = array.array("h", audio.readframes(audio.getnframes()))
    if not samples:
        raise ValueError(f"{path} holds no audio")

    summary = log.rsplit("Summary:", 1)[1]
    duration = len(samples) / channels / rate
    momentary = None
    if duration >= MIN_LOUDNESS_S:
        momentary = max_momentary(log)
    elif not loop and targets["categories"].get(category, {}).get("pad_short"):
        padded = run_ffmpeg(path, pad_s=PAD_S)
        if logs is not None:
            logs.append(padded)
        momentary = max_momentary(padded)
    limit = 32768 * 10 ** (targets["silence_threshold_dbfs"] / 20)
    text = as_text(samples)
    leading, trailing, inner = silences(text, channels, limit, round(MIN_SILENCE_S * rate))
    integrated = ebur128_value(summary, r"\bI:") if duration >= MIN_LOUDNESS_S else None
    result = {
        "duration": duration,
        "sample peak": ebur128_value(summary, r"Sample peak:\s+Peak:"),
        "true peak": ebur128_value(summary, r"True peak:\s+Peak:"),
        "integrated loudness": integrated,
        "max momentary loudness": momentary,
        "leading silence": leading / rate,
        "trailing silence": trailing / rate,
        "clipped runs": clipped_runs(samples, channels, text),
        "dc offset": dc_offset(samples, channels),
        "longest inner silence": inner / rate,
        "side under mid": side_under_mid(samples, channels),
        "quietest passage": quietest_passage(log, integrated),
    }
    clicks = False
    if loop:
        seams = list(seam(samples, channels, round(SEAM_WINDOW_S * rate)))
        result["loop seam jump"] = max(jump for jump, _ in seams)
        clicks = any(
            jump > max(targets["loop_click_floor"], targets["loop_click_ratio"] * step)
            for jump, step in seams
        )
    if with_description:
        threshold = targets["silence_threshold_dbfs"]
        result["description"] = describe(samples, channels, rate, leading, threshold)
    return result, clicks


def defects(result, clicks, target=None, metric=None):
    """Without a target the file is a layer: quieter than the mix by design, and free to rest."""
    if result["true peak"] > MAX_TRUE_PEAK_DBTP:
        yield f"true peak: above {MAX_TRUE_PEAK_DBTP} dBTP"
    if result["clipped runs"]:
        yield f"clipped runs: {CLIP_MIN_RUN} or more samples in a row at full scale"
    if abs(result["dc offset"]) > MAX_DC_OFFSET:
        yield f"dc offset: more than {MAX_DC_OFFSET} of full scale"
    if target is None:
        if result["leading silence"] >= result["duration"]:
            yield "silence: the whole file is silent"
    else:
        loudness = result[metric]
        if loudness is not None and abs(loudness - target["loudness_lufs"]) > LOUDNESS_TOLERANCE_LU:
            yield (
                f"loudness: more than {LOUDNESS_TOLERANCE_LU} LU "
                f"from the target of {target['loudness_lufs']} LUFS"
            )
        for name in ("leading silence", "trailing silence"):
            if result[name] > target["max_silence_s"]:
                yield f"{name}: longer than {target['max_silence_s']} s"
        if result["longest inner silence"] > target["max_inner_silence_s"]:
            yield f"longest inner silence: longer than {target['max_inner_silence_s']} s"
    if clicks:
        yield "loop seam: the jump from the last sample to the first clicks"


UNITS = {
    "duration": "s",
    "sample peak": "dBFS",
    "true peak": "dBTP",
    "integrated loudness": "LUFS",
    "max momentary loudness": "LUFS",
    "leading silence": "s",
    "trailing silence": "s",
    "dc offset": "of full scale",
    "longest inner silence": "s",
    "loop seam jump": "of full scale",
    "side under mid": "dB",
}


def print_table(rows):
    widths = [max(map(len, column)) for column in zip(*rows)]
    for row in rows:
        print("  ".join(cell.ljust(width) for cell, width in zip(row, widths)).rstrip())


def category_line(category, files):
    """Sum up the (path, loudness) of a category; return the line and whether a file stands out."""
    line = f"{category}: {len(files)} file{'s' if len(files) > 1 else ''}"
    levels = [loudness for _, loudness in files if loudness is not None]
    if not levels:
        return f"{line}, loudness n/a", False
    line += f", loudness {min(levels):.1f} to {max(levels):.1f} LUFS"
    median = statistics.median(levels)
    outliers = [
        path for path, loudness in files
        if loudness is not None and abs(loudness - median) > LOUDNESS_TOLERANCE_LU
    ]
    if outliers:
        line += f", outlier: {', '.join(outliers)}"
    return line, bool(outliers)


def measure_all(project, targets):
    """Measure each sound of the manifest that has a category, and compare those of a category."""
    root = Path(project)
    if not audio_files.manifest_file(root).is_file():
        print(f"{project}: no {audio_files.MANIFEST}", file=sys.stderr)
        return 2
    entries, broken = audio_files.readable_entries(root)
    for line in broken:
        print(line, file=sys.stderr)
    rows = [("path", "category", "duration", "loudness", "true peak", "defects")]
    skipped, categories, failed = [], {}, False
    for entry in entries:
        if entry.get("kind") not in ("sfx", "music"):
            continue
        path, category = entry["path"], str(entry.get("category") or "")
        if not category:
            skipped.append(f"{path}: not measured: no category")
            continue
        loop = bool(entry.get("loop"))
        try:
            if category not in targets["categories"]:
                raise ValueError(f"unknown category {category}")
            # os.path.isfile: False, never an error, on a name the system refuses.
            if not os.path.isfile(root / path):
                raise ValueError("file missing")
            result, clicks = measure(root / path, loop, targets, category=category)
        except ValueError as error:
            skipped.append(f"{path}: not measured: {' '.join(str(error).split())}")
            failed = True
            continue
        metric = loudness_metric(category, loop)
        loudness = result[metric]
        found = list(defects(result, clicks, targets["categories"][category], metric))
        failed = failed or bool(found)
        categories.setdefault(category, []).append((path, loudness))
        rows.append((
            path,
            category,
            f"{result['duration']:.3f} s",
            "n/a" if loudness is None else f"{loudness:.1f} LUFS",
            f"{result['true peak']:.1f} dBTP",
            "; ".join(found) or "none",
        ))
    print_table(rows)
    for line in skipped:
        print(line)
    for category, files in sorted(categories.items()):
        line, outlier = category_line(category, files)
        print(line)
        failed = failed or outlier
    if broken:
        return 2
    return 1 if failed else 0


def main(argv=None):
    targets = load_targets()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("file", nargs="?")
    parser.add_argument("--category", choices=targets["categories"])
    parser.add_argument("--loop", action="store_true", help="also check the loop seam")
    parser.add_argument(
        "--describe",
        action="store_true",
        help="also print the attack, ring, centre and bands of a sound effect",
    )
    parser.add_argument(
        "--all", metavar="PROJECT",
        help="measure every sound of the project's audio manifest, instead of one file",
    )
    args = parser.parse_args(argv)
    if args.all is not None:
        if args.file or args.category or args.loop or args.describe:
            parser.error("--all takes no file, --category, --loop or --describe")
        try:
            return measure_all(args.all, targets)
        except tools.MissingTool as error:
            print(error, file=sys.stderr)
            return 2
    if not (args.file and args.category):
        parser.error("the file and --category are required")

    try:
        result, clicks = measure(args.file, args.loop, targets, args.describe, category=args.category)
    except (tools.MissingTool, ValueError) as error:
        print(error, file=sys.stderr)
        return 2
    description = result.pop("description", [])
    metric = loudness_metric(args.category, args.loop)
    for name in ("integrated loudness", "max momentary loudness"):
        if name != metric:
            del result[name]
    width = result.pop("side under mid", None)
    quietest = result.pop("quietest passage", None)
    for name, value in result.items():
        if value is None:  # only the loudness can be missing
            print(f"{name}: n/a (shorter than {MIN_LOUDNESS_S} s)")
        elif name == "clipped runs":
            print(f"{name}: {value}")
        else:
            print(f"{name}: {value:.3f} {UNITS[name]}")
    if args.category == "music":  # information only: the width is never a defect
        text = "n/a (mono or silent)" if width is None else f"{width:.1f} dB"
        if width is not None and width > NEAR_MONO_DB:
            text += f" (warning: close to mono, more than {NEAR_MONO_DB} dB under)"
        print(f"side under mid: {text}")
        if quietest:  # information only: a quiet passage may be a choice
            depth, start, end = quietest
            print(
                f"quietest passage: {depth:.1f} LU under the whole, "
                f"from {start:.1f} s to {end:.1f} s"
            )
    failures = list(defects(result, clicks, targets["categories"][args.category], metric))
    for failure in failures:
        print(f"FAIL {failure}")
    for line in description:
        print(line)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
