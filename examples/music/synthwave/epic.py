"""Example song: electro-orchestral synthwave loop (Tron: Legacy-like style), D minor."""

DM, BB, F, C, GM, A = (("D4", "F4", "A4"), ("Bb3", "D4", "F4"), ("A3", "C4", "F4"),
                       ("C4", "E4", "G4"), ("G3", "Bb3", "D4"), ("A3", "C#4", "E4"))
ROOT = {DM: "D", BB: "Bb", F: "F", C: "C", GM: "G", A: "A"}


def arp(chords):
    out = []
    for ch in chords:
        out += [(n, 0.25) for n in (ch[0], ch[1], ch[2], ch[1])] * 4
    return out


def bass(chords):
    out = []
    for ch in chords:
        r = ROOT[ch]
        out += [(r + "2", 0.5, 105), (r + "3", 0.5, 75)] * 4
    return out


def pad(chords):
    return [(tuple(n[:-1] + str(int(n[-1]) - 1) for n in ch), 4) for ch in chords]


KIT = [("kick", 1, 110), (("kick", "clap"), 1), ("kick", 1), (("kick", "clap"), 1)]
HATS = [("kick", 0.5, 70), ("open_hihat", 0.5, 60)] * 4
GROOVE = [("kick", 0.5, 110), ("open_hihat", 0.5), (("kick", "clap"), 0.5), ("open_hihat", 0.5)] * 2

INTRO = [DM, BB, F, C]
VERSE = [DM, BB, F, C, DM, BB, GM, A]
CHORUS = [BB, F, C, DM, BB, F, GM, A]

SONG = {
    "tempo": 116,
    "key": "Dm",
    "instruments": {
        "lead": {"program": 81, "velocity": 95},   # saw lead
        "arp": {"program": 90, "velocity": 70},    # polysynth
        "bass": 38,                                # synth bass 1
        "pad": {"program": 50, "velocity": 70},    # synth strings 1
        "brass": {"program": 61, "velocity": 95},  # brass section
        "drums": {"kit": 24},                      # electronic kit
    },
    "sections": {
        "intro": {
            "arp": arp(INTRO), "bass": bass(INTRO), "pad": pad(INTRO), "drums": HATS * 4,
        },
        "verse": {
            "lead": [
                ("A3", 1), ("D4", 1), ("E4", 0.5), ("F4", 1.5),
                ("F4", 1), ("D4", 1), ("Bb3", 2),
                ("A3", 1), ("C4", 1), ("F4", 1), ("E4", 1),
                ("E4", 2), ("G4", 1), ("E4", 1),
                ("D4", 0.5), ("F4", 0.5), ("A4", 2), ("G4", 1),
                ("F4", 1), ("D4", 1), ("F4", 1), ("G4", 1),
                ("Bb4", 2), ("A4", 1), ("G4", 1),
                ("A4", 2), ("E4", 1), ("C#4", 1),
            ],
            "arp": arp(VERSE), "bass": bass(VERSE), "pad": pad(VERSE), "drums": GROOVE * 8,
        },
        "chorus": {
            "lead": [
                ("D4", 4), ("C4", 2), ("F4", 2), ("E4", 2), ("G4", 2), ("A4", 4),
                ("F4", 2), ("D5", 2), ("C5", 4), ("Bb4", 2), ("D5", 2),
                ("C#5", 2), ("E4", 1), ("A4", 1),
            ],
            "arp": arp(CHORUS), "bass": bass(CHORUS), "brass": pad(CHORUS),
            "drums": GROOVE * 8,
        },
    },
    "form": ["intro", "verse", "chorus"],
}

MIX = {"drums": -3, "arp": -5, "pad": -4, "brass": -2}
