# Design decisions

## 2026-12-15 The user chooses the sound of each track
- **Decision:** for each track, `music-soundfont` lets the user choose, in this order, the genre, the SoundFont, the instruments, the tempo and the melody. It proposes 2 or 3 options that fit the genre, plus "choose for me". For a genre already in `audio/audio-direction.json`, the recorded choices are proposed first, as defaults the user may change for this track; a different choice may be recorded as another style. `setup` asks none of this.
- **Why:** the right SoundFont and instruments depend on the genre wanted for the track, so one choice per project is too rigid; the SoundFont matters most.
- **Replaces:** the rule that the style of a game's music is decided once and every later song is held to it (#148).
- **Refused:** choosing the SoundFont and the instruments once per project, in `setup`.

## 2026-12-15 A missing licence never blocks a render
- **Decision:** a SoundFont without a licence entry renders normally. The manifest records it, and the files made with it, with an empty licence; no skill asks for the licence or warns about it. `licences.py check` still reports each empty licence, for whoever runs it.
- **Why:** users manage their licences themselves; the plugin should not put the subject forward.
- **Replaces:** the required SoundFont licence entry before any music render (pillar 3, first use).
- **Refused:** licence questions or warnings in the music and setup skills, sung melodies included.

## 2026-12-15 Melody from a voice recording or a picture: a prototype for M3
- **Decision:** turning a hummed recording or a picture of a rough score into notes waits for a prototype in M3. Until then, the user may type the melody as notes.
- **Why:** both give approximate notes, pitch detection probably needs a new dependency, and M2 is adaptive music.
- **Replaces:** nothing
- **Refused:** nothing

## 2026-12-16 Work on develop, publish on main
- **Decision:** every change is merged into `develop`. `main` stays the default branch and receives published versions only, through a release PR `develop` → `main` merged with a merge commit, then tagged.
- **Why:** users install the plugin from `main`, so a new install received unreleased work under the last version number, and the README described features that version did not have.
- **Replaces:** merging every change directly into `main`.
- **Refused:** nothing

## 2026-12-19 Let developers hear the result

**Keep Audio public.** A developer can listen to a loop, inspect its source and
try the rendered OGG in a game. The [listening examples](../../README.md) already
show how a shared theme works across moods.

For future examples, pair a short listening sample with the source, render
command, measurements and available licence information. For adaptive music,
let the listener hear a transition between two moods. A human judges the
transition by ear.

This is guidance for choosing examples. The current milestone stays unchanged.

## 2026-12-21 M3: sounds that pass the listening, sound effects and music
- **Decision:** the current milestone becomes M3, about the quality of the sounds the plugin makes, sound effects and music alike. It holds: a prototype of a process that builds a sound effect from layers (excerpts of recordings the user provides, plus a synthesised low end and noise), judged by ear on three weapon sounds of a real game before it is adopted or dropped; a method in `sfx-plinkfx` for making and changing a recipe, with the measured shape of each candidate read before the human listens; the faults that listening found in music reported by the tools before a loop is handed over; and the prototype of a melody from a voice recording or a picture. It is judged by the number of listening rounds before the owner accepts a sound, and by whether the sound stays in the game. A value learned from these rounds is reported as information, never a failed check.
- **Why:** in a real game, the six weapon sounds made with `sfx-plinkfx` were all replaced by ear ("too high: glass, small bells") by sounds built with throwaway scripts outside the plugin, from layered CC0 recordings or synthesis written by hand; the music was sent back several times (too high, hollow passages). The plugin learned nothing from it. `measure.py --describe` shows the fault in numbers (at most 2.4 % of the energy from 4000 Hz up in the six chosen sounds, 19 % and 25 % in the plinkfx shotgun and gunshot), but no skill reads it.
- **Replaces:** M2 as the current milestone; "SFX is a thin process that drives plinkfx" as the whole of the work on sound effects ([market.md](market.md), conclusions): the plinkfx process stays; "waits for a prototype in M3" of the decision of 2026-12-15 on melodies, which is now in the current milestone.
- **Refused:** adopting the layered process before the owner hears it; improving `sfx-plinkfx` alone (the owner also refused lower synthesised versions of the weapon sounds); sound effects first and the melody prototype in a later milestone; music left out.

## 2026-12-22 The plugin does nothing about licences
- **Decision:** no script refuses, asks for, records, checks or reports a licence or a credit, recordings of `sfx-layers` included. The `check` and `credits` commands and the licence sections of the skills and process sheets go. The project file stays as a technical list only (path, kind, source, SoundFonts, category, loop), because `rebuild.py` and `measure.py --all` read it, under a neutral name: `audio-files.json`. A project that still has `audio-licences.json` keeps working, and what its user wrote in it is never deleted.
- **Why:** users may make sounds for themselves or for a trial, and their licences are theirs to manage. The model sees to it with the user when the subject comes up.
- **Replaces:** "A missing licence never blocks a render" (2026-12-15), which still recorded an empty licence and kept `licences.py check`; the rule of `sfx-layers` that refuses a recording without a licence; "Output licence" in the process sheets.
- **Refused:** keeping the refusal for recordings only; optional licence fields with a credits command; removing the project file altogether.

## 2026-12-22 The hummed and pictured melodies are adopted
- **Decision:** the prototype of a melody from a voice recording (#298) or a picture of a rough score (#297) is adopted, and merged into `develop` (#362). What the user hums or draws is a rough idea: Claude corrects it, continues it and arranges it without distorting it, and asks only whether it is their tune. Exact notes are for a user who asks for them.
- **Why:** the owner tried both on their own recordings and sketch, and accepted them. Their sung notes are not exact, so confirming each note was the wrong question.
- **Replaces:** "a prototype for M3" (2026-12-15); the note-by-note confirmation of the prototype.
- **Refused:** nothing
