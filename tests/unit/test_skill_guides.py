"""The skills name scripts the plugin ships; the audio guides name those that do their checks."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GUIDES = ROOT / "skills" / "audio"


def test_every_script_named_in_a_skill_exists():
    named = {
        (file.relative_to(ROOT).as_posix(), script)
        for file in (ROOT / "skills").rglob("*.md")
        for script in re.findall(r"\bscripts/(\w+\.py)\b", file.read_text(encoding="utf-8"))
    }

    assert named
    assert [pair for pair in sorted(named) if not (ROOT / "scripts" / pair[1]).is_file()] == []


def test_audio_guides_name_the_scripts_with_options_they_accept():
    for guide, script, options in [
        ("mixing.md", "measure.py", ["--all"]),
        ("music.md", "measure.py", ["--category", "--loop"]),
        ("sound-design.md", "listening_page.py", ["--candidate", "--music", "--fastest"]),
    ]:
        text = (GUIDES / guide).read_text(encoding="utf-8")
        source = (ROOT / "scripts" / script).read_text(encoding="utf-8")
        assert f"scripts/{script}" in text, guide
        for option in options:
            assert option in text and f'"{option}"' in source, (guide, option)


def test_audio_guides_point_to_no_document_the_plugin_does_not_ship():
    for guide in GUIDES.glob("*.md"):
        text = guide.read_text(encoding="utf-8")
        for pointer in ("design doc", "pipeline guidance", "saves guidance"):
            assert pointer not in text, (guide.name, pointer)
        for link in re.findall(r"\]\(([^)#]+\.md)\)", text):
            assert (GUIDES / link).is_file(), (guide.name, link)
