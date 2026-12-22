"""List what is needed to make audio and how to install what is missing. Installs nothing."""

import sys

MIN_PYTHON = (3, 12)

# Version check at the top, before imports that may use newer syntax.
if __name__ == "__main__" and sys.version_info < MIN_PYTHON:
    print(f"python: too old ({sys.version_info.major}.{sys.version_info.minor}, needs {MIN_PYTHON[0]}.{MIN_PYTHON[1]})", file=sys.stderr)
    sys.exit(1)

import argparse
import importlib.util
import json
import os
from pathlib import Path

import audio_files
import tools

# Searched besides the audio folders of the project. Windows has no standard folder: ~/soundfonts.
SOUNDFONT_DIRS = [
    Path("/usr/share/sounds/sf2"),
    Path("/usr/share/sounds/sf3"),
    Path("/usr/share/soundfonts"),
    Path.home() / "soundfonts",
]

# The scripts of this plugin that an unattended run may call, for the program that runs it to read.
RUNNABLE_SCRIPTS = tools.PLUGIN_ROOT / "runnable-scripts.json"
RENDER_SCRIPTS = ["scripts/render_music.py", "scripts/sfx_plinkfx.py"]

# The skills paste a SoundFont path between double quotes into a shell command.
SHELL_METACHARACTERS = set('$`"\\;&|<>()')


def is_unsafe(char):
    # isprintable() is false for control characters, line separators included.
    return char in SHELL_METACHARACTERS or not char.isprintable()


def has_tool(name):
    try:
        tools.require(name)
    except tools.MissingTool:
        return False
    return True


def soundfont_folders(project):
    return [project / name for name in audio_files.AUDIO_DIRS] + SOUNDFONT_DIRS


def installed_soundfonts(project, wanted=None):
    """Return the usable SoundFonts. Print a line for each one skipped because of its name.

    With `wanted`, a file name with or without its extension, only the files that have it.
    """
    found = {}  # real file: the path listed for it
    for folder in soundfont_folders(project):
        for path in sorted(folder.rglob("*")):
            if path.suffix.lower() not in audio_files.SOUNDFONT_SUFFIXES or not path.is_file():
                continue
            if wanted is not None and wanted not in (path.name, path.stem):
                continue
            # Sub-folders come from the same pack as the file. as_posix: a Windows separator is fine.
            name = path.relative_to(folder).as_posix()
            if any(map(is_unsafe, name)):
                shown = "".join("?" if is_unsafe(char) else char for char in name)
                print(
                    f"skipped a SoundFont in {folder} because of its name, rename it: {shown}"
                    " (? stands for a control character or shell metacharacter)"
                )
            else:
                real = path.resolve()
                listed = found.setdefault(real, path)
                # Prefer the file over a system link to it (default-GM). A link in the project
                # stays: the manifest records it under its own path.
                if listed.is_symlink() and not path.is_symlink() and not listed.is_relative_to(project):
                    found[real] = path
    return list(found.values())


def undeclared_scripts():
    """Return the render scripts that the plugin's declaration does not list: all if it is unusable."""
    try:
        declared = json.loads(RUNNABLE_SCRIPTS.read_text(encoding="utf-8"))["scripts"]
        return [script for script in RENDER_SCRIPTS if script not in declared]
    except (OSError, ValueError, KeyError, TypeError):
        return RENDER_SCRIPTS


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", nargs="?", default=".", help="folder of the game project")
    project = Path(os.path.abspath(parser.parse_args(argv).project))

    if not project.is_dir():
        parser.error(f"{project}: not a folder")

    # A broken manifest must not hide the state of the tools.
    readable = True
    try:
        audio_files.load(project)
    except ValueError as error:
        print(f"{audio_files.manifest_file(project)}: cannot be read ({error}), fix it first")
        readable = False
    present = {name: has_tool(name) for name in ("fluidsynth", "ffmpeg", "node", "plinkfx")}
    present["mido"] = importlib.util.find_spec("mido") is not None
    soundfonts = installed_soundfonts(project)
    present["soundfont"] = bool(soundfonts)

    for name, found in present.items():
        state = "ok" if found else "missing"
        # plinkfx is a Node.js program: installed is not enough.
        if name == "plinkfx" and not present["node"]:
            state = "needs Node.js" if found else "missing, needs Node.js"
        print(f"{name}: {state}")
        if name == "soundfont":
            for path in soundfonts:
                print(f"  {path}")
        if not found:
            linux, windows = tools.INSTALL_LINES[name]
            print(f"  Linux: {linux}\n  Windows: {windows}")
    undeclared = undeclared_scripts()
    if undeclared:
        print(
            f"{RUNNABLE_SCRIPTS}: missing or incomplete, does not list {', '.join(undeclared)}:"
            " unattended runs may not be allowed to render. Update or reinstall the plugin"
        )
    return 0 if readable and all(present.values()) and not undeclared else 1


if __name__ == "__main__":
    sys.exit(main())
