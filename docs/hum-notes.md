# Notes from a hum

`python3 scripts/hum_notes.py <recording> --tempo <beats per minute> [--transpose <semitones>] [--correct [--key <key>]]`

Prints the melody of a recording of one voice as a [pattern](score-format.md#patterns) of a
song, rests included:

```
[("C4", 1), ("E4", 0.5), (None, 0.5), ("G4", 2)]
```

It needs ffmpeg, which reads any audio format it knows. The recording is only read: it is not
copied and no file is written. The same recording and options give the same output.

- The pitch is found with the YIN method (de Cheveigné and Kawahara, 2002), between 65 and
  1000 Hz, and rounded to the nearest semitone. A tone a little above 1000 Hz gives no note; a
  much higher one, such as a high whistle, may be read as a wrong note.
- A vibrato is evened out over 180 ms. From about 170 beats per minute, this can also erase a
  sixteenth sung without a break between two notes of one same pitch.
- A beat of `--tempo` is a quarter note. Note starts and ends are rounded to a sixteenth of it.
  The tempo is not found from the recording.
- The first note starts on the first beat: the silences before it and after the last note are
  left out.
- Silences, and sounds with no clear pitch, become rests. A gap shorter than a sixteenth
  lengthens the note before it.
- A note shorter than a sixteenth is left out, with a tolerance of 20 ms: a slide or a breath
  gives no note.
- The same pitch sung twice gives two notes when a short silence lies between the two, or when the
  loudness clearly dips and rises again (under 60 % of its level within 200 ms before and after).
  Without either, it is one long note. A very strong tremolo may be cut by mistake.
- `--transpose` shifts every note, negative to go down.
- `--correct` also prints a reading corrected to the key (below).

The exit code is 2, with one line on stderr and no notes, when the recording is silent or has no
clear pitch, is longer than 60 s, or cannot be read.

## Correcting an inaccurate voice

With `--correct`, the script prints the raw pattern, the corrected one, the key it assumed, and
one line per changed note (`no note changed` when there is none):

```
raw: [("C4", 1), ("D#4", 0.5), ("E4", 1), ("G5", 1), ("E4", 1), ("C#4", 0.25), ("C4", 2)]
corrected: [("C4", 1), ("D4", 0.5), ("E4", 1), ("G4", 1), ("E4", 1), ("C4", 2.25)]
key: C (estimated)
note 2: D#4 -> D4 (outside C, and not both clear and held)
note 4: G5 -> G4 (about an octave away from its neighbours)
note 6: C#4 -> merged into note 7 (a slide outside C between two longer notes)
```

Notes are numbered in the raw pattern, rests not counted. In this order:

1. **Octave.** A note or a run of notes that leaps by 10 to 15 semitones and then leaps back the
   other way is moved by an octave. A smaller leap, such as a sixth, is kept, and so is a run that
   does not come back or that has more notes than the rest of the melody.
2. **Key.** The major or natural minor scale that fits all the notes best, each weighted by its
   duration, the notes of the tonic chord counting more. `--key` imposes it, written as in a song
   (`"C"`, `"F#"`, `"Bbm"`): it is the key of the printed notes, so after `--transpose`.
3. **Slides.** A note of one sixteenth outside the key, with a longer note right before and right
   after it, is merged into the one nearer in pitch. The total duration does not change.
4. **Notes outside the key.** Each goes to the note of the key on the side where it was sung, one
   semitone away. It is kept when it was clearly meant: at most 0.2 semitone from its own pitch,
   and at least three sixteenths long. A note repeated on one pitch moves as a whole.

Steps 3 and 4 use the key, so a wrong key gives wrong corrections: check it first. Except for an
octave or a slide, no note moves by more than one semitone, and no rise becomes a fall or a fall a
rise; two different notes can become the same one.

What it cannot do:

- A note sung wrong that lands on another note of the key is not changed.
- A short chromatic note that was meant is moved, as is a short raised seventh in a minor key.
- An octave error on the first or last notes, with a neighbour on one side only, is not changed.
  A short octave leap up and back that was meant is folded.
- A key is hard to tell on a few notes, and a major key and its relative minor have the same
  notes: the name may be the wrong one of the two, and the correction is then the same.
- The rhythm is not corrected.

## How far it has been tried

On synthetic tones, and on one real recording (17 s, an untrained voice), before the correction
and the split on loudness existed: only its first 7 notes were read right. Nothing says yet how well
the correction does on a real voice, so read the notes and listen to them before using them.
