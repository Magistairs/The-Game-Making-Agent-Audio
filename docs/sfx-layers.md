# Layered sound effects (prototype)

`scripts/sfx_layers.py` builds a sound effect from layers written in a recipe: excerpts of
recordings, a synthesised low end and bands of noise. It is a prototype (#291): no skill and no
sheet yet, and the owner decides by ear whether it becomes a process. For a sound without any
recording, use `sfx-plinkfx`.

The plugin downloads nothing: the user brings the recordings and states their licence. Tools:
`ffmpeg` only.

## Two commands

```sh
python3 scripts/sfx_layers.py excerpt "<project>" "<recording>" "<name>" \
    --start <seconds> --length <seconds> --source "<pack, URL>" --licence "<licence>" \
    [--attribution "<credit>"] [--replace]
python3 scripts/sfx_layers.py render "<project>" "audio/sfx/<name>.layers.json" \
    --category ui|repeated|impact [--replace] [--format both|wav|ogg]
```

- `excerpt` cuts the part a sound needs into `audio/recordings/<name>.wav` (mono, 48 kHz, 16
  bits, at most 4 s: about 96 kB per second) and records it in `audio-licences.json` with the
  kind `recording`. Start a few milliseconds before the attack. It refuses an empty source or
  licence.
- `render` mixes the layers, brings the sound to the loudness target of the category, trims
  the silence, measures the WAV and the OGG like every other sound (the shape is printed once,
  see [describe.md](describe.md)), and writes them to `assets/audio/`. The sound takes the
  licences and the credits of its recordings: a recording without a licence in the manifest
  stops the render. `scripts/rebuild.py` renders the sound again from its recipe.

The same recipe and the same recordings give the same files.

## The recipe

`audio/sfx/<name>.layers.json`; the name is the name of the sound.

```json
{
  "duration": 0.34,
  "drive_db": 4,
  "layers": [
    { "type": "recording", "file": "audio/recordings/pump.wav", "rate": 0.95,
      "highpass": 70, "lowpass": 4500, "decay": 0.05, "gain_db": 2 },
    { "type": "thump", "from": 195, "to": 75, "decay": 0.06, "delay": 0.003, "gain_db": -8 },
    { "type": "noise", "highpass": 300, "lowpass": 2400, "decay": 0.08, "seed": 7, "gain_db": -3 }
  ]
}
```

| Field | What it does |
|---|---|
| `duration` | length of the sound in seconds; the mix is cut there |
| `fade` | length of the fade-out that ends at `duration` (default: 55 % of it) |
| `highpass` | cut-off in Hz under which the whole mix is removed (default 60) |
| `drive_db` | gain before a soft saturation that glues the layers (default 0: none) |
| `layers` | the layers, at least one of them a `recording` |

Every layer has `type`, `decay` (seconds for its level to fall to 37 %), and optionally `delay`
(seconds before it starts), `gain_db`, `highpass` and `lowpass` (Hz).

| Type | Its own fields | Its job |
|---|---|---|
| `recording` | `file` (in the project), `start` (seconds into the file), `rate` (0.25 to 4; under 1 is lower and longer), `hold` (seconds before the decay starts) | the body: the grain a synthesiser does not give |
| `thump` | `from`, `to` (Hz): a sine that slides down | the weight under the body |
| `noise` | `seed`, `rise` (seconds to full level) | pink noise in a band: the air and the tail |

What moved a sound in the hand-made versions this prototype copies: a lower `rate` and
`lowpass` on the recordings make it darker; two or three recordings of different guns, a few
milliseconds apart, make it thicker; the `thump` gives the weight; long `noise` layers with a
slow `rise`, started after the attack, make the tail of a far shot or an explosion.
