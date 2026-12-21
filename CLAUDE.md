# The Game Making Agent: Audio

A Claude Code plugin of processes that make a game's audio, mainly music (song as code → SoundFonts → scripted mix), with SFX through plinkfx. Design: [docs/design/product.md](docs/design/product.md).

## Rules

- Be critical: say plainly when a better option exists, and point out what the user forgot.
- Talk to the user in `fr`, question and button text included. Write documents, issues and PRs in `en`.
- Keep features inside the current milestone.
- Every change goes through an issue and a PR into `develop`, the base branch. `main` holds published versions only, because users install from it: it changes only through a release PR `develop` → `main`, merged with a merge commit (never squashed) and tagged `vX.Y.Z`. Never push to either.
- The plugin stands alone: nothing in this repository depends on or refers to another workflow plugin, except its family name ("The Game Making Agent: Audio", plugin `tgma-audio`, marketplace `the-game-making-agent-audio`) and the README's closing "Made with" credit line.
- Agents cannot listen: never claim a sound is good; every PR that changes audio asks the human to listen.
- The committed example OGGs under `examples/` are rendered again only in a human session (MuseScore_General, absent from unattended runs): a ticket lists that render as a human step, never as a criterion of an unattended run.
- Stack, toolchain and pitfalls: [docs/design/stack.md](docs/design/stack.md).
