"""Every process has a complete sheet (see docs/process-sheet.md)."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIELDS = (
    "Run mode",
    "Cost and API keys",
    "Output licence",
    "Styles covered",
    "Output check",
)
# Skills that produce no audio.
NOT_PROCESSES = {"audio", "setup"}


def sheet_problems(skills_dir):
    problems = []
    for process in sorted(p for p in skills_dir.iterdir() if p.is_dir() and p.name not in NOT_PROCESSES):
        sheet = process / "sheet.md"
        if not sheet.is_file():
            problems.append(f"{process.name}: no sheet.md")
            continue
        text = re.sub(r"<!--.*?-->", "", sheet.read_text(encoding="utf-8"), flags=re.S)
        parts = re.split(r"^## +(.+?)[ \t]*$", text, flags=re.M)
        values = dict(zip(parts[1::2], (body.strip() for body in parts[2::2])))
        problems += [f"{process.name}: empty field '{f}'" for f in FIELDS if not values.get(f)]
    return problems


def test_every_process_has_a_complete_sheet():
    assert sheet_problems(ROOT / "skills") == []


def test_check_fails_on_a_missing_sheet_or_empty_field(tmp_path):
    full = "".join(f"## {field}\n\nvalue\n\n" for field in FIELDS)
    sheets = {
        "complete": full,
        "blank": full.replace("## Output licence\n\nvalue", "## Output licence\n\n<!-- todo -->"),
        "no-sheet": None,
    }
    for name, content in sheets.items():
        (tmp_path / name).mkdir()
        if content is not None:
            (tmp_path / name / "sheet.md").write_text(content, encoding="utf-8")

    assert sheet_problems(tmp_path) == [
        "blank: empty field 'Output licence'",
        "no-sheet: no sheet.md",
    ]
