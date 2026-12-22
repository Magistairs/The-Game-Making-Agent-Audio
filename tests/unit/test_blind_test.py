import base64
import json
import math
import re
import struct
import subprocess
import wave

import blind_test
import tools

# A browser reduced to what the page uses, with an audio clock that the test moves by hand.
# A track lasts as many seconds as it has bytes.
BROWSER = """
const starts = [];
let clock = 0;
globalThis.AudioContext = class {
  get currentTime() { return clock; }
  resume() {}
  decodeAudioData(data) { return Promise.resolve({ duration: data.byteLength }); }
  createBufferSource() {
    const source = { connect() {}, start(at, from) { starts.push([source.buffer.duration, from]); }, stop() { source.stopped = true; } };
    return source;
  }
};
const elements = {};
const checked = {};
globalThis.document = {
  getElementById: (id) => elements[id] ??= { value: "", dataset: { sound: btoa("x".repeat(id.startsWith("playA") ? 10 : 7)) } },
  querySelector: (selector) => checked[selector.match(/pair\\d+/)[0]] ?? null,
};
"""
SCENARIO = """
const settle = () => new Promise((done) => setImmediate(done));
(async () => {
  const result = { atFirst: elements.answers.hidden };
  elements.playA1.onclick(); await settle();
  clock = 4;
  elements.playB1.onclick(); await settle();
  clock = 6;
  elements.playA1.onclick(); await settle();
  clock = 14;  // A is 4 s into its second turn
  elements.playB1.onclick(); await settle();
  result.pressed = [elements.playA1.ariaPressed, elements.playB1.ariaPressed];
  elements.playA2.onclick(); await settle();  // another pair starts from its beginning
  result.starts = starts;
  checked.pair1 = { value: "B" };
  elements.reason1.value = " warmer | less busy ";
  document.oninput();
  result.halfway = [elements.answers.hidden, elements.todo.textContent];
  checked.pair2 = { value: "no preference" };
  document.oninput();
  result.done = elements.answers.hidden;
  result.text = elements.answers.value;
  console.log(JSON.stringify(result));
})();
"""


def tone(path, amplitude, seconds=1):
    with wave.open(str(path), "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(8000)
        audio.writeframes(b"".join(
            struct.pack("<h", round(amplitude * 32767 * math.sin(2 * math.pi * 440 * i / 8000)))
            for i in range(8000 * seconds)
        ))
    return str(path)


def make(tmp_path, name, *options, pairs=2):
    page, key = tmp_path / f"{name}.html", tmp_path / f"{name}.json"
    pair = ["--pair", tone(tmp_path / "plugin-song.wav", 0.5), tone(tmp_path / "bare-song.wav", 0.1)]
    assert blind_test.main(["make", str(page), str(key), *pair * pairs, *options]) == 0
    return page.read_text(encoding="utf-8"), json.loads(key.read_text(encoding="utf-8"))


def sides(key):
    return [pair["A"]["side"] for pair in key["pairs"]]


def test_the_page_and_the_output_hide_the_key(tmp_path, capsys):
    text, key = make(tmp_path, "page")
    printed = "".join(capsys.readouterr())

    assert "://" not in text and re.findall(r'\b(?:src|href)="([^"]*)"', text) == ["data:,"]
    sounds = [base64.b64decode(data) for data in re.findall(r'data-sound="([^"]*)"', text)]
    assert len(sounds) == 4
    for origin in ("plugin", "bare", "song", "without"):
        assert origin not in re.sub(r'data-sound="[^"]*"', "", text) + printed
        assert not any(origin.encode() in sound for sound in sounds)
    assert not re.search(r"\bwith\b", printed)
    for pair in key["pairs"]:
        assert {(side["side"], side["file"]) for side in pair.values()} == {
            ("with", str(tmp_path / "plugin-song.wav")), ("without", str(tmp_path / "bare-song.wav")),
        }


def test_a_seed_repeats_the_order_and_its_absence_leaves_it_random(tmp_path, monkeypatch):
    # The order alone: encoding hundreds of tracks would be slow.
    monkeypatch.setattr(blind_test, "equal_loudness", lambda tracks: [b"1", b"2"])

    assert make(tmp_path, "a", "--seed", "3", pairs=64) == make(tmp_path, "b", "--seed", "3", pairs=64)
    first, second = (sides(make(tmp_path, name, pairs=64)[1]) for name in "cd")
    assert first != second and set(first) == {"with", "without"}


def test_the_page_switches_at_the_same_position_and_its_answers_are_counted(tmp_path, capsys):
    text, key = make(tmp_path, "page")
    script = text.partition("<script>")[2].rpartition("</script>")[0]

    run = subprocess.run([tools.require("node"), "-"], input=BROWSER + script + SCENARIO,
                         capture_output=True, encoding="utf-8")

    assert run.returncode == 0, run.stderr
    result = json.loads(run.stdout)
    # A lasts 10 s and B 7 s: each start is the track and the position it starts from.
    assert result["starts"] == [[10, 0], [7, 4], [10, 6], [7, 4], [10, 0]]
    assert result["pressed"] == ["false", "true"]
    assert result["atFirst"] and result["halfway"] == [True, "Pairs still to answer: 1"]
    assert result["done"] is False

    answers = tmp_path / "answers.txt"
    answers.write_text(result["text"], encoding="utf-8")
    capsys.readouterr()
    assert blind_test.main(["count", str(tmp_path / "page.json"), str(answers)]) == 0
    chosen = key["pairs"][0]["B"]["side"]
    expected = {"with": 0, "without": 0, "no preference": 1, chosen: 1}
    assert capsys.readouterr().out == "".join(f"{side}: {n}\n" for side, n in expected.items())


def test_answers_that_do_not_fit_the_key_are_refused(tmp_path, capsys):
    side = {"A": {"side": "with"}, "B": {"side": "without"}}
    key, answers = tmp_path / "key.json", tmp_path / "answers.txt"
    key.write_text(json.dumps({"test": "abc", "pairs": [side, side]}), encoding="utf-8")

    for text, reason in (
        ("Blind test other\nPair 1: A\nPair 2: B", "not those of this key"),
        ("Blind test abc\nPair 1: A", "each pair from 1 to 2 once"),
        ("Blind test abc\nPair 1: A\nPair 1: B\nPair 2: B", "each pair from 1 to 2 once"),
    ):
        answers.write_text(text, encoding="utf-8")
        assert blind_test.main(["count", str(key), str(answers)]) == 2
        output = capsys.readouterr()
        assert reason in output.err and not output.out


def test_a_missing_or_silent_track_is_named_and_nothing_is_written(tmp_path, capsys):
    good, silent = tone(tmp_path / "good.wav", 0.5), tone(tmp_path / "silent.wav", 0)
    page, key = tmp_path / "page.html", tmp_path / "key.json"

    for bad, reason in ((str(tmp_path / "gone.wav"), "no such file"), (silent, "silent")):
        assert blind_test.main(["make", str(page), str(key), "--pair", good, bad]) == 2
        assert f"{bad}: {reason}" in capsys.readouterr().err
        assert not page.exists() and not key.exists()
