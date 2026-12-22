"""Example song: fantasy, epic: the calm loop's flute theme on horns and trumpet, D minor.

Same chords as the calm loop, now with a string ostinato, choir, timpani and a light snare.
Rendered to epic.ogg through MuseScore_General (see audio-files.json)."""

DM = ("D3", "F3", "A3")
BB = ("Bb2", "D3", "F3")
F = ("F3", "A3", "C4")
C = ("C3", "E3", "G3")
GM = ("G2", "Bb2", "D3")
A = ("A2", "C#3", "E3")

PROGRESSION_A = [DM, BB, F, C, DM, GM, A, A]
PROGRESSION_B = [BB, F, GM, DM, BB, C, A, DM]


def up(note, octaves=1):
    return note[:-1] + str(int(note[-1]) + octaves)


def ostinato(chord):
    """Eighths on the chord tones, an octave up, accented on the beat."""
    low, mid, high = (up(n) for n in chord)
    return [(n, 0.5, 100 if i % 2 == 0 else 78) for i, n in enumerate((low, high, mid, high) * 2)]


def choir(chord):
    return [(tuple(up(n) for n in chord), 4)]


def timpani(chord):
    root = chord[0]
    return [(root, 1, 110), (root, 0.5, 75), (root, 0.5, 85), (root, 2, 100)]


def cello(chord):
    root = up(chord[0], -1)
    return [(root, 0.5, 100 if i % 2 == 0 else 80) for i in range(8)]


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
SNARE = [("snare", 1, 70), ("snare", 0.5, 55), ("snare", 0.5, 60), ("snare", 1, 75), ("snare", 1, 60)]

SONG = {
    "tempo": 100,
    "key": "Dm",
    "instruments": {
        "horns": {"program": 60, "velocity": 100},     # French horn
        "trumpet": {"program": 56, "velocity": 95},
        "strings": {"program": 48, "velocity": 85},
        "cello": {"program": 42, "velocity": 85},
        "choir": {"program": 52, "velocity": 75},
        "timpani": 47,
        "drums": {"kit": 48, "velocity": 80},          # orchestra kit
    },
    "sections": {
        "a": {"horns": [(up(n, -1), b) for n, b in THEME_A], "strings": bars(PROGRESSION_A, ostinato),
              "cello": bars(PROGRESSION_A, cello), "timpani": bars(PROGRESSION_A, timpani), "drums": SNARE * 8},
        "b": {"trumpet": THEME_B, "horns": [(up(n, -1), b) for n, b in THEME_B],
              "strings": bars(PROGRESSION_B, ostinato), "cello": bars(PROGRESSION_B, cello),
              "choir": bars(PROGRESSION_B, choir), "timpani": bars(PROGRESSION_B, timpani), "drums": SNARE * 8},
    },
    "form": ["a", "b"],
}
MIX = {"trumpet": -1, "strings": -3, "choir": -5, "timpani": -2, "drums": -6}
