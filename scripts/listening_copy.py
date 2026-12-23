"""Make the M4A listening copy of a sound, in a temporary folder.

Prints the path of the copy, then the Markdown link to the original.
Exit code: 0 done, 2 it could not be.
"""

import argparse
import sys
import tempfile
from pathlib import Path

import picture
import tools

BITRATE = "192k"


def copy(sound):
    """Write the M4A copy in a new temporary folder and return its path."""
    if not sound.is_file():
        raise ValueError(f"{sound}: no such file")
    output = Path(tempfile.mkdtemp(prefix="tgma-listen-")) / f"{sound.stem}.m4a"
    # "file:": the input is never read as an option or another protocol.
    args = ["-i", f"file:{sound}", "-c:a", "aac", "-b:a", BITRATE, str(output)]
    picture.run_ffmpeg(args, f"{sound}: ffmpeg cannot make the M4A copy")
    return output


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("file", help="sound to hand over")
    sound = Path(parser.parse_args(argv).file).absolute()
    try:
        output = copy(sound)
    except (tools.MissingTool, ValueError, OSError) as error:
        print(error, file=sys.stderr)
        return 2
    print(output)
    print(f"[{sound.name}]({sound.as_uri()})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
