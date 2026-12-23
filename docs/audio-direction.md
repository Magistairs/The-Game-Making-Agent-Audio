# Audio direction

A game project records each of its music styles once in `audio/audio-direction.json`, as the
defaults of that style: by default, two tracks of the same style use the same SoundFont,
instruments, tempo and key. The user may change them for one track; the file then stays as it
is unless the user agrees to record the change as another style or mood.

```json
{
  "styles": {
    "my-style": {
      "soundfont": "my-soundfont.sf2",
      "instruments": {
        "lead": 73,
        "keys": {"program": 4, "velocity": 64},
        "drums": {"kit": 0}
      },
      "moods": {
        "my-mood": {"tempo": [80, 100], "key": "Am"}
      }
    }
  }
}
```

The names above are placeholders. The format has no default and no built-in style or mood
name: every value is the project's, and every key below is required.

| Key | Value |
|---|---|
| `styles` | `{style name: style}`, at least one |
| `soundfont` | file name of the SoundFont of the style, without a folder |
| `instruments` | `{name: instrument}`, at least one, written as in `SONG["instruments"]` of the [score format](score-format.md#keys-of-song): a General MIDI program from 0 to 127, `{"program": program}` or a [drum kit](score-format.md#drums) `{"kit": program}`, both with an optional [`velocity`](score-format.md#velocity). At most 15 instruments and one kit |
| `moods` | `{mood name: mood}`, at least one |
| `tempo` | of a mood: `[lowest, highest]` in beats per minute, two rising positive numbers |
| `key` | of a mood: a key signature written as in the [score format](score-format.md#keys-of-song) |

## Commands

```sh
python3 scripts/direction.py check <project folder>
python3 scripts/direction.py song <project folder> <song file> --style <name> --mood <name>
```

`check` prints one line per style: its SoundFont, number of instruments (kit included) and
moods. It exits 1 with one line per problem, naming the field, or one line when the project has
no such file. It does not check that the SoundFont exists.

`song` first checks the file in the same way, then loads the song as `scripts/score.py` does
(a relative path starts at the project folder) and prints one `ok` or `FAIL` line for each of:

- `instruments`: every instrument of the song has a name of the style, with the same program or
  kit. The song may use only some of them, and its velocities are not compared.
- `tempo`: the song's tempo is inside the mood's range, bounds included.
- `key`: the song's key is written as the mood's key.

It exits 1 on any `FAIL`, and on an unknown style or mood, with one line listing the names the
file holds. It exits 2 on the song errors that `score.py` reports in one line; any other
exception of the song's own code keeps its traceback, as in `score.py`.
