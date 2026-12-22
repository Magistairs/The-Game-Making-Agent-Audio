---
name: setup
description: Use when setting up audio for a project or diagnosing a missing audio tool or SoundFont. Check prerequisites and show installation steps without installing anything.
---

# Setup

1. Run the check on the project (`python` instead of `python3` on Windows):

   ```sh
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/setup_check.py" "<project folder>"
   ```

   It prints one `ok` or `missing` line per item, and the path of each installed SoundFont
   under `soundfont: ok`. It exits 0 when everything is there, 1 when
   something is missing. On Python older than 3.12 it prints only `python: too old (X.Y, needs 3.12)`
   and exits 1.

   It also checks `runnable-scripts.json`, at the root of this plugin: the list of the scripts
   that unattended runs may call to render music and sound effects. It prints a line, and exits
   1, only when that file is missing or does not list both render scripts. Tell the user that
   the plugin's copy is incomplete: update or reinstall it. Rendering in an interactive session
   still works.

2. Explain the result to the user, in their language. For each missing item, say what it is
   for and give the install line of their system, as printed:

   | Item | Used for |
   |---|---|
   | `fluidsynth` | renders MIDI through a SoundFont (music) |
   | `ffmpeg` | mixes, encodes and measures audio |
   | `node` | runs plinkfx (sound effects) |
   | `plinkfx` | synthesises sound effects |
   | `mido` | writes the MIDI files (music) |
   | `soundfont` | the instruments of the music |

3. An installed SoundFont is `ok` at once: do not ask where it comes from or under which
   licence. The user manages licences; the first render records the SoundFont in the
   manifest with an empty licence, which `licences.py check` still reports.
   `MuseScore_General` (MIT, parts PD or CC0) is the recommended one, `FluidR3_GM.sf2` (MIT,
   Debian package `fluid-soundfont-gm`) the fallback.

   A SoundFont whose file name (or a sub-folder name) has a control character, newline
   included, or one of ``$ ` " \ ; & | < > ( )`` is listed as skipped. Never put such a name
   in a shell command, even if you found it another way: stop and ask the user to rename it.

Never install a tool or download a SoundFont: the user does it, then asks to check again.
