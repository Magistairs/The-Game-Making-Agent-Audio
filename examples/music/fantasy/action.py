"""Example song: a D minor orchestral battle loop for a fantasy RPG fight. Format: docs/score-format.md.

The calm loop's chords and flute theme, played as a battle: galloping strings, a cello
ostinato and timpani drive the theme on horns, then its second half on trumpet over choir
and held horns. Same key as the calm and epic loops, so a game can crossfade between them.
Rendered to action.ogg through MuseScore_General (see audio-files.json)."""

DM = ("D4", "F4", "A4")
BB = ("Bb3", "D4", "F4")
F = ("F3", "A3", "C4")
C = ("C4", "E4", "G4")
GM = ("G3", "Bb3", "D4")
A = ("A3", "C#4", "E4")

PROGRESSION_A = [DM, BB, F, C, DM, GM, A, A]
PROGRESSION_B = [BB, F, GM, DM, BB, C, A, DM]


def down(note, octaves=1):
    return note[:-1] + str(int(note[-1]) - octaves)


def gallop(chord):
    """One bar of eighth-two-sixteenths, accented on the beat."""
    return [entry for _ in range(4) for entry in ((chord, 0.5, 104), (chord, 0.25, 78), (chord, 0.25, 84))]


def ostinato(chord):
    """Low root in eighths with an octave leap on the off-beats of beats 2 and 4."""
    low, high = down(chord[0], 2), down(chord[0], 1)
    return [(low, 0.5, 100), (low, 0.5, 80), (low, 0.5, 90), (high, 0.5, 90)] * 2


def timpani(chord):
    root, fifth = down(chord[0], 1), down(chord[2], 2)
    return [(root, 1, 112), (root, 0.5, 80), (root, 0.5, 86), (fifth, 1, 100), (root, 1, 92)]


def roll(chord):
    """Two beats of hits, then a crescendo sixteenth roll into the next section."""
    root = down(chord[0], 1)
    return [(root, 1, 110), (root, 1, 90)] + [(root, 0.25, 70 + 6 * i) for i in range(8)]


def hold(chord, octaves=0):
    return [(tuple(down(n, octaves) for n in chord), 4)]


def bars(chords, make):
    return [entry for chord in chords for entry in make(chord)]


THEME_A = [
    ("A4", 1.5), ("D5", 0.5), ("E5", 1), ("F5", 1),
    ("D5", 3), ("F5", 1),
    ("A5", 1.5), ("G5", 0.5), ("F5", 1), ("E5", 1),
    ("G5", 2), ("E5", 1), ("C5", 1),
    ("D5", 1.5), ("E5", 0.5), ("F5", 1), ("A5", 1),
    ("G5", 1.5), ("F5", 0.5), ("E5", 1), ("D5", 1),
    ("C#5", 1), ("E5", 1), ("A5", 2),
    ("A5", 1), ("G5", 1), ("E5", 1), ("C#5", 1),
]

THEME_B = [
    ("F5", 1.5), ("D5", 0.5), ("Bb4", 1), ("D5", 1),
    ("C5", 2), ("A4", 2),
    ("Bb4", 1), ("D5", 1), ("G5", 1.5), ("F5", 0.5),
    ("F5", 2), ("E5", 1), ("D5", 1),
    ("D5", 1), ("F5", 1), ("Bb5", 1.5), ("A5", 0.5),
    ("G5", 1.5), ("E5", 0.5), ("C5", 2),
    ("E5", 1.5), ("D5", 0.5), ("C#5", 1), ("E5", 1),
    ("D5", 3), ("A4", 1),
]

SONG = {
    "tempo": 156,
    "key": "Dm",
    "instruments": {
        "horns": {"program": 60, "velocity": 100},
        "trumpet": {"program": 56, "velocity": 96},
        "strings": 48,
        "cellos": 42,
        "choir": {"program": 52, "velocity": 72},
        "timpani": 47,
    },
    "sections": {
        "theme": {
            "horns": THEME_A,
            "strings": bars(PROGRESSION_A, gallop),
            "cellos": bars(PROGRESSION_A, ostinato),
            "timpani": bars(PROGRESSION_A[:-1], timpani) + roll(PROGRESSION_A[-1]),
        },
        "answer": {
            "trumpet": THEME_B,
            "horns": bars(PROGRESSION_B, lambda c: hold(c, 1)),
            "choir": bars(PROGRESSION_B, hold),
            "strings": bars(PROGRESSION_B, gallop),
            "cellos": bars(PROGRESSION_B, ostinato),
            "timpani": bars(PROGRESSION_B[:-1], timpani) + roll(PROGRESSION_B[-1]),
        },
    },
    "form": ["theme", "answer"],
}
MIX = {"horns": 1, "strings": -2, "choir": -4, "timpani": -2}
