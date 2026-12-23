---
name: music-adaptive
description: Use when composing adaptive or interactive music with layers to stack or fade, faster, slower or transposed loop variants, or tracks that switch on a bar line. Measure each OGG and record it in the project.
---

# Adaptive music: layers, variants and track sets

See [sheet.md](sheet.md) for what this process costs and produces. If a tool or a SoundFont
is missing, run the `tgma-audio:setup` skill: never install or download anything.

Choose by what the game reacts with:

- **Layers**: the same music gets fuller or thinner (intensity), or goes on unchanged under a
  part added while an event lasts (a boss is alive).
- **Variants**: the same music, faster or transposed.
- **Track set**: the game leaves one piece of music for a clearly different one (another place,
  another melody). Go to [Track sets](#track-sets).

When the request names stages or a boss, ask before composing whether the music must change or
stay the same and get heavier, even if a ticket already lists tracks. Tracks that would share
theme, chords and tempo are heard as one piece: make them layers of one song. When nobody can
answer, follow the ticket and say so. A track set takes no `LAYERS`: render each layered song on
its own.

Menu music hands over to no track on a bar line: make it with `tgma-audio:music-soundfont`.

**File names in commands.** If a file or folder name in a song, set or output path has a control
character, newline included, or one of ``$ ` " \ ; & | < > ( )``, never put it in a shell
command: stop and ask the user to rename the file.

1. **Write the song** as in steps 1 to 3 of
   `${CLAUDE_PLUGIN_ROOT}/skills/music-soundfont/SKILL.md` (brief and choices, song file and
   its lint, SoundFont). Its step 5 applies too: `MIX`, `PAN`, `REVERB`, and a track close to mono.
2. **Declare what the game needs** next to `SONG`, only what was asked for (format: *Layers*
   and *Variants* in `${CLAUDE_PLUGIN_ROOT}/docs/score-format.md`):

   ```python
   LAYERS = {"base": ["keys", "bass"], "percussion": ["drums"], "lead": ["lead"]}
   VARIANTS = {"fast": {"tempo_factor": 1.25}, "low": {"transpose": -3}}
   ```

   Layers share the full loop's length and loop point, with every instrument in one layer. A
   variant is a loop of its own, without layers: a tempo variant has another length, so the
   game switches to it and cannot stack it on the layers. Ask what the game reacts to when
   the request does not say; when nobody can answer (unattended run), take it from the
   project's design documents, and say what you chose at hand-over.
3. **Render** everything in one command (`python` instead of `python3` on Windows). The song
   file is run as Python code: if neither you nor the user wrote it in this session, read it
   before rendering.

   ```sh
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/render_music.py" "<project folder>" "audio/src/theme.py" \
       --soundfont "<name of the SoundFont>" -o "assets/audio/theme.ogg"
   ```

   It writes `theme.ogg`, one `theme-<layer>.ogg` per layer and one `theme-<variant>.ogg` per
   variant, each with its manifest entry. The full loop and each variant are checked with
   `scripts/measure.py --category music --loop`. A layer is checked for true peak, clipped runs,
   DC offset, loop seam and total silence only: it is quieter than the loop by design and may rest.
4. **Fix a failed check** (exit 1: nothing at all is written or recorded) as in step 6 of
   `tgma-audio:music-soundfont`. A silent layer needs notes or a different grouping.
5. **Hand over** the full loop, each layer and each variant as in step 7 of
   `tgma-audio:music-soundfont` (links, M4A copies to send, the preview below included).
   Never give a verdict on the sound. The render prints no measured values for a layer that
   passes. Ask the user to listen to the layers alone and together, and to each variant.

   **Preview the changes** when the game will fade layers or switch tracks, since separate loops
   do not let the user hear a hand-over: with ffmpeg, make one OGG outside the game's assets,
   about 10 s per state (song alone, layer added, layer gone, next track), at the volumes and
   fades the game will use, its peak under 0 dB. Give it a descriptive English name, since users
   share previews, and list the second of each change.

Playing, fading and syncing the layers is the game's work (this plugin ships no playback code):
start them together and keep them running, changing only their volume, from a bar line. A layer
that leaves fades out over a few bars, since a cut is heard as a drop. A decoded stereo loop
takes about 0.4 MB per second in Web Audio: on a phone, load only what plays and what comes next.

## Track sets

1. **Write one song per track** (step 1 above), a whole number of bars each, without `LAYERS`
   or `VARIANTS`. The whole set has one SoundFont, `tempo` and `metre`: have the user choose
   them once, and only the rest per track. Write the songs for each other: the same key, or
   keys that can follow one another.

   **One track first.** In an interactive session, write, lint and render the first track alone
   (`tgma-audio:music-soundfont`) and have the user listen to it before you write the others:
   a remark on the first (too high, a hole, the wrong instruments) applies to all of them, and
   a set written whole is rewritten whole. Give this trial render the file name the set will
   write for that track (`-o "assets/audio/<set>-<track>.ogg"`): the render of the set then
   replaces it, and no extra file or manifest entry is left. Unattended, write the set, and
   say in the report that nobody heard a track before the others were written.

   **Tracks that differ.** Tracks that share their chords, instruments and rhythm are heard as
   one track: give each its own melody, and change at least the instruments or the rhythm.
   When the game only needs the same music to react (more tension, a boss), a layer over one
   track does it better than another track: offer it.
2. **Write the set file** (format and rules: *Track sets* in
   `${CLAUDE_PLUGIN_ROOT}/docs/score-format.md`). `switch_bars` sets how long the game may
   wait before it switches: 1 bar by default, more to keep musical phrases whole.

   ```python
   # audio/src/run.py
   SET = {"tempo": 120, "key": "Am", "switch_bars": 2,
          "tracks": {"stage": "stage.py", "boss": "boss.py"}}
   ```

3. **Render** the set; `-o` names the manifest. As in step 3 above, use `python` on Windows,
   and read any set or track file that neither you nor the user wrote in this session: they are
   run as Python code.

   ```sh
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/render_music.py" "<project folder>" "audio/src/run.py" \
       --soundfont "<name of the SoundFont>" -o "assets/audio/run.json"
   ```

   It writes `run.json` and one `run-<track>.ogg` per track, each checked with
   `scripts/measure.py --category music --loop` and recorded in `audio-files.json`. A failed
   check (exit 1) writes nothing: fix it as in step 4 above.
4. **Hand over** as in step 5 above: each loop, the manifest and the preview of the switches.
   Say what differs between the tracks (melody, instruments, rhythm).

### How a game switches tracks

The manifest holds `sample_rate` and, per track of `tracks`: `file` (next to the manifest),
`loop_samples`, `tempo` and `switch_points` (samples from the start of the loop). The game
waits for the next switch point of the **playing** track, starts the new track there from its
start, and cross-fades briefly. Divide samples by `sample_rate` to get seconds: a player may
resample the file. For example with Web Audio, where `playing` is `{track, source, gain,
startedAt}`: a source with `loop: true`, started from its start at `startedAt` and connected
through `gain` (value 1) to `musicBus`, the game's music bus (so that its volume setting keeps
working):

```js
function switchTo(name, buffer) {  // buffer: the decoded file of manifest.tracks[name]
  const from = manifest.tracks[playing.track], rate = manifest.sample_rate;
  const length = from.loop_samples / rate, elapsed = ctx.currentTime - playing.startedAt;
  const turn = Math.floor(elapsed / length) * length;
  const point = from.switch_points.map(p => p / rate).find(p => turn + p > elapsed) ?? length;
  const at = playing.startedAt + turn + point, fade = 0.05;
  const source = new AudioBufferSourceNode(ctx, { buffer, loop: true });
  const gain = new GainNode(ctx, { gain: 0 });
  source.connect(gain).connect(musicBus);
  gain.gain.setValueAtTime(0, at);
  gain.gain.linearRampToValueAtTime(1, at + fade);
  playing.gain.gain.setValueAtTime(1, at);
  playing.gain.gain.linearRampToValueAtTime(0, at + fade);
  source.start(at);
  playing.source.stop(at + fade);
  playing = { track: name, source, gain, startedAt: at };
}
```

The example does not handle a second request before the switch happens: the game must ignore
or queue it.
