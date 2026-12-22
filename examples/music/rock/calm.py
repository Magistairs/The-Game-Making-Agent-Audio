"""Example song: rock, calm: picked acoustic guitar, clean lead, brushed groove, E minor.

The theme of the rock action loop, slowed down over its chorus chords (C, G, D, E minor).
Rendered to calm.ogg through MuseScore_General (see audio-files.json)."""

C = ("C3", "G3", "C4", "E4")
G = ("G2", "D3", "G3", "B3")
D = ("D3", "A3", "D4", "F#4")
EM = ("E2", "B2", "E3", "G3")
PROGRESSION = [C, G, D, EM] * 2


def picking(chord):
    """One bar of picked eighths: root, then the upper notes up and down."""
    root, a, b, c = chord
    return [(n, 0.5) for n in (root, a, b, c, b, a, b, a)]


def bass(chord):
    return [(chord[0][:-1] + str(int(chord[0][-1]) - 1), 2, 85), (chord[0], 2, 65)]


def bars(chords, make):
    return [entry for chord in chords for entry in make(chord)]


GROOVE = [(("kick", "ride"), 1, 70), ("ride", 1, 45), (("rimshot", "ride"), 1, 60), ("ride", 0.5, 45), ("kick", 0.5, 55)]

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

SONG = {
    "tempo": 84,
    "key": "Em",
    "instruments": {
        "lead": {"program": 27, "velocity": 85},     # clean electric guitar
        "guitar": {"program": 25, "velocity": 70},   # steel-string acoustic guitar
        "bass": 33,                                  # fingered bass
        "drums": {"kit": 0, "velocity": 70},
    },
    "sections": {
        "a": {"guitar": bars(PROGRESSION, picking), "bass": bars(PROGRESSION, bass), "drums": GROOVE * 8},
        "b": {"guitar": bars(PROGRESSION, picking), "bass": bars(PROGRESSION, bass), "drums": GROOVE * 8,
              "lead": THEME},
    },
    "form": ["a", "b"],
}
MIX = {"drums": -5, "guitar": -2}
