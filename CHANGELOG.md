# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this
project follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [v0.6.0] - 2026-12-23

The plugin is still a work in progress: expect changes.

### Before you update

- **Removed:** the plugin no longer does anything about licences: no question, refusal, record,
  check or credit line. The licences of your SoundFonts and recordings are yours to manage.
- **Changed:** the project file `audio-licences.json` is now `audio-files.json`. An existing file is
  still read, and is renamed the next time the plugin writes to it. Every entry and field is kept,
  the licences you filled in included.
- **Changed:** if you call the scripts yourself, `licences.py` is now `audio_files.py`, without its
  `credits` command, and `sfx_layers.py excerpt` takes an optional `--source-file` instead of
  `--source`, `--licence` and `--attribution`.

### Music

- **Added:** hum a melody. Claude reads the notes of your recording, corrects an inaccurate voice,
  gives you the melody alone to hear and asks whether it is still your tune. It then continues and
  arranges it.
- **Added:** give a picture of a rough score. Claude gives you the melody it read to hear, says what
  it guessed, and asks whether it is your tune before it writes the song.
- **Added:** a track can be a piece that plays once, with a beginning, a build and an ending,
  instead of a loop.
- **Added:** a song can set the reverb of each instrument with `REVERB`. A song without it keeps the
  same settings as before.
- **Added:** an arrangement guide: roles kept from start to end, a regular bass, and the choice,
  phrasing and level of the lead.
- **Added:** `render_music.py --lead` prints the level of each instrument against the lead, and
  `render_music.py --presets` lists the instruments of a SoundFont.
- **Added:** `measure.py --category music` warns when a track is close to mono. It never fails the
  check.
- **Added:** moods that share a theme come with one file that chains them, to hear the changes.
- **Changed:** a high melody, silent drums or a quiet passage are reported to you, and the music is
  changed for them only when you ask.

### Sound effects

- **Changed:** `sfx-plinkfx` starts from the closest sound of the catalogue and can print its
  parameters (`--show`). The shotgun recipe is now one possible start among others.
- **Changed:** the sound design guide gives principles to choose from instead of the values of one
  game.

### Listening and setup

- **Added:** Claude puts each finished OGG in the conversation, so that you can hear it from a phone.
  It gives a link to the local file alone only when the session cannot send files.
- **Changed:** Claude never plays a sound on your computer unless you ask.
- **Changed:** Claude asks you to rename an input file whose name is unsafe in a command, instead of
  using it.
- **Fixed:** when mido is missing, the music scripts print its install line instead of an error
  trace.

## [v0.5.0] - 2026-12-22

The plugin is still a work in progress: expect changes.

### Music

- **Added:** a song can place each instrument from left to right with `PAN`. It applies to the
  loop, its layers, its variants and the tracks of a set. A song without `PAN` keeps every
  instrument in the centre, as before.
- **Added:** `measure.py --category music` reports how wide the stereo image is (`side under mid`).
  It is information, never a failed check.
- **Added:** `measure.py --category music` reports the quietest 3 s of a loop (`quietest passage`):
  how far it is under the loop as a whole, and when. `music-soundfont` reads it before the
  hand-over, and names to you a passage more than 3 LU under.
- **Added:** the song lint reports a melody that stays high (`high register`) and drums that rest
  for more than 2 bars (`silent drums`). `music-soundfont` and `music-adaptive` run the lint
  before a render.
- **Changed:** in an interactive session, `music-adaptive` renders one track of a set for you to
  hear before it writes the others, and gives each track its own melody.
- **Changed:** the example rock action loop is rendered again with its guitar and lead placed apart.
- **Changed:** seven example loops (synthwave, darksynth sci-fi, lo-fi ambient) are rendered again
  with their melody one octave down.

### Sound effects

- **Added:** the `sfx-layers` process, for gunshots, explosions and heavy impacts: it mixes
  excerpts of recordings you bring, a synthesised low end and bands of noise from a recipe, and
  records the licences of the recordings.
- **Added:** the `repeated` category, for a sound that plays many times in a row. It is quieter
  than `impact` and `ui`, and levels sounds shorter than 0.4 s too.
- **Added:** `sfx-plinkfx` prints the shape of each render (attack, ring time, spectral centre,
  bands), has a method to change a recipe from your remarks, and comes with a shotgun recipe.
- **Added:** the listening page can play a track of the game's music under the compared sounds
  (`--music`). The music is off when the page opens, and has its own volume.
- **Changed:** `sfx-plinkfx` searches one category of the catalogue instead of listing all of it.
- **Changed:** each sound is measured twice before its level and silence are corrected. If the two
  measurements differ, nothing is written to your sounds, and the evidence is kept in
  `.tgma/state/sfx-mismatch/` of the project.

### Direction and review

- **Added:** the `audio` skill, a guide to plan or review sound design, music and mixing. It makes
  no audio file.
- **Changed:** shorter skill descriptions, which say more clearly when to use each skill.

## [v0.4.0] - 2026-12-17

The plugin is still a work in progress: expect changes.

### Sound effects

- **Added:** a listening page, to choose between several versions of a sound by ear. It is one
  HTML file with the sounds embedded, and repeats the chosen sound faster and faster, as a game
  does. `sfx-plinkfx` says when to use it, and `scripts/listening_page.py` writes it.

## [v0.3.0] - 2026-12-16

The plugin is still a work in progress: expect changes.

### Music choices

- **Added:** with `music-soundfont`, you choose the genre, SoundFont, instruments, tempo and
  melody of each track.
- **Added:** the agreed audio direction is recorded and proposed first as defaults, which you
  may change for a track; songs that follow it are checked against it.
- **Added:** a fuller hand-over gives the instruments, SoundFont, tempo and who chose the
  melody.
- **Changed:** a SoundFont with no licence entry can be used to render without being asked for
  one.
- **Changed:** `music-adaptive` chooses the SoundFont, tempo and metre once for a whole track
  set.
- **Changed:** `music-adaptive` asks first whether you want layers or a track set when your
  request names stages or a boss, and offers a preview of what it hands over.
- **Changed:** the music skills think of phone speakers.

### Setup and rendering

- **Added:** the setup check prints the path of each installed SoundFont.
- **Added:** the render scripts are declared in `runnable-scripts.json`, so unattended runs can
  use them, and the setup check verifies that file.
- **Changed:** song, set, recipe and output file names are checked before a skill runs a
  command with them.

### Documentation

- **Changed:** the design documents match the current behaviour of the plugin.
- **Changed:** stale SoundFont licence wording is removed.

## [v0.2.1] - 2026-12-14

A small update. The plugin is still a work in progress: expect changes.

### Before you update

- **Changed:** the plugin is now called `tgma-audio` and its skills are
  `/tgma-audio:<process>`. If you installed it as
  `the-game-making-agent-audio@the-game-making-agent-audio`, uninstall it and install
  `tgma-audio@the-game-making-agent-audio`.
- **Changed:** the licence is now Apache 2.0 with the Commons Clause (v0.2.0 was MIT): you may
  use, modify and share the plugin, not sell it.
- **Changed:** Python 3.12 or later is required, and the setup check says so.

### Adaptive music

- **Added:** a `music-adaptive` skill that makes, from songs written as code, layers your game
  can stack or fade, and faster, slower or transposed variants of a loop.
- **Added:** track sets: one loop per track on a shared bar grid, with a manifest that tells
  your game where it can switch from one to another.
- **Added:** songs can declare their metre (4/4 by default) and their layers, and
  `score.py --transpose` writes a transposed MIDI file without moving the drums.

### Sound effects

- **Added:** render a plinkfx recipe of your own project when no catalogue sound fits.
- **Added:** `--variants` renders several takes of a repeated sound.
- **Added:** `--format ogg|wav|both` chooses the files written.
- **Changed:** one-shot interface and impact sounds are levelled on their loudest moment, so
  short hits now reach their loudness target.
- **Changed:** a sound recorded from another source is no longer replaced without `--replace`.
- **Changed:** when you compare several short sounds, Claude hands over one file that plays
  each of them three times.
- **Fixed:** a missing Node.js is reported by the setup check and before plinkfx runs.

### Music rendering

- **Added:** an audio direction file that records the music styles of your game once, and
  `direction.py` to check it and a song against it.
- **Added:** `lint_score.py` warns about faults visible in the notes before rendering (out of
  key, flat velocity, low chords, unused instruments, repeated bars).
- **Changed:** `--soundfont` accepts a bare file name, and can be left out when your project
  has one licensed SoundFont.
- **Changed:** instrument stems are rendered in parallel, which is faster.
- **Changed:** a structural mistake in a song is reported in one clear sentence.

### Checking your sounds

- **Added:** `measure.py` also reports clipping, DC offset and silence inside a sound.
- **Added:** `measure.py --all` measures every sound of a project and names those that stand
  out in their category.
- **Added:** `measure.py --describe` gives the attack, ring time, spectral centre and band
  shares of a sound effect.
- **Added:** `picture.py` draws the waveform and spectrogram of one sound, or two side by side
  on the same scales.
- **Added:** `rebuild.py` renders the sounds of a project again from their recorded sources, or
  reports which would change (the loops of a track set are skipped).

### Licences and credits

- **Added:** `licences.py credits` prints the credit lines your game owes.
- **Changed:** `licences.py check` also reports stale entries and missing sources.
- **Fixed:** a malformed licence manifest is reported clearly instead of crashing.

### Examples and documentation

- **Changed:** the example loops are now 24 (8 styles, 3 moods each), listed in the README with
  advice on how to ask for better results.
- **Added:** an example sword clash sound effect with its recipe.
- **Added:** contributing and security guides, and a bug report form.
- **Changed:** Claude hands over audio files as clickable links to the OGG.
- **Fixed:** the SoundFont download link for Windows.

[v0.6.0]: https://github.com/Magistairs/The-Game-Making-Agent-Audio/compare/v0.5.0...v0.6.0
[v0.5.0]: https://github.com/Magistairs/The-Game-Making-Agent-Audio/compare/v0.4.0...v0.5.0
[v0.4.0]: https://github.com/Magistairs/The-Game-Making-Agent-Audio/compare/v0.3.0...v0.4.0
[v0.3.0]: https://github.com/Magistairs/The-Game-Making-Agent-Audio/compare/v0.2.1...v0.3.0
[v0.2.1]: https://github.com/Magistairs/The-Game-Making-Agent-Audio/compare/5f291eb...v0.2.1
