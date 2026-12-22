# music-adaptive

## Run mode

`unattended`, once FluidSynth, ffmpeg, mido and a SoundFont are installed. Listening to the result stays human.

## Cost and API keys

Free: local tools only, no API key.

## Styles covered

Instrumental loops in the styles of `music-soundfont`, with a melody written for the project
that must not copy an existing one. From one score: the full loop, aligned
layers that sum back to it, and variants with another tempo or transposed (drums untouched).
From one score per track: a track set, different loops with the same tempo and metre that a
game switches between on a bar line, with a JSON manifest of the switch points
([format](../../docs/score-format.md#track-sets)). No re-orchestrated variants, stingers or
transitions, and no runtime playback or fading. Menu music needs no switch points: use `music-soundfont`.

## Output check

The full loop, each variant and each track of a set:
`scripts/measure.py --category music --loop` (true peak, clipped runs, DC offset, loudness,
leading, trailing and inner silence, loop seam). Each layer: true peak, clipped runs, DC offset,
loop seam and total silence only. If any file fails, nothing is written or recorded. The check
does not judge how the music sounds.
