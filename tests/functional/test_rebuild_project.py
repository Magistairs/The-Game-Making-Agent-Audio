"""rebuild.py on a sample project: an effect from a recipe, a loop and a piece, with the real tools."""

import shutil

import measure
import rebuild
import sfx_plinkfx
import tools
from test_sample_project import render_loop, require_tools


def test_a_project_is_the_same_until_its_recipe_is_edited(tmp_path, capsys):
    fluid = require_tools(tmp_path)
    recipe = tmp_path / "audio" / "sfx" / "clash.json"
    recipe.parent.mkdir(parents=True)
    shutil.copy(tools.PLUGIN_ROOT / "examples" / "sfx" / "sword-clash.json", recipe)
    assert sfx_plinkfx.main([str(tmp_path), "audio/sfx/clash.json", "--category", "impact"]) == 0
    render_loop(tmp_path, fluid)
    render_loop(tmp_path, fluid, output="assets/audio/piece.ogg", flags=["--piece"])
    loop, piece = (tmp_path / "assets" / "audio" / name for name in ("loop.ogg", "piece.ogg"))
    assert measure.main([str(piece), "--category", "music"]) == 0
    targets = measure.load_targets()
    lengths = [measure.measure(file, False, targets)[0]["duration"] for file in (loop, piece)]
    assert lengths[1] > lengths[0]  # the same song, and what rings after it
    capsys.readouterr()

    assert rebuild.main([str(tmp_path), "--check"]) == 0
    assert capsys.readouterr().out.splitlines() == [
        f"assets/audio/{name}: same" for name in ("clash.ogg", "clash.wav", "loop.ogg", "piece.ogg")
    ]

    recipe.write_text(recipe.read_text().replace('"freq":1180', '"freq":880'))

    assert rebuild.main([str(tmp_path), "--check"]) == 1
    lines = capsys.readouterr().out.splitlines()
    assert [line.split(" (")[0] for line in lines] == [
        "assets/audio/clash.ogg: changed",
        "assets/audio/clash.wav: changed",
        "assets/audio/loop.ogg: same",
        "assets/audio/piece.ogg: same",
    ]
