"""The committed examples are the models agents copy: they must still load and be licensed."""

import json
import runpy
from pathlib import Path

import pytest

import licences
import score

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
ENTRIES = json.loads((EXAMPLES / "audio-licences.json").read_text(encoding="utf-8"))["files"]

@pytest.mark.parametrize(
    "path",
    sorted(EXAMPLES.rglob("*.py")),
    ids=lambda path: path.relative_to(EXAMPLES).as_posix(),
)
def test_example_song_renders_to_midi(path, tmp_path):
    module = runpy.run_path(str(path))
    score.render(module["SONG"]).save(tmp_path / "song.mid")
    if "LAYERS" in module:
        score.check_layers(module["LAYERS"], module["SONG"]["instruments"])


@pytest.mark.parametrize("path", sorted((EXAMPLES / "sfx").glob("*.json")), ids=lambda path: path.name)
def test_example_recipe_has_layers_and_a_rendered_sound(path):
    assert json.loads(path.read_text(encoding="utf-8"))["layers"]
    assert (EXAMPLES / f"{path.stem}.ogg").is_file()


def test_every_example_ogg_has_a_licence():
    licences = {entry["path"]: entry.get("licence", "").strip() for entry in ENTRIES}
    audio = [path.relative_to(EXAMPLES).as_posix() for path in EXAMPLES.rglob("*.ogg")]

    assert [path for path in sorted(audio) if not licences.get(path)] == []


@pytest.mark.parametrize("entry", ENTRIES, ids=lambda entry: entry["path"])
def test_example_licence_entry_points_to_existing_files(entry):
    # An installed SoundFont is listed by file name only and never committed (docs/licence-manifest.md).
    if entry["kind"] != "soundfont":
        assert (EXAMPLES / entry["path"]).is_file()
    if licences.is_project_file(entry["source"]):
        assert (EXAMPLES / entry["source"]).is_file()
