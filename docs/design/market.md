# Market

Research done on 2026-12-12 from web search listings. Activity and licence figures are as
shown on those pages; anything not read from the source repository is marked
"unverified".

## Target audience

Game developers who work with Claude Code, and the agents in their sessions. See
[product.md](product.md#audience).

## Comparable tools

- **plinkfx**, a Claude Code plugin ([repo](https://github.com/maximilianfeix/plinkfx),
  [listing](https://claudemarketplaces.com/plugins/maximilianfeix-plinkfx/plinkfx)). SFX
  only, synthesised from JSON layer recipes, deterministic. CLI renders WAV/OGG offline,
  `measure` and `check` (LUFS, true peak, clicks, clipping, cut tails, BS.1770). Code MIT,
  sounds CC0. No key, no account. ~165 stars, v0.3.0. No music. *We take:* it as the SFX
  synthesis back-end, instead of a synth of our own.
- **game-sounds**, a Claude Code plugin
  ([README](https://cdn.jsdelivr.net/npm/@citedy/game-sounds@3.0.1/README.md)). About 552
  ready-made retro sounds in 63 packs. *We take:* nothing. It is a library, not a process.
- **game-creator `add-audio` / `game-audio` skills**
  ([listing](https://claudemarketplaces.com/skills/opusgamelabs/game-creator/add-audio)).
  Web Audio music and SFX played at runtime, with no files. *We take:* the confirmation that
  code-defined music is wanted. We render files instead, so any engine can use them.
- **ElevenLabs-based skills** (for example
  [audiogen](https://skillsmp.com/skills/zeveck-audiogen-claude-skills-audiogen-skill-md)),
  built on the [ElevenLabs SFX API](https://elevenlabs.io/docs/overview/capabilities/sound-effects).
  Prompt-to-audio for SFX and music, with a paid key. Licence terms of generated audio:
  unverified. *We take:* the BYOK case, as a human step with its licence recorded.
- **Reaper MCP servers** ([xdarkzx-reaper-mcp](https://pypi.org/project/xdarkzx-reaper-mcp/),
  [bonfire-systems/reaper-mcp](https://awesome.ecosyste.ms/projects/github.com%2Fbonfire-systems%2Freaper-mcp)).
  They drive a running Reaper: tracks, MIDI, FX, render. *We take:* them as the building
  block of the optional Reaper mix back-end.
- **jsfxr** ([repo](https://www.Github.com/chr15m/jsfxr)), not a plugin. The reference
  sfxr port, with presets and WAV export. *We take:* nothing directly; plinkfx covers this
  need.

## What works / what we take

- SFX synthesised from parameters, deterministic, with no files (plinkfx).
- Automatic measurement against loudness targets per category (plinkfx).
- CC0 as the default licence of produced sounds.
- Reaper driven by scripts or MCP for a better mix.

## What we improve

- No comparable tool makes music that is reproducible from source and cheap to vary.
- None of them states, per process, its run mode, cost, licence, styles and checks in a
  form an agent can read and compare.
- Licences are rarely traced file by file, soundfonts included.

## What we ignore

- Ready-made sound libraries: they are heavy, need per-file licences and miss the game's
  style. Existing packs enter through the processing process.
- An SFX synth of our own: plinkfx covers it.
- Voice and TTS.

## What we do differently

Song as code, rendered through soundfonts into stems, then mixed by script: edits and
variants (faster, darker, layered) are code changes.

## What this tool brings

Music production that an agent can run and check, plus one sheet format that puts every
audio process (ours, plinkfx, BYOK) side by side.

## Conclusions

The product's own work is the music and, since M3, the sound effects mixed from recordings
(`sfx-layers`, [decision](decisions.md) of 2026-12-21). Synthesised SFX stay a thin process that
drives plinkfx. M1 was one SFX process through plinkfx and one measured soundfont loop.

## Decisions

- SFX overlap with plinkfx: wrap plinkfx (sheet and licence manifest), and keep the effort
  on music and, since M3, on sound effects that synthesis does not cover.
- Ignore ready-made sound libraries.

## Platforms

Claude Code plugin (marketplace in this repository), Linux and Windows.

## Business model

Free.

## Licence

Code and docs are source-available under the [plugin licence](../../LICENSE), Apache 2.0 with the Commons Clause: use, modify and share, no selling. Soundfonts and example sounds keep their own licence,
recorded in the licence manifest. In a user's project, a soundfont without a stated licence is
used and recorded with an empty one ([decision](decisions.md)).
