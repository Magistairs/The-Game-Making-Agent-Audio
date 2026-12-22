import base64
import json
import re
import subprocess

import listening_page
import tools

# A browser reduced to what the page uses, with an audio clock that the test moves by hand.
BROWSER = """
const starts = [];
let tick = null;
let clock = 0;
globalThis.AudioContext = class {
  get currentTime() { return clock; }
  resume() {}
  decodeAudioData() { return Promise.resolve({ duration: 0.1 }); }
  createBufferSource() {
    const play = { connect() {}, start(at) { play.at = at; starts.push(play); }, stop() { play.stopped = true; if (play.at > clock) play.cancelled = true; } };
    return play;
  }
};
globalThis.setInterval = (callback) => { tick = callback; return 1; };
globalThis.clearInterval = () => { tick = null; };
const elements = { play: {}, speed: {}, reset: {}, cadence: {} };
const choice = { dataset: { sound: "" } };
globalThis.document = {
  getElementById: (id) => elements[id],
  // Any selector but the sound radios also catches the volume slider, as a loose "input" would.
  querySelectorAll: (selector) => selector === 'input[name="sound"]' ? [choice] : [choice, elements.volume].filter(Boolean),
};
"""
MUSIC = """
elements.music = { dataset: { music: "" }, disabled: true, textContent: "Music: off" };
elements.volume = { value: "0.5" };
globalThis.AudioContext.prototype.createGain = () => ({ connect() {}, gain: {} });
"""
MUSIC_SCENARIO = """
setImmediate(() => {
  const loops = () => starts.filter((play) => play.loop);
  const result = { enabled: !elements.music.disabled, loopsAtOpen: loops().length };
  elements.music.onclick();
  elements.play.onclick();
  result.on = [elements.music.textContent, loops().length];
  clock = 1;
  tick();
  result.sounds = starts.filter((play) => !play.loop).length > 1;
  elements.music.onclick();
  result.off = [elements.music.textContent, loops()[0].stopped];
  console.log(JSON.stringify(result));
});
"""
SCENARIO = """
setImmediate(() => {
  const run = (until, step) => { while (clock < until) { clock += step; tick(); } };
  const heard = (from) => starts.filter((play) => !play.cancelled && play.at >= from).map((play) => play.at);
  const result = {};
  elements.play.onclick();
  run(6, 1);  // a timer that comes once a second, for an interval of 0.5 s
  result.late = heard(0).filter((at) => at <= 6);
  run(14, 4);  // too late for the plays in between
  elements.speed.onclick();
  result.speeding = elements.speed.textContent;
  const from = clock;
  run(clock + 10, 0.1);
  result.faster = heard(from).filter((at) => at <= clock);
  result.atFastest = elements.cadence.textContent;
  elements.reset.onclick();
  result.afterReset = [elements.speed.textContent, elements.cadence.textContent];
  elements.play.onclick();
  result.stopped = [tick, heard(clock + 0.001).length];
  console.log(JSON.stringify(result));
});
"""


def build(tmp_path, *labels, current=False):
    args = [str(tmp_path / "page.html"), "--title", "Shot <1>", "--start", "0.5", "--fastest", "0.25"]
    for i, label in enumerate(labels):
        (tmp_path / f"{i}.wav").write_bytes(b"sound %d" % i)
        args += ["--candidate", str(tmp_path / f"{i}.wav"), label]
    if current:
        (tmp_path / "now.ogg").write_bytes(b"current")
        args += ["--current", str(tmp_path / "now.ogg")]
    assert listening_page.main(args) == 0
    return (tmp_path / "page.html").read_text(encoding="utf-8")


def page_script(text):
    """The script of the page: the text between its only pair of script tags."""
    before, tag, rest = text.partition("<script>")
    script, end, _ = rest.rpartition("</script>")
    assert tag and end and "<script" not in script
    return script


def test_the_page_embeds_every_sound_and_loads_nothing(tmp_path):
    text = build(tmp_path, "A", "B", current=True)

    embedded = re.findall(r'data-sound="([^"]*)"', text)
    assert [base64.b64decode(data) for data in embedded] == [b"sound 0", b"sound 1", b"current"]
    assert "://" not in text
    assert re.findall(r'\b(?:src|href)="([^"]*)"', text) == ["data:,"]


def test_the_music_is_an_optional_track_that_is_off_when_the_page_opens(tmp_path):
    without = build(tmp_path, "A")
    (tmp_path / "theme.ogg").write_bytes(b"theme")
    args = [str(tmp_path / "m.html"), "--title", "T", "--candidate", str(tmp_path / "0.wav"), "A",
            "--music", str(tmp_path / "theme.ogg"), "--start", "0.5", "--fastest", "0.25"]
    assert listening_page.main(args) == 0
    text = (tmp_path / "m.html").read_text(encoding="utf-8")

    assert 'id="music"' not in without and "data-music" not in without
    music = re.search(r'<button id="music"([^>]*)>Music: off</button>', text)
    assert base64.b64decode(re.search(r'data-music="([^"]*)"', music.group(1)).group(1)) == b"theme"
    assert "disabled" in music.group(1) and 'id="volume"' in text
    assert "://" not in text

    script = page_script(text)
    run = subprocess.run([tools.require("node"), "-"], input=BROWSER + MUSIC + script + MUSIC_SCENARIO,
                         capture_output=True, encoding="utf-8")
    assert run.returncode == 0, run.stderr
    result = json.loads(run.stdout)
    assert result["enabled"] and result["loopsAtOpen"] == 0
    assert result["on"] == ["Music: on", 1] and result["sounds"]
    assert result["off"] == ["Music: off", True]


def test_a_missing_music_file_is_named_and_nothing_is_written(tmp_path, capsys):
    build(tmp_path, "A")
    page, missing = tmp_path / "m.html", tmp_path / "gone.ogg"

    args = [str(page), "--title", "T", "--candidate", str(tmp_path / "0.wav"), "A",
            "--music", str(missing), "--start", "1", "--fastest", "1"]
    assert listening_page.main(args) == 2

    assert str(missing) in capsys.readouterr().err
    assert not page.exists()


def test_the_title_and_the_labels_are_escaped(tmp_path):
    text = build(tmp_path, '<b onclick="x">&')

    assert "<span>&lt;b onclick=&quot;x&quot;&gt;&amp;</span>" in text
    assert text.count("Shot &lt;1&gt;") == 2 and "Shot <1>" not in text


def test_a_missing_sound_is_named_and_nothing_is_written(tmp_path, capsys):
    page, missing = tmp_path / "page.html", tmp_path / "gone.wav"

    args = [str(page), "--title", "T", "--candidate", str(missing), "A", "--start", "1", "--fastest", "1"]
    assert listening_page.main(args) == 2

    assert str(missing) in capsys.readouterr().err
    assert not page.exists()


def test_the_cadence_follows_the_audio_clock(tmp_path):
    script = page_script(build(tmp_path, "A"))
    code = BROWSER + script + SCENARIO

    run = subprocess.run([tools.require("node"), "-"], input=code, capture_output=True, encoding="utf-8")

    assert run.returncode == 0, run.stderr
    result = json.loads(run.stdout)
    assert result["late"] == [i / 2 for i in range(13)]  # nothing missed, nothing moved
    assert result["speeding"] == "Stop speeding up"
    gaps = [b - a for a, b in zip(result["faster"], result["faster"][1:])]
    assert all(b <= a + 1e-9 for a, b in zip(gaps, gaps[1:])) and abs(gaps[-1] - 0.25) < 1e-9
    assert result["atFastest"] == "Interval: 0.25 s (4.0 plays per second, the fastest)"
    assert result["afterReset"] == ["Speed up", "Interval: 0.50 s (2.0 plays per second)"]
    assert result["stopped"] == [None, 0]
