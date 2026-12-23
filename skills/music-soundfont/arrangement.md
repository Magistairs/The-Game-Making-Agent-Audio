# Arranging a track

Who plays what, and how the parts stand together. Read it before you choose the instruments and
write the song (steps 1 and 2 of [SKILL.md](SKILL.md)), and use its comparison of the lead in step 5.

These are principles, not checks: nothing here fails a track, and no style is the right one.
The user's request wins over all of them, then the style. They come from the remarks of one owner
on a few tracks. When a track departs from one on purpose, say so in the hand-over.

## Roles

- An instrument the user gives a role to (the melody, the bass, rare accents) keeps it from start
  to end. A melody asked for on the violin is on the violin from its first statement, and no other
  instrument takes it over, not even for an intro or a repeat. Rare accents stay rare.
- Naming one instrument makes it the main one, not a soloist: put others around it, in
  supporting roles, unless the user asks for a solo.
- Name each instrument the user did not ask for in the hand-over, with its role.

## Bass

- Give it one figure per bar that a listener can recognise, on beats that fit the metre (in 4/4,
  for example, the root on 1 and the fifth on 3; in 3/4 or 6/8, another one). It keeps its rhythm
  while its notes follow the chords.
- Keep it in one low register: a jump of an octave belongs to the figure, or is not there.
- Start it in the first section, unless the brief says otherwise.
- Vary it at the end of a phrase, to lead into the next one, not at random.

For phone speakers, see step 2 of the skill.

## Lead

**Choose its sound.** The presets of a General MIDI instrument differ from one SoundFont to the
next, and the first one is not always the best. List those of the chosen SoundFont: write a file
`preview/presets.txt` that holds the line `inst 1`, then, after the caution of step 3 of the skill
on names, run:

```sh
fluidsynth -ni -q -a file -o audio.file.name="preview/unused.wav" -f "preview/presets.txt" "<path of the SoundFont>"
```

It prints one `bank-program name` line per preset (and writes `unused.wav`, to delete). A song
selects a program of **bank 0** only, the lines that start with `000-`: never offer another one.
Look past the obvious number: a violin line may also suit the fiddle (110) or, for a section,
the strings (48) and slow strings (49).

Bowed and wind instruments are the weak point of General MIDI. When the lead is one of them, in an
interactive session, offer two short samples before you write the song: the same phrase of the
melody, a few bars with at least one long note, on two presets. Make each as in *Play the melody
alone* (step 1 of the skill), in its own files (`preview/lead-1.py`, `preview/lead-2.py`), and let
the user choose. Unattended, choose by name, and say that nobody compared the presets.

**Make a sustained lead breathe** (strings, winds, voice):

- Join the notes of a phrase: each lasts until the next one starts, and a rest is a breath between
  two phrases.
- Give the notes [velocities](../../docs/score-format.md#velocity) that rise towards the top of
  the phrase and fall after it, not one flat value.
- A velocity is set when a note starts, so one note cannot swell by itself. For a swell on a long
  note, use a preset with a slow attack, or a second, softer instrument (a string section behind a
  solo violin) that rests, then joins the same pitch partway through the note.

Long notes held high can tire: one owner refused a held clarinet over tremolo strings for an
exploration track, and preferred plucked instruments an octave lower with shorter notes. A plucked
lead moved down can in turn sound dull: try another preset, since the render has no equaliser.

**Compare it with each other stem.** The lead is in front of the accompaniment: measure it, never
assume it. Write `preview/balance.py`, which gives each instrument its own file at its level in
the mix (instrument names in `a-z`, `0-9`, `_` and `-`; `/` in the path, on Windows too):

```python
import runpy

song = runpy.run_path("<absolute path of the song file>")
SONG, MIX, PAN = song["SONG"], song.get("MIX", {}), song.get("PAN", {})
LAYERS = {name: [name] for name in SONG["instruments"]}
```

Render it into a new temporary folder, given as the project so that the game's `audio-files.json`
gets no entry, with the cautions of steps 3 and 4 of the skill (`python` on Windows). Leave
`--piece` out, for a piece too:

```sh
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/render_music.py" "<temporary folder>" "<absolute path of balance.py>" --soundfont "<path of the SoundFont>" -o "balance.ogg"
```

Then measure each `balance-<instrument>.ogg`:

```sh
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/measure.py" "<temporary folder>/balance-<instrument>.ogg" --category music
```

Read only its `integrated loudness`: a `FAIL` is expected on one instrument alone. If another
instrument is as loud as the lead or louder, lower it in `MIX`, or thin it out or move it to
another register where the lead plays, then compare again. A part in the same register hides the
lead even when it is a little softer. Report the closest instrument and its distance in LU.

## Growth

A piece grows in density or in register from section to section, and a loop used in gameplay keeps
its beat: both are in step 2 of the skill (*A piece*, and the beat in gameplay music). In a loop,
bring variety by adding or changing a supporting part, not by stopping the beat or the bass.
