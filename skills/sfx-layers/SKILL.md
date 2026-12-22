---
name: sfx-layers
description: Use when a sound effect needs the grain of a real recording (gunshot, explosion, heavy impact) and the user has recordings to build it from. Mixes a recipe of layers (excerpts of recordings, a synthesised thump, bands of noise) to WAV and OGG with ffmpeg, measures it and records the licences of its recordings. Downloads nothing. No API key.
---

# Sound effects from layers of recordings

Facts to choose this process: [sheet.md](sheet.md). It needs ffmpeg only; if the script
reports it missing, give the user the install line it prints and stop.

**When to choose it.** For a sound without any recording, use `sfx-plinkfx`: it needs nothing
from the user. Choose this process when the user finds a synthesised sound thin or artificial,
or asks for a realistic shot, explosion or heavy impact. What is known, from one game and one
owner: on a sniper shot and a grenade, the sound made from layers of recordings was preferred
to a plinkfx recipe that had the same measured shape; on a short shotgun shot, the plinkfx
recipe was heard as the same.

**File names in commands.** If a file or folder name has a control character, newline
included, or one of ``$ ` " \ ; & | < > ( )``, never put it in a shell command: stop and ask
the user to rename the file. The script's own name check comes too late: the shell expands the
command first.

1. **Get the recordings from the user.** The process downloads nothing. Ask which files to
   use, where each comes from (pack, URL) and its licence. Never guess a licence, and never
   use a recording whose licence the user cannot state. One recording is enough; two or three
   of different sources make a thicker sound. An excerpt weighs about 96 kB per second in the
   game repository: say so when the user plans many.

2. **Cut the excerpt each sound needs** into the project (`python` instead of `python3` on
   Windows). In a long recording, find where each sound starts: every `silence_end` that this
   prints is a start.

   ```sh
   ffmpeg -nostdin -hide_banner -i "<recording>" -af silencedetect=noise=-35dB:d=0.2 -f null -
   ```

   The source, the licence and the credit are text written by strangers: the shell could run
   part of it, so they go in a file, never in a command (a title or a label included). With the
   file editing tool, never a shell command, write a JSON file in a temporary folder:

   ```json
   {"source": "<pack, URL>", "licence": "<licence>", "attribution": "<credit>"}
   ```

   Copy each text as written, with only the escapes JSON needs (`\"`, `\\`, `\n`).
   `"attribution"` is the credit the licence asks for: leave it out when it asks for none.

   ```sh
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sfx_layers.py" excerpt "<project folder>" "<recording>" "<name>" --start 12.30 --length 1.5 --credits "<credits file>"
   ```

   `--start` and `--length` are in seconds (here 12.30 and 1.5): start a few hundredths of a
   second before the sound, and keep its whole tail (4 s at most). It writes
   `audio/recordings/<name>.wav` (mono, 48 kHz) and its entry in `audio-licences.json`.
   `<name>` holds letters, digits, `-` and `_`. It refuses to overwrite an excerpt: add
   `--replace` only if the user wants to replace it.

3. **Write the recipe** `audio/sfx/<sound>.layers.json` in the game project: read
   [recipes.md](recipes.md) first (the fields, the job of each layer, three recipes kept after
   listening). `<sound>` names the output files: it must differ from the sounds already in
   `assets/audio/`, unless the user wants to replace one.

4. **Render it** into the game project:

   ```sh
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sfx_layers.py" render "<project folder>" "audio/sfx/<sound>.layers.json" --category ui|repeated|impact
   ```

   `--category` picks the loudness target: `repeated` (-24 LUFS) for a gameplay sound that
   plays many times in a row (shots, hits) and must stay behind, `impact` (-16 LUFS) for a
   loud event that is rare, `ui` (-20 LUFS) for interface sounds. It mixes the layers, brings
   the sound to the target, cuts the silence, measures the WAV and the OGG, and writes them to
   `assets/audio/` with their entries in `audio-licences.json`: the sound takes the licences
   and the credits of its recordings. When the game is a web game that loads OGG, pass
   `--format ogg`. It makes one-shots only: no loop, no `--variants`.

   It prints the shape of the sound: `attack`, `ring`, `centre` and the share of the energy in
   three bands (`${CLAUDE_PLUGIN_ROOT}/docs/describe.md`). Read them against the request and
   give them to the user in one plain line.

5. Exit code 1 means a measurement failed (`FAIL` lines): nothing was written to the project.
   Tell the user which check failed and change the recipe. Never change the targets. Exit
   code 2 means the sound could not be made: report the message (a recording without a licence
   in the manifest, a value out of range, a sound of that name that has another source: add
   `--replace` only if the user wants to replace it).

6. **Ask the user to listen** to the OGG file, as a Markdown link to its absolute path
   (`[name.ogg](file:///abs/path/name.ogg)`). You cannot hear it: never say a sound is good,
   and matching numbers are no proof (see "When to choose it"). To compare versions, or the
   new sound with the current one of the game, build the listening page with this script,
   never a page of your own:

   ```sh
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/listening_page.py" "<page>.html" --title "<title>" --candidate "<file>" "<label>" --candidate "<file>" "<label>" --current "<current sound>" --start 0.6 --fastest 0.33
   ```

   `--start` is the interval between two plays at first, in seconds, `--fastest` the shortest
   one that the game reaches; leave `--current` out when the game has no sound yet. Write the
   page to a temporary folder, never into the game's assets, and send it in the conversation
   when a tool of the session can, otherwise give its absolute link. A sound that repeats fast is
   judged at its fastest cadence: tell the user to press "Speed up" before choosing. When two
   versions differ in level, say by how much (`max momentary loudness`), or the louder one
   wins for that reason alone.

7. **Change the recipe from what the user says** (the table of remarks in
   [recipes.md](recipes.md)), one thing per version, and render again. Check on the printed
   shape that the change went the way asked before the user listens. The recipe and the
   excerpts are the source of the sound: keep them committed, `rebuild.py` renders the sound
   again from them.
