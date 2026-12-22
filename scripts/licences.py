"""Record and check the audio manifest of a project (format: docs/licence-manifest.md)."""

import argparse
import json
import os
import sys
from pathlib import Path

MANIFEST = "audio-licences.json"
AUDIO_DIRS = ("assets/audio", "audio")
SOUNDFONT_SUFFIXES = {".sf2", ".sf3"}
SUFFIXES = SOUNDFONT_SUFFIXES | {".wav", ".ogg", ".mp3", ".flac", ".opus", ".m4a", ".aac", ".aif", ".aiff"}
OWN_FIELDS = {"path", "kind", "source", "soundfonts", "category", "loop"}  # those `add` writes


def manifest_path(project, file):
    """Relative to the project when inside it, else the file name (installed SoundFonts)."""
    root = Path(os.path.abspath(project))
    full = Path(os.path.abspath(root / file))
    return full.relative_to(root).as_posix() if full.is_relative_to(root) else full.name


def load(project):
    entries, broken = readable_entries(project)
    if broken:
        raise ValueError(broken[0])
    return entries


def soundfont_entries(project):
    return [e for e in load(project) if e.get("kind") == "soundfont"]


def add(project, file, kind, source, soundfonts=(), category=None, loop=False):
    """Record an entry, replacing the one with the same path. The other entries are kept as they are.

    The replaced entry keeps the fields `add` does not write (those of the user).
    category and loop say how measure.py --all has to measure the file.
    """
    entry = {
        "path": manifest_path(project, file),
        "kind": kind,
        "source": source,
    }
    if soundfonts:
        entry["soundfonts"] = [manifest_path(project, soundfont) for soundfont in soundfonts]
    if category:
        entry["category"] = category
    if loop:
        entry["loop"] = True
    entries = []
    for other in load(project):
        if other["path"] == entry["path"]:
            entry.update((key, value) for key, value in other.items() if key not in OWN_FIELDS)
        else:
            entries.append(other)
    entries.append(entry)
    entries.sort(key=lambda e: e["path"])
    text = json.dumps({"files": entries}, indent=2, ensure_ascii=False) + "\n"
    (Path(project) / MANIFEST).write_text(text, encoding="utf-8")


def readable_entries(project):
    """Return the entries that have a path, and a line for each part of the manifest that is broken."""
    manifest = Path(project) / MANIFEST
    if not manifest.is_file():
        return [], []
    try:
        files = json.loads(manifest.read_text(encoding="utf-8"))["files"]
    except ValueError as error:
        return [], [f"{MANIFEST}: not valid JSON ({error})"]
    except (KeyError, TypeError):  # no "files" in it
        files = None
    if not isinstance(files, list):
        return [], [f'{MANIFEST}: not an object with a "files" list']
    entries, broken = [], []
    for index, entry in enumerate(files):
        if not isinstance(entry, dict):
            broken.append(f"{MANIFEST}: files[{index}]: not an object")
        elif not (isinstance(entry.get("path"), str) and entry["path"]):
            broken.append(f"{MANIFEST}: files[{index}]: no path")
        else:
            entries.append(entry)
    return entries, broken


def is_project_file(source):
    """Whether a source names a file of the project: not a URL, an absolute path or free text."""
    return (
        isinstance(source, str)
        and source.endswith((".json", ".py"))
        and "://" not in source
        and not any(char.isspace() for char in source)
        and not os.path.isabs(source)
    )


def present_files(root, suffixes):
    """The files of those suffixes under the audio folders, relative to the project."""
    return {
        path.relative_to(root).as_posix()
        for folder in AUDIO_DIRS
        for path in (root / folder).rglob("*")
        if path.suffix.lower() in suffixes and path.is_file()
    }


def soundfonts_of(entry):
    """The SoundFont paths of an entry, or None when the field is broken."""
    soundfonts = entry.get("soundfonts", [])
    if isinstance(soundfonts, list) and all(isinstance(soundfont, str) for soundfont in soundfonts):
        return soundfonts
    return None


def check(project):
    """Return the problems found, one line each: those of the manifest itself, then sorted by path."""
    root = Path(project)
    if not root.is_dir():
        return [f"{project}: not a folder"]
    entries, broken = readable_entries(root)
    used = present_files(root, SUFFIXES)
    problems = []  # (path, problem)
    for entry in entries:
        path, source = entry["path"], entry.get("source")
        soundfonts = soundfonts_of(entry)
        if soundfonts is None:
            problems.append((path, "soundfonts is not a list of paths"))
        else:
            used.update(soundfonts)
        # os.path.isfile: False, never an error, on a name the system refuses.
        if entry.get("kind") != "soundfont" and not os.path.isfile(root / path):
            problems.append((path, f"listed in {MANIFEST}, file missing"))
        if is_project_file(source) and not os.path.isfile(root / source):
            problems.append((path, f"source {source} missing"))
    listed = {entry["path"] for entry in entries}
    problems += [(path, f"no entry in {MANIFEST}") for path in used - listed]
    return broken + [f"{path}: {problem}" for path, problem in sorted(problems)]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check").add_argument("project")
    adding = commands.add_parser("add")
    adding.add_argument("project")
    adding.add_argument("file", help="relative to the project folder, or absolute")
    adding.add_argument("--kind", required=True, choices=["sfx", "music", "soundfont"])
    adding.add_argument("--source", required=True)
    adding.add_argument("--soundfont", action="append", default=[], dest="soundfonts",
                        help="SoundFont used to render the file, repeatable")
    adding.add_argument("--category", help="category of measure_targets.json, for measure.py --all")
    adding.add_argument("--loop", action="store_true", help="the file loops")
    args = vars(parser.parse_args(argv))

    if args.pop("command") == "add":
        add(**args)
        return 0
    problems = check(args["project"])
    for problem in problems:
        print(problem, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
