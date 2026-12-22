"""Example song: a gentle D minor fantasy loop for flute, harp, strings, cello and horn. Format: docs/score-format.md.

Rendered to calm.ogg through MuseScore_General (see audio-files.json)."""

DM = ("D3", "F3", "A3")
BB = ("Bb2", "D3", "F3")
F = ("F3", "A3", "C4")
C = ("C3", "E3", "G3")
GM = ("G2", "Bb2", "D3")
A = ("A2", "C#3", "E3")

PROGRESSION_A = [DM, BB, F, C, DM, GM, A, A]
PROGRESSION_B = [BB, F, GM, DM, BB, C, A, DM]


def harp(chord):
    """One bar of rising and falling arpeggio in eighths, an octave above the chord."""
    low, mid, high = (n[:-1] + str(int(n[-1]) + 1) for n in chord)
    top = low[:-1] + str(int(low[-1]) + 1)
    return [(n, 0.5) for n in (low, mid, high, top, high, mid, low, mid)]


def bars(chords, make):
    return [entry for chord in chords for entry in make(chord)]


def pad(chord):
    return [(chord, 4)]


def cello(chord):
    root = chord[0][:-1] + str(int(chord[0][-1]) - 1)
    return [(root, 2), (chord[0][:-1] + chord[0][-1], 2)]


SONG = {
    "tempo": 80,
    "key": "Dm",
    "instruments": {
        "flute": {"program": 73, "velocity": 82},
        "harp": {"program": 46, "velocity": 58},
        "strings": {"program": 48, "velocity": 52},
        "cello": {"program": 42, "velocity": 64},
        "horn": {"program": 60, "velocity": 60},
    },
    "sections": {
        "a": {
            "flute": [
                ("A4", 1.5), ("D5", 0.5), ("E5", 1), ("F5", 1),
                ("D5", 3), ("F5", 1),
                ("A5", 1.5), ("G5", 0.5), ("F5", 1), ("E5", 1),
                ("G5", 2), ("E5", 1), ("C5", 1),
                ("D5", 1.5), ("E5", 0.5), ("F5", 1), ("A5", 1),
                ("G5", 1.5), ("F5", 0.5), ("E5", 1), ("D5", 1),
                ("C#5", 1), ("E5", 1), ("A5", 2),
                ("A5", 1), ("G5", 1), ("E5", 1), ("C#5", 1),
            ],
            "harp": bars(PROGRESSION_A, harp),
            "strings": bars(PROGRESSION_A, pad),
            "cello": bars(PROGRESSION_A, cello),
        },
        "b": {
            "flute": [
                ("F5", 1.5), ("D5", 0.5), ("Bb4", 1), ("D5", 1),
                ("C5", 2), ("A4", 2),
                ("Bb4", 1), ("D5", 1), ("G5", 1.5), ("F5", 0.5),
                ("F5", 2), ("E5", 1), ("D5", 1),
                ("D5", 1), ("F5", 1), ("Bb5", 1.5), ("A5", 0.5),
                ("G5", 1.5), ("E5", 0.5), ("C5", 2),
                ("E5", 1.5), ("D5", 0.5), ("C#5", 1), ("E5", 1),
                ("D5", 3), ("A4", 1),
            ],
            "harp": bars(PROGRESSION_B, harp),
            "strings": bars(PROGRESSION_B, pad),
            "cello": bars(PROGRESSION_B, cello),
            "horn": [
                ("D4", 4), ("C4", 4), ("D4", 4), ("F4", 4),
                ("D4", 4), ("E4", 4), ("E4", 4), ("F4", 4),
            ],
        },
    },
    "form": ["a", "b"],
}
MIX = {"flute": 1, "harp": -2, "strings": -3, "horn": -4}
