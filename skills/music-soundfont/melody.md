# A melody from the user's recording, picture or exact notes

Read this in step 1 of [SKILL.md](SKILL.md), before the song is written, when the user brings a
recording of their tune or a picture of its score, or asks for their exact notes. Steps named "of
the skill" are those of that file.

## From a recording

A recording of the user humming (or singing) their own tune is
another way to give the melody: one voice, 60 s at most. By default it is a rough idea: you
correct it, continue it and arrange it, and the user must still recognise their tune. The
recording is the user's voice: it is processed locally by the script, never copied into the
project and never sent to an online service. Read it where it is, and convert or move nothing.

Ask how fast they hummed, in beats per minute (the script does not find it). If they do not
know, start from 100, and run again at half or double that tempo if most durations come out
very long or very short. This is the tempo of the recording only: ask for the instruments and
the tempo of the piece separately, as choices of the track, and never take them from the
recording. The durations are in beats, so the theme follows the tempo of the piece.

Then, after the caution of step 3 of the skill on names (the recording's path too), run (`python`
instead of `python3` on Windows):

```sh
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/hum_notes.py" "<recording>" --tempo "<beats per minute>" --correct
```

It prints the raw reading and the corrected one as
[patterns](../../docs/score-format.md#patterns), the key it assumed and each note it changed
(what it corrects, and its limits: [hum-notes.md](../../docs/hum-notes.md)). Never say it read
the tune right. On exit code 2 it gives no notes: tell the user its message and offer that they
hum again or type the notes. Then [confirm the melody](#confirm-the-melody), with the corrected
reading and no note-by-note check.

## From a picture

A picture of a rough score of the user's own tune is another way
to give the melody: one melody line on a staff with a clef, or written note names. Chords,
several voices and full scores are not read. Open the image file with the Read tool. **Mark
each note or rhythm you are unsure of** with `?` and say why, and mark what you assumed
because the picture does not show it (octave, duration, key, metre). Never settle a doubt in
silence. Then [confirm the melody](#confirm-the-melody).

**No readable melody** (not a score or note names, too blurred, only chords or several
voices): say so plainly and offer that the user types the notes. Never invent a melody and
attribute it to the user; compose one only if they ask, and call it yours.

## Confirm the melody

Confirm the melody read from the user's input (a recording or a picture) before any song
is written. The user needs no musical knowledge to answer: show no list of notes unless they
ask for it.

1. **Play the melody alone,** as corrected: write it, one instrument and nothing else, as a
   song file in `preview/melody.py` ([score format](../../docs/score-format.md)) at the tempo of
   the input (100 when it gives none), and, after the cautions of steps 3 (names) and 4 (Python
   code) of the skill, render it (`python` instead of `python3` on Windows):

   ```sh
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/render_music.py" --preview "<project folder>" "preview/melody.py" --soundfont "<name of the SoundFont>" -o "preview/melody.ogg"
   ```

   The preview gets no entry in `audio-files.json`, so it stays in `preview/`: never put it
   under `assets/audio/` or `audio/`, where `audio_files.py check` wants an entry per file. Hand
   it over as in step 7 of the skill: the file itself in the conversation, or, when the session has
   no tool that sends files, its link and an offer to play it (`ffplay -nodisp -autoexit "<file>"`).
2. **Say what was corrected or guessed,** in plain words and by place in the tune, not by note
   name: "near the end, one note was a little too low: I raised it", "I could not read the
   third note of your picture: I guessed it". Say so too when nothing was.
3. **Ask one question: is it your tune?** Add that they can also hear the reading before
   correction (render it the same way, from `preview/melody-raw.py` to
   `preview/melody-raw.ogg`), or ask for their [exact notes](#exact-notes). Then wait for the
   answer. When it is not their tune, let them say in their own words where it goes wrong, or give
   the melody again. Change that place, or for a recording run the script again with another
   `--tempo` or `--key`, then play it and ask again. Note each correction.
4. **Only then write the song,** with the tune they recognised as its theme:
   - **Keep the theme:** same contour (each rise, fall and repeated note) and same rhythm. You
     may move the whole of it by the same number of semitones, to suit the instrument or the key
     of the song; say so in the hand-over. A rest may follow its last note, to fill the bar.
     A voice closes its notes early: a short rest read inside a phrase is usually not part of
     the rhythm. On an instrument that sustains (bowed, wind, organ), hold the note until the next
     one starts, and let the last note of a phrase ring its full length, never cut short.
   - **Continue it:** state the theme first, then compose the continuation from its motifs and
     rhythm, with the chords and the other instruments around it.
   - **Bring it back** before the loop point, recognisable, so that the loop leads from the
     user's tune to its start.

   If its length or key breaks the crossfade with an existing loop, tell the user and let them
   choose.

## Exact notes

Only for a user who asks for them: show the reading before correction as
text, bar by bar (state the metre you assumed), each note name with its octave and each rest,
with its duration in beats and a `?` on each doubt. Let the user correct it, play it alone as
above and wait for their agreement. These notes then enter the song unchanged, as the same
`(pitch, beats)` pairs: never transpose, shorten or adjust them without asking. Continue them
and bring them back as above, unless the user wants nothing added.

## Unattended run

An unconfirmed melody, corrected or not, is never used or presented as the
user's. Compose the theme as when no melody is given, say it is yours, and name the recording
or picture in your report as a human step: hear and confirm the melody in an interactive
session.

## Hand-over

In step 7 of the skill, say which bars come from the user's recording or picture (the theme and its
returns), which notes were corrected (bar, what was read, what it became, by you or by them) or that
none was, by how much the theme was transposed, if it was, and which bars you composed.
