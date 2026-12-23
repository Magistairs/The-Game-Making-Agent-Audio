# music-soundfont

## Run mode

Unattended, once FluidSynth, ffmpeg, mido and a SoundFont are installed. Listening to the result stays human. Recording a music style in
`audio/audio-direction.json` needs the user; unattended, the file is never written or changed.
The plugin lists its render scripts in `runnable-scripts.json`, at its root, for the program that
runs the agent to read and allow: with one that reads it, there is no permission to add by hand.

## Cost and API keys

Free: local tools only, no API key.

## Styles covered

Instrumental music, as a seamless loop (the default) or as a piece with a beginning, a build
and an ending that plays once (menu theme, cutscene, trailer, credits), that General MIDI
instruments and a drum kit can play: chiptune and electronic (with a fitting SoundFont),
orchestral, folk, pop, rock, jazz, ambient. The quality is that of the SoundFont. The melody is
written for the project, or is the user's own (typed and kept as given, or hummed into a
recording or read from their picture, corrected, recognised by them, then continued); it must
not copy an existing one.
No voice, no effects beyond the SoundFont and FluidSynth's reverb (`REVERB` in the song). Layers and variants of a
loop: see `music-adaptive`.

## Output check

`scripts/measure.py --category music --loop`: true peak, clipped runs, DC offset, loudness,
leading, trailing and inner silence, loop seam. A piece is measured without `--loop`: the same
checks but the loop seam. If the track fails, nothing is written. Two lines
are information and never fail a file: the width (`side under mid`, with a warning when the track is close to mono) and the `quietest passage`,
how far the quietest 3 s of the track are under its loudness as a whole, and when. The check
does not judge how the music sounds.
