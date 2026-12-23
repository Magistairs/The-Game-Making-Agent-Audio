# The Game Making Agent: Audio

A [Claude Code](https://claude.com/claude-code) plugin that makes the audio of a game: sound
effects and music loops, written into your project as ready-to-use OGG files and measured.

## Listen: 8 styles, 3 moods each

Every loop below was written as code by Claude and rendered by this plugin's `music-soundfont`
process. **The request was only a genre and a use**: "music for a cozy sailing game: a calm
loop, an epic one to break the monotony, and an action one for tense moments". Nobody wrote or
chose a melody, an instrument, a tempo or a mix: Claude picked them all. Eight loops were
corrected later: seven melodies moved one octave down, one mix spread from left to right.
**All 24 use one free General MIDI SoundFont**,
MuseScore_General (MIT, parts PD or CC0; [credits](examples/audio-files.json)).

In each style the three moods are separate loops, each at its own tempo, that a game switches
between as the action changes: **calm** for exploration or menus, **epic** to break the
monotony, **action** for a fight or a race against time. For moods that must crossfade, say
so in your request: they are then written with one key, one chord progression and one
length, at the same tempo or twice it.

| Style | What was asked | Loops | Instruments Claude chose |
|---|---|---|---|
| **Fantasy** | a fantasy RPG: a gentle loop, then a battle | [calm](https://github.com/Magistairs/The-Game-Making-Agent-Audio/raw/main/examples/music/fantasy/calm.ogg) · [epic](https://github.com/Magistairs/The-Game-Making-Agent-Audio/raw/main/examples/music/fantasy/epic.ogg) · [action](https://github.com/Magistairs/The-Game-Making-Agent-Audio/raw/main/examples/music/fantasy/action.ogg) | flute, harp, strings, horns, trumpet, choir, timpani ([songs](examples/music/fantasy)) |
| **Rock** | an action game | [calm](https://github.com/Magistairs/The-Game-Making-Agent-Audio/raw/main/examples/music/rock/calm.ogg) · [epic](https://github.com/Magistairs/The-Game-Making-Agent-Audio/raw/main/examples/music/rock/epic.ogg) · [action](https://github.com/Magistairs/The-Game-Making-Agent-Audio/raw/main/examples/music/rock/action.ogg) | acoustic, clean, overdriven and distorted guitars, bass, drums, strings ([songs](examples/music/rock)) |
| **Synthwave** | a retro-futuristic neon brick breaker, "like the Tron films" | [calm](https://github.com/Magistairs/The-Game-Making-Agent-Audio/raw/main/examples/music/synthwave/calm.ogg) · [epic](https://github.com/Magistairs/The-Game-Making-Agent-Audio/raw/main/examples/music/synthwave/epic.ogg) · [action](https://github.com/Magistairs/The-Game-Making-Agent-Audio/raw/main/examples/music/synthwave/action.ogg) | saw lead, polysynth arpeggios, synth bass, synth strings, brass, electronic kit ([songs](examples/music/synthwave)) |
| **Neo-noir synth** | a darker electro option for the same game, "like Blade Runner" | [calm](https://github.com/Magistairs/The-Game-Making-Agent-Audio/raw/main/examples/music/neo-noir/calm.ogg) · [epic](https://github.com/Magistairs/The-Game-Making-Agent-Audio/raw/main/examples/music/neo-noir/epic.ogg) · [action](https://github.com/Magistairs/The-Game-Making-Agent-Audio/raw/main/examples/music/neo-noir/action.ogg) | synth brass, sweep pad, bowed glass, synth bass, electric piano, 808 kit ([songs](examples/music/neo-noir)) |
| **Darksynth sci-fi** | a dark sci-fi tower defense against insect swarms | [calm](https://github.com/Magistairs/The-Game-Making-Agent-Audio/raw/main/examples/music/darksynth-scifi/calm.ogg) · [epic](https://github.com/Magistairs/The-Game-Making-Agent-Audio/raw/main/examples/music/darksynth-scifi/epic.ogg) · [action](https://github.com/Magistairs/The-Game-Making-Agent-Audio/raw/main/examples/music/darksynth-scifi/action.ogg) | saw lead, halo pad, space voice, synth bass, synth brass, toms ([songs](examples/music/darksynth-scifi)) |
| **Hybrid orchestral sci-fi** | the same game, an orchestral option to compare | [calm](https://github.com/Magistairs/The-Game-Making-Agent-Audio/raw/main/examples/music/orchestral-scifi/calm.ogg) · [epic](https://github.com/Magistairs/The-Game-Making-Agent-Audio/raw/main/examples/music/orchestral-scifi/epic.ogg) · [action](https://github.com/Magistairs/The-Game-Making-Agent-Audio/raw/main/examples/music/orchestral-scifi/action.ogg) | strings, brass, horns, choir, timpani, harp, synth bass ([songs](examples/music/orchestral-scifi)) |
| **Cozy acoustic** | a cozy sailing adventure | [calm](https://github.com/Magistairs/The-Game-Making-Agent-Audio/raw/main/examples/music/cozy-acoustic/calm.ogg) · [epic](https://github.com/Magistairs/The-Game-Making-Agent-Audio/raw/main/examples/music/cozy-acoustic/epic.ogg) · [action](https://github.com/Magistairs/The-Game-Making-Agent-Audio/raw/main/examples/music/cozy-acoustic/action.ogg) | nylon guitar, flute, accordion, fiddle, strings, acoustic bass ([songs](examples/music/cozy-acoustic)) |
| **Lo-fi ambient** | the same game, a lo-fi option to compare | [calm](https://github.com/Magistairs/The-Game-Making-Agent-Audio/raw/main/examples/music/lofi-ambient/calm.ogg) · [epic](https://github.com/Magistairs/The-Game-Making-Agent-Audio/raw/main/examples/music/lofi-ambient/epic.ogg) · [action](https://github.com/Magistairs/The-Game-Making-Agent-Audio/raw/main/examples/music/lofi-ambient/action.ogg) | electric piano, piano, vibraphone, warm pad, seashore, bass, laid-back drums ([songs](examples/music/lofi-ambient)) |

This is the baseline, what you get from a few words. Read the next section to do better.

### Get better results

Each indication you give replaces a guess:

- **References**: films, games or artists whose *style* you want ("the synths of Tron:
  Legacy", "a sea shanty"). Claude takes the style, never the melody.
- **Use in the game**: where it plays, how long the player stays there, what comes before
  and after, and which moods must crossfade.
- **Tempo and key**: a number of beats per minute ("around 140"), major or minor, "darker",
  "brighter".
- **Instruments**: name them, or forbid some ("no synths", "a solo cello", "only 8-bit
  voices"). The General MIDI list has 128.
- **Melody**: type a few notes (`E G A B`), give a rhythm, or ask for a variation of a
  loop you liked. A theme of your own makes the music yours.
- **Structure and length**: a longer loop repeats less (the action loops above last
  25 to 37 seconds); ask for an intro, a break, a build-up.
- **Mix**: after listening, "drums quieter", "more bass", "the arpeggio covers the theme".
- **SoundFont**: the biggest change. One General MIDI SoundFont does everything correctly
  but nothing like a dedicated one: its synths sound like a 1990s keyboard, its guitars are
  thin. A SoundFont made for one style (analog synths, an orchestral library, a real guitar)
  lifts every loop of that style.

Then listen and say what is wrong: the song is code, so every change is one more render.

### And a sound effect

From a plinkfx recipe of its own:
[sword-clash.ogg](https://github.com/Magistairs/The-Game-Making-Agent-Audio/raw/main/examples/sword-clash.ogg),
two blades ringing and scraping ([recipe](examples/sfx/sword-clash.json)), and
[shotgun-low.ogg](https://github.com/Magistairs/The-Game-Making-Agent-Audio/raw/main/examples/shotgun-low.ogg),
a low, short shot made to repeat ([recipe](examples/sfx/shotgun-low.json)).

> **Status: early (0.6.0).** Four processes work: synthesised sound effects, sound effects from layers of
> recordings, SoundFont music and adaptive music.
> Linux and Windows. Expect changes.

## What it does

You ask Claude for a sound ("a coin pickup", "a calm village loop") and a **process** makes
it. A process is a Claude Code skill plus scripts:

| Process | Makes | Needs |
|---|---|---|
| `sfx-plinkfx` | sound effects synthesised by [plinkfx](https://github.com/maximilianfeix/plinkfx): interface, pickups, jumps, hits, explosions, magic... | ffmpeg, Node.js |
| `sfx-layers` | sound effects that need the grain of a recording (gunshots, explosions, heavy impacts): excerpts of recordings you bring, mixed with a synthesised low end and bands of noise from a recipe | ffmpeg, your recordings |
| `music-soundfont` | instrumental music, as a loop or as a piece with a beginning and an ending: Claude writes the song as Python, which is rendered to MIDI, then to one stem per instrument through a SoundFont, then mixed | FluidSynth, ffmpeg, mido, a SoundFont |
| `music-adaptive` | from one song: the full loop, layers your game can stack or fade, and faster or transposed variants; or, from one song per track, a track set your game switches between on a bar line | same as `music-soundfont` |

Another skill, `setup`, checks what is missing and tells you how to install it.

Every process:

- **runs locally and for free**: no API key, no account, no network once installed, and
  nothing is downloaded;
- **measures its output** (true peak, loudness, leading and trailing silence, loop seam) and
  refuses to write a file that fails. Sound effects are corrected first (gain, silence trim);
- **records** every file it writes, and every SoundFont it used, in `audio-files.json` at the
  root of your project ([format](docs/audio-files.md));
- **has a sheet** (`skills/<process>/sheet.md`) that states its run mode, cost, styles covered
  and how its output is checked, so that you or an agent can choose a process from facts.

What it does not do:

- **It cannot listen.** Measurements catch technical defects, not bad taste: listen to every
  sound before you ship it. The plugin never claims that a sound is good.
- No voice or text-to-speech. No recordings of its own: `sfx-layers` works on the ones you
  bring.
- No audio engine for your game: it makes files, your game plays them.
- It never installs anything by itself: it tells you what to install.

## Install

In Claude Code:

```
/plugin marketplace add Magistairs/The-Game-Making-Agent-Audio
/plugin install tgma-audio@the-game-making-agent-audio
```

Then install the tools the processes use. Python 3.12+ and Node.js are needed in both cases.

**Linux (Debian/Ubuntu)**

```sh
sudo apt install python3-mido fluidsynth ffmpeg musescore-general-soundfont-lossless
```

**Windows**

```powershell
winget install Python.Python.3.13 Gyan.FFmpeg FluidSynth.FluidSynth
python -m pip install mido
```

Then download the MuseScore_General SoundFont from the official
MuseScore archive:
[MuseScore_General.sf2](https://ftp.osuosl.org/pub/musescore/soundfont/MuseScore_General/MuseScore_General.sf2)
into `%USERPROFILE%\soundfonts`.

**Both platforms: install plinkfx (required for sound effects)**

Ask Claude to **"Set up the audio tools"** — the `setup` skill checks everything and
prints the exact `npm ci` line for your system, using the real plugin folder (a
versioned cache path that changes on update). Run that line.

## First use

Open Claude Code in your game project and ask, in your own words:

1. **"Set up the audio tools."** The `setup` skill checks FluidSynth, ffmpeg, mido, Node.js,
   plinkfx and your SoundFonts, and lists what is missing with the install line for your system. An
   installed SoundFont is used at once.
2. **"Add a coin pickup sound."** The `sfx-plinkfx` skill picks a sound from the plinkfx
   catalogue and writes it to `assets/audio/` as WAV and OGG. When none fits, it writes a
   recipe of your project in `audio/sfx/` and changes it from what you hear.
3. **"Make a short calm music loop for the village."** The `music-soundfont` skill first agrees
   the music style with you and records it in `audio/audio-direction.json` (defaults per style),
   lets you choose each track's genre, SoundFont, instruments, tempo and melody (each can be
   skipped), then writes the song as a Python file and renders a measured OGG loop. You can type
   the melody, hum it into a recording or give a picture of a rough score. A hum may be
   inaccurate: Claude corrects it, asks whether it is still your tune, then continues it.

Then listen to both, and ask for changes: the song is code, so "slower", "add a flute" or
"a darker variant for the night" are cheap edits.

## Songs as code

A song is a Python file that defines `SONG`: tempo, key, General MIDI instruments, sections
of `(pitch, beats)` patterns, and the order of the sections. An optional `MIX` sets the gain
of each instrument, `PAN` its place from left to right and `REVERB` its space. `LAYERS` and `VARIANTS` ask for adaptive music.

```python
SONG = {
    "tempo": 90,
    "key": "Dm",
    "instruments": {"flute": 73, "harp": 46},
    "sections": {
        "a": {"flute": [("D5", 2), ("F5", 1), ("A5", 1)],
              "harp": [(("D3", "F3", "A3"), 4)]},
    },
    "form": ["a", "a"],
}
```

Full format: [docs/score-format.md](docs/score-format.md). The song file is run as Python, so
treat it like any other code of your project.

## Scripts

The skills call these scripts; you can run them yourself too (`python` instead of `python3`
on Windows):

```sh
# Check the tools and SoundFonts for a project
python3 scripts/setup_check.py <project>

# List the plinkfx catalogue, or one of its categories
python3 scripts/sfx_plinkfx.py --list [category]

# Render a plinkfx sound effect into <project>/assets/audio/: a catalogue name, or a recipe
# .json file of the project (path relative to <project>)
python3 scripts/sfx_plinkfx.py <project> <name or recipe.json> --category ui|repeated|impact [--variants 1-4]

# Cut an excerpt of a recording into <project>/audio/recordings/, then mix a recipe of layers
# (<name>.layers.json, path relative to <project>) into <project>/assets/audio/
# --source-file, optional: a text file that says where the recording comes from
python3 scripts/sfx_layers.py excerpt <project> <recording> <name> --start <s> --length <s> [--source-file <source.txt>]
python3 scripts/sfx_layers.py render <project> <recipe.layers.json> --category ui|repeated|impact

# Print the notes of a recording of one voice; --correct adds a reading corrected to the key
# (limits: docs/hum-notes.md)
python3 scripts/hum_notes.py <recording> --tempo <bpm> [--transpose <semitones>] [--correct [--key <key>]]

# Report faults of writing in a song before rendering it (docs/score-format.md)
python3 scripts/lint_score.py <song.py>

# Render a song to an OGG loop (--piece: it plays once, with an ending; --preview: a melody
# alone, once through, not recorded; --lead: also print the level of each instrument against it)
python3 scripts/render_music.py <project> <song.py> --soundfont <file.sf2> -o <file.ogg> [--piece | --preview] [--lead <instrument>]

# List the presets of a SoundFont that a song can use (bank 0)
python3 scripts/render_music.py --presets <project> --soundfont <file.sf2>

# Measure a file; fails on a technical defect (targets in scripts/measure_targets.json)
python3 scripts/measure.py <file> --category ui|repeated|impact|music [--loop]
# --describe adds the attack, ring time, spectral centre and band shares of a sound effect
# (docs/describe.md)
python3 scripts/measure.py <file> --category ui|repeated|impact --describe

# Measure every sound of a project's manifest and name those that stand out in their category
python3 scripts/measure.py --all <project>

# Render every sound of a project again from its recorded source; --check only reports which
# would change (format: docs/audio-files.md)
python3 scripts/rebuild.py <project> [--check] [--only <path or pattern>]

# Draw the waveform and spectrogram of a file, or of two on the same scales
# (how to read it: docs/picture.md)
python3 scripts/picture.py <file> <output.png> [--against <other file>]

# Make the M4A copy of a sound in a temporary folder, and print the link to the original
python3 scripts/listening_copy.py <file>

# Write a page that repeats one sound at a rising cadence, to choose between candidates by ear
# (--candidate is repeated; --start and --fastest are the seconds between two plays)
python3 scripts/listening_page.py <page.html> --title <title> --candidate <file> <label> [--current <file>] [--music <file>] --start 0.6 --fastest 0.33

# Compare tracks made with and without the plugin, blind and at equal loudness: write the page and
# its key, then count the answers (protocol: docs/blind-test.md)
python3 scripts/blind_test.py make <page.html> <key.json> --pair <with> <without> [--pair ...] [--seed <number>]
python3 scripts/blind_test.py count <key.json> <answers.txt>

# Check that every audio file and SoundFont of a project has a manifest entry
python3 scripts/audio_files.py check <project>

# Check the project's audio direction, or a song against one of its styles and moods
# (format: docs/audio-direction.md)
python3 scripts/direction.py check <project>
python3 scripts/direction.py song <project> <song.py> --style <name> --mood <name>
```

## Licence

The plugin is under [Apache 2.0 with the Commons Clause](LICENSE): you may use, modify and share it, not sell it or a modified version, as a product or as a hosted or paid service. It is not open source.

## More

- [Product design](docs/design/product.md): goals, pillars, planned processes.
- [Process sheet format](docs/process-sheet.md).
- [Contributing](CONTRIBUTING.md): bugs, features, tests and pull requests.

## Direction and review

Use `/tgma-audio:audio` for planning or reviewing sound design, music, audio feedback or mixing. This guidance needs no asset generation.

---

Made with [The Game Making Agent](https://github.com/Magistairs/The-Game-Making-Agent).
