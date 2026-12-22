# Writing a recipe of layers

Read this when a recipe of layers is made or changed (steps 3 and 7 of the skill). You cannot
hear: the numbers show that a change went the way the user asked, never that the sound is good.

## The recipe

`audio/sfx/<sound>.layers.json` in the game project; the name is the name of the sound. Times
are in seconds, frequencies in Hz.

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
| `duration` | length of the sound; the mix is cut there (10 s at most) |
| `fade` | length of the fade-out that ends at `duration` (default: 55 % of it) |
| `highpass` | cut-off under which the whole mix is removed (default 60) |
| `drive_db` | gain before a soft saturation that glues the layers (default 0: none) |
| `layers` | the layers, at least one of them a `recording` |

Every layer has `type`, `decay` (time for its level to fall to 37 %), and optionally `delay`
(time before it starts), `gain_db`, `highpass` and `lowpass`.

| Type | Its own fields | Its job |
|---|---|---|
| `recording` | `file` (an excerpt of the project), `start` (seconds into the file), `rate` (0.25 to 4; under 1 is lower and longer), `hold` (time before the decay starts) | the body: the grain a synthesiser does not give |
| `thump` | `from`, `to`: a sine that slides down | the weight under the body |
| `noise` | `seed`, `rise` (time to full level) | pink noise in a band: the air and the tail |

The same recipe and the same excerpts give the same files.

## Three recipes kept after listening

One game, one owner, CC0 recordings of firearms and of one explosion. Each sound was heard as
the one chosen by ear for the game. Start from the closest, with the user's own recordings.

| Sound | `duration`, `drive_db` | Recordings (`rate`, `lowpass`, `decay`, `delay`, `gain_db`) | `thump` (`from` → `to`, `decay`, `gain_db`) | `noise` (band, `rise`, `decay`, `delay`, `gain_db`) |
|---|---|---|---|---|
| Shotgun, short, repeats (`repeated`) | 0.34, 4 | three guns: 0.95, 4500, 0.05, 0, 2 · 0.85, 3000, 0.06, 0.012, 0 · 0.75, 1600, 0.06, 0.004, -1 | 195 → 75, 0.06, -8 | one: 300 to 2400, 0.003, 0.08, 0, -3 |
| Sniper, far shot with a tail (`repeated`) | 1.0, 4 | two guns: 0.95, 5000, 0.05, 0, 2 · 0.75, 1800, 0.08, 0.006, 0 | 220 → 80, 0.07, -8 | two seeds: 200 to 1100 and 200 to 900, 0.05, 0.3, 0.03, -9 |
| Grenade (`impact`) | 1.2, 3 | an explosion and a gun: 0.8, 3000, 0.13, 0, 1 · 0.65, 1600, 0.09, 0, 0 | 150 → 50, 0.13, -4 | two seeds: 130 to 900 and 130 to 700, 0.05, 0.34, 0.03, -8 |

What they share: the first recording stays near its own pitch and keeps the attack; each
further one is slower and darker (lower `rate` and `lowpass`) and starts a few milliseconds
later; the recordings decay fast (0.05 to 0.13 s) and the noise carries the tail; every
recording has `highpass` 50 to 70.

## From a remark to a change

Change one thing per version, then check the printed shape (`centre`, the three bands, `ring`)
before the user listens. The first four rows are what moved the three sounds above; the others
follow from what each field does and were not judged by ear yet.

| The user says | Change |
|---|---|
| too high, thin, "glass" | lower `rate` and `lowpass` of the recordings |
| no weight | `thump`: higher `gain_db`, lower `to`, longer `decay` |
| too thin, "one small gun" | one more recording of another source, 4 to 12 ms later, slower and darker |
| too dry, stops short | longer `duration`; `noise` layers with a longer `decay`, started after the attack (`delay` 0.03, `rise` 0.05) |
| too dull, muffled | raise `lowpass` of the first recording; `rate` nearer 1 |
| too long, tires when it repeats | shorter `duration` and `decay`; fewer or quieter `noise` layers |
| harsh, distorted | lower `drive_db`; lower `lowpass` on the first recording |
| the layers are heard apart | higher `drive_db` (3 to 4); shorter `delay` between the recordings |
