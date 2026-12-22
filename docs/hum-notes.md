# Notes from a hum

`python3 scripts/hum_notes.py <recording> --tempo <beats per minute> [--transpose <semitones>]`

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
- The same pitch sung twice needs a short silence between the two, or it is one long note.
- `--transpose` shifts every note, negative to go down.

The exit code is 2, with one line on stderr and no notes, when the recording is silent or has no
clear pitch, is longer than 60 s, or cannot be read.

It has been tried on synthetic tones only: nothing says yet how well it reads a real voice, so
read the notes and listen to them before using them.
