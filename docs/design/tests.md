# Tests

| Kind | Used | Why | Command |
|---|---|---|---|
| Unit | yes | measurement (`--describe` included), sheet check, file list (`audio_files.py`), score → MIDI, score lint, audio direction, sound picture, listening page, listening copy, blind test page and count, notes from a hum (synthetic tones only), setup check, tool helper, music scripts and `rebuild` without mido (help, then the install line), README consistency, process skill commands (every path double-quoted), skill descriptions (each starts with `Use when`, at most 220 characters), skill length (each `SKILL.md` at most 20,000 characters), skill guides (every script they name exists), examples (every example song renders to MIDI, every example file has a manifest entry), process scripts (`sfx_plinkfx`, `sfx_layers`, `render_music`, layers, variants and track sets included), `rebuild` | `python3 -m pytest -q -m "not functional"` |
| Integration | yes, inside unit | both render pipelines (`sfx_plinkfx`, `render_music`) with fakes for external tools | `python3 -m pytest -q -m "not functional"` |
| Real use tests | yes | an empty sample project: each process renders its output, which is measured against thresholds (for `music-adaptive`, one song with its layers, a faster and a transposed variant, all measured and listed in the manifest); a full reverb send rings longer after a note than none, and a loop, its layers, its variant and a piece with the longest reverb pass every check; `measure.py --all` names a louder file as outlier; `picture.py` draws the committed examples with the real ffmpeg; a sound effect and a music loop rendered into two empty projects give identical audio bytes and manifest entries; `rebuild.py --check` reports a recipe sound effect, a loop and a piece (longer than the loop of the same song) as `same`, then the effect as `changed` once its recipe is edited; the two sides of each `blind_test.py` pair have one loudness and no metadata of their origin; `sfx_layers.py` cuts an excerpt and mixes a sound from it with the real ffmpeg, twice with the same bytes, and `rebuild.py --check` reports it as `same`; the plinkfx category names in the `sfx-plinkfx` skill match those of the pinned plinkfx, and `--list pickup` keeps only that category | `python3 -m pytest -q -m functional` |
| Screenshots or captures | no | audio; the measurement replaces them | none |
| UI tests | no | the plugin has no UI | none |

## When the full suite runs

Unit tests run on every PR (`toolchain.test`), and CI (`.github/workflows/test.yml`) runs
them on Linux and Windows with `claude plugin validate .` on every PR and push to `develop` or `main`: no
agent runs the plugin validation itself. Functional tests need the installed tools and
SoundFont, so the playtester (with the exact `toolchain.headless` command, no extra flag)
and the human run them, not each PR. Listening is human, once per PR that touches sound, plus the
[blind test](../blind-test.md) before a release.
