"""The two sides of each pair of a blind test page, measured with the real ffmpeg."""

import base64
import re
import subprocess

import blind_test
import measure
import tools


def track(path, source, channels):
    """A 6 s track that names its origin in its metadata."""
    command = [tools.require("ffmpeg"), "-v", "error", "-f", "lavfi", "-t", "6", "-i", source]
    command += ["-ac", channels, "-metadata", "title=ORIGIN", "-metadata", "artist=ORIGIN", str(path)]
    subprocess.run(command, check=True)
    return path


def test_the_sides_of_a_pair_have_one_loudness_and_no_origin(tmp_path):
    files = [
        track(tmp_path / "loud.ogg", "anoisesrc=color=pink:amplitude=0.6:seed=1", "2"),
        track(tmp_path / "mono.wav", "anoisesrc=color=pink:amplitude=0.1:seed=2", "1"),
        # The quieter one has the higher peak: both must go down for it.
        track(tmp_path / "steady.wav", "aevalsrc=0.8*sin(880*PI*t):s=44100", "2"),
        track(tmp_path / "peaks.wav", "aevalsrc=if(lt(mod(t\\,0.5)\\,0.02)\\,1\\,0.05)*sin(880*PI*t):s=44100", "2"),
    ]
    before = [file.read_bytes() for file in files]
    page = tmp_path / "page.html"
    loud, mono, steady, peaks = map(str, files)

    assert blind_test.main(
        ["make", str(page), str(tmp_path / "key.json"), "--pair", loud, mono, "--pair", steady, peaks]
    ) == 0

    assert [file.read_bytes() for file in files] == before
    sounds = []
    for i, data in enumerate(re.findall(r'data-sound="([^"]*)"', page.read_text(encoding="utf-8"))):
        sound = tmp_path / f"side{i}.m4a"
        sound.write_bytes(base64.b64decode(data))
        assert b"ORIGIN" not in sound.read_bytes()
        result, _ = measure.measure(sound, False, measure.load_targets())
        assert result["true peak"] <= measure.MAX_TRUE_PEAK_DBTP
        sounds.append(result["integrated loudness"])
    assert len(sounds) == 4
    assert abs(sounds[0] - sounds[1]) <= 0.5
    assert abs(sounds[2] - sounds[3]) <= 0.5
