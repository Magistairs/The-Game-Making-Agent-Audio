---
name: sfx-plinkfx
description: Use when making a synthesised sound effect such as a UI click, hit, coin or jump. Render a plinkfx sound or recipe to WAV and OGG, measure it and record it in the project. No API key.
---

# Sound effects through plinkfx

Facts to choose this process: [sheet.md](sheet.md). It needs ffmpeg and the pinned plinkfx;
if the script reports one missing, give the user the install line it prints and stop.

**File names in commands.** This covers any file or folder name put in a command, input files
included: recipes, output paths, the files of `--candidate`, `--current` and `--music`, and those
given to `ffmpeg` or `measure.py` (a sound pack's author chose their names). If one has a control
character, newline included, or one of ``$ ` " \ ; & | < > ( )``, never put it in a shell
command: stop and ask the user to rename the file. The script's own name check comes too late:
the shell expands the command first.

1. If you know the exact catalogue name, render it directly. Otherwise list just
   one category (button → `ui`, coin → `pickup`, collision → `hit`). Reserve unfiltered
   `--list` for broad discovery. Use the pinned copy (`python` on Windows), never `npx`.

   For impacts, search with `--list hit` and set the loudness with `--category impact`
   in step 2. Choose the catalogue filter from this list.

   `alert card creature explosion farm footstep hit horror jingle jump magic mechanic nature pickup powerup puzzle scifi shoot ui vehicle world`

   ```sh
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sfx_plinkfx.py" --list ui
   ```

2. Render it into the game project (`python` instead of `python3` on Windows):

   ```sh
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sfx_plinkfx.py" "<project folder>" "<name>" --category ui|repeated|impact
   ```

   `--category` picks the loudness target: `ui` (-20 LUFS) for interface sounds and quiet
   feedback, `repeated` (-24 LUFS) for a gameplay sound that plays many times in a row (shots,
   hits, footsteps) and must stay behind, `impact` (-16 LUFS) for a loud event that is rare.
   Under 0.4 s a sound has no loudness in `ui` and `impact` and keeps the level of its render.
   `repeated` levels it too: it measures a short one-shot with silence added after it (the file
   itself is not padded), because shots, hits and steps are mostly that short and would otherwise
   stay far louder than wanted. It writes `assets/audio/<name>.wav` and `.ogg` and
   their entries in `audio-files.json`. A loop sound also gets its seam checked.
   When the game is a web game that loads OGG, pass `--format ogg` so that only the OGG is written.

   For a sound the game plays many times in a row (footsteps, hits, shots, UI ticks), add
   `--variants N` (2 to 4): it writes `<name>-1` to `<name>-N` instead, and the game picks one
   at random each time. If one variant fails, none is written.

   Before measuring, the script corrects the render: a gain towards the loudness target
   (maximum momentary loudness, integrated for a loop), held 0.5 dB under the true peak
   limit, then (except for loops) a cut of leading or trailing silence beyond the limit,
   with a short fade. It prints the gain and the cut: tell the user.

   After the measurements of each sound it prints its shape: `attack`, `ring`, `centre` and
   the share of the energy in three bands (`${CLAUDE_PLUGIN_ROOT}/docs/describe.md`). They
   never fail a sound. Read them against the request before you hand the sound over, and give
   them to the user in one plain line: a sound asked "low and heavy" whose `centre` is at
   2000 Hz with a fifth of its energy from 4000 Hz up is not what was asked, whatever its name.

3. Exit code 1 means a measurement still failed after the correction (`FAIL` lines, for
   example a loudness target the peak limit does not let the sound reach): nothing was written
   to the project. Tell the user which check failed, and offer another sound (or, for a recipe
   of the project, a change to it). Never change the targets or process the audio further to
   make it pass. Exit code 2 means the sound could not be made: report the message. The script
   refuses this way to overwrite a sound that `audio-files.json` records from another
   source: add `--replace` only if the user wants to replace that sound.

4. Ask the user to listen to the OGG file, as a Markdown link to its absolute path
   (`[name.ogg](file:///abs/path/name.ogg)`): a bare URL is often not clickable in a terminal,
   and some desktops do not open WAV files. When a tool of the session can send files, send the
   sound too, as an M4A copy made in a temporary folder, since some phones cannot read OGG:
   `ffmpeg -nostdin -i "<file>" -c:a aac -b:a 192k "<copy>.m4a"`. Otherwise, in an interactive
   session, offer to play it (`ffplay -nodisp -autoexit "<file>"`), and never play it unasked: the
   user may be away from the machine. You cannot hear them: never say a sound is good.

   **To compare several sounds**, or a new sound with the current one of the game, build the
   listening page with this script, never a page of your own. It plays each sound alone; hearing
   it over the game's music or other sounds is fine too, if the user asks:

   ```sh
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/listening_page.py" "<page>.html" --title "<title>" --candidate "<file>" "<label>" --candidate "<file>" "<label>" --current "<current sound>" --start 0.6 --fastest 0.33
   ```

   - `--candidate` is repeated for each sound; leave `--current` out when the game has none.
     Choose a title and labels without the characters that the rule on file names above forbids.
   - `--start` is the interval between two plays at first, in seconds (0.6 if nothing better is
     known), `--fastest` the shortest one that the game reaches.
   - `--music "<file>"` adds one game music track that the user starts and stops on the page
     (looping, off when the page opens, with a volume control). Add it only when the user asks
     to hear the sounds over the game's mix; otherwise each sound is heard alone.
   - Give it the WAV files, or M4A copies when there is only an OGG (`--current` and `--music`
     too). Write the page to a temporary folder, never into the game's assets. It is one file with the sounds inside: send it in the
     conversation when a tool of the session can, otherwise give its absolute link.

   With a current sound, measure it and each candidate with the category of step 2, and report for
   each candidate the difference in `max momentary loudness`, in LU (candidate minus current).
   Under 0.4 s a sound has no loudness in `ui` and `impact` (`n/a`): say so, and report the
   difference in `true peak`, in dB, named as a peak and not as loudness. Add `--describe` and
   report also, for each candidate, its `centre` and its high band against the current sound. `FAIL` lines on the current sound
   do not stop the comparison.

   ```sh
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/measure.py" "<file>" --category ui|repeated|impact
   ```

   **A sound that repeats fast** (automatic fire, footsteps, ticks) is judged at its fastest
   cadence from the first round: a sound that pleases alone can tire when it repeats. Tell the
   user to press "Speed up" and to choose only once the page says "the fastest". Offer short,
   quiet and dark candidates first (`--category repeated`, a small high band), and suggest for the game's code, as a starting point, at most 3 plays
   per second (then `--fastest 0.33`) and a volume that falls as the cadence rises. The page
   plays at a constant volume.

5. When no catalogue sound fits, make a recipe of the project. Start from the closest catalogue
   sound, `<sound>`. For a shot or a dry hit that repeats,
   `${CLAUDE_PLUGIN_ROOT}/examples/sfx/shotgun-low.json` (low and short, kept in one game) is
   another possible start: take the one closer to the request, or offer a candidate from each.
   Print the catalogue sound (`plinkfx show <sound>`, the plugin's pinned copy, on Linux and
   Windows):

   ```sh
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sfx_plinkfx.py" --show <sound>
   ```

   Save the JSON as `audio/sfx/<recipe>.json` in the game project, change it, and render it
   with the command of step 2, giving the recipe path relative to the project instead of a
   sound name. `<recipe>` is a new name of letters, digits, `-` and `_`, which names the output
   files: it must differ from the sounds already in `assets/audio/`, unless the user wants to
   replace one.

   ```sh
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sfx_plinkfx.py" "<project folder>" "audio/sfx/<recipe>.json" --category ui|repeated|impact
   ```

   Before you change a value, read [recipes.md](recipes.md): what each field does, the job of
   each layer, and which change answers a remark such as "too high", "no weight" or "too dry".
   When the user already chose a sound for this event, shape the recipe on its measures
   first. Otherwise change one thing per candidate. Check on the printed shape that the
   change went the way asked before the user listens.

   Ask the user to listen (step 4), change the recipe from what they say, and render again
   after each round. The recipe is the source of the sound: keep it committed.

   A recipe that has the measures of the chosen sound can still be heard as worse: on a far
   shot and an explosion of one game, the owner preferred a mix of recordings to a recipe with
   the same bands, `ring` and `centre`. When the user still finds a shot, an explosion or a
   heavy impact artificial after two rounds, offer the `sfx-layers` process, which builds the
   sound from recordings that the user brings.
