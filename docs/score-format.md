# Score format

A song is a Python file that defines a dictionary named `SONG`. `scripts/score.py` turns it
into a MIDI file with one track per instrument:

```sh
python3 scripts/score.py examples/night_walk.py -o night_walk.mid
```

The file is run as Python, so it may use variables and functions to avoid repeating itself,
and it must be as trusted as any other code of the project. This is the accepted design of
song as code (human decision on PR #34): a security review does not block on it. Full example:
[examples/night_walk.py](../examples/night_walk.py).

## Keys of `SONG`

All are required, except `metre`.

| Key | Value |
|---|---|
| `tempo` | beats per minute |
| `metre` | time signature, `(4, 4)` when absent: `(beats per bar, note that counts as one)`, the note being 1, 2, 4, 8 or 16. A beat of `tempo` and of the [patterns](#patterns) stays a quarter note, so a bar of `(6, 8)` lasts 3 beats. It sets the bar of [track sets](#track-sets) and of [lint](#lint), and is not written in the MIDI file |
| `key` | key signature: `"C"`, `"F#"`, `"Bb"`, and with `m` for minor: `"Am"`, `"C#m"` |
| `instruments` | `{name: General MIDI program}`, at most 15 entries, plus at most one [drum kit](#drums). Programs are numbered from 0 (0 is the acoustic grand piano). See [Velocity](#velocity) to set how hard an instrument plays |
| `sections` | `{section name: {instrument name: pattern}}` |
| `form` | the section names in playing order; a name may repeat |

The key is written in the MIDI file as information: it does not transpose or change notes.

## Patterns

A pattern is a list of `(pitch, beats)` pairs, played one after the other. An entry may add
a [velocity](#velocity) as a third element: `(pitch, beats, velocity)`.

| Pitch | Meaning |
|---|---|
| `"C4"`, `"F#3"`, `"Bb2"` | one note; `"C4"` is middle C (MIDI 60) |
| `("A3", "C4", "E4")` | a chord |
| `None` | a rest |

`beats` is a positive number: `1` is one beat, `0.5` half a beat, `1/3` a triplet.

The patterns of a section must all have the same length, which is the length of the section.
An instrument without a pattern in a section is silent during it.

## Drums

An instrument declared as `{"kit": program}` instead of a number is a drum kit. The program
selects the kit of the SoundFont: 0 is the standard kit.

```python
"instruments": {"bass": 33, "drums": {"kit": 0}},
"sections": {"a": {"drums": [(("kick", "hihat"), 0.5), ("hihat", 0.5), ("snare", 1)]}},
```

In its patterns a pitch is one of these names, or a note name that stands for the General
MIDI percussion number (`"C2"` is 36, the kick). Chords and rests work as for other
instruments. An unknown name is an error.

| Name | Number | Name | Number |
|---|---|---|---|
| `kick` | 36 | `low_tom` | 45 |
| `rimshot` | 37 | `mid_tom` | 47 |
| `snare` | 38 | `high_tom` | 50 |
| `clap` | 39 | `crash` | 49 |
| `hihat` (closed) | 42 | `ride` | 51 |
| `pedal_hihat` | 44 | `tambourine` | 54 |
| `open_hihat` | 46 | `cowbell` | 56 |

## Velocity

Velocity is how hard a note is played, a whole number from 1 to 127. In a SoundFont it
changes the timbre as well as the level. Without any setting every note has velocity 80.

- **Per instrument:** declare it as `{"program": program, "velocity": velocity}`, or for the
  drum kit `{"kit": program, "velocity": velocity}`.
- **Per note:** a third element of a pattern entry overrides the instrument's velocity for
  this entry only; on a chord it applies to all its notes.

```python
"instruments": {"keys": {"program": 4, "velocity": 64}},  # a softer part
"sections": {"a": {"keys": [("A3", 1, 100), ("C4", 1), ("E4", 2)]}},  # an accent on A3
```

A value outside 1-127 is an error.

## Mix

Next to `SONG`, the file may define `MIX`: the gain in dB of an instrument in the final mix,
0 when absent. Only `scripts/render_music.py` (skills `music-soundfont` and `music-adaptive`)
reads it, not the MIDI file.

```python
MIX = {"drums": -3, "lead": 2}
```

`--lead <instrument>` prints the loudness of each instrument as it is in the mix (`MIX`, `PAN`,
`REVERB` and the overall gain included), and its distance to that one in LU. It is information, not
a check. It takes a song, not a [track set](#track-sets): give the song file of one track.

Next to `MIX`, the file may define `PAN`: the position of an instrument in the stereo image, from
-1 (left) to 1 (right), 0 (centre) when absent. It is written in the render, not in the MIDI
file, and it is not an effect: a position of `p` keeps the near side as it is and turns the far
side down by `|p|` (0.5 to the left: the right channel at half level). An unknown instrument, a
value outside -1 to 1 or a value that is not a number is refused, and a song without `PAN`
renders the same bytes as before. It applies to the loop, the layers (so they still sum to the
loop), the variants and the tracks of a set. There is no position per drum of the kit.

```python
PAN = {"guitar": -0.5, "lead": 0.4}
```

### Reverb

Next to `PAN`, the file may define `REVERB`: how much of each instrument goes into a stereo reverb
(FluidSynth's own), and the room.

```python
REVERB = {"send": {"lead": 0.5, "strings": 0.7, "bass": 0.05}, "size": 0.7, "level": 0.9}
```

| Key | Value |
|---|---|
| `send` | required: `{instrument name: send}`, from 0 (dry) to 1. An instrument left out is dry. Above 0, the send that the SoundFont itself may give the instrument is added |
| `size` | the size of the room, from 0 to 1: the larger, the longer the reverb. 0.7 when absent. At 1 it rings for more than 10 s |
| `level` | the level of the reverb, from 0 to 1, for all the instruments. 0.9 when absent |

An unknown instrument or key, a value outside 0 to 1 or a value that is not a number is refused.
A song without `REVERB`, or with an empty one, keeps FluidSynth's default reverb and renders the
same bytes as before. `REVERB` is written in the render, not in the MIDI file, and `--preview`
ignores it, as it does `MIX` and `PAN`. It applies to the loop, the layers (which still sum to the
loop), the variants, the tracks of a set (each has its own) and a [piece](#loop-or-piece).

In a loop, what rings past the end is mixed back onto the start, over as many turns as it lasts,
up to 30 s (3 s without `REVERB`). If an instrument still sounds then, the script says that the
rest is cut.

## Loop or piece

`scripts/render_music.py` renders a song as a seamless loop: the file lasts exactly as long as the
`form`, and what still rings after the last note is mixed back onto the start.

With `--piece` the same format gives a piece, which plays once: the file starts with the song and
goes on until what rings after the last note has died away, so it is longer than the `form`.

```sh
python3 scripts/render_music.py <project folder> audio/src/credits.py \
    --soundfont "<name>" -o assets/audio/credits.ogg --piece
```

The file ends 0.25 s after the last sound above the silence threshold (-60 dBFS), so rests at the
end of the song are cut. A sound that still rings 25 s after the end of the song is faded out
over 5 s. A piece is measured like a loop, without the loop seam, and its entry in
`audio-files.json` has no `loop`, which means that it does not loop: `scripts/rebuild.py` renders
it again as a piece. `--piece` refuses a song with [`LAYERS`](#layers) or [`VARIANTS`](#variants),
and a [track set](#track-sets): these are loops.

## Layers

Next to `SONG`, the file may also define `LAYERS`: which instruments form which layer, as
`{layer name: [instrument names]}`. The names are those of `SONG["instruments"]`. For
[examples/night_walk.py](../examples/night_walk.py):

```python
LAYERS = {"base": ["keys", "bass"], "percussion": ["drums"], "lead": ["lead"]}
```

`scripts/score.py` refuses an unknown instrument and an instrument listed twice, in two layers
or in the same one. `LAYERS` does not change the MIDI file.

`scripts/render_music.py` writes, next to the full loop, one loop per layer named
`<output name>-<layer>.ogg` (`theme.ogg` gives `theme-base.ogg`): same length and loop point,
same `MIX` gains and same overall gain as the full loop, so that the layers played together
sum to it. It therefore also requires every instrument to be in a layer, no empty layer, and
layer names made of `a-z`, `0-9`, `_` and `-`. The sum is exact before encoding, but OGG Vorbis
is lossy: a layered song is encoded at quality 10, and on the example above the decoded layers
still differ from the decoded loop by up to about -35 dBFS (about -58 dBFS RMS).

Each layer is measured for true peak, clipped runs, DC offset, loop seam and total silence, not
for loudness or for the length of its rests. If one file of the render fails, nothing is written.

## Variants

Next to `SONG`, the file may also define `VARIANTS`: named variants of the song, as
`{variant name: {option: value}}`, with the options `tempo_factor` and `transpose` described
below.

```python
VARIANTS = {"fast": {"tempo_factor": 1.25}, "low": {"transpose": -3}}
```

`scripts/render_music.py` writes one loop per variant named `<output name>-<variant>.ogg`, with
the same `MIX`, `PAN` and `REVERB`. Each is a loop of its own, at the `music` loudness target and measured like the
full loop; it has no layers. Variant names are made of `a-z`, `0-9`, `_` and `-`, and differ
from the layer names.

The same two options of `scripts/score.py` make the MIDI file of a variant. They may be
combined.

`--tempo-factor` (`tempo_factor`) multiplies the tempo, for example a faster version for low
health. It changes the length of the loop, so the variant is its own loop, not a layer:

```sh
python3 scripts/score.py examples/night_walk.py -o night_walk_fast.mid --tempo-factor 1.25
```

`--transpose` (`transpose`) shifts every pitched note by a whole number of semitones, negative to go down.
The drum kit is unchanged, and so is the key written in the MIDI file. A note pushed outside
the MIDI range 0..127 is an error that names the instrument, and no file is written.

```sh
python3 scripts/score.py examples/night_walk.py -o night_walk_low.mid --transpose -3
```

## Track sets

A track set is several different songs a game switches between on a bar line, for example a
stage and a boss with its own theme ([layers](#layers) suit one song that gets heavier). It has
one [song file](#keys-of-song) per track, and a set file that defines `SET` instead of `SONG`:

```python
# audio/src/run.py
SET = {
    "tempo": 120,
    "metre": (4, 4),
    "key": "Am",
    "switch_bars": 2,
    "tracks": {"stage": "stage.py", "boss": "boss.py"},
}
```

| Key | Value |
|---|---|
| `tempo` | required: the tempo of every track |
| `tracks` | required: `{track name: song file}`, the file relative to the folder of the set file. Track names are made of `a-z`, `0-9`, `_` and `-` |
| `metre` | the metre of every track, `(4, 4)` when absent |
| `key` | the key of every track; leave it out to let each track have its own |
| `switch_bars` | a switch point every that many bars, 1 when absent |

Each track has the `tempo`, `metre` and (when the set declares it) `key` of the set, lasts a
whole number of bars, and has no `LAYERS` or `VARIANTS`; its `MIX`, `PAN` and `REVERB` apply. A set that breaks
one of these rules, or has an unknown key, is refused before anything is rendered.

`scripts/render_music.py` takes the set file, and `-o` names the JSON manifest (a `.json`
file):

```sh
python3 scripts/render_music.py <project folder> audio/src/run.py \
    --soundfont "<name>" -o assets/audio/run.json
```

It writes one loop per track next to the manifest, `<manifest name>-<track>.ogg`, each
measured like the full loop of a song. Each has its manifest entry, with the set file as its
source. Nothing is written if a track fails. `scripts/rebuild.py` skips these files: render
the set again with the command above.

The manifest of the set above, for a `stage` of 8 bars and a `boss` of 4:

```json
{
  "sample_rate": 48000,
  "tracks": {
    "stage": {"file": "run-stage.ogg", "loop_samples": 768000, "tempo": 120,
              "switch_points": [0, 192000, 384000, 576000]},
    "boss": {"file": "run-boss.ogg", "loop_samples": 384000, "tempo": 120,
             "switch_points": [0, 192000]}
  }
}
```

| Field | Value |
|---|---|
| `sample_rate` | the rate of the loops and of every sample count below, in Hz |
| `file` | the loop of the track, relative to the folder of the manifest |
| `loop_samples` | the length of the loop, in samples |
| `tempo` | beats per minute, as the set declares it |
| `switch_points` | the bar lines where the game may leave the track, in samples from the start of the loop. The first is 0; they repeat at every turn of the loop |

The last switch point is less than `switch_bars` bars from the end when the number of bars is
not a multiple of it: the next one is then 0 of the next turn.

## Lint

`scripts/lint_score.py` reads a song and, before any render, prints one line per fault of
writing that its notes show:

```sh
python3 scripts/lint_score.py examples/night_walk.py
```

It exits 0 without findings, 1 with findings (0 with `--report`) and 2 when the song cannot be
loaded. It reports: note time outside the major or natural minor scale of `key`, flat
velocity, chords in the low register (a root and its fifth alone are not reported), an
instrument that plays nothing, one bar repeated many times in a row (the bar of `metre`), an
instrument with more than a quarter of its note time at or above G5 (`high register`), and a
drum kit that rests for more than 2 bars in a row (`silent drums`; the song loops, so a rest
at its end and a rest at its start count as one: ignore a finding `across the loop point` for a
[piece](#loop-or-piece)).
Flat velocity is one finding for the whole song: it is reported only when every instrument
with many notes keeps one single velocity (two such instruments may differ from each other).
The drum kit is left out of it and has no pitch: only its repeats are checked, and whether it
plays at all, and its rests. The limits are the constants at the top of the script. A finding
is a fact about the notes, which may be what the writer wants.

The limits of the last two are starting points that say what to report, not rules of writing. A
high synth lead can be heard as shrill, while a piano, a flute or a music box may live above G5; a
rest of the drums can be heard as a hole, or be the tension a stealth or horror track wants. Report
these two findings to the user, who decides: the song changes for them only on request.

## Errors

A mistake in the structure of the song gives one sentence. `scripts/score.py` and
`scripts/render_music.py` print it after the file name, as `<file>: <message>`, and exit 2.

| Message | Fix |
|---|---|
| `defines no SONG` | define the dictionary `SONG` in the file |
| `SONG must be a dictionary, not <type>` | make `SONG` a dictionary |
| `SONG is missing: <keys>` | add every [key](#keys-of-song) listed |
| `SONG['tempo'] must be a positive number of beats per minute, not <value>` | set a number above 0 |
| `SONG['instruments'] must be a non-empty dictionary` | declare at least one instrument |
| `SONG['sections'] must be a non-empty dictionary` | define at least one section |
| `SONG['form'] must be a non-empty list of section names` | list the sections to play |
| `SONG['form']: unknown section <name>, the sections are <names>` | fix the name in `form`, or add the section |
| `SONG['metre']: metre must be a time signature such as (3, 4), not <value>` | write `metre` as in [the keys of `SONG`](#keys-of-song) |
| `SONG['key']: unknown key <value>, ...` | write the key as in [the keys of `SONG`](#keys-of-song) |
| `instrument <name>: program must be a whole number from 0 to 127, not <value>` | fix the program or the kit of the instrument |

`scripts/score.py` also prints `<file>: cannot read the song file (<reason>)` for a missing or
unreadable file. Any other exception raised by the code of the song keeps its traceback in
`scripts/score.py`; `scripts/render_music.py` reports it as `<file>: cannot load the song (...)`.

## The MIDI file

- Type 1, 480 ticks per beat, one track per instrument, named after it and in the order of
  `instruments`. The first track also holds the tempo and the key.
- Each instrument has its own channel. Channel 10 (index 9), the General MIDI percussion
  channel, is used by the drum kit only.
- The same song and options always give the same bytes.
