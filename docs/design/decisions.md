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
