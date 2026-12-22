import pytest

import lint_score


def lint(folder, instruments, patterns, form=("a",), options=(), more=None):
    song = {
        "tempo": 120,
        "key": "Am",
        "instruments": instruments,
        "sections": {"a": patterns, **(more or {})},
        "form": list(form),
    }
    path = folder / "song.py"
    path.write_text(f"SONG = {song!r}")
    return lint_score.main([str(path), *options])


def test_a_clean_song_has_no_finding(tmp_path, capsys):
    # The drum kit is no pitch: its low hits together are neither out of key nor a low chord.
    # A root and its fifth under C3 (power chord) are no low chord either.
    patterns = {
        "lead": [("A4", 1, 90), (("C5", "E5"), 1), ("B4", 2)],
        "bass": [(("A1", "E2"), 2), ("E2", 2)],
        "drums": [(("kick", "low_tom"), 2), (("rimshot", "clap"), 2)],
    }

    assert lint(tmp_path, {"lead": 73, "bass": 33, "drums": {"kit": 0}}, patterns) == 0
    assert capsys.readouterr().out == ""


def test_one_varied_instrument_clears_flat_velocity(tmp_path, capsys):
    patterns = {
        "lead": [("A4", 0.125, 90)] + [("A4", 0.125)] * 32,
        "pad": [("A4", 0.125)] * 33,
    }

    assert lint(tmp_path, {"lead": 73, "pad": 89}, patterns) == 0
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize(
    "instruments, patterns, form, finding",
    [
        pytest.param(
            {"lead": 73},
            {"lead": [("A4", 1), ("C#5", 1), ("B4", 2)]},
            ["a"],
            "out of key: 25 % of the note time of `lead` is outside A minor (section a)",
            id="out of key",
        ),
        pytest.param(
            # The varied drum kit does not count.
            {"lead": 73, "pad": {"program": 89, "velocity": 70}, "drums": {"kit": 0}},
            {
                "lead": [("A4", 0.125)] * 33,
                "pad": [("A4", 0.125)] * 33,
                "drums": [("kick", 4, 100), ("kick", 0.125)],
            },
            ["a"],
            "flat velocity: every instrument with more than 32 notes has one single velocity: "
            "`lead` (33 notes at 80), `pad` (33 notes at 70) (section a)",
            id="flat velocity",
        ),
        pytest.param(
            {"bass": 33},
            {"bass": [(("E2", "G2", "B2"), 2), (("A1", "C2"), 2)]},  # a triad, a third
            ["a", "a"],  # a section played twice is still one line
            "low chords: `bass` has notes together under C3 in 4 of its chords (section a)",
            id="low chords",
        ),
        pytest.param(
            {"lead": 73, "pad": 89},
            {"lead": [("A4", 4)], "pad": [(None, 4)]},
            ["a"],
            "unused instrument: `pad` plays no note in any section of the form",
            id="unused instrument",
        ),
        pytest.param(
            # 16 equal bars: above the limit of the lead, at the one of the drum kit.
            {"lead": 73, "drums": {"kit": 0}},
            {"lead": [("A4", 4)], "drums": [("kick", 4)]},
            ["a"] * 16,
            "repeat: `lead` plays the same bar 16 times in a row, bars 1 to 16 (section a)",
            id="repeat",
        ),
        pytest.param(
            # 30 % of the note time at or above G5: the limit is a quarter.
            {"lead": 73},
            {"lead": [("A4", 2), ("C5", 0.5), ("E5", 0.5), ("G5", 1), ("A5", 0.5), ("E5", 0.5)]},
            ["a", "a"],
            "high register: 30 % of the note time of `lead` is at or above G5 (section a)",
            id="high register",
        ),
    ],
)
def test_a_fault_is_one_line(tmp_path, capsys, instruments, patterns, form, finding):
    assert lint(tmp_path, instruments, patterns, form) == 1
    assert capsys.readouterr().out.splitlines() == [finding]

    assert lint(tmp_path, instruments, patterns, form, ["--report"]) == 0
    assert capsys.readouterr().out.splitlines() == [finding]


@pytest.mark.parametrize(
    "form, findings",
    [
        # A rest of 2 bars is a break.
        (["a", "b", "b", "a"], []),
        (
            ["a", "b", "b", "b", "a", "b", "b", "b"],
            [
                "silent drums: `drums` plays nothing for 3 bars in a row, bars 2 to 4 (section b)",
                "silent drums: `drums` plays nothing for 3 bars in a row, bars 6 to 8 (section b)",
            ],
        ),
        # The song loops: 2 silent bars at its end and 2 at its start are one rest of 4 bars.
        (
            ["b", "b", "a", "a", "b", "b"],
            [
                "silent drums: `drums` plays nothing for 4 bars in a row across the loop point, "
                "bars 5 to 6 then 1 to 2 (section b)"
            ],
        ),
        (["b", "a", "a", "b"], []),
    ],
)
def test_a_drum_kit_that_rests_longer_than_a_break_is_reported(tmp_path, capsys, form, findings):
    instruments = {"lead": 73, "drums": {"kit": 0}}
    played = {"lead": [("A4", 1, 90), ("C5", 1), ("B4", 2)], "drums": [("kick", 2), ("snare", 2)]}
    rest = {"b": {"lead": [("E4", 1, 70), ("A4", 3)]}}  # a bar where only the lead plays

    assert lint(tmp_path, instruments, played, form, more=rest) == bool(findings)
    assert capsys.readouterr().out.splitlines() == findings


def test_a_drum_kit_that_never_plays_is_only_an_unused_instrument(tmp_path, capsys):
    instruments = {"lead": 73, "drums": {"kit": 0}}
    played = {"lead": [("A4", 1, 90), ("C5", 1, 70), ("B4", 2)] * 4}

    assert lint(tmp_path, instruments, played) == 1
    assert capsys.readouterr().out.splitlines() == [
        "unused instrument: `drums` plays no note in any section of the form"
    ]


def test_a_quarter_of_the_note_time_in_the_high_register_is_not_reported(tmp_path, capsys):
    # G5 is the first high pitch; F5, under it, is not counted.
    patterns = {"lead": [("A4", 2, 90), ("G5", 1), ("F5", 1)]}

    assert lint(tmp_path, {"lead": 73}, patterns) == 0
    assert capsys.readouterr().out == ""
