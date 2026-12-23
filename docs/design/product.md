# The Game Making Agent: Audio — product design

Current milestone: M3, sounds that pass the listening (see [Third milestone](#third-milestone))

## Design status

| Topic | State | Note |
|---|---|---|
| Pitch | decided | |
| Comparable tools | decided | see [market.md](market.md) |
| Audience | decided | |
| Core loop | decided | |
| Pillars and anti-pillars | decided | |
| Interface | decided | |
| Main features | decided | |
| First use | decided | |
| Final scope | decided | |
| Platforms | decided | |
| First milestone | decided | |
| Test strategy | decided | |

## Pitch

A Claude Code plugin of **processes** that make a game's audio: sound effects and music.
Each process is a skill that produces audio, along with a **process sheet** that states:
whether it can run unattended or needs a human step, its cost and API keys, the styles it
covers, and how its output is checked. A project, or any agent working in it, can pick a
process from these facts instead of guessing.

It is a standalone domain plugin. It does not depend on any other plugin, and nothing in
this repository refers to one, except its family name ("The Game Making Agent: Audio", plugin
`tgma-audio`, marketplace `the-game-making-agent-audio`) and the README's closing "Made with" credit line. A
workflow plugin installed in the same project uses its skills like those of any other plugin.

## Audience

Game developers who work with Claude Code, and the agents running in their sessions
(interactive or unattended). Skill level: comfortable with a terminal. No audio
engineering knowledge is assumed. Musical taste and the final judgement stay with them.

## Core loop

- **Every sound:** pick a process from the sheets, produce the asset (or its source: a
  recipe or a score), then measure it automatically (duration, peak, loudness, silence,
  clean loop point).
- **Every PR that adds audio:** the human listens to the batch and accepts it or asks for
  changes. Edits are cheap because the source is code (for example, a faster variant for
  low health).
- **Every project:** choose the processes once, install their tools and soundfonts, then
  reuse them.

## Pillars and anti-pillars

Pillars, each checked by a test:

1. **Every process has a complete sheet.** A test fails when a process lacks a sheet or
   leaves a criterion empty.
2. **Every output is measured.** Each produced sound passes the automatic measurement
   (duration, peak, loudness, silence, loop seam) before it is committed. A layer of an
   adaptive set is not checked for loudness (see [Second milestone](#second-milestone)).
3. **No licence handling** ([decision](decisions.md) of 2026-12-22). The plugin neither refuses,
   asks for, records nor reports a licence or a credit; `audio-files.json` is a technical list of
   the project's files, used by `rebuild.py` and `measure.py --all`.

Anti-pillars:

1. **Never judges a sound by ear.** Agents cannot listen. The plugin never claims that a
   sound "is good": the aesthetic call is the human's.
2. **No runtime audio engine.** The plugin ships no playback or mixing library for the
   game to embed: that belongs to the game's code.

## Interface

- One skill per process (for example `sfx-plinkfx`, `music-soundfont`), each with its sheet
  in `skills/<process>/sheet.md` (format: [process-sheet.md](../process-sheet.md)), plus one
  entry skill that picks a process from the sheets (planned, not built yet).
- A `setup` skill that checks the tools and SoundFonts of a project. It produces no audio, so
  it is not a process and has no sheet.
- An `audio` skill (`/tgma-audio:audio`) of guidance for planning or reviewing a game's sound
  design, music, audio feedback and mixing, in three guides (`sound-design.md`, `music.md`,
  `mixing.md`). The guides name the scripts that make some of their checks (`measure.py`,
  `listening_page.py`). It renders nothing, so it is not a process and has no sheet;
  it is not the entry skill that picks a process.
- Each skill's description starts with `Use when`, followed by the use case, and has at most 220
  characters, since every session loads all of them. A `SKILL.md` has at most 20,000 characters,
  since Claude Code attaches only the start of a skill again after a compaction: what only some
  requests need goes in a guide next to it. Unit tests check all three. The skills name each other
  with the plugin prefix (`tgma-audio:setup`).
- Python scripts in `scripts/` render and measure (see [stack.md](stack.md)). Sources
  (recipes, scores) and outputs live in the project that uses the plugin (for example
  `audio/src/` and `assets/audio/`), with the manifest `audio-files.json` at its
  root ([audio-files.md](../audio-files.md)).
- The user chooses the sound of each track: genre, SoundFont, instruments, tempo, and melody
  if they have one (typed as notes, hummed into a recording or read from a picture of a rough
  score). `music-soundfont` proposes 2 or 3 options that fit the
  genre, plus "choose for me" ([decision](decisions.md)). `music-soundfont` asks for them in an
  interactive session; unattended, it asks nothing (see [Main features](#main-features)).
  `music-adaptive` gathers the same choices; for a track set, the SoundFont, tempo and metre are
  chosen once for the whole set, and only the rest per track.
- The choices made for a style are recorded in the project's `audio/audio-direction.json`
  ([audio-direction.md](../audio-direction.md)). For a later track of that style they are the
  defaults, proposed first so that the tracks of a game match; the user may change them for one
  track, and a different choice may be recorded as another style. Unattended, the music skills use
  the file as it is and never write or change it.
- `runnable-scripts.json`, at the root of the plugin, lists two render scripts
  (`scripts/render_music.py`, `scripts/sfx_plinkfx.py`), so that a program that runs the agent
  unattended can read it and allow them without a manual entry. It only declares them: it grants
  no permission by itself, and the other scripts, `scripts/sfx_layers.py` included, are not listed.
- No agents and no hooks, so the context cost stays small.

## Main features

Planned processes (final scope):

| Kind | Process | Run mode |
|---|---|---|
| SFX | Synthesis through plinkfx (an existing plugin, see [market.md](market.md)): this process adds the sheet, a gain and silence correction, and the project's file list | unattended |
| SFX | Layers of recordings (`sfx-layers`: excerpts the user brings, mixed with a synthesised low end and noise; M3) | human step (the user brings the recordings), then unattended |
| SFX | Processing of recordings or free packs (trim, normalise, variations) | unattended once files exist |
| SFX | BYOK generation | human step |
| Music | Song as code → MIDI → one stem per instrument through soundfonts → scripted mix and export | unattended once tools and soundfonts are installed |
| Music | Processing of BYOK or free tracks (loop cut, normalise) | unattended once files exist |
| Music | Adaptive music (`music-adaptive`: layers and variants from one score, or a track set from one score per track; M2) | unattended |

Plus one shared measurement tool used by every process. SFX synthesis is not rebuilt here: plinkfx already does it, with its own measurement, so this plugin's own work is the music and the sound effects mixed from recordings.

**Built so far (M1):**

- **`sfx-plinkfx`** (`scripts/sfx_plinkfx.py`): renders a plinkfx catalogue sound by name, or
  a recipe JSON file of the project, to
  WAV, corrects its gain and silence (no silence cut on a loop sound; each correction comes from
  measuring the render twice, and when the two measurements differ it stops with exit 2, writes
  no sound, and keeps the raw WAV, both results and the ffmpeg logs in
  `.tgma/state/sfx-mismatch/<sound>/` of the project, never in a temporary destination), encodes the OGG with
  ffmpeg, measures each file it keeps against the `ui`, `repeated` or `impact` target (and the loop seam
  for a loop sound), then writes them to `assets/audio/` and records them in the
  manifest. `--format ogg|wav|both` (default `both`) chooses the files kept; the skill
  passes `--format ogg` for a web game that loads OGG, so that a build copying `assets/` does
  not ship both. It never limits or compresses, so a peaky sound can still miss its targets: a
  sound that fails is not written, and the skill offers another one (or, for a recipe of the
  project, a change to it). It refuses to overwrite a sound of the project that the manifest
  records from another source (a catalogue sound and a recipe of the same name, for example)
  unless `--replace` is given. `--variants N` (2 to 4) writes plinkfx takes of a repeated sound
  as `<name>-1` to `<name>-N`, all or none. `--list [category]` prints the pinned plinkfx catalogue (name,
  category, description), so that an agent under a command allowlist can pick a sound without
  running plinkfx itself; the skill renders a known name directly, otherwise lists one category
  (its list of category names must match the pinned plinkfx, a functional test checks it), and
  keeps the unfiltered list for broad discovery. `--show <sound>` prints the parameters of a
  catalogue sound as JSON, the start of a recipe. It checks for Node.js before running plinkfx and gives its install
  line when it is missing. With the measurements of each sound it prints its shape (`--describe`,
  below), as information, which the skill reads against the request before the human listens.
  When no catalogue sound fits, the skill makes a recipe of the project: its guide
  (`skills/sfx-plinkfx/recipes.md`) says what each field does and which change answers a remark
  such as "too high" or "no weight", one change per candidate, starting from the measures of a
  sound the user already chose, if any. After two rounds still heard as artificial on a shot, an
  explosion or a heavy impact, the skill offers `sfx-layers`.
- **`music-soundfont`** (`skills/music-soundfont/`, `scripts/render_music.py`): the skill
  first gathers the brief (style, use in the game, mood, approximate length, whether the track
  loops or is a piece that ends (M3, below), and whether a loop must crossfade with another loop
  of the project), asking for what is missing or,
  unattended, taking it from the design documents or assuming it and saying so. It takes
  the SoundFont, instruments, tempo range and key from the audio direction file; without one, it
  proposes them to the user and records them once agreed (unattended, it picks instruments that
  fit the style). In an interactive session it then has the user choose, for each track, the
  genre, SoundFont, instruments and tempo (2 or 3 options and "choose for me", one answer may
  hand over the rest) and optionally a melody that becomes the song's theme (typed notes such as
  `C4 D4 E4`, or read from a recording or a picture: M3, below); it skips what the request settles, offers no choice that breaks the crossfade
  of two loops (see [Interface](#interface)). It then writes the
  song, with a melody of its own when none was given, and runs the score lint (below) before the
  render: it changes the song for each finding, or keeps it when the style wants it and names it
  in the hand-over. High instruments and silent drums are matters of taste: it reports them, and
  changes the song for them only when the brief or the user asks. Moods of one theme that the game crossfades between are written from the
  first song file: same key, chord progression bar for bar, tempo (or a 2:1 ratio), loop length
  and theme, with another arrangement. The script renders it to
  MIDI, then each instrument to a 32-bit float stem with FluidSynth (at most 4 stems at a time,
  fewer on a machine with fewer cores, since each FluidSynth process holds the whole SoundFont in
  memory). ffmpeg mixes the stems
  (gain per instrument from the song's `MIX`, stereo position from its `PAN`), wraps the tail that rings past the end back
  onto the start of the loop (reverb of the song: M3, below) and exports an OGG at the `music` loudness target. The loop is
  measured, loop seam included, then written and recorded with the
  SoundFont it used. A SoundFont without an entry gets one, with no source, once the render
  passes; an existing entry is never changed. No WAV is kept. `--soundfont` takes a path
  or a file name, searched in the project's audio folders and the system SoundFont folders, and
  may be omitted when the manifest has one SoundFont. `--lead <instrument>` also prints the loudness
  of each instrument as it is in the mix and its distance to that one, as information, never a
  failure (a song only, not a track set). `--presets` renders nothing: it lists the presets of a
  SoundFont that a song can use (bank 0).
- **Shared measurement tool** (`scripts/measure.py`, targets in
  `scripts/measure_targets.json`): reports duration, sample and true peak, loudness (maximum
  momentary for a one-shot sound effect, integrated for a loop or music), leading and trailing
  silence, clipped runs, DC offset, the longest inner silence and the loop seam jump. It fails on
  any clipped run (3 samples or more in a row at full scale: a clean peak touches it once or
  twice), a DC offset above 1 % of full scale in a channel (it eats headroom and clicks at start
  and stop), an inner silence longer than the category's `max_inner_silence_s` (0.2 s for SFX,
  which leaves room for the gap of a double beep; 1 s for music, one beat at 60 BPM; a shorter
  dip than 1 ms is a wave crossing zero), a true peak
  above -1 dBTP, a loudness more than 2 LU from the category target (`ui` -20, `repeated` -24, `impact` -16,
  `music` -18 LUFS; not checked under 400 ms, except for a one-shot `repeated` sound, measured
  with silence added after it while the file itself is not padded), leading or trailing silence below -60 dBFS
  longer than the category limit (0.1 s for SFX, 0.5 s for music), or a clicking loop seam.
  Duration is reported, not checked. For music it also prints the width (`side under mid`, in dB,
  with a warning when the track is close to mono, more than 12 dB under)
  and the `quietest passage` (how far the quietest 3 s are under the loudness of the whole file,
  and when; nothing for a shorter file), as information only, never a failure. A layer is measured with no category target: true peak,
  clipped runs, DC offset, loop seam, and a refusal when the whole file is silent (a layer may
  rest, so no silence length). `--describe` adds the shape of a sound effect in numbers
  ([describe.md](../describe.md)): attack, ring time, spectral centre and the energy in three
  bands (it gives no values for a file longer than 10 s or a silent one). `--all <project>` measures again every manifest entry that has a category, and names the
  files more than 2 LU from the median of their category as outliers.
- **Score as code** (`scripts/score.py`, format in [score-format.md](../score-format.md)): a
  Python `SONG` dictionary becomes a type 1 MIDI file, one track per instrument, with a
  General MIDI drum kit on channel 10, velocity per instrument and per note, and two variants
  that may be combined: `--tempo-factor` and `--transpose N` (whole semitones, drum kit and
  written key unchanged; a note pushed outside 0..127 is an error naming the instrument). A
  mistake in the structure of the song (no `SONG`, a missing key, a bad tempo, an empty
  instrument or section list, an unknown section in the form) gives one sentence,
  `<file>: <message>`, and exit code 2, in `score.py` and `render_music.py` alike. This is the
  first step of the music process. Without mido, `score.py`, `render_music.py`, `lint_score.py`
  and `direction.py` still print their help, and give its install line with exit code 2 when they
  need it; `rebuild.py` still renders the sound effects, and names each song it skips with that
  line (exit code 1).
- **Score lint** (`scripts/lint_score.py`, see [score-format.md](../score-format.md#lint)):
  before any render, prints one line per fault of writing that a song's notes show: notes out
  of the key's scale, flat velocity across the song, chords in the low register, an instrument
  that plays nothing, one bar repeated many times in a row, an instrument that stays high (more
  than a quarter of its note time at or above G5) and drums that rest for more than 2 bars in a
  row, the loop point included. The limits of the last two are starting points for what to report,
  not rules of writing. A finding is a fact about the
  notes, never a verdict on the music (anti-pillar 1), and never blocks a render. It exits 1 with
  findings (0 with `--report`) and 2 on a song that cannot be loaded. `music-soundfont` and
  `music-adaptive` run it before a render.
- **Manifest of audio files** (`scripts/audio_files.py`, format in
  [audio-files.md](../audio-files.md)): `add` and `check` on the project's `audio-files.json`,
  which holds each file's path, kind, source, SoundFonts, category and whether it loops. `check`
  names each problem on its own line, sorted by path: a missing entry, an entry whose file or
  project source (`.json` or `.py`) is missing, and a malformed manifest, without a traceback. It
  checks no licence. A project that only has the former `audio-licences.json` is read from it, and
  the first write renames it; fields the user added to an entry are kept.
- **Rebuild** (`scripts/rebuild.py`, see
  [audio-files.md](../audio-files.md#rebuilding)): renders every `sfx` and `music`
  entry of a project's manifest again from its recorded source, with the script that made it
  (a music entry without `loop` is a piece), and prints one line per file: `same`, `changed` (duration, true peak and loudness before and
  after) or `skipped: <reason>`. Without `--check` it replaces a changed file and updates its
  entry; with `--check` it renders to a temporary folder and changes nothing. `--only` takes a
  manifest path or a `*`/`?` pattern. An entry missing a needed key (`source`, `category`, one
  SoundFont for music) is skipped, never guessed; adaptive music (a song with layers or
  variants, and the loops of a track set) and third-party sounds are skipped too. It exits 1 on
  a render failure (and, with `--check`, on a file that would change), 2 on a missing or broken
  manifest or an `--only` that matches nothing. `changed` is a byte difference, not a verdict on
  the sound (anti-pillar 1). The README documents it; no skill calls it yet.
- **Audio direction** (`scripts/direction.py`, format in
  [audio-direction.md](../audio-direction.md)): a project records the defaults of each music
  style in `audio/audio-direction.json` (SoundFont, instruments, and per mood a tempo range and a
  key), so that two tracks of one style match unless the user changes one. `direction.py check`
  checks the file; `direction.py song` checks a song's instruments, tempo and key against a style
  and mood. `music-soundfont` writes the file with the user and runs both commands, the second
  only against a style and mood that the track follows.
- **Sound picture** (`scripts/picture.py`, how to read it in [picture.md](../picture.md)): draws
  one audio file, or two on the same time and frequency scales with `--against`, as a PNG of
  its waveform above its spectrogram, with ffmpeg only, so that a change can be seen before it
  is heard. It never judges the sound (anti-pillar 1). It is a stand-alone script that the
  README documents: no skill calls it yet.
- **Listening page** (`scripts/listening_page.py`): writes one HTML file with the sounds
  embedded (`--candidate <file> <label>`, repeated, and optionally `--current <file>`), which
  needs no network (its content security policy refuses every request). The user picks one
  sound and plays it repeatedly, from `--start` seconds between two plays; "Speed up" shortens
  the interval down to `--fastest`, the fastest cadence the game reaches, so that a sound that
  repeats fast is judged at that cadence. It plays at a constant volume. `--music <file>` adds
  one game music track that loops under the sounds, off when the page opens, with a volume
  control; `sfx-plinkfx` adds it only when the user asks to hear the sounds over the game's mix.
  The skills give it the WAV files, or M4A copies when there is only an OGG.
  The page is written outside the game's assets, never judges a sound (anti-pillar 1) and is not
  a playback engine for the game (anti-pillar 2). `sfx-plinkfx` and `sfx-layers` call it, and send
  the page in the conversation when a tool of the session can; the README lists it.
- **Setup** (`skills/setup`, `scripts/setup_check.py`): see *First use*.
- **Hand-over** (every process skill): each output OGG is given as a Markdown link to its
  absolute `file://` path (a bare URL is often not clickable in a terminal). When a tool of the
  session can send files, the skill also sends an M4A copy made in a temporary folder, since some
  phones cannot read OGG. `scripts/listening_copy.py` makes the copy and prints the link, one
  command for every skill; the copy is for listening only, and a loop's seam is judged on the OGG,
  because AAC can add a short gap there. Otherwise, in an interactive session, the skill (except
  `sfx-layers`) offers to play the file with `ffplay`. It never plays a sound unasked, since the
  user may be away from the machine, and never gives a verdict.
  To compare several sounds, or a new sound with the game's current one, `sfx-plinkfx` and
  `sfx-layers` build a listening page (above). With a current sound, `sfx-plinkfx` reports each
  candidate's difference in maximum momentary loudness (in true peak under 0.4 s in `ui` and
  `impact`), and its spectral centre and high band against that sound. `music-soundfont` and `music-adaptive` also report the
  measured values and what to listen for, with the style and mood of the audio direction used
  (or that the project has none). `music-soundfont` first rereads the request against the song
  (each instrument the user named keeps its role in every section). It also names the instruments
  (and which ones the user did not ask for), the SoundFont, the
  tempo and who chose the melody (the user or the agent, and for a recording or a picture which
  notes were corrected), and the quietest passage with its time and cause, which it fills only when
  the brief or the user asks, since it can be a hole or a wanted rest, and
  `music-adaptive` asks the user to hear the layers alone
  and together, each variant, and each loop of a track set. When the game will fade layers or
  switch tracks, it also gives one preview OGG, kept outside the game's assets, that plays
  these changes, with the time of each; `music-soundfont` gives the same kind of preview for
  several moods of one theme. When the
  user hears clipping or
  dropouts that the measurements do not show, `music-soundfont` first checks the file with
  one ffmpeg command, since playback in a virtual machine often stutters.
- **File names in commands** (every process skill, and the sound design guide of `audio`): a song,
  set, recipe, input sound (from a sound pack, for example) or output file or folder name with a control character or a shell metacharacter (``$ ` " \ ; & | < > ( )``)
  is never put in a shell command: the skill stops and asks the user to rename it, since the
  shell expands the command before any script check. Every path in the skills' commands is
  double-quoted, and a unit test checks it.
- **Examples** (`examples/`): 24 loops written as songs, 8 styles in three moods each
  (`music/<style>/calm`, `epic`, `action`; separate loops, each at its own tempo, not made to
  crossfade), all rendered through MuseScore_General from a
  request that gave only a genre and a use (seven had their melody moved one octave down later,
  since that register was refused by ear in a game), and two sound effects made from plinkfx recipes
  (`sfx/sword-clash.json`, `sfx/shotgun-low.json`), with their OGG files and their own manifest; the README
  links to them. `night_walk.py`, with no OGG, is the sample song the `music-soundfont` skill
  points to.

**Built so far (M2):**

- **`music-adaptive`** (`skills/music-adaptive/`, `scripts/render_music.py`): from one song
  file, the full loop plus its layers and variants below, measured as decided in
  [Second milestone](#second-milestone), each recorded in the manifest, and written
  only if all of them pass. The skill picks layers when the same music gets fuller, or goes on
  under a part added while an event lasts (a boss is alive), and a track set when the game moves
  to a clearly different piece. When a request names stages or a boss, it asks before composing
  whether the music must change or stay the same and get heavier, since tracks that share theme,
  chords and tempo are heard as one piece; unattended, it follows the ticket and says so.
- **Layers** (`LAYERS` in the song file, see [score-format.md](../score-format.md#layers)):
  `{layer name: [instruments]}`. `score.py` refuses an unknown instrument or one listed twice;
  `render_music.py` also requires every instrument in a layer, no empty layer and layer names
  in `a-z`, `0-9`, `_`, `-`. It writes, next to the full loop, one `<output name>-<layer>.ogg`
  per layer with the same length, `MIX` gains, `PAN` positions, `REVERB` and overall gain as the loop. A layered song and
  its layers are encoded at Vorbis quality 10 (5 otherwise).
- **Variants** (`VARIANTS` in the song file, see
  [score-format.md](../score-format.md#variants)): the tempo factor and the transposed variant
  above, combinable. `render_music.py` renders each as its own loop,
  `<output name>-<variant>.ogg`, with the song's `MIX`, `PAN` and `REVERB`, without layers.
- **Track sets** (`SET` in a file of its own, read by `scripts/render_music.py`): for a game
  that switches between tracks on a bar line. `SET` holds `tempo`, `tracks` (`{track name: song
  file}`, relative to the set file) and optionally `metre` (4/4 by default), `key` (left out for
  a key per track) and `switch_bars` (a switch point every that many bars, 1 by default). Before
  anything is rendered, a track whose tempo, metre or key differs from the set, whose loop is
  not a whole number of bars, or that declares `LAYERS` or `VARIANTS` is refused. The whole set is
  rendered through one SoundFont, each track with its own `MIX`, `PAN` and `REVERB`. Each track is rendered and measured as a full `music` loop, `<output name>-<track>.ogg`, and recorded in
  `audio-files.json`; only if all of them pass, `-o` (a `.json` file) receives the set manifest:
  `sample_rate` and, per track, `file`, `loop_samples`, `tempo` and `switch_points` (samples from
  the loop start, each rounded on its own). It ships no switching logic (anti-pillar 2): the
  `music-adaptive` skill (menu music stays with `music-soundfont`) shows in prose and a Web Audio example how
  a game switches at the next switch point of the playing track. The format is in
  [score-format.md](../score-format.md#track-sets), and the README lists track sets.
- **Metre** (`metre` in a song, for example `(3, 4)`, 4/4 when absent): `score.py` checks it,
  `lint_score.py` uses it for the length of a bar, and track sets use it for their bar grid. It
  is not written into the MIDI file.

**Built so far (M3):**

- **`sfx-layers`** (`skills/sfx-layers/`, `scripts/sfx_layers.py`): one-shot sound effects mixed
  from recordings the user brings, with ffmpeg only. `excerpt` cuts up to 4 s of a recording into
  `audio/recordings/` (mono) and records it, with its source when `--source-file` gives one (a text
  file, so that no shell expands what a third party wrote). `render` mixes a recipe `<name>.layers.json` of three kinds of layers, `recording` (at
  least one), `thump` (a sine that slides down) and `noise` (a band of pink noise), with an optional
  soft saturation. The sound is then levelled, trimmed, measured and written like a `sfx-plinkfx`
  sound (two measurements before each correction, the `ui`, `repeated` or `impact` target, printed
  shape, `--format`, `--replace`). It makes no loop and no variants. `rebuild.py` renders it again from its recipe. The skill's guide
  (`recipes.md`) holds the fields, three recipes kept after listening (shotgun, sniper, grenade)
  and which change answers a remark.
- **One track of a set heard first** (`music-adaptive`): in an interactive session, the first track
  is rendered alone and the user listens to it before the others are written; unattended, the set is
  written whole and the report says that nobody heard a track first. Each track has its own melody
  and at least other instruments or another rhythm.
- In the entries above: the `repeated` category, the printed shape and the recipe method of
  `sfx-plinkfx`, the lint findings on high instruments and silent drums, the quietest passage, the
  warning on a track close to mono.
- **Reverb and width** (`REVERB` in the song file, see
  [score-format.md](../score-format.md#reverb)): how much of each instrument goes into FluidSynth's
  stereo reverb, with the size and level of the room. It applies to loops, layers, variants, the
  tracks of a set and pieces; a song without it renders as before. In a loop, up to 30 s of
  tail is mixed back onto the start, and the render names an instrument that still rings then,
  whose rest is cut. The skill gives every style that is not dry a reverb, with the bass and
  the kick nearly dry. When the width carries its warning, it widens the track and renders again,
  or names the warning and why it stays.
- **Arrangement guide** (`skills/music-soundfont/arrangement.md`): read before the song is written,
  unattended too. It covers the General MIDI programs that fit each style, the role of each
  instrument, kept from start to end, a regular bass
  figure, and the sound and phrasing of the lead. In an interactive session, the skill offers two
  short samples of a bowed or wind lead on two presets. It measures the lead against each other
  instrument at its level in the mix (`--lead`), and lowers, thins out or moves one that is as loud. These are
  principles, not checks: the user's request, then the style, win over them.
- **Piece** (`music-soundfont`, `render_music.py --piece`, see
  [score-format.md](../score-format.md#loop-or-piece)): a track that plays once, with an intro, a
  build and an ending (cutscene, trailer, credits, sometimes a menu theme). The render keeps what
  rings after the last note instead of mixing it back onto the start, then ends in silence. It is
  measured like a loop but for the seam, and its manifest entry has no `loop`. A song with `LAYERS`
  or `VARIANTS`, and a track set, are refused. The loop stays the default, and the rule for
  gameplay music.
- **Melody from a recording or a picture** (`music-soundfont`, guide `melody.md`,
  [decision](decisions.md) of 2026-12-22): the user hums their
  tune (one voice, 60 s at most) or gives a picture of a rough score (one melody line, or note
  names). `scripts/hum_notes.py --correct` ([hum-notes.md](../hum-notes.md)) reads the recording on the
  user's machine, at a tempo they give, and prints the notes, raw and corrected to the key; Claude
  reads the picture itself and marks each doubt. The skill plays the corrected melody alone
  (`render_music.py --preview`, kept in `preview/`, neither measured against the checks nor
  recorded in the manifest), says in plain words what it corrected or guessed, and asks one
  question: is it your tune? Only then does it write the song, which keeps the theme (on an
  instrument that sustains, a note the voice cut short is held until the next one), continues it
  and brings it back. A user who asks for exact notes corrects them as text, and they enter the song
  unchanged. Unattended, a melody nobody confirmed is never used as the user's.
- **Blind test** (`scripts/blind_test.py`, protocol in [blind-test.md](../blind-test.md)): a tool
  for the owner of this plugin, which no skill calls. Before a release, it puts pairs of tracks made
  with and without the plugin on one HTML page, at equal loudness and in a random order, with the
  key in a separate file, then counts the owner's answers. It never judges a track itself
  (anti-pillar 1).

**Music process.** Claude writes the song as code. The code is rendered to MIDI, then each
instrument is rendered through a soundfont, and a script mixes the stems and exports the
song. The free baseline is FluidSynth for rendering and ffmpeg for mixing. Reaper is an
optional mixing back-end of the same process (scripts or an MCP server) for users who own
it. The style comes mostly from choosing soundfonts that fit the game. A style reference
(a description of a reference track, never its melody) is a human input.

The trade-off this keeps hard: reproducible, unattended output versus audio quality. Free
soundfonts and a scripted mix are below what a human produces in a DAW.

## First use

Install the plugin, then run the `setup` skill. It stops at once on a Python older than 3.12,
then checks the tools (FluidSynth, ffmpeg,
Node.js, the pinned plinkfx), the Python package mido, and that at least one soundfont is installed (in
the project's audio folders or the usual system folders). It
prints one `ok` or `missing` line per item, with the Linux and Windows install lines for a
missing one, and installs nothing. An installed soundfont is `ok` at once, with or without a
manifest entry, and the path of each one is listed under that line, so that the music skills can
offer them; an audio manifest that cannot be read is reported and makes the check fail. So does
a `runnable-scripts.json` of the plugin (see [Interface](#interface)) that is missing or does not
list these two render scripts: the plugin is then to be updated or reinstalled, and an interactive
session can still render.
plinkfx normally comes with the plugin, since Claude Code
installs its npm dependencies; a development checkout runs `npm ci` (see
[stack.md](stack.md)).

The recommended SoundFont is MuseScore_General. A SoundFont reached through several paths (a
system link) counts once, and one whose name has a shell or control character is reported as
skipped, to be renamed. Setup asks nothing about licences, and does not choose the SoundFont of the
music: that is a choice per track, or per track set.

Then produce one SFX and one short loop. Target: a first result within 15 minutes, once the
tools are installed.

## Final scope

- About 7 processes (the table above) and one shared measurement tool.
- Outputs: WAV source renders and OGG (or the format the project asks for) game assets.
- A melody given as a hummed recording or a picture of a rough score, adopted in M3
  ([decision](decisions.md)).
- Out of scope: voice acting and TTS, 3D or spatial audio, any runtime engine.

## Platforms

Distributed as a Claude Code plugin (`claude-plugin`), through a marketplace in this
repository. Runs on Linux and Windows. The first output target is web games (Web Audio).
The rendered files fit any engine.

## First milestone

**M1: plinkfx SFX and soundfont music.**

- In: the sheet format; the SFX process that drives plinkfx; the soundfont
  music process (FluidSynth and ffmpeg baseline) producing one loop; the shared
  measurement tool; the project's file list; the setup skill.
- Out: Reaper back-end, BYOK processes, adaptive music (M2, below), any synth of our own.
- Proves all three pillars on two real processes, one SFX and one music.

## Second milestone

**M2: adaptive music.** Aligned layers and variants rendered from one score (epic #110). From
one song file the user gets the full loop plus, on request, a set of layer loops (for example
base, percussion, lead) and named variants. The layers share the full loop's length and loop
point, so the game can cross-fade or stack them. A tempo variant changes the loop length, so
it is a separate loop, not a layer.

Decisions (2026-12-13):

- **Structure:** a new process `music-adaptive`, with its own skill and sheet, that reuses
  `scripts/render_music.py`.
- **Measurement:** the full mix is checked against the `music` target. Each layer keeps the
  mix gain and is checked only for true peak, clipped runs, DC offset, total silence and loop
  seam. A test checks that the layers sum back to the full mix.
- **Sparse layers:** a layer is exempt from the leading and trailing silence limits of
  `music`, but a layer that is entirely silent is refused.
- **Variants:** the existing tempo factor, plus a transposed variant (a whole number of
  semitones, drums untouched). Other variants (re-orchestrated, stingers, transitions) stay
  out.
- **Track sets** (2026-12-14): a mode of `music-adaptive`, not a process of its own. Game
  music almost always needs clean hand-overs between tracks, so the set's tracks share a bar
  grid and switch points. Menu music is the exception and stays with `music-soundfont`.

Out: the process picker (entry skill), the processing of recordings or tracks, BYOK
generation, the Reaper back-end, and any runtime cross-fading or playback logic for the game
(anti-pillar 2).

Exit criteria:

1. In an empty sample project, the functional test (`pytest -m functional`) renders one song
   with at least 2 declared layers into the full loop and one OGG per layer. All of them have
   the same sample count, and each file passes the checks that the measurement decision above
   gives it. A layer is exempt from the leading and trailing silence limits of `music`, but
   an entirely silent layer is refused.
2. A unit test checks that the decoded layers, summed, match the full mix decoded from the
   same render within a tolerance stated in the test (placeholder: residual peak below
   -50 dBFS). Open choice for the human: the built unit test meets this placeholder with smooth
   test tones, but on a real render (`examples/night_walk.py`) the decoded layers differ from
   the decoded loop by up to about -35 dBFS peak (about -58 dBFS RMS), from Vorbis coding
   noise. Whether the tolerance should hold on real renders, and at what value, is not settled.
3. The same test project renders a faster variant (tempo factor > 1) as its own loop, which
   passes `measure.py --category music --loop`.
4. The test project's file list has one entry per layer and variant, naming its SoundFont.
5. `music-adaptive` has a complete sheet: the sheet test passes, and Run mode says
   `unattended`.
6. A failed measurement of any layer or variant leaves the project unchanged (unit test). An
   entirely silent layer is such a failure; leading or trailing silence in a layer is not.
7. The same test project renders a transposed variant: a variant made with `--transpose`
   leaves the drums unchanged and passes `measure.py --category music --loop`.

## Third milestone

**M3: sounds that pass the listening.** Sound effects and music alike ([decision](decisions.md) of
2026-12-21). In a real game, the six weapon sounds made with `sfx-plinkfx` were all replaced by
ear, and the music was sent back several times; the plugin learned nothing from it. M3 puts what
those listening rounds taught into the processes.

- **Layered sound effects, a prototype.** A process that builds a sound from layers written in a
  recipe: excerpts of recordings the user provides, plus a synthesised low end and noise, mixed
  by ffmpeg, levelled, measured and recorded with each source. It is judged by ear
  on three weapon sounds of a real game (shotgun, sniper, grenade), made again by the plugin
  alone, before the process is adopted or dropped. Outcome (2026-12-22): adopted as `sfx-layers`
  after the owner heard the three sounds as the game's own.
- **A method in `sfx-plinkfx`.** How to make and change a recipe (what each parameter does, which
  one answers "too high", "too dry", "no weight"), and the measured shape of each candidate
  (`measure.py --describe`) read against the request before the human listens.
- **Music.** The faults that listening found (melodies and arpeggios too high, a passage clearly
  quieter than the rest) are reported by the tools before a loop is handed over, and one track of
  a set is approved by ear before the others are written.
- **Melody from a voice recording or a picture, a prototype** (decision of 2026-12-15). Outcome
  (2026-12-22): adopted after the owner tried it on their own recordings and sketch. The reading of
  an untrained voice is still imperfect ([hum-notes.md](../hum-notes.md#how-far-it-has-been-tried)),
  which is why the skill corrects it and asks whether it is their tune.

How it is judged: the number of listening rounds before the owner accepts a sound, and whether
the sound stays in the game. This is one owner's ear on a few kinds of sound: a value learned
from it (a share of high frequencies, a level) is reported as information, never a failed check.

Out: BYOK generation, the Reaper back-end, a synthesis engine of our own, any download by the
plugin (the user provides the recordings), and runtime playback logic (anti-pillar 2).

## Test strategy

- Unit tests (Python, pytest) for the measurement tool, the sheet check, the file list
  check, score → MIDI, the setup check and the process scripts (external tools
  faked). Details: [tests.md](tests.md).
- Functional test: in an empty sample project, each process produces its output, and the
  output is measured against thresholds.
- Listening is human, once per PR that touches sound. Before a release, the owner also runs the
  [blind test](../blind-test.md); a release where the tracks made without the plugin win needs
  their explicit decision.

## Invariants

- A process writes a file into the project only after it passes the measurement; a failure
  leaves the project unchanged.
- Every file a process writes gets its entry in `audio-files.json`, with the SoundFonts it
  used. The fields that the user added to an entry are never deleted.
- One exception to both rules above: the preview of a melody to confirm, kept in `preview/`,
  outside the game's audio folders.
- A recording of the user's voice is read where it is: never copied into the project nor sent to an
  online service.
- The plugin neither refuses, asks for, records nor reports a licence (pillar 3).
- No skill or script installs a tool or downloads anything: they say what is missing and
  give the install line.
- The same score and options always give the same MIDI bytes; renders are deterministic (the
  functional test renders a sound effect and a music loop into two empty projects and compares
  the audio bytes and manifest entries).

## Non-goals

- Judging how a sound sounds (see anti-pillars).
- A runtime audio engine.
- Voice acting, TTS and spatial audio (a hummed melody is an input, not a voice).
- A library of ready-made sounds: existing packs enter through the processing process.
- A synthesis engine of our own for SFX: plinkfx covers it. The low end and noise of `sfx-layers`
  only support a recording: a recipe without one is refused.

## Trade-offs

- **Simple mix by default.** ffmpeg sets a gain and a stereo position (`PAN`, a level per
  channel, not a spatial effect) per instrument and the loudness target. The only effect is
  FluidSynth's reverb (`REVERB`): no equaliser, no compression. A polished mix needs Reaper (optional) or the human.
- **Layer fidelity versus file size.** Layers only sum back to the loop as closely as the lossy
  Vorbis encoding allows, so a layered song and its layers are encoded at quality 10, about
  3 times larger than the quality 5 of a plain loop.
- **Recordings in the repository.** The excerpts `sfx-layers` mixes stay in the game's repository
  (about 96 kB per second each), so that a sound can be rendered again from its source.
- **No licence handling.** Users manage their licences themselves, for SoundFonts and recordings
  alike, so a game can ship audio whose licence nobody checked.
- **Measurement is not quality.** The measurements catch technical defects, not an ugly
  sound: every audio PR waits for a human listen.
