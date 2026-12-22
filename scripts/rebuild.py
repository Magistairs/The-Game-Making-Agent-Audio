"""Render every sound of a project again from its recorded source, or report which would change.

One line per file: same, changed (measured values before and after) or skipped: <reason>.
Exit code: 1 a file fails to render or, with --check, would change; 2 the project could not be
read or --only matches nothing; else 0 (a file that cannot be rebuilt does not count).
"""

import argparse
import contextlib
import fnmatch
import io
import re
import shutil
import sys
import tempfile
from pathlib import Path

import licences
import measure
import sfx_layers
import sfx_plinkfx
import tools

# The values printed for a changed file, besides its loudness.
SHOWN = ("duration", "true peak")


class Skipped(Exception):
    """An entry that cannot be rebuilt: listed, but not counted in the exit code."""


class Failed(Exception):
    """A render that fails."""


def required(entry, key):
    if not entry.get(key):
        raise Skipped(f"no {key}")
    return entry[key]


def render_sound(root, entry, source, category, folder):
    """Render the sfx entry into the folder; return the file written."""
    path = Path(entry["path"])
    if source.startswith(sfx_plinkfx.CATALOGUE_PREFIX):
        try:
            sound = name = sfx_plinkfx.sound_name(source.removeprefix(sfx_plinkfx.CATALOGUE_PREFIX))
        except argparse.ArgumentTypeError as error:
            raise Skipped(str(error)) from None
    elif source.endswith(sfx_layers.RECIPE_SUFFIX):
        if path.stem != sfx_layers.recipe_name(source) or path.suffix not in sfx_plinkfx.FORMATS["both"]:
            raise Skipped(f"the file name does not come from its source {source}")
        code = sfx_layers.render(
            root, source, category, replace=True, suffixes=(path.suffix,), destination=folder
        )
        return None if code else folder / sfx_plinkfx.OUTPUT_DIR / path.name
    elif source.endswith(".json"):
        sound, name = source, Path(source).stem  # make() refuses a recipe outside the project
    else:
        raise Skipped(f"source is not a recipe or a plinkfx sound: {source}")
    # <name>, or the variant <name>-N of sfx_plinkfx --variants.
    match = re.fullmatch(re.escape(name) + r"(?:-([1-4]))?", path.stem)
    if not match or path.suffix not in sfx_plinkfx.FORMATS["both"]:
        raise Skipped(f"the file name does not come from its source {source}")
    take = int(match[1]) if match[1] else None
    code = sfx_plinkfx.make(
        root, sound, category, replace=True, suffixes=(path.suffix,), takes=[take], destination=folder
    )
    if code:
        return None
    return folder / sfx_plinkfx.OUTPUT_DIR / path.name


def render_song(root, entry, source, folder):
    """Render the music entry into the folder; return the file written."""
    soundfonts = required(entry, "soundfonts")
    if not (isinstance(soundfonts, list) and len(soundfonts) == 1 and isinstance(soundfonts[0], str)):
        raise Skipped("soundfonts does not name exactly one SoundFont")
    # A song is run as code: only one inside the project.
    if not (source.endswith(".py") and (root / source).resolve().is_relative_to(root)):
        raise Skipped(f"source is not a song file of the project: {source}")
    if not entry["path"].lower().endswith(".ogg"):
        raise Skipped("render_music.py only writes .ogg files")
    import render_music  # needs mido, which a project with sound effects only does without

    try:
        if render_music.render(root, source, soundfonts[0], entry["path"], destination=folder):
            return None
    except render_music.TrackSet:
        raise Skipped("adaptive music sets are not rebuilt") from None
    return folder / entry["path"]


def render(root, entry, folder):
    """Render the entry into the folder; return the file and the entry its script records."""
    source = required(entry, "source")
    category = required(entry, "category")
    if not (isinstance(source, str) and isinstance(category, str)):
        raise Skipped("source or category is not a text")
    if category not in measure.load_targets()["categories"]:
        raise Skipped(f"unknown category {category}")
    # The render writes to <temporary folder>/<path>: an absolute path or ".." would leave it,
    # even with --check.
    path = Path(entry["path"])
    if path.is_absolute() or ".." in path.parts or not (root / path).resolve().is_relative_to(root):
        raise Skipped("the path is not relative to the project folder")
    output = io.StringIO()  # what the render scripts print is only kept to explain a failure
    try:
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            if entry["kind"] == "sfx":
                file = render_sound(root, entry, source, category, folder)
            else:
                file = render_song(root, entry, source, folder)
    except (tools.MissingTool, ImportError, ValueError, OSError, KeyError, TypeError) as error:
        raise Failed(str(error)) from error
    if file is None:
        lines = output.getvalue().splitlines()
        failures = [line for line in lines if line.startswith("FAIL")] or lines
        raise Failed(f"the render has a defect: {'; '.join(failures)}")
    rendered = licences.load(folder)
    if len(rendered) > 1:
        raise Skipped("adaptive music sets are not rebuilt")
    return file, rendered[0]


def measured(path, entry):
    """Return the values shown for a file, or why it has none."""
    if not path.is_file():
        return "missing"
    loop = bool(entry.get("loop"))
    try:
        result, _ = measure.measure(path, loop, measure.load_targets(), category=entry["category"])
    except (tools.MissingTool, ValueError):
        return "unreadable"
    values = []
    for name in (*SHOWN, measure.loudness_metric(entry["category"], loop)):
        value = result[name]
        values.append(f"{name} " + ("n/a" if value is None else f"{value:.3f} {measure.UNITS[name]}"))
    return ", ".join(values)


def rebuild(root, entry, check):
    """Render one entry and, without check, replace its file; return "same" or "changed (...)"."""
    with tempfile.TemporaryDirectory() as temporary:
        file, rendered = render(root, entry, Path(temporary).resolve())
        target = root / entry["path"]
        # Bytes: the same sources and tools give the same file (tests/functional).
        if target.is_file() and target.read_bytes() == file.read_bytes():
            return "same"
        report = f"changed (before: {measured(target, entry)}; after: {measured(file, rendered)})"
        if not check:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(file, target)
            # As its script records it: a swapped SoundFont changes the licence too.
            licences.add(
                root,
                entry["path"],
                entry["kind"],
                entry["source"],
                rendered["licence"],
                rendered["attribution"],
                entry.get("soundfonts", ()),
                entry["category"],
                rendered.get("loop", False),
            )
        return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("project", help="folder of the game project")
    parser.add_argument(
        "--check", action="store_true",
        help="change nothing; exit 1 when a file would change or fails to render",
    )
    parser.add_argument(
        "--only", metavar="PATTERN",
        help="only the files with this manifest path, or matching this pattern (* and ?)",
    )
    args = parser.parse_args(argv)

    root = Path(args.project).resolve()
    if not (root / licences.MANIFEST).is_file():
        print(f"{args.project}: no {licences.MANIFEST}", file=sys.stderr)
        return 2
    entries, broken = licences.readable_entries(root)
    if broken:
        print("\n".join(broken), file=sys.stderr)
        return 2
    entries = [e for e in entries if e.get("kind") in ("sfx", "music")]
    if args.only is not None:
        entries = [
            e for e in entries
            if e["path"] == args.only or fnmatch.fnmatchcase(e["path"], args.only)
        ]
        if not entries:
            print(f"--only {args.only}: no sfx or music entry matches", file=sys.stderr)
            return 2

    failed = False
    for entry in entries:
        try:
            line = rebuild(root, entry, args.check)
            # Without --check, a changed file was replaced: that is a success.
            failed = failed or (args.check and line != "same")
        except (Skipped, Failed, OSError) as error:
            line = f"skipped: {' '.join(str(error).split())}"
            failed = failed or not isinstance(error, Skipped)
        print(f"{entry['path']}: {line}", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
