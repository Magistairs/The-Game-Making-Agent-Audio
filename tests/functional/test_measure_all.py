"""measure.py --all on a sample project, with the real ffmpeg."""

import array
import math
import wave

import audio_files
import measure
import tools

RATE = 48000
# A 1 kHz mono sine of amplitude a measures 20*log10(a) - 3 LUFS.
ON_TARGET = 10 ** ((measure.load_targets()["categories"]["music"]["loudness_lufs"] + 3.01) / 20)


def write_wav(path, amplitude):
    values = (amplitude * math.sin(2 * math.pi * 1000 * i / RATE) for i in range(2 * RATE))
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes(array.array("h", (round(v * 32767) for v in values)).tobytes())


def test_a_louder_file_is_reported_as_outlier(tmp_path, capsys):
    tools.require("ffmpeg")
    for name, amplitude in (("a.wav", ON_TARGET), ("b.wav", ON_TARGET), ("loud.wav", 2 * ON_TARGET)):
        write_wav(tmp_path / name, amplitude)
        audio_files.add(tmp_path, name, "music", "test", category="music")

    assert measure.main(["--all", str(tmp_path)]) == 1

    assert capsys.readouterr().out.splitlines()[-1].endswith("outlier: loud.wav")
