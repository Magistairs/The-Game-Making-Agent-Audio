# sfx-layers

## Run mode

human step: the user brings the recordings and states the source and the licence of each.
Once the excerpts are in the project, cutting, mixing and measuring run unattended with
ffmpeg. Listening to the result stays with the human.

## Cost and API keys

Free, no API key, no account. It renders on the machine, without network, and downloads
nothing. Each excerpt stays in the game repository: about 96 kB per second, 4 s at most (three
weapon sounds of one game used six excerpts, 755 kB).

## Output licence

That of the recordings: a sound takes the licences of every recording it uses, joined with
`AND`, and their credits. The user states them when an excerpt is cut, and a recording without
a licence in `audio-licences.json` stops the render. The synthesised layers add no licence.

## Styles covered

One-shot sound effects that need the grain of a real recording: gunshots, explosions, heavy
impacts, and other sounds the user has recordings for. Each is a mix of excerpts (slowed down,
filtered, with a fast decay), a synthesised low end and bands of noise for the tail. No sound
without a recording (that is `sfx-plinkfx`), no loop, no variants, no voice, no music.

## Output check

The mix is first corrected: a gain towards the loudness target of the `ui`, `repeated` or
`impact` category, held under the true peak limit, and a cut of the silence beyond the limit
with a short fade. Then `scripts/measure.py` runs on the WAV and the OGG (true peak, clipped
runs, DC offset, loudness, leading, trailing and inner silence), and the shape of the sound is
printed as information (attack, ring, spectral centre, energy in three bands). A sound that
fails is not added to the project.
