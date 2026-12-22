"""Check the audio direction file of a project, or a song against it (docs/audio-direction.md).

Exit code: 0 all is well, 1 the file has a problem or the song fails a check, 2 the song has
a mistake that score.py reports in one line, or mido is not installed.
"""

import argparse
import json
import math
import sys
from pathlib import Path

import score
import tools

FILE = "audio/audio-direction.json"


def keys_problems(value, where, required, optional=()):
    """Problems of an object that must hold the `required` keys, and may hold the `optional`."""
    if not isinstance(value, dict):
        return [f"{where}: must be an object, not {value!r}"]
    problems = [f"{where}: missing key {key!r}" for key in required if key not in value]
    known = {*required, *optional}
    return problems + [f"{where}: unknown key {key!r}" for key in value if key not in known]


def named_problems(value, where, check_one):
    """Problems of an object of name to entry: it holds at least one, each checked in turn."""
    if not (isinstance(value, dict) and value):
        return [f"{where}: must be a non-empty object"]
    return [
        problem
        for name, entry in value.items()
        for problem in check_one(entry, f"{where}[{name!r}]")
    ]


def value_problems(check, value, where):
    """The problem a check of score.py finds in a value, as a list of none or one."""
    try:
        check(value, where)
    except ValueError as error:
        return [str(error)]
    return []


def instrument_problems(spec, where):
    if not isinstance(spec, dict):
        return value_problems(score.check_program, spec, where)
    kind = "kit" if "kit" in spec else "program"
    problems = keys_problems(spec, where, [kind], ["velocity"])
    if kind in spec:
        problems += value_problems(score.check_program, spec[kind], where)
    if "velocity" in spec:
        problems += value_problems(score.check_velocity, spec["velocity"], where)
    return problems


def mood_problems(mood, where):
    problems = keys_problems(mood, where, ["tempo", "key"])
    if not isinstance(mood, dict):
        return problems
    if "tempo" in mood:
        tempo = mood["tempo"]
        if not (
            isinstance(tempo, list)
            and len(tempo) == 2
            and all(type(bound) in (int, float) for bound in tempo)
            and 0 < tempo[0] < tempo[1] < math.inf
        ):
            problems.append(
                f"{where}.tempo: must be [lowest, highest], two rising positive numbers, "
                f"not {tempo!r}"
            )
    if "key" in mood:
        problems += value_problems(score.check_key, mood["key"], f"{where}.key")
    return problems


def style_problems(style, where):
    problems = keys_problems(style, where, ["soundfont", "instruments", "moods"])
    if not isinstance(style, dict):
        return problems
    if "soundfont" in style:
        name = style["soundfont"]
        if not (isinstance(name, str) and name and not {"/", "\\"} & set(name)):
            problems.append(f"{where}.soundfont: must be a file name without folder, not {name!r}")
    if "instruments" in style:
        instruments, field = style["instruments"], f"{where}.instruments"
        problems += named_problems(instruments, field, instrument_problems)
        if isinstance(instruments, dict):
            try:
                score.instrument_specs(instruments)
            except ValueError as error:
                problems.append(f"{field}: {error}")
    if "moods" in style:
        problems += named_problems(style["moods"], f"{where}.moods", mood_problems)
    return problems


def load(project):
    """Return the direction file of a project and its problems, one line each."""
    path = Path(project) / FILE
    if not path.is_file():
        return None, [f"{path}: no such file, the project has no audio direction"]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        return None, [f"{path}: invalid JSON ({error})"]
    problems = keys_problems(data, FILE, ["styles"])
    if isinstance(data, dict) and "styles" in data:
        problems += named_problems(data["styles"], "styles", style_problems)
    return data, problems


def song_checks(song, style, mood):
    """Return (check, passed, detail) for a valid song against a style and one of its moods."""
    wanted, _ = score.instrument_specs(style["instruments"])
    found, _ = score.instrument_specs(song["instruments"])

    def sound(spec):
        kind = "kit" if "kit" in spec else "program"
        return f"{kind} {spec[kind]}"

    wrong = [
        f"{name!r} ({sound(spec)}, the style has "
        f"{sound(wanted[name]) if name in wanted else 'no such name'})"
        for name, spec in found.items()
        if name not in wanted or sound(spec) != sound(wanted[name])
    ]
    low, high = mood["tempo"]
    return [
        ("instruments", not wrong, ", ".join(wrong) or "all in the style"),
        ("tempo", low <= song["tempo"] <= high, f"{song['tempo']}, the mood has {low} to {high}"),
        ("key", song["key"] == mood["key"], f"{song['key']}, the mood has {mood['key']}"),
    ]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help=f"check {FILE}").add_argument("project")
    checking = commands.add_parser("song", help="check a song against a style and a mood")
    checking.add_argument("project", help="folder of the game project")
    checking.add_argument("song", help="song file, absolute or relative to the project folder")
    checking.add_argument("--style", required=True)
    checking.add_argument("--mood", required=True)
    args = parser.parse_args(argv)

    try:
        data, problems = load(args.project)
    except tools.MissingTool as error:  # mido, which checks the key of each mood
        print(error, file=sys.stderr)
        return 2
    if problems:
        print(*problems, sep="\n", file=sys.stderr)
        return 1
    styles = data["styles"]
    if args.command == "check":
        for name, style in styles.items():
            count, moods = len(style["instruments"]), ", ".join(style["moods"])
            print(f"{name}: SoundFont {style['soundfont']}, {count} instruments, moods {moods}")
        return 0

    if args.style not in styles:
        known = ", ".join(map(repr, styles))
        print(f"unknown style {args.style!r}: the file holds {known}", file=sys.stderr)
        return 1
    moods = styles[args.style]["moods"]
    if args.mood not in moods:
        known = ", ".join(map(repr, moods))
        message = f"unknown mood {args.mood!r} in style {args.style!r}: it holds {known}"
        print(message, file=sys.stderr)
        return 1
    try:
        song, _ = score.load_song(str(Path(args.project) / args.song))
    except ValueError as error:
        print(f"{args.song}: {' '.join(str(error).splitlines())}", file=sys.stderr)
        return 2
    checks = song_checks(song, styles[args.style], moods[args.mood])
    for check, passed, detail in checks:
        print(f"{'ok' if passed else 'FAIL'} {check}: {detail}")
    return 0 if all(passed for _, passed, _ in checks) else 1


if __name__ == "__main__":
    sys.exit(main())
