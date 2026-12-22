"""Example song: a driving E minor rock loop for an action game. Format: docs/score-format.md.

Distorted power chords, picked bass, drums and an overdriven lead in the chorus.
Rendered to action.ogg through MuseScore_General (see audio-licences.json)."""

E5 = ("E2", "B2", "E3")
G5 = ("G2", "D3", "G3")
A5 = ("A2", "E3", "A3")
B5 = ("B2", "F#3", "B3")
C5 = ("C3", "G3", "C4")
D5 = ("D3", "A3", "D4")


def chug(chords):
    """Eighth-note power chords, the first of each beat accented."""
    return [(chord, 0.5, 112 if i % 2 == 0 else 92) for i, chord in enumerate(chords)]


def bass(guitar):
    """The root of each guitar chord, one octave lower, in the same rhythm."""
    return [(chord[0][:-1] + str(int(chord[0][-1]) - 1), beats, velocity)
            for chord, beats, velocity in guitar]


def bar_of(chord):
    return [chord] * 8


RIFF_1 = [E5] * 6 + [G5, A5]
RIFF_2 = [E5] * 4 + [D5, D5, C5, B5]
RIFF_3 = [E5] * 4 + [G5, G5, A5, B5]
VERSE = chug(RIFF_1 + RIFF_2 + RIFF_1 + RIFF_2 + RIFF_1 + RIFF_2 + RIFF_1 + RIFF_3)
CHORUS = chug(bar_of(C5) + bar_of(G5) + bar_of(D5) + bar_of(E5)) * 2

BEAT = [
    (("kick", "hihat"), 0.5), ("hihat", 0.5), (("snare", "hihat"), 0.5), ("hihat", 0.5),
    (("kick", "hihat"), 0.5), (("kick", "hihat"), 0.5), (("snare", "hihat"), 0.5), ("hihat", 0.5),
]
DRIVE = [
    (("kick", "open_hihat"), 0.5), ("hihat", 0.5), (("snare", "open_hihat"), 0.5),
    ("kick", 0.5), (("kick", "open_hihat"), 0.5), ("hihat", 0.5),
    (("snare", "open_hihat"), 0.5), ("hihat", 0.5),
]


def crash(bar):
    """The same bar with a crash on its first hit."""
    first, beats = bar[0]
    hits = first if isinstance(first, tuple) else (first,)
    return [(tuple(h for h in hits if "hihat" not in h) + ("crash",), beats)] + bar[1:]


FILL = BEAT[:4] + [("snare", 0.25)] * 4 + [
    ("high_tom", 0.25), ("high_tom", 0.25), ("mid_tom", 0.25), ("low_tom", 0.25),
]

SONG = {
    "tempo": 150,
    "key": "Em",
    "instruments": {
        "lead": {"program": 29, "velocity": 100},
        "guitar": 30,
        "bass": 34,
        "drums": {"kit": 0, "velocity": 100},
    },
    "sections": {
        "verse": {
            "guitar": VERSE,
            "bass": bass(VERSE),
            "drums": crash(BEAT) + BEAT * 6 + FILL,
        },
        "chorus": {
            "guitar": CHORUS,
            "bass": bass(CHORUS),
            "drums": crash(DRIVE) + DRIVE * 3 + crash(DRIVE) + DRIVE * 2 + FILL,
            "lead": [
                ("G4", 1.5), ("E4", 0.5), ("G4", 1), ("A4", 1),
                ("B4", 2), ("D5", 1), ("B4", 1),
                ("A4", 1.5), ("F#4", 0.5), ("A4", 1), ("D5", 1),
                ("B4", 3), (None, 1),
                ("E5", 1.5), ("D5", 0.5), ("C5", 1), ("B4", 1),
                ("D5", 2), ("B4", 1), ("G4", 1),
                ("A4", 1), ("B4", 1), ("D5", 1), ("F#5", 1),
                ("E5", 3), (None, 1),
            ],
        },
    },
    "form": ["verse", "chorus"],
}
MIX = {"lead": 1, "guitar": -3, "bass": -1}
PAN = {"guitar": -0.5, "lead": 0.4}
