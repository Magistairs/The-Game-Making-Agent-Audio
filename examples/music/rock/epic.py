"""Example song: rock, epic: a half-time anthem with power chords, strings and toms, E minor.

The theme of the rock action loop, played big over its chorus chords, then answered an octave up.
Rendered to epic.ogg through MuseScore_General (see audio-files.json)."""

C5 = ("C3", "G3", "C4")
G5 = ("G2", "D3", "G3")
D5 = ("D3", "A3", "D4")
E5 = ("E2", "B2", "E3")
PROGRESSION = [C5, G5, D5, E5] * 2


def down(note, octaves=1):
    return note[:-1] + str(int(note[-1]) - octaves)


def anthem(chord):
    """A ringing chord on the bar, then quarter-note hits."""
    return [(chord, 2, 115), (chord, 1, 95), (chord, 1, 100)]


def bass(chord):
    return [(down(chord[0]), 0.5, 105 if i % 2 == 0 else 85) for i in range(8)]


def strings(chord):
    return [(tuple(n[:-1] + str(int(n[-1]) + 1) for n in chord), 4)]


def bars(chords, make):
    return [entry for chord in chords for entry in make(chord)]


HALF = [("kick", 1, 115), ("hihat", 0.5, 70), ("kick", 0.5, 95),
        ("snare", 1, 120), ("low_tom", 0.5, 90), ("mid_tom", 0.5, 95)]
FIRST = [(("kick", "crash"), 1, 120)] + HALF[1:]
FILL = HALF[:3] + [("high_tom", 0.25, 100), ("high_tom", 0.25, 90), ("mid_tom", 0.25, 100), ("mid_tom", 0.25, 95),
                   ("low_tom", 0.25, 105), ("low_tom", 0.25, 100), ("snare", 0.25, 110), ("snare", 0.25, 120)]

THEME = [
    ("G4", 1.5), ("E4", 0.5), ("G4", 1), ("A4", 1),
    ("B4", 2), ("D5", 1), ("B4", 1),
    ("A4", 1.5), ("F#4", 0.5), ("A4", 1), ("D5", 1),
    ("B4", 4),
    ("E5", 1.5), ("D5", 0.5), ("C5", 1), ("B4", 1),
    ("D5", 2), ("B4", 1), ("G4", 1),
    ("A4", 1), ("B4", 1), ("D5", 1), ("F#5", 1),
    ("E5", 4),
]
HIGH = [(n[:-1] + str(int(n[-1]) + 1), beats) for n, beats in THEME]

SONG = {
    "tempo": 112,
    "key": "Em",
    "instruments": {
        "lead": {"program": 29, "velocity": 105},     # overdriven guitar
        "guitar": 30,                                 # distortion guitar
        "strings": {"program": 48, "velocity": 80},
        "bass": 34,                                   # picked bass
        "drums": {"kit": 0, "velocity": 100},
    },
    "sections": {
        "a": {"guitar": bars(PROGRESSION, anthem), "bass": bars(PROGRESSION, bass),
              "drums": FIRST + HALF * 6 + FILL, "lead": THEME},
        "b": {"guitar": bars(PROGRESSION, anthem), "bass": bars(PROGRESSION, bass),
              "drums": FIRST + HALF * 6 + FILL, "lead": THEME[:16] + HIGH[16:],
              "strings": bars(PROGRESSION, strings)},
    },
    "form": ["a", "b"],
}
MIX = {"guitar": -4, "strings": -3, "drums": -2, "lead": 1}
