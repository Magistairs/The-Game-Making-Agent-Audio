"""sfx_layers.py with the real ffmpeg: an excerpt, a sound mixed from it, and its rebuild."""

import json
import subprocess

import pytest

import licences
import rebuild
import sfx_layers
import tools

RECIPE = {
    "duration": 0.5,
    "drive_db": 4,
    "layers": [
        {"type": "recording", "file": "audio/recordings/burst.wav", "rate": 0.8, "lowpass": 3000, "decay": 0.06},
        {"type": "thump", "from": 180, "to": 70, "decay": 0.07, "delay": 0.003, "gain_db": -6},
        {"type": "noise", "highpass": 200, "lowpass": 1200, "rise": 0.02, "decay": 0.15, "gain_db": -9},
    ],
}


def test_a_layered_sound_is_made_the_same_twice_and_rebuilt(tmp_path, capsys):
    try:
        ffmpeg = tools.require("ffmpeg")
    except tools.MissingTool as error:
        pytest.skip(str(error))
    project = tmp_path / "game"
    project.mkdir()
    # A "recording" brought by the user: two seconds of noise, the burst starts at 0.5 s.
    brought = tmp_path / "brought.wav"
    source = "anoisesrc=c=white:r=44100:a=0.5:seed=3,volume='if(lt(t,0.5),0,exp(-(t-0.5)/0.2))':eval=frame"
    subprocess.run([ffmpeg, "-v", "error", "-f", "lavfi", "-t", "2", "-i", source, str(brought)], check=True)
    cut = ["excerpt", str(project), str(brought), "burst", "--start", "0.49", "--length", "1"]
    stated = tmp_path / "credits.json"
    stated.write_text(json.dumps({"source": "made for this test", "licence": "CC0-1.0"}), encoding="utf-8")
    assert sfx_layers.main(cut + ["--credits", str(stated)]) == 0
    recipe = project / "audio" / "sfx" / "boom.layers.json"
    recipe.parent.mkdir()
    recipe.write_text(json.dumps(RECIPE), encoding="utf-8")
    render = ["render", str(project), "audio/sfx/boom.layers.json", "--category", "impact"]

    assert sfx_layers.main(render) == 0
    first = {name: (project / "assets" / "audio" / name).read_bytes() for name in ("boom.wav", "boom.ogg")}
    assert sfx_layers.main(render) == 0

    for name, content in first.items():
        assert (project / "assets" / "audio" / name).read_bytes() == content
    assert licences.check(project) == []
    capsys.readouterr()
    assert rebuild.main([str(project), "--check"]) == 0
    assert capsys.readouterr().out.splitlines() == ["assets/audio/boom.ogg: same", "assets/audio/boom.wav: same"]

    recipe.write_text(json.dumps({**RECIPE, "drive_db": 0}), encoding="utf-8")

    assert rebuild.main([str(project), "--check"]) == 1
