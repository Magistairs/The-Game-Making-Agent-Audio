"""Write a page that repeats one sound at a rising cadence, to choose between candidates by ear.

The page is one HTML file with the sounds embedded. It needs no network.
Exit code: 0 the page is written, 2 it could not be.
"""

import argparse
import base64
import html
import sys
from pathlib import Path
from string import Template

# The content security policy makes the browser refuse any network request.
PAGE = Template("""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" href="data:,">
<title>$title</title>
<style>
:root { color-scheme: light dark; }
body { max-width: 32rem; margin: 0 auto; padding: 1rem; font: 1.1rem/1.4 system-ui, sans-serif; overflow-wrap: anywhere; }
h1 { font-size: 1.4rem; }
fieldset { margin: 0; padding: 0; border: 0; min-width: 0; }
fieldset label { display: flex; align-items: center; gap: .75rem; min-height: 3rem; border-bottom: 1px solid gray; }
input[type=radio] { flex: none; width: 1.4rem; height: 1.4rem; }
#volume { width: 100%; }
button { display: block; width: 100%; min-height: 3.5rem; margin-top: .75rem; font: inherit; }
</style>
</head>
<body>
<h1>$title</h1>
<fieldset>
<legend>Sound to judge</legend>
$sounds
</fieldset>
<p id="cadence"></p>
<button id="play">Play</button>
<button id="speed">Speed up</button>
<button id="reset">Back to the start interval</button>$music
<script>
const START = $start, FASTEST = $fastest;
const STEP = 0.93;       // each play shortens the interval by this factor while speeding up
const LOOKAHEAD_S = 1.5; // longer than the 1 s between the timers of a page in the background
const TICK_MS = 100;

const context = new AudioContext();
const element = (id) => document.getElementById(id);
const choices = [...document.querySelectorAll('input[name="sound"]')];
const sounds = new Map();
let chosen = choices[0];
let interval = START;
let speeding = false;
let timer = null;
// The plays scheduled on the audio clock: when each starts, and the interval that follows it.
let plays = [];

function start(at, gap) {
  const source = context.createBufferSource();
  source.buffer = sounds.get(chosen);
  source.connect(context.destination);
  source.start(at);
  plays.push({ at, gap, source, end: at + source.buffer.duration });
}

// Schedule what is due soon. A play missed by a very late timer is dropped, the next ones keep time.
function fill() {
  const now = context.currentTime;
  let { at, gap } = plays.at(-1);
  while (at + gap < now + LOOKAHEAD_S) {
    at += gap;
    if (speeding) gap = Math.max(FASTEST, gap * STEP);
    if (at >= now) start(at, gap);
  }
  // Forget the ended plays, but never the last one heard: replan() counts from it.
  plays = plays.filter((play, i) => play.end > now || !plays[i + 1] || plays[i + 1].at > now);
  show();
}

// Take back the plays not heard yet, change something, then schedule them again.
function replan(change) {
  if (timer !== null) {
    const now = context.currentTime;
    for (const play of plays) if (play.at > now) play.source.stop();
    plays = plays.filter((play) => play.at <= now);
    interval = plays.at(-1).gap;
  }
  change();
  if (timer !== null) {
    plays.at(-1).gap = interval;
    fill();
  }
  show();
}

function silence() {
  for (const play of plays) play.source.stop();
}

function show() {
  if (timer !== null) {
    const heard = plays.filter((play) => play.at <= context.currentTime);
    if (heard.length) interval = heard.at(-1).gap;
  }
  const limit = interval <= FASTEST ? ", the fastest" : "";
  element("cadence").textContent =
    "Interval: " + interval.toFixed(2) + " s (" + (1 / interval).toFixed(1) + " plays per second" + limit + ")";
  element("play").textContent = timer === null ? "Play" : "Stop";
  element("speed").textContent = speeding ? "Stop speeding up" : "Speed up";
}

element("play").onclick = () => {
  if (timer !== null) {
    show();
    clearInterval(timer);
    timer = null;
    silence();
    plays = [];
  } else if (sounds.has(chosen)) {
    context.resume();
    timer = setInterval(fill, TICK_MS);
    start(context.currentTime, interval);
    fill();
  }
  show();
};
element("speed").onclick = () => replan(() => { speeding = !speeding; });
element("reset").onclick = () => replan(() => { speeding = false; interval = START; });

for (const choice of choices) {
  choice.onchange = () => replan(() => {
    silence();
    chosen = choice;
  });
  const bytes = Uint8Array.from(atob(choice.dataset.sound), (character) => character.charCodeAt(0));
  context.decodeAudioData(bytes.buffer).then(
    (buffer) => {
      sounds.set(choice, buffer);
      choice.disabled = false;
    },
    () => choice.parentElement.append(" (this browser cannot read this file)"),
  );
}
show();

// The optional game music: a loop under the sounds, off when the page opens.
const musicButton = element("music");
if (musicButton) {
  const volume = element("volume");
  const gain = context.createGain();
  gain.connect(context.destination);
  let track = null;
  let loop = null;
  const bytes = Uint8Array.from(atob(musicButton.dataset.music), (character) => character.charCodeAt(0));
  context.decodeAudioData(bytes.buffer).then(
    (buffer) => { track = buffer; musicButton.disabled = false; },
    () => { musicButton.textContent = "Music (this browser cannot read this file)"; },
  );
  volume.oninput = () => { gain.gain.value = Number(volume.value); };
  musicButton.onclick = () => {
    if (loop) {
      loop.stop();
      loop = null;
      musicButton.textContent = "Music: off";
    } else if (track) {
      context.resume();
      gain.gain.value = Number(volume.value);
      loop = context.createBufferSource();
      loop.buffer = track;
      loop.loop = true;
      loop.connect(gain);
      loop.start();
      musicButton.textContent = "Music: on";
    }
  };
}
</script>
</body>
</html>
""")


def sound_row(path, label, checked):
    if not Path(path).is_file():
        raise ValueError(f"{path}: no such file")
    data = base64.b64encode(Path(path).read_bytes()).decode("ascii")
    state = " checked" if checked else ""
    # autocomplete: a reload must not keep another row selected than the one the script starts on.
    return (
        f'<label><input type="radio" name="sound" autocomplete="off" disabled{state} data-sound="{data}">'
        f"<span>{html.escape(label)}</span></label>"
    )


def music_controls(path):
    if not Path(path).is_file():
        raise ValueError(f"{path}: no such file")
    data = base64.b64encode(Path(path).read_bytes()).decode("ascii")
    return (
        f'\n<button id="music" disabled data-music="{data}">Music: off</button>\n'
        '<label>Music volume <input id="volume" type="range" min="0" max="1" step="0.05" value="0.5"></label>'
    )


def page(title, sounds, start, fastest, music=None):
    """The HTML of the page; sounds are (file, label) pairs, the first one is selected."""
    rows = [sound_row(path, label, i == 0) for i, (path, label) in enumerate(sounds)]
    return PAGE.substitute(
        title=html.escape(title), sounds="\n".join(rows), start=start, fastest=fastest,
        music=music_controls(music) if music else "",
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("output", help="HTML page to write")
    parser.add_argument("--title", required=True)
    parser.add_argument(
        "--candidate", nargs=2, action="append", required=True, metavar=("FILE", "LABEL"),
        help="a sound to judge and its label; repeat it for each candidate",
    )
    parser.add_argument("--current", metavar="FILE", help="the sound the game has now, to compare")
    parser.add_argument("--music", metavar="FILE", help="a game music track the user can loop under the sounds")
    parser.add_argument("--start", type=float, required=True, help="seconds between two plays at first")
    parser.add_argument("--fastest", type=float, required=True, help="shortest interval, in seconds")
    args = parser.parse_args(argv)

    # A forgotten output must not overwrite a sound.
    if not args.output.lower().endswith(".html"):
        print(f"{args.output}: the output must be a .html file", file=sys.stderr)
        return 2
    if not 0 < args.fastest <= args.start < float("inf"):
        print("the intervals must be above 0, and --fastest no longer than --start", file=sys.stderr)
        return 2
    sounds = args.candidate + ([[args.current, "Current sound"]] if args.current else [])
    try:
        Path(args.output).write_text(page(args.title, sounds, args.start, args.fastest, args.music), encoding="utf-8")
    except (ValueError, OSError) as error:
        print(error, file=sys.stderr)
        return 2
    print(f"{args.output}: {len(sounds)} sound(s) embedded")
    return 0


if __name__ == "__main__":
    sys.exit(main())
