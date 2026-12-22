"""Render a plinkfx sound into a project, correct its level and silence, measure it, record its CC0 licence.

Exit code: 0 the sound is in the project, 1 it has a defect, 2 it could not be made.
The shape of each sound (attack, ring, centre, bands) is printed with its measurements.
A sound that fails is not written to the project; two differing measurements keep their evidence
in <project>/.tgma/state/sfx-mismatch/.
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import licences
import measure
import tools

OUTPUT_DIR = "assets/audio"
CATALOGUE_PREFIX = "plinkfx sound "  # the source recorded for a catalogue sound
CATEGORIES = ("ui", "repeated", "impact")  # the sound effect targets of measure_targets.json
MISMATCH_DIR = ".tgma/state/sfx-mismatch"  # where the evidence of two differing measurements is kept
OGG_QUALITY = "6"
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")  # a sound or recipe name becomes an argument of ffmpeg
FORMATS = {"ogg": (".ogg",), "wav": (".wav",), "both": (".wav", ".ogg")}  # --format
# Kept under the true peak limit of measure.py: the Vorbis encoder can raise the peak a little.
PEAK_HEADROOM_DB = 0.5
# Share of the silence limit left after a trim: the OGG can measure slightly more silence.
KEPT_SILENCE = 0.5
FADE_S = 0.01
# bitexact: without it, ffmpeg writes its version and a random OGG serial number.
BITEXACT = ("-fflags", "+bitexact", "-flags:a", "+bitexact")


def run(tool, *args, folder):
    if tool == "plinkfx":
        tools.require("node")  # its launcher fails with a raw error without it
    # The temporary folder as cwd: on Windows the npm shim would run a node.exe found in the cwd.
    result = subprocess.run(
        [tools.require(tool), *args], cwd=folder, capture_output=True, encoding="utf-8", errors="replace"
    )
    if result.returncode:
        raise ValueError(f"{tool} failed: {result.stderr.strip()}")
    return result.stdout


def filter_wav(wav, filters, folder):
    output = wav.with_name(wav.stem + ".tmp.wav")  # never a sound name: those have no dot
    run("ffmpeg", "-nostdin", "-v", "error", "-i", wav.name, "-af", filters, *BITEXACT, output.name, folder=folder)
    output.replace(wav)


def measure_twice(wav, targets, evidence, category):
    """Measure a file twice: a suspected wrong measurement once gave a gain 7.7 dB off (issue 257).

    A gain or a cut is never made from a doubtful measurement. When the two differ, the raw
    file measured, both results and the ffmpeg logs are kept in a folder of `evidence`, named in the error.
    """
    logs = []
    result, _ = measure.measure(wav, False, targets, False, logs, category)
    again, _ = measure.measure(wav, False, targets, False, logs, category)
    if again != result:
        kept = Path(evidence) / wav.stem
        kept.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(wav, kept / wav.name)
        (kept / "measurements.json").write_text(json.dumps([result, again], indent=2), encoding="utf-8")
        for number, log in enumerate(logs, 1):
            (kept / f"ebur128-{number}.log").write_text(log, encoding="utf-8")
        raise ValueError(
            f"{wav.name}: two measurements of the same file differ:\n{result}\n{again}\n"
            f"evidence kept in {kept}"
        )
    return result


def set_gain(wav, category, loop, folder, evidence):
    """Bring the loudness towards the target of the category, without passing the peak limit."""
    targets = measure.load_targets()
    result = measure_twice(wav, targets, evidence, category)
    loudness = result[measure.loudness_metric(category, loop)]
    # A sound too short to have a loudness only gets turned down if its peak is too high.
    wanted = 0 if loudness is None else targets["categories"][category]["loudness_lufs"] - loudness
    room = measure.MAX_TRUE_PEAK_DBTP - PEAK_HEADROOM_DB - result["true peak"]
    gain = min(wanted, room)
    print(f"gain: {gain:+.2f} dB" + (" (held by the true peak limit)" if room < wanted else ""))
    filter_wav(wav, f"volume={gain:.2f}dB", folder)


def trim_silence(wav, category, folder, evidence):
    """Cut the leading and trailing silence that is beyond the limit, with a fade at each cut."""
    targets = measure.load_targets()
    result = measure_twice(wav, targets, evidence, category)
    limit = targets["categories"][category]["max_silence_s"]
    start, end = (
        result[name] - limit * KEPT_SILENCE if result[name] > limit else 0
        for name in ("leading silence", "trailing silence")
    )
    if not (start or end):
        return
    print(f"trimmed: {start:.3f} s at the start, {end:.3f} s at the end")
    length = result["duration"] - start - end
    filters = [f"atrim=start={start:.6f}:end={start + length:.6f}", "asetpts=PTS-STARTPTS"]
    if start:
        filters.append(f"afade=t=in:d={FADE_S}")
    if end:
        filters.append(f"afade=t=out:st={length - FADE_S:.6f}:d={FADE_S}")
    filter_wav(wav, ",".join(filters), folder)


def finish(wav, category, loop, folder, project, suffixes):
    """Correct the level and silence of a WAV, encode it and measure each file to keep.

    Return these files and the exit code of the first measurement that fails, 0 if none does.
    """
    evidence = Path(project) / MISMATCH_DIR  # the project, never a temporary destination
    set_gain(wav, category, loop, folder, evidence)
    if not loop:  # a cut would break the loop
        trim_silence(wav, category, folder, evidence)
    ogg = wav.with_suffix(".ogg")
    if ogg.suffix in suffixes:
        run(
            "ffmpeg", "-nostdin", "-v", "error", "-i", wav.name, "-c:a", "libvorbis", "-q:a", OGG_QUALITY,
            *BITEXACT, ogg.name, folder=folder,
        )
    files = [file for file in (wav, ogg) if file.suffix in suffixes]
    shape = ["--describe"]  # once: information for whoever chooses, never a defect
    for file in files:
        print(f"{file.name}:", flush=True)
        code = measure.main([str(file), "--category", category] + (["--loop"] if loop else []) + shape)
        shape = []
        if code:
            return files, code
    return files, 0


def publish(files, destination, source, licence, category, attribution="", loop=False):
    """Move the finished sounds into the destination and record their licence."""
    licences.load(destination)  # a broken manifest must fail before a file is in the project
    output = Path(destination) / OUTPUT_DIR
    output.mkdir(parents=True, exist_ok=True)
    for file in files:
        target = output / file.name
        shutil.move(file, target)
        licences.add(destination, target.absolute(), "sfx", source, licence, attribution, category=category, loop=loop)
        print(f"added {target}")


def copy_recipe(project, recipe, folder):
    """Copy a recipe of the project into the folder; return its sound name and its path in the project."""
    root = Path(project).resolve()
    file = (root / recipe).resolve()
    if not file.is_relative_to(root):
        raise ValueError(f"{recipe}: the recipe is outside the project folder")
    name = Path(recipe).stem
    # The name becomes an argument of plinkfx and ffmpeg, through cmd.exe on Windows.
    if not NAME.fullmatch(name):
        raise ValueError(f"{recipe}: name the recipe with letters, digits, - and _ only")
    shutil.copyfile(file, Path(folder) / (name + ".json"))
    return name, file.relative_to(root).as_posix()


def check_overwrite(project, name, source, suffixes):
    """Refuse to replace a sound of the project that the manifest records from another source."""
    root = Path(project)
    targets = [root / OUTPUT_DIR / (name + suffix) for suffix in suffixes]
    for entry in licences.load(project):
        recorded = root / entry["path"]
        # samefile, not the names: on Windows and macOS, Coin.wav is coin.wav.
        if entry.get("source") != source and recorded.exists():
            if any(target.exists() and target.samefile(recorded) for target in targets):
                raise ValueError(
                    f"{entry['path']} already exists, from {entry.get('source')}: "
                    "render a recipe under another name, or add --replace to overwrite it"
                )


def make(project, sound, category, replace=False, suffixes=FORMATS["both"], takes=(None,), destination=None):
    """Render each take: None is the sound itself, written as <name>; n is its variant <name>-n.

    With `destination`, the files and their entries go to that folder instead of the project.
    """
    destination = destination or project
    with tempfile.TemporaryDirectory() as folder:
        name, source = sound, CATALOGUE_PREFIX + sound
        if sound.endswith(".json"):
            name, source = copy_recipe(project, sound, folder)
            sound = name + ".json"
        names = [name if take is None else f"{name}-{take}" for take in takes]
        if not replace:
            for target_name in names:
                check_overwrite(project, target_name, source, suffixes)
        loop = json.loads(run("plinkfx", "show", sound, folder=folder)).get("loop")
        files = []
        for take, target_name in zip(takes, names):
            wav = Path(folder) / (target_name + ".wav")
            option = [] if take is None else ["--variant", str(take - 1)]
            run("plinkfx", "render", sound, "-o", wav.name, *option, folder=folder)
            finished, code = finish(wav, category, loop, folder, project, suffixes)
            if code:
                if len(takes) > 1:
                    print(f"variant {target_name} failed: no variant was written")
                return code
            files += finished
        publish(files, destination, source, "CC0-1.0", category, loop=bool(loop))
    return 0


def sound_name(text):
    # plinkfx also takes inline JSON: only a catalogue name or a recipe file is accepted.
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", text):
        raise argparse.ArgumentTypeError(f"{text!r} is not a plinkfx sound name")
    return text


def sound_or_recipe(text):
    return text if text.endswith(".json") else sound_name(text)


def print_catalogue(*command):
    """Print what the pinned plinkfx prints for `list [category]` or `show <sound>`."""
    with tempfile.TemporaryDirectory() as folder:
        print(run("plinkfx", *command, folder=folder), end="")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("project", nargs="?", help="folder of the game project")
    parser.add_argument(
        "name", nargs="?", type=sound_or_recipe,
        help="a sound of --list, or a recipe .json file (path relative to the project)",
    )
    parser.add_argument("--category", choices=CATEGORIES, help="loudness target (required to render)")
    parser.add_argument("--replace", action="store_true", help="overwrite a sound that has another source")
    parser.add_argument("--format", choices=FORMATS, default="both", help="file format written (default: both)")
    parser.add_argument(
        "--variants", type=int, choices=range(1, 5), default=1,
        help="takes of a repeated sound, written as <name>-1 to <name>-N (default 1: <name>)",
    )
    parser.add_argument(
        "--list", nargs="?", const="", type=lambda text: sound_name(text) if text else text,
        metavar="PLINKFX_CATEGORY", help="print the catalogue, or one plinkfx category of it, and exit",
    )
    parser.add_argument(
        "--show", type=sound_name, metavar="SOUND",
        help="print the parameters of a catalogue sound as JSON, the start of a recipe, and exit",
    )
    args = parser.parse_args(argv)
    if args.list is not None or args.show:
        if args.project or args.category or (args.list is not None and args.show):
            parser.error("--list and --show take no project, sound or --category, and not each other")
    elif not (args.project and args.name and args.category):
        parser.error("the project, the sound name and --category are required")
    elif not Path(args.project).is_dir():
        parser.error(f"{args.project}: not a folder")

    try:
        if args.show:
            return print_catalogue("show", args.show)
        if args.list is not None:
            return print_catalogue("list", *([args.list] if args.list else []))
        takes = [None] if args.variants == 1 else range(1, args.variants + 1)
        return make(args.project, args.name, args.category, args.replace, FORMATS[args.format], takes)
    except (tools.MissingTool, ValueError, OSError) as error:
        print(error, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
