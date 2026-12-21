# Stack

## Choice

A Claude Code plugin: skills in Markdown, scripts in **Python 3** (3.12 or later) with two
packages, **mido** (MIDI files) and **pytest** (tests). The scripts call external command-line
tools: **FluidSynth** (renders MIDI through a SoundFont into WAV), **ffmpeg** (mixes stems,
encodes OGG, measures loudness with its `ebur128` filter) and **plinkfx** (the SFX back-end,
pinned through npm).

Compared on 2026-12-12:

| Option | For | Against |
|---|---|---|
| Python + mido/pytest (chosen) | the most common language for audio scripts; mido is the usual MIDI library; pytest is well known to the model | two Python packages to install |
| Python stdlib only | nothing to install from pip | a MIDI writer of our own to maintain |
| Node/TypeScript | same language as plinkfx and web games | a build step; fewer audio scripts in the wild |

Sources: [mido](https://pypi.org/project/mido/), [pytest](https://pypi.org/project/pytest/),
[FluidSynth](https://www.fluidsynth.org/), [ffmpeg ebur128](https://ffmpeg.org/ffmpeg-filters.html#ebur128),
[plinkfx](https://github.com/maximilianfeix/plinkfx).

**What it cannot handle in the final scope:** a polished mix (effects, automation) is beyond
ffmpeg filters. Reaper is the optional back-end for that, and it is a human step.

## Toolchain

| Command | Value |
|---|---|
| install | `npm ci` (plinkfx, pinned by `package-lock.json`) |
| build | none (`null`): nothing to compile |
| test | `python3 -m pytest -q -m "not functional"` |
| headless | `python3 -m pytest -q -m functional` (renders each process in an empty sample project and measures the output) |
| capture | none (`null`): audio has nothing to screenshot |
| serve, play | none (`null`) |

Installed on the machine by the human (never by an agent):

- **Linux (Debian/Ubuntu):** `sudo apt install python3-mido python3-pytest fluidsynth ffmpeg fluid-soundfont-gm`.
  The last package is the FluidR3 GM SoundFont (MIT), used by the tests.
- **Windows:** `winget install Python.Python.3.13 Gyan.FFmpeg FluidSynth.FluidSynth`, then
  `python -m pip install mido pytest`. Package IDs: unverified.
- Node.js (for plinkfx).
- SoundFont recommended to users: MuseScore_General (MIT, parts PD or CC0; one-line install on Debian/Ubuntu); FluidR3 GM stays the test SoundFont.

The Python packages and the tools are system-wide. plinkfx is pinned by `package-lock.json`:
Claude Code installs a marketplace plugin's npm dependencies into its folder at install, update
and session start (with `--ignore-scripts`), so only a development checkout or a fresh worktree
runs `npm ci`. No skill or script installs anything itself (#24, refused in PR #32).

Distribution: `.claude-plugin/marketplace.json` and `plugin.json` in this repository
(`claude-plugin`); the skills are also listed on skills.sh (`other` in `distribution`), which reads them from the
repository. Users install from `main`, the default branch, which holds published versions only;
work is merged into `develop` ([decision](decisions.md)).

## Test strategy

See [tests.md](tests.md). pytest finds tests under `tests/unit` (fast) and `tests/functional`
(needs FluidSynth, ffmpeg, plinkfx and the test SoundFont). In both, a missing required tool
makes the test fail and name the tool, never skip or pass.
`tests/conftest.py` marks every test under `tests/functional` as `functional`, so the
toolchain commands select by marker and never name a test folder (it would become read-only
for the implementer).
Renders are deterministic: fixed seeds, fixed SoundFont, fixed sample rate.

## Rules for the implementer

- Scripts live in `scripts/`, skills in `skills/<process>/SKILL.md`; each process has its
  sheet in `skills/<process>/sheet.md`.
- Every external tool is called through one helper that checks it is on the PATH and gives
  the install line on failure. Never download anything while rendering.
- Generated audio (WAV, OGG) in tests goes to a temporary folder, never into the repository.
- SoundFonts are never committed: they are installed by the human and listed in the
  licence manifest, with their licence or an empty one when nobody stated it.
- Every process script records each file it produces with `licences.add`, and the SoundFonts it
  used ([licence-manifest.md](../licence-manifest.md)).
- A process fact or pitfall goes in its `skills/<process>/SKILL.md`, a script's flags and limits
  in its skill or `docs/<name>.md`. Feature PRs leave this file, `product.md` and `tests.md` (in
  `docs/design/`) to the designer's sync PR, which records merged work: parallel PRs conflict on them.

## Known pitfalls

- Debian's Python refuses `pip install` outside a virtual environment (PEP 668): install
  mido and pytest with apt on Linux.
- On Windows, `shutil.which` searches the current directory first, even with `path=`: find
  tools through `scripts/tools.py`, which only looks in explicit absolute folders.
- `npx` downloads packages: call `node_modules/.bin/plinkfx` after `npm ci`, never `npx`.
- `plinkfx render` writes WAV only (`export` writes whole categories): encode the OGG of one
  sound with ffmpeg.
- plinkfx levels its sounds on its own momentary loudness targets and keeps quiet reverb
  tails: `sfx_plinkfx.py` corrects gain and silence before `measure.py`.
- One-shot `ui`, `repeated` and `impact` sounds are levelled on their maximum momentary loudness (BS.1770,
  400 ms window; integrated loudness mostly measures the decay of a short hit), `music` and
  loops on integrated loudness. Nothing limits or compresses, so a very short transient
  (`step-metal` as `impact`) can still be held by the true peak limit under its target.
- The Vorbis encoder can move the true peak and the silence of a WAV a little: leave a margin
  under the limits before encoding.
- FluidSynth needs `-ni` (no shell, no MIDI input) and `-F <file>` to render to a file
  without an audio device.
- FluidSynth writes 16-bit files by default, and its quiet stems lose resolution once the mix is
  raised to the loudness target: render with `-O float`.
- A loop cut at the end of the song loses what still rings there and clicks: render past the
  end (a later `end_of_track`) and mix that tail back onto the start.
- ffmpeg `ebur128` gives no loudness under 400 ms (integrated reports -70 LUFS): in `ui` and
  `impact`, do not pad short sounds, skip the loudness check under 400 ms (true peak and
  silence still apply). Padded, a sound reads quieter the shorter it is, and a very short one
  cannot reach -20 or -16 LUFS under the true peak limit.
- `repeated` (-24 LUFS) is the exception (`"pad_short"` in `measure_targets.json`): a one-shot
  under 400 ms is measured a second time with 0.5 s of silence after it, and its loudness is
  that of the window that holds the whole sound. Shots, hits and steps are mostly under 400 ms,
  and without it they keep the level of their render, far above what was chosen by ear. The
  target is low enough to be reached: the 22 ms `hover` gets there with a true peak of -4.7 dBTP.
