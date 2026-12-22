# sfx-plinkfx

## Run mode

unattended, once ffmpeg and the pinned plinkfx (`npm ci`) are installed. Listening to the
result stays with the human.

## Cost and API keys

Free, no API key, no account. It renders on the machine, without network.

## Output licence

CC0-1.0: plinkfx dedicates its sounds and every file rendered from them to the public domain
(`LICENSE-SOUNDS` of the package). No credit needed.

## Styles covered

Synthesised game sound effects from the plinkfx catalogue, with a retro to casual-game
character: interface, pickups, jumps, hits, explosions, power-ups, shots, footsteps, magic,
alerts, jingles, mechanisms, world, creatures, nature, cards, vehicles, horror, farm, sci-fi
and puzzle. When none fits, a recipe of the project (a plinkfx JSON file, synthesised the
same way). No recordings, no voice, no music tracks: a sound that needs the grain of a real
recording (a realistic shot, an explosion) is for `sfx-layers`.

## Output check

The render is first corrected: a gain towards the loudness target of the `ui`, `repeated` or
`impact` category, held under the true peak limit, and (except for loops) a cut of the silence beyond
the limit with a short fade. Then `scripts/measure.py` runs on the WAV and the OGG (true
peak, clipped runs, DC offset, loudness from 400 ms up, or of any length in `repeated`,
leading, trailing and inner silence, loop seam for loop sounds), and the shape of each sound
is printed as information (attack, ring, spectral centre, energy in three bands). The
loudness is the maximum momentary loudness (the loudest 400 ms, BS.1770), or the integrated
loudness for loops; the gain aims at the same one. A sound that still fails is not added to
the project: a very short transient may be held by the true peak limit under its target.
