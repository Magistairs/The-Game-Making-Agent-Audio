"""Find the external tools the scripts call, and say how to install what the plugin needs."""

import importlib
import os
import sys
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
# npm installs plinkfx inside the plugin, pinned by package-lock.json: never take it from the PATH.
PLINKFX_DIR = PLUGIN_ROOT / "node_modules" / ".bin"

# item: (Linux install line, Windows install line)
INSTALL_LINES = {
    "fluidsynth": ("sudo apt install fluidsynth", "winget install FluidSynth.FluidSynth"),
    "ffmpeg": ("sudo apt install ffmpeg", "winget install Gyan.FFmpeg"),
    "node": ("sudo apt install nodejs npm", "winget install OpenJS.NodeJS.LTS"),
    "plinkfx": (f'npm ci --prefix "{PLUGIN_ROOT}"',) * 2,
    "mido": ("sudo apt install python3-mido", "python -m pip install mido"),
    "soundfont": (
        "sudo apt install musescore-general-soundfont-lossless",
        "download MuseScore_General into %USERPROFILE%\\soundfonts from "
        "https://ftp.osuosl.org/pub/musescore/soundfont/MuseScore_General/MuseScore_General.sf2",
    ),
}


class MissingTool(Exception):
    pass


def install_line(name):
    linux, windows = INSTALL_LINES[name]
    return windows if sys.platform == "win32" else linux


def require(name):
    """Return the path of the tool, or raise MissingTool with its install line."""
    # Not shutil.which: on Windows it searches the current directory first, even with path=,
    # so a file planted in the game project would be run instead of the real tool.
    if name == "plinkfx":
        folders, suffix = [PLINKFX_DIR], ".cmd"
    else:
        entries = os.environ.get("PATH", "").split(os.pathsep)
        folders, suffix = [Path(e) for e in entries if os.path.isabs(e)], ".exe"
    file = name + (suffix if sys.platform == "win32" else "")
    for folder in folders:
        path = folder / file
        if path.is_file() and os.access(path, os.X_OK):
            return str(path)
    raise missing(name)


def missing(name):
    return MissingTool(f"{name} is not available. Install it with: {install_line(name)}")


class MissingModule:
    """Stands for a Python module that is not installed: using it raises MissingTool."""

    def __init__(self, name):
        self.name = name

    def __getattr__(self, attribute):
        if attribute.startswith("__"):  # hasattr and copy ask for these: not a use of the module
            raise AttributeError(attribute)
        raise missing(self.name)


def module(name):
    """Return the Python module, or a stand-in when it is not installed.

    A script then still starts and prints its help; the install line comes when it needs the
    module, as for a tool of `require`."""
    try:
        return importlib.import_module(name)
    except ModuleNotFoundError as error:
        if error.name != name:  # installed, and one of its own imports fails: keep the cause
            raise
        return MissingModule(name)
