---
name: music-soundfont
description: Use when composing a standalone music track or looping theme, from a brief, a hummed recording or a picture of a score. Write it in code, render it with a SoundFont, measure the OGG and record it.
---

# Music through a SoundFont

See [sheet.md](sheet.md) for what this process costs and produces. If a tool or a SoundFont
is missing, run the `tgma-audio:setup` skill: never install or download anything.

1. **Gather the brief**, before writing the song: the style, the use in the game (menu,
   exploration, combat, boss...), the mood, an approximate length, whether the track **loops or
   ends**, and whether a loop must crossfade with another loop of the project. Ask for what is not
   given: when the request does not say, ask whether the track loops (the default, and always
   so for gameplay music) or is a **piece**, which starts, builds, ends and plays once (a
   cutscene, a trailer, credits, sometimes a menu theme). When nobody can
   answer (unattended run), take each from the project's design documents, or else assume it
   (instruments: acoustic piano, acoustic bass, strings), and state each assumption in your
   report. When the new loop must crossfade with an existing one, read that song file first and
   keep its key, chords, tempo and length (see *Several moods of one theme* below).

   **Choices per track** (interactive session only; unattended runs ask nothing and behave as
   above). Before writing the song, have the user choose, in this order: genre, SoundFont
   (among the installed ones), instruments, tempo in BPM, melody. Skip what the request already
   settles. For the first four, offer 2 or 3 fitting options (fewer when fewer SoundFonts are
   installed), one line each on what it suits, plus "choose for me"; one answer may hand over
   all the remaining choices. For the instruments, read [arrangement.md](arrangement.md) first:
   it lists the presets of a SoundFont and offers samples of a bowed or wind lead. The melody
   is optional: the user types notes (`C4 D4 E4`, with or without durations), gives a recording of themselves humming it or a picture of a rough score
   (both below), or lets you compose it. Keep typed notes as the song's theme and state the
   rhythm you assumed when none was given. When a loop must crossfade with another, offer no
   choice that changes its key, chords, tempo or length.

   **A melody from a recording.** A recording of the user humming (or singing) their own tune is
   another way to give the melody: one voice, 60 s at most. By default it is a rough idea: you
   correct it, continue it and arrange it, and the user must still recognise their tune. The
   recording is the user's voice: it is processed locally by the script, never copied into the
   project and never sent to an online service. Read it where it is, and convert or move nothing.

   Ask how fast they hummed, in beats per minute (the script does not find it). If they do not
   know, start from 100, and run again at half or double that tempo if most durations come out
   very long or very short. This is the tempo of the recording only: ask for the instruments and
   the tempo of the piece separately, as choices of the track, and never take them from the
   recording. The durations are in beats, so the theme follows the tempo of the piece.

   Then, after the caution of step 3 on names (the recording's path too), run (`python` instead
   of `python3` on Windows):

   ```sh
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/hum_notes.py" "<recording>" --tempo "<beats per minute>" --correct
   ```

   It prints the raw reading and the corrected one as
   [patterns](../../docs/score-format.md#patterns), the key it assumed and each note it changed
   (what it corrects, and its limits: [hum-notes.md](../../docs/hum-notes.md)). Never say it read
   the tune right. On exit code 2 it gives no notes: tell the user its message and offer that they
   hum again or type the notes. Then **confirm the melody** as below, with the corrected reading and
   no note-by-note check.

   **A melody from a picture.** A picture of a rough score of the user's own tune is another way
   to give the melody: one melody line on a staff with a clef, or written note names. Chords,
   several voices and full scores are not read. Open the image file with the Read tool. **Mark
   each note or rhythm you are unsure of** with `?` and say why, and mark what you assumed
   because the picture does not show it (octave, duration, key, metre). Never settle a doubt in
   silence. Then **confirm the melody** as below.

   **No readable melody** (not a score or note names, too blurred, only chords or several
   voices): say so plainly and offer that the user types the notes. Never invent a melody and
   attribute it to the user; compose one only if they ask, and call it yours.

   **Confirm the melody** read from the user's input (a recording or a picture) before any song
   is written. The user needs no musical knowledge to answer: show no list of notes unless they
   ask for it.

   1. **Play the melody alone,** as corrected: write it, one instrument and nothing else, as a
      song file in `preview/melody.py` ([score format](../../docs/score-format.md)) at the tempo of
      the input (100 when it gives none), and, after the caution of step 3 on names, render it
      (`python` instead of `python3` on Windows):

      ```sh
      python3 "${CLAUDE_PLUGIN_ROOT}/scripts/render_music.py" --preview "<project folder>" "preview/melody.py" --soundfont "<name of the SoundFont>" -o "preview/melody.ogg"
      ```

      The preview gets no entry in `audio-files.json`, so it stays in `preview/`: never put it
      under `assets/audio/` or `audio/`, where `audio_files.py check` wants an entry per file. Link
      it as in step 7 and offer to play it (`ffplay -nodisp -autoexit "<file>"`).
   2. **Say what was corrected or guessed,** in plain words and by place in the tune, not by note
      name: "near the end, one note was a little too low: I raised it", "I could not read the
      third note of your picture: I guessed it". Say so too when nothing was.
   3. **Ask one question: is it your tune?** Add that they can also hear the reading before
      correction (render it the same way, from `preview/melody-raw.py` to
      `preview/melody-raw.ogg`), or ask for their exact notes (below). Then wait for the answer.
      When it is not their tune, let them say in their own words where it goes wrong, or give the
      melody again. Change that place, or for a recording run the script again with another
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

   **Exact notes,** only for a user who asks for them: show the reading before correction as
   text, bar by bar (state the metre you assumed), each note name with its octave and each rest,
   with its duration in beats and a `?` on each doubt. Let the user correct it, play it alone as
   above and wait for their agreement. These notes then enter the song unchanged, as the same
   `(pitch, beats)` pairs: never transpose, shorten or adjust them without asking. Continue them
   and bring them back as above, unless the user wants nothing added.

   **Unattended run:** an unconfirmed melody, corrected or not, is never used or presented as the
   user's. Compose the theme as when no melody is given, say it is yours, and name the recording
   or picture in your report as a human step: hear and confirm the melody in an interactive
   session.

   **Audio direction:** `audio/audio-direction.json` ([format](../../docs/audio-direction.md)).

   - **The file exists:** its style gives the SoundFont and instruments, its mood the tempo
     range and key: propose them first as the defaults of the choices above. Ask which style
     and mood when the request does not settle it, and before adding one (unattended: take the
     closest, and say so). When the user changes them for this track, offer to record the
     choice as another style or mood; never edit the existing one without agreement, and run
     `direction.py song` only against a style and mood the track follows. If
     `direction.py` reports problems in the file, show them and repair it only once the user agrees.
   - **No file, the user can answer:** ask for the style in open questions (what the game is,
     what the music is for, references). Propose the SoundFont (step 3), the instruments and,
     for each use the user names, a mood with a tempo range and a key (moods that crossfade
     share the key, and a tempo or a 2:1 ratio). Show the whole file, write it only after the
     user agrees, then run `direction.py check "<project folder>"` (as `song` in step 2).
   - **No file, nobody to answer:** fall back as above, and report that the project has no
     audio direction. Never write the file.

   For that proposal, or without a file, pick General MIDI programs that fit the style,
   numbered from 0 as in the score format:

   | Style | Programs | Drum kit |
   |---|---|---|
   | fantasy, orchestral | 48 strings, 73 flute, 68 oboe, 60 French horn, 46 harp, 47 timpani | none |
   | village, folk, medieval | 24 nylon guitar, 74 recorder, 110 fiddle, 32 acoustic bass | none |
   | ambient | 89 warm pad, 95 sweep pad, 11 vibraphone, 46 harp | none |
   | pop | 0 piano, 25 steel guitar, 33 electric bass, 48 strings | standard (0) |
   | rock | 29 overdriven guitar, 30 distortion guitar, 34 picked bass | standard (0) |
   | jazz | 0 piano, 66 tenor sax, 11 vibraphone, 32 acoustic bass | standard (0) |
   | chiptune | 80 square lead, 81 saw lead, 38 synth bass | standard (0) |
   | electronic | 81 saw lead, 90 polysynth pad, 38 synth bass | standard (0) |

   Synth leads and square waves (programs 80-87) are for chiptune or electronic styles only:
   elsewhere they sound like a retro game. Synth basses (38, 39) do too.
2. **Write the song** in the game project (for example `audio/src/theme.py`), in the format of
   `${CLAUDE_PLUGIN_ROOT}/docs/score-format.md`. A full example is
   `${CLAUDE_PLUGIN_ROOT}/examples/night_walk.py`. Compose your own melody: a style reference
   given by the user describes a track, never copy its melody. End a loop so that it leads
   back to its start.

   **Arrange it** with [arrangement.md](arrangement.md), read before you write the song (unattended
   too): the role of each instrument, the figure of the bass, the sound and phrasing of the lead.

   **A piece** does not lead back to its start. Give it, as sections of the `form`:
   - an intro: few instruments, low velocity;
   - a build: sections that add instruments, density, register and velocity up to a climax, so
     that the climax is clearly louder than the intro;
   - an ending: a cadence onto the home chord, held as the last note. The render keeps what
     rings after it, so write no rest for it.

   Phone and laptop speakers play almost nothing under about 200 Hz: a bass or drum part that
   must be heard there also needs energy between about 200 and 600 Hz (picked bass, low toms).
   In gameplay music, keep the beat going through every section unless a break is wanted: a
   section without it is heard as a hole.

   **Lint the song before rendering** (after the cautions of steps 3, names, and 4, Python code,
   `python` on Windows): `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/lint_score.py" "audio/src/theme.py"`
   prints one line per fault its notes show
   ([Lint](../../docs/score-format.md#lint)). Change the song for each finding, or keep it when
   the style wants it. `high register` (a synth lead that lives at or above G5 was refused by ear as
   shrill: move it an octave down first, and only then choose a softer instrument; a piano
   in that register was liked) and
   `silent drums` (a rest of more than 2 bars is heard as a hole in gameplay music) are the two
   a listener notices first: fix them unless the brief asks for that sound. In a piece, drums may
   rest in the intro and the ending, and a finding `across the loop point` does not apply. A
   finding never blocks a render; name each finding you kept, and why, in the hand-over.
   A finding on the user's own melody (typed, or from a recording or a picture), `high
   register` included, is named to them and never fixed without asking.

   With a direction file, check the song before rendering, after the cautions of steps 3 (names)
   and 4 (Python code, `python` on Windows). Fix a `FAIL` in the song, or ask the user before
   changing the direction (unattended: never change it):
   `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/direction.py" song "<project folder>" "audio/src/theme.py" --style "<style>" --mood "<mood>"`

   **Several moods of one theme.** Loops a game crossfades between (calm, action, epic of one
   place) share the key, the chord progression, the tempo (or a 2:1 ratio), the number of bars
   of the loop and the theme (melody and bass roots). They differ by instruments, density,
   register and drums. Write the second mood from the first song file, not from a blank page:
   copy it, then change the arrangement, keeping the chords bar for bar. Model:
   `${CLAUDE_PLUGIN_ROOT}/examples/music/darksynth-scifi/` (one theme and bass line in E minor,
   arranged three ways; its tempos differ, do not copy that).
   With a direction file, these moods are the `moods` of its style, each with its tempo and key;
   when they cannot crossfade, tell the user (changing them is a change of direction).
   Hand over, besides the loops, one file that plays them one after the other, so that the user
   hears the changes: *Preview the changes* in step 5 of
   `${CLAUDE_PLUGIN_ROOT}/skills/music-adaptive/SKILL.md`.
3. **Choose a SoundFont** that fits the game (with a direction file: the style's), among the installed
   ones (`setup_check.py` lists them). An installed SoundFont is used at once: it needs no entry
   in `audio-files.json`, and the render adds it.
   If the SoundFont's file name (or a sub-folder name), a style or mood name of the direction
   file, or a file or folder name in a song or output path, has a control character, newline
   included, or one of ``$ ` " \ ; & | < > ( )``, never put it in a shell command: stop and ask
   the user to rename it (for a file, before any command of this skill that names it).
   Pass its name to `--soundfont`.
4. **Render** (`python` instead of `python3` on Windows). The song file is run as Python code:
   if neither you nor the user wrote it in this session, read it before rendering (accepted
   design: [score format](../../docs/score-format.md)).

   ```sh
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/render_music.py" "<project folder>" "audio/src/theme.py" \
       --soundfont "<name of the SoundFont>" -o "assets/audio/theme.ogg"
   ```

   For a piece, add `--piece`: the file goes on until the last note has died away, and its loop
   seam is not checked.

   Song, `-o` and `--soundfont` paths are absolute or relative to the project folder; outside it, a
   SoundFont is matched in the manifest by file name (give its full path, not a symlink to it).

   For layers the game can stack or fade, or variants (faster, transposed), use the
   `tgma-audio:music-adaptive` skill.

5. **Balance** with a `MIX` dictionary in the song file, the gain of an instrument in dB (0
   when absent): `MIX = {"drums": -3, "lead": 2}`. Compare the lead with each other instrument as
   in [arrangement.md](arrangement.md#lead).
   **Place** the instruments with a `PAN` dictionary, from -1 (left) to 1 (right), centre when
   absent: `PAN = {"guitar": -0.5, "lead": 0.4}`. Keep the bass, the kick (the drums) and the lead
   in the middle or close to it, and put parts that double each other apart, one on each side.
   Without `PAN` every instrument is in the centre and the track is close to mono.
   **Give it space** with a `REVERB` dictionary ([format](../../docs/score-format.md#reverb)), unless
   the style is dry (chiptune): `REVERB = {"send": {"lead": 0.5, "strings": 0.7, "bass": 0.05}, "size": 0.7}`.
   Keep the bass and the kick (the drums) nearly dry, 0 to 0.1, since a wet low end gets muddy; send
   the lead and the accompaniment more, and sustained parts (pads, strings, choir) the most. An
   instrument left out is dry. If the render prints that an instrument still rings and the rest is
   cut, change its program (the sound itself dies away too slowly) or lower `size`.

   **Close to mono.** When the `side under mid` line of the render carries a warning, widen the track
   and render again. `PAN` alone may not be enough: place the parts further apart (0.6 to 0.9 on each
   side, not 0.3), write a second part that answers or doubles the first on the other side, raise the
   `REVERB` sends and `size`, and lower a centred part that covers the rest with `MIX`. If you keep
   the warning (the style or the brief wants it), name it in the hand-over with the reason.
6. **Fix a failed check** (exit 1: nothing is written or recorded, so an older file of that name
   stays: look at the exit code before you hand over or reuse the file):
   - `true peak`: lower the gain of the loudest instrument, often the drums;
   - `dc offset`: one instrument usually causes it, often a synth bass: change its program;
   - `leading silence` or `trailing silence`: start and end the song with notes, not rests;
   - `loop seam` (never for a piece): make the last bar lead into the first.
7. **Reread the request first**, then the song file: check each instrument the user named and each
   role they gave (who plays the melody, the bass, the accents) in every section of the `form`.
   Fix what differs and render again, or name the difference in the hand-over.

   **Hand over** the file. You cannot hear it: never say it sounds good. Give it as a Markdown link
   to its absolute path (`[theme.ogg](file:///abs/path/theme.ogg)`; a bare URL is often not
   clickable in a terminal). When a tool of the session can send files, send it too, as an M4A
   copy made in a temporary folder, since some phones cannot read OGG:
   `ffmpeg -nostdin -i "<file>" -c:a aac -b:a 192k "<copy>.m4a"`. The copy is for listening only:
   AAC can add a short gap at the loop point, so say that the seam is judged on the OGG. Otherwise,
   in an interactive session, offer to play it (`ffplay -nodisp -autoexit -loop 2 "<file>"` to hear
   the seam; without `-loop 2` for a piece, which has none), and never play it unasked: the user may be away from the machine. Report the measured values,
   the width (`side under mid` of `measure.py`, in dB: the smaller, the wider; information, not a
   check; with its warning and why you kept it, if it has one), what to listen for (balance, placement, and the loop point, or the build and the ending
   of a piece), and the chosen instruments (General MIDI name and
   program, drum kit; which of them the user did not ask for, with their role) with their style,
   the SoundFont, the tempo and who chose the melody (the user or you), so that the user can ask
   for others. For a melody from a recording or a picture,
   say which bars come from the user's recording or picture (the theme and its returns), which
   notes were corrected (bar, what was read, what it became, by you or by them) or that none was,
   by how much the theme was transposed, if it was, and which bars you composed. Name the style and
   mood of the direction used, or say that the project has no audio direction.
   Read the `quietest passage` line of the measurements: how far the quietest 3 s of the track
   are under its loudness as a whole, and when. In a loop, a passage more than 3 LU under was heard as a
   hole in gameplay music (one game, one owner: 3.7 LU sent back, 1.6 LU and less kept). Fill
   it before the hand-over (an instrument that rests there, a beat that stops), unless the
   brief asks for a quiet passage. Name it to the user with its time in every case: filled,
   kept on purpose, or still more than 3 LU under after you tried. In a piece, never fill it:
   report it with its time, and say whether it is the intro, the ending (often, since the last
   note dies away there) or a passage in between. If the user finds
   the music too high or shrill, move the melody and arpeggios down an octave in every section,
   layer and track that plays them (capping only the top notes is too little), and replace a
   bright program. If the user hears clipping or dropouts the measurements do not show, check
   the file before changing the song, since playback in a virtual machine often stutters:
   `ffmpeg -hide_banner -i "<file>" -af astats=measure_perchannel=none,silencedetect=n=-60dB:d=0.02 -f null -`
   (a peak level under 0 dB, a flat factor of 0 and no `silence_start` mean a clean file).
