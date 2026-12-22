"""Compare tracks made with and without the plugin, without knowing which is which.

`make` writes one HTML page with the pairs at equal loudness, and the key in a separate file.
`count` reads the key and the answers copied from the page. Protocol: docs/blind-test.md.
Exit code: 0 done, 2 it could not be.
"""

import argparse
import base64
import hashlib
import json
import random
import re
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path
from string import Template

import measure
import tools

# ebur128 gives this loudness to silence, and to a file too short to measure.
SILENCE_LUFS = -70.0
# The AAC encoder can move the true peak a little: stay this far under the limit before encoding.
ENCODING_MARGIN_DB = 1.0
NO_PREFERENCE = "no preference"

# The content security policy makes the browser refuse any network request.
PAGE = Template("""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" href="data:,">
<title>Blind test</title>
<style>
:root { color-scheme: light dark; }
body { max-width: 32rem; margin: 0 auto; padding: 1rem; font: 1.1rem/1.4 system-ui, sans-serif; }
h1 { font-size: 1.4rem; }
h2 { font-size: 1.2rem; margin: 2rem 0 .5rem; }
.sides { display: flex; gap: .5rem; }
button { flex: 1; min-height: 3.5rem; font: inherit; }
button[aria-pressed=true] { font-weight: bold; outline: 3px solid; }
fieldset { margin: .75rem 0; padding: 0; border: 0; min-width: 0; }
fieldset label { display: flex; align-items: center; gap: .75rem; min-height: 3rem; border-bottom: 1px solid gray; }
input[type=radio] { flex: none; width: 1.4rem; height: 1.4rem; }
input[type=text], textarea { box-sizing: border-box; width: 100%; min-height: 3rem; font: inherit; }
</style>
</head>
<body>
<h1>Blind test</h1>
<p>Press A, then B: the music goes on from the same position. Tracks repeat until you press Stop.</p>
$pairs
<h2>Your answers</h2>
<p id="todo"></p>
<textarea id="answers" rows="$rows" readonly hidden aria-label="Answers to copy"></textarea>
<script>
const PAIRS = $count, TEST = "$test";

const context = new AudioContext();
const element = (id) => document.getElementById(id);
// Only one pair is kept decoded: a phone has not the memory for all of them.
let loaded = { pair: null, sounds: null };
let playing = null; // what is heard: its pair, side and source, and the position it started from
let presses = 0;

function decode(button) {
  const bytes = Uint8Array.from(atob(button.dataset.sound), (character) => character.charCodeAt(0));
  return context.decodeAudioData(bytes.buffer);
}

function stop() {
  if (!playing) return;
  playing.source.stop();
  element("play" + playing.side + playing.pair).ariaPressed = "false";
  playing = null;
}

async function play(pair, side) {
  const press = ++presses;
  context.resume();
  if (loaded.pair !== pair) {
    stop();
    loaded = { pair, sounds: Promise.all([decode(element("playA" + pair)), decode(element("playB" + pair))]) };
  }
  let sounds;
  try {
    sounds = await loaded.sounds;
  } catch {
    element("error" + pair).textContent = "This browser cannot read these tracks.";
    return;
  }
  if (press !== presses) return; // another button was pressed while the tracks were decoded
  const buffer = sounds[side === "A" ? 0 : 1];
  const now = context.currentTime;
  let position = 0;
  if (playing) position = (playing.from + now - playing.at) % playing.source.buffer.duration % buffer.duration;
  stop();
  const source = context.createBufferSource();
  source.buffer = buffer;
  source.loop = true;
  source.connect(context.destination);
  source.start(now, position);
  playing = { pair, side, source, at: now, from: position };
  element("play" + side + pair).ariaPressed = "true";
}

function update() {
  const lines = ["Blind test " + TEST];
  let missing = 0;
  for (let pair = 1; pair <= PAIRS; pair++) {
    const choice = document.querySelector('input[name="pair' + pair + '"]:checked');
    const reason = element("reason" + pair).value.trim();
    if (!choice) missing++;
    else lines.push("Pair " + pair + ": " + choice.value + (reason ? " | " + reason : ""));
  }
  element("todo").textContent = missing ? "Pairs still to answer: " + missing : "Copy this text:";
  element("answers").hidden = missing > 0;
  element("answers").value = lines.join("\\n");
}

for (let pair = 1; pair <= PAIRS; pair++) {
  for (const side of ["A", "B"]) element("play" + side + pair).onclick = () => play(pair, side);
  element("stop" + pair).onclick = () => { presses++; stop(); };
}
element("answers").onfocus = () => element("answers").select();
document.oninput = update;
update();
</script>
</body>
</html>
""")


def run_ffmpeg(source, options, output):
    command = [tools.require("ffmpeg"), "-nostdin", "-v", "error", "-i", "file:" + str(source)]
    result = subprocess.run(
        [*command, *options, str(output)], capture_output=True, encoding="utf-8", errors="replace"
    )
    if result.returncode:
        raise ValueError(f"ffmpeg cannot convert {source}:\n{result.stderr.strip()}")


def level(track, wav):
    """Decode the track to `wav`; return its integrated loudness and its true peak.

    Always in stereo: a browser plays a mono file 3 LU louder than it measures.
    """
    if not Path(track).is_file():
        raise ValueError(f"{track}: no such file")
    run_ffmpeg(track, ["-map", "0:a:0", "-ar", "44100", "-ac", "2", "-c:a", "pcm_f32le"], wav)
    summary = measure.run_ffmpeg(wav).rsplit("Summary:", 1)[1]
    loudness = measure.ebur128_value(summary, r"\bI:")
    if not loudness > SILENCE_LUFS:
        raise ValueError(f"{track}: silent, or too short to have a loudness")
    return loudness, measure.ebur128_value(summary, r"True peak:\s+Peak:")


def equal_loudness(tracks):
    """The tracks as M4A bytes without metadata, at the loudness of the quietest one.

    They are only ever lowered: all of them a little more when a peak would pass the limit.
    """
    with tempfile.TemporaryDirectory() as folder:
        wavs = [Path(folder) / f"{i}.wav" for i in range(len(tracks))]
        levels = [level(track, wav) for track, wav in zip(tracks, wavs)]
        highest = measure.MAX_TRUE_PEAK_DBTP - ENCODING_MARGIN_DB
        target = min(loudness - max(0, peak - highest) for loudness, peak in levels)
        sounds = []
        for wav, (loudness, _) in zip(wavs, levels):
            m4a = wav.with_suffix(".m4a")
            # M4A: some phones cannot read OGG.
            options = ["-af", f"volume={target - loudness:.2f}dB", "-map_metadata", "-1"]
            run_ffmpeg(wav, [*options, "-c:a", "aac", "-b:a", "256k"], m4a)
            sounds.append(m4a.read_bytes())
        return sounds


def section(number, sounds):
    a, b = (base64.b64encode(sound).decode("ascii") for sound in sounds)
    choices = "\n".join(
        f'<label><input type="radio" name="pair{number}" autocomplete="off" value="{value}">{text}</label>'
        for value, text in (("A", "A is better"), ("B", "B is better"), (NO_PREFERENCE, "No preference"))
    )
    return f"""<h2>Pair {number}</h2>
<div class="sides">
<button id="playA{number}" aria-pressed="false" data-sound="{a}">A</button>
<button id="playB{number}" aria-pressed="false" data-sound="{b}">B</button>
<button id="stop{number}">Stop</button>
</div>
<p id="error{number}"></p>
<fieldset>
{choices}
</fieldset>
<input type="text" id="reason{number}" autocomplete="off" maxlength="200" placeholder="Why, in a few words" aria-label="Reason for pair {number}">"""


def make(pairs, seed=None):
    """The HTML of the page and its key, for (with, without) pairs of files."""
    rng = random.Random(seed)
    sections, key, digest = [], [], hashlib.sha256()
    for number, tracks in enumerate(pairs, 1):
        sides = list(zip(("with", "without"), tracks, equal_loudness(tracks)))
        if rng.random() < 0.5:
            sides.reverse()
        sections.append(section(number, [sound for _, _, sound in sides]))
        key.append({name: {"side": side, "file": track} for name, (side, track, _) in zip("AB", sides)})
        for _, _, sound in sides:
            digest.update(sound)
    # Ties the answers to their key: it comes from what the page holds, so it reveals nothing.
    test = digest.hexdigest()[:8]
    text = PAGE.substitute(pairs="\n".join(sections), count=len(pairs), rows=len(pairs) + 2, test=test)
    return text, {"test": test, "pairs": key}


def count(key, answers):
    """How many pairs went to each side, from the text copied from the page."""
    if f"Blind test {key['test']}" not in map(str.strip, answers.splitlines()):
        raise ValueError(f"the answers are not those of this key: no line 'Blind test {key['test']}'")
    found = re.findall(rf"^\s*Pair (\d+): (A|B|{NO_PREFERENCE})\s*(?:\|.*)?$", answers, re.MULTILINE)
    numbers = sorted(int(number) for number, _ in found)
    if numbers != list(range(1, len(key["pairs"]) + 1)):
        raise ValueError(f"the answers must hold each pair from 1 to {len(key['pairs'])} once, found {numbers}")
    return Counter(
        choice if choice == NO_PREFERENCE else key["pairs"][int(number) - 1][choice]["side"]
        for number, choice in found
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    maker = commands.add_parser("make", help="write the page and its key")
    maker.add_argument("page", help="HTML page to write")
    maker.add_argument("key", help="JSON file to write, that says which side is which")
    maker.add_argument(
        "--pair", nargs=2, action="append", required=True, metavar=("WITH", "WITHOUT"),
        help="the track made with the plugin, then the one made without; repeat it for each pair",
    )
    maker.add_argument("--seed", type=int, help="always the same order; without it the order is random")
    counter = commands.add_parser("count", help="count the answers")
    counter.add_argument("key", help="JSON file written by make")
    counter.add_argument("answers", help="text file with the answers copied from the page")
    args = parser.parse_args(argv)

    try:
        if args.command == "make":
            # A forgotten argument must not overwrite a track.
            for path, suffix in ((args.page, ".html"), (args.key, ".json")):
                if not path.lower().endswith(suffix):
                    raise ValueError(f"{path}: must be a {suffix} file")
            text, key = make(args.pair, args.seed)
            Path(args.key).write_text(json.dumps(key, indent=2) + "\n", encoding="utf-8")
            Path(args.page).write_text(text, encoding="utf-8")
            print(f"{args.page}: {len(args.pair)} pair(s). Do not open {args.key} before you have answered.")
        else:
            key = json.loads(Path(args.key).read_text(encoding="utf-8"))
            result = count(key, Path(args.answers).read_text(encoding="utf-8-sig"))
            for side in ("with", "without", NO_PREFERENCE):
                print(f"{side}: {result[side]}")
    except (tools.MissingTool, ValueError, OSError) as error:
        print(error, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
