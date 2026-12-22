"""Build a sound effect from layers: excerpts of recordings, a synthesised low end, bands of noise.

excerpt: cut the part of a recording that a sound needs into <project>/audio/recordings/ and
record its source and licence. render: mix the layers of a recipe <name>.layers.json, correct the
level and the silence, measure the sound and record the licence of its recordings.

Exit code: 0 done, 1 the sound has a defect, 2 it could not be made.
A sound that fails is not written to the project. Nothing is downloaded: the user brings the recordings.
"""

import argparse
import json
import math
import re
import shutil
import sys
import tempfile
from pathlib import Path

import licences
import measure
import sfx_plinkfx
import tools
from sfx_plinkfx import BITEXACT, FORMATS, MISMATCH_DIR, OGG_QUALITY, OUTPUT_DIR

RECORDINGS_DIR = "audio/recordings"
RECIPE_SUFFIX = ".layers.json"  # tells a recipe of layers from a plinkfx recipe
RATE = 48000
MAX_EXCERPT_S = 4.0
MAX_DURATION_S = 10.0
ENVELOPE_BLOCK = 64  # samples between two steps of an envelope: 1.3 ms
SLIDE_S = 0.05  # time constant of the pitch slide of a thump
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")  # it becomes an argument of ffmpeg
FFMPEG = ("ffmpeg", "-nostdin", "-v", "error")


def number(holder, key, default=None, low=0.0, high=math.inf):
    """A finite number of the recipe within [low, high]: it is written into an ffmpeg filter."""
    value = holder.get(key, default)
    if value is None:
        raise ValueError(f"{key} is missing")
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{key} is not a number: {value!r}")
    if not low <= value <= high:
        raise ValueError(f"{key} is {value}: it must be from {low} to {high}")
    return value


def band(layer):
    """The high-pass and low-pass filters of a layer; the low-pass is steeper on noise."""
    filters = []
    if "highpass" in layer:
        filters.append(f"highpass=f={number(layer, 'highpass', low=10, high=20000)}")
    if "lowpass" in layer:
        cut = f"lowpass=f={number(layer, 'lowpass', low=10, high=20000)}"
        filters += [cut, cut] if layer.get("type") == "noise" else [cut]
    return filters


def project_file(root, text):
    if not (isinstance(text, str) and text):
        raise ValueError("file is missing")
    file = (root / text).resolve()
    if not file.is_relative_to(root):
        raise ValueError(f"{text}: the file is outside the project folder")
    if not file.is_file():
        raise ValueError(f"{text}: file missing")
    return file


def recording_layer(root, layer, duration):
    file = project_file(root, layer.get("file", ""))
    rate = number(layer, "rate", 1.0, 0.25, 4.0)
    start = number(layer, "start", 0.0)
    hold, decay = number(layer, "hold", 0.0), number(layer, "decay", low=0.001)
    filters = ["aformat=channel_layouts=mono", f"aresample={RATE}"]
    if rate != 1:  # played slower, it is lower and longer
        filters += [f"asetrate={round(RATE * rate)}", f"aresample={RATE}"]
    filters += band(layer)
    filters += [f"asetnsamples={ENVELOPE_BLOCK}", f"volume='exp(-max(0,t-{hold})/{decay})':eval=frame"]
    return ["-ss", f"{start}", "-t", f"{MAX_EXCERPT_S}", "-i", "file:" + str(file)], filters


def thump_layer(root, layer, duration):
    start, end = number(layer, "from", low=20, high=2000), number(layer, "to", low=20, high=2000)
    decay = number(layer, "decay", low=0.001)
    phase = f"{end}*t+({start}-{end})*{SLIDE_S}*(1-exp(-t/{SLIDE_S}))"
    source = f"aevalsrc='sin(2*PI*({phase}))*exp(-t/{decay})':s={RATE}"
    return ["-f", "lavfi", "-t", f"{duration}", "-i", source], band(layer) or ["anull"]


def noise_layer(root, layer, duration):
    seed = layer.get("seed", 1)
    if isinstance(seed, bool) or not isinstance(seed, int) or not 0 <= seed < 2**31:
        raise ValueError(f"seed is not a whole number from 0: {seed!r}")
    rise, decay = number(layer, "rise", 0.003, 0.0005), number(layer, "decay", low=0.001)
    source = f"anoisesrc=c=pink:r={RATE}:a=1:seed={seed}"
    filters = [f"asetnsamples={ENVELOPE_BLOCK}", *band(layer)]
    filters.append(f"volume='min(1,t/{rise})*exp(-t/{decay})':eval=frame")
    return ["-f", "lavfi", "-t", f"{duration}", "-i", source], filters


LAYERS = {"recording": recording_layer, "thump": thump_layer, "noise": noise_layer}


def mix_command(root, recipe, output):
    """The ffmpeg arguments that mix the recipe into `output`, and the recordings it uses."""
    duration = number(recipe, "duration", low=0.02, high=MAX_DURATION_S)
    fade = number(recipe, "fade", duration * 0.55, 0.001, duration)
    layers = recipe.get("layers")
    if not (isinstance(layers, list) and layers and all(isinstance(layer, dict) for layer in layers)):
        raise ValueError("layers is not a list of layers")
    inputs, chains, recordings = [], [], []
    for index, layer in enumerate(layers):
        try:
            kind = layer.get("type")
            if kind not in LAYERS:
                raise ValueError(f"type is not one of {', '.join(LAYERS)}")
            source, filters = LAYERS[kind](root, layer, duration)
            filters.append(f"volume={number(layer, 'gain_db', 0.0, -60, 24)}dB")
            filters.append(f"adelay={round(1000 * number(layer, 'delay', 0.0, high=duration))}")
        except ValueError as error:
            raise ValueError(f"layer {index + 1}: {error}") from None
        if kind == "recording":
            recordings.append(layer["file"])
        inputs += source
        chains.append(f"[{index}:a]{','.join(filters)}[l{index}]")
    if not recordings:
        raise ValueError("no recording layer: a sound without a recording is made with sfx_plinkfx.py")
    post = [f"amix=inputs={len(layers)}:normalize=0:duration=longest"]
    post.append(f"highpass=f={number(recipe, 'highpass', 60, 10, 2000)}")
    drive = number(recipe, "drive_db", 0.0, high=24)
    if drive:  # saturation: glues the layers and holds the peaks
        post += [f"volume={drive}dB", "asoftclip=type=tanh"]
    post += [f"atrim=0:{duration}", f"afade=t=out:st={duration - fade:.6f}:d={fade:.6f}:curve=qsin"]
    graph = ";".join(chains) + ";" + "".join(f"[l{i}]" for i in range(len(layers))) + ",".join(post) + "[out]"
    command = [*FFMPEG, *inputs, "-filter_complex", graph, "-map", "[out]"]
    return command + ["-ar", str(RATE), "-c:a", "pcm_f32le", *BITEXACT, output], recordings


def licence_of(project, recordings):
    """The licence and the credit of a sound made from these recordings of the project."""
    entries = {entry["path"]: entry for entry in licences.load(project)}
    found = []
    for recording in recordings:
        entry = entries.get(licences.manifest_path(project, Path(project) / recording))
        if not (entry and licences.has_licence(entry)):
            raise ValueError(
                f"{recording}: no licence in {licences.MANIFEST}: add the recording with the excerpt command"
            )
        found.append(entry)
    names = sorted({entry["licence"] for entry in found})
    credits = sorted({entry["attribution"] for entry in found if entry.get("attribution")})
    return " AND ".join(names), "; ".join(credits)


def recipe_name(recipe):
    name = Path(recipe).name.removesuffix(RECIPE_SUFFIX)
    if not Path(recipe).name.endswith(RECIPE_SUFFIX) or not NAME.fullmatch(name):
        raise ValueError(f"{recipe}: name the recipe <name>{RECIPE_SUFFIX}, with letters, digits, - and _ only")
    return name


def render(project, recipe, category, replace=False, suffixes=FORMATS["both"], destination=None):
    """Mix the recipe and add the sound to the project, or to `destination` instead."""
    destination = destination or project
    root = Path(project).resolve()
    name = recipe_name(recipe)
    file = project_file(root, recipe)
    source = file.relative_to(root).as_posix()
    try:
        content = json.loads(file.read_text(encoding="utf-8"))
    except ValueError as error:
        raise ValueError(f"{recipe}: not valid JSON ({error})") from None
    if not isinstance(content, dict):
        raise ValueError(f"{recipe}: not a JSON object")
    if not replace:
        sfx_plinkfx.check_overwrite(project, name, source, suffixes)
    with tempfile.TemporaryDirectory() as folder:
        wav, ogg = (Path(folder) / (name + suffix) for suffix in (".wav", ".ogg"))
        command, recordings = mix_command(root, content, wav.name)
        licence, attribution = licence_of(project, recordings)
        sfx_plinkfx.run(*command, folder=folder)
        evidence = Path(project) / MISMATCH_DIR
        sfx_plinkfx.set_gain(wav, category, False, folder, evidence)
        sfx_plinkfx.trim_silence(wav, category, folder, evidence)
        if ogg.suffix in suffixes:
            sfx_plinkfx.run(
                *FFMPEG, "-i", wav.name, "-c:a", "libvorbis", "-q:a", OGG_QUALITY, *BITEXACT, ogg.name,
                folder=folder,
            )
        files = [file for file in (wav, ogg) if file.suffix in suffixes]
        shape = ["--describe"]  # once: information for whoever chooses, never a defect
        for file in files:
            print(f"{file.name}:", flush=True)
            code = measure.main([str(file), "--category", category, *shape])
            if code:
                return code
            shape = []
        licences.load(destination)  # a broken manifest must fail before a file is in the project
        output = Path(destination) / OUTPUT_DIR
        output.mkdir(parents=True, exist_ok=True)
        for file in files:
            target = output / file.name
            shutil.move(file, target)
            licences.add(destination, target.absolute(), "sfx", source, licence, attribution, category=category)
            print(f"added {target}")
    return 0


def read_credits(file):
    """The source, licence and credit of a recording, as written in a JSON file.

    Third parties write these texts: in a file, no shell ever expands them.
    """
    try:
        content = json.loads(Path(file).read_text(encoding="utf-8"))
    except ValueError as error:
        raise ValueError(f"{file}: not valid JSON ({error})") from None
    keys = ("source", "licence", "attribution")
    if not (isinstance(content, dict) and set(content) <= set(keys)
            and all(isinstance(value, str) for value in content.values())):
        raise ValueError(f"{file}: not a JSON object of texts with the keys {', '.join(keys)} only")
    source, licence, attribution = (content.get(key, "") for key in keys)
    if not (source.strip() and licence.strip()):
        raise ValueError(f"{file}: source and licence cannot be empty")
    return source, licence, attribution


def excerpt(project, recording, name, start, length, credits, replace):
    """Cut a part of a recording into the project, as mono 16-bit, and record its licence."""
    if not NAME.fullmatch(name):
        raise ValueError(f"{name}: name the excerpt with letters, digits, - and _ only")
    source, licence, attribution = read_credits(credits)
    if not Path(recording).is_file():
        raise ValueError(f"{recording}: file missing")
    licences.load(project)  # a broken manifest must fail before a file is in the project
    target = Path(project) / RECORDINGS_DIR / (name + ".wav")
    if target.exists() and not replace:
        raise ValueError(f"{target} already exists: choose another name, or add --replace")
    with tempfile.TemporaryDirectory() as folder:
        sfx_plinkfx.run(
            *FFMPEG, "-ss", f"{start}", "-t", f"{length}", "-i", "file:" + str(Path(recording).resolve()),
            "-map", "0:a:0", "-af", f"aformat=channel_layouts=mono,aresample={RATE}", "-c:a", "pcm_s16le",
            *BITEXACT, "excerpt.wav", folder=folder,
        )
        cut = Path(folder) / "excerpt.wav"
        result, _ = measure.measure(cut, False, measure.load_targets())
        if result["leading silence"] >= result["duration"]:
            raise ValueError(f"{recording}: silent from {start} s for {length} s")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(cut, target)
    licences.add(project, target.absolute(), "recording", source, licence, attribution)
    print(f"added {target} ({result['duration']:.3f} s, true peak {result['true peak']:.1f} dBTP)")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    cutting = commands.add_parser("excerpt", help="cut a part of a recording into the project")
    cutting.add_argument("project", help="folder of the game project")
    cutting.add_argument("recording", help="the audio file to cut from")
    cutting.add_argument("name", help=f"name of the excerpt, written as {RECORDINGS_DIR}/<name>.wav")
    cutting.add_argument("--start", type=float, default=0.0, help="where the excerpt starts, in seconds")
    cutting.add_argument("--length", type=float, default=2.0, help="its length in seconds (default 2)")
    cutting.add_argument(
        "--credits", required=True,
        help='JSON file: {"source": "pack, URL", "licence": "CC0-1.0", "attribution": "credit asked for, if any"}',
    )
    cutting.add_argument("--replace", action="store_true", help="overwrite an excerpt of that name")
    rendering = commands.add_parser("render", help="mix the layers of a recipe into the project")
    rendering.add_argument("project", help="folder of the game project")
    rendering.add_argument("recipe", help=f"a <name>{RECIPE_SUFFIX} file (path relative to the project)")
    rendering.add_argument(
        "--category", choices=sfx_plinkfx.CATEGORIES, required=True, help="loudness target"
    )
    rendering.add_argument("--replace", action="store_true", help="overwrite a sound that has another source")
    rendering.add_argument("--format", choices=FORMATS, default="both", help="file format written (default: both)")
    args = parser.parse_args(argv)
    if not Path(args.project).is_dir():
        parser.error(f"{args.project}: not a folder")
    try:
        if args.command == "excerpt":
            if not (0 <= args.start and 0.02 <= args.length <= MAX_EXCERPT_S):
                parser.error(f"--start is from 0, --length from 0.02 to {MAX_EXCERPT_S}")
            return excerpt(
                args.project, args.recording, args.name, args.start, args.length,
                args.credits, args.replace,
            )
        return render(args.project, args.recipe, args.category, args.replace, FORMATS[args.format])
    except (tools.MissingTool, ValueError, OSError) as error:
        print(error, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
