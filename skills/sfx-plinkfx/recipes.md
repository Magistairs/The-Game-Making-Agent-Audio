# Changing a plinkfx recipe

Read this when a recipe of the project is made or changed (step 5 of the skill). It says what
a recipe holds, how to read the shape the script prints, and which change answers a remark.
You cannot hear: the numbers show that a change went the way the user asked, never that the
sound is good.

## What a recipe holds

A JSON object: `layers`, mixed together, and a few effects on the whole sound. Times are in
seconds, frequencies in Hz. A field left out keeps its default.

| Field of a layer | What it does |
|---|---|
| `wave` | `sine`, `triangle` (soft tones); `square`, `saw` (bright, buzzing); `noise` (white), `pink` (softer), `brown` (rumble); `crunch` (8-bit noise); `metal` (bells, cymbals); `modal` (wood, bars, glass, with `modes`); `pluck` (string, with `damp` and `blend`) |
| `freq`, `to`, `sweep`, `curve` | start pitch (default 440), end pitch of a slide, its duration, and how early it happens (above 1: early) |
| `arp`, `arpRate`, `vib`, `fm` | steps in semitones and seconds per step; vibrato `[rate, depth in semitones]`; FM `[ratio, index, index decay]`, which adds bright, metallic partials |
| `at` | when the layer starts |
| `a`, `h`, `d`, `shape` | attack (default 0.002), hold, decay to silence (default 0.2), and the decay curve: 2 natural, 4 and more snappy, -3 soft to -7 percussive |
| `lp`, `lpTo` | low-pass: removes what is above the cutoff; `lpTo` is the cutoff at the end of the layer |
| `hp`, `hpTo` | high-pass: removes what is under the cutoff |
| `bp`, `bpTo`, `q` | band-pass centre; `q` is the resonance of the filters (default 0.707): higher is narrower and more whistling |
| `drive` | saturation: adds harmonics, so brightness and level; 0 is clean |
| `gain` | level of the layer against the others (default 1) |

| Field of the sound | What it does |
|---|---|
| `verb` | small room `[size 0 to 1, wet mix]`: adds a tail |
| `echo` | `[delay, feedback 0 to 1, wet mix]` |
| `bits`, `rate` | bit depth and sample rate reduction: grit, retro |
| `vary`, `varyF`, `varyG` | spread between the takes of `--variants`: pitch in semitones (default 0.4), brightness in semitones, level per layer in dB |
| `loop` | a seamless loop instead of a one-shot |
| `gain`, `limit` | level and limiter of plinkfx. The script sets the final level from `--category`, so `gain` changes nothing there. Exception: a `ui` or `impact` one-shot under 0.4 s keeps the level of its render, so `gain` makes it louder or quieter, within the true peak limit |

## One layer per job

A sound that reads well has few layers, each with one job. Know the job of each layer before
changing a value:

- **Body**: the weight. A `sine` or `triangle` that slides down (`freq` 120 to 200, `to` 40 to
  80), short.
- **Crack or click**: the start. A `noise` layer in a band (`bp` 1000 to 2500), `d` near 0.02,
  `shape` -5 to -7.
- **Texture**: what the sound is made of. Filtered `noise`, `pink` or `brown`, or a tone
  (`square`, `metal`, `modal`, `pluck`).
- **Tail**: the space. A quiet low-passed noise with a long `d`, or `verb`.

The catalogue `shotgun` is a texture (`noise`, `hp` 300, `lp` 8000 falling to 1500), a body
(`sine` 120 to 40) and a tail (`brown`, `lp` 600), with `verb`.

## Read the shape before the user listens

The script prints the shape of each sound after its measurements: `attack`, `ring`, `centre`
and the share of the energy in three bands (`${CLAUDE_PLUGIN_ROOT}/docs/describe.md`). Before
handing a sound over:

1. Compare the shape with the request and with the last remark. "Lower" means a lower `centre`
   and a smaller high band than the previous render; "shorter" means a shorter `ring`. If the
   numbers did not move that way, the change did nothing: change the recipe again before the
   user spends a listen on it.
2. When the game has a sound for this event, or sounds the user already chose, measure them
   with `--describe` and compare: a candidate far from what the user chose (twice the
   `centre`, ten times the high band) will likely be refused for the same reason. You can
   shape a recipe on such a sound: change the filters and the layer gains until `centre`, the
   three bands and `ring` are close to its numbers. Lowering `lp` alone moves the energy to
   the low band (a boom); a sound chosen by ear often keeps a third or more in the middle
   band, which a band of noise from 250 to 2000 Hz gives. Close numbers remove the measured
   differences, they do not make the same sound: the user still decides by ear.
3. Give the numbers with each candidate, in one line, in plain words: "darker than the current
   one: centre 450 Hz against 1700 Hz, almost nothing above 4000 Hz".

A starting point, from one game and one owner, not a rule: the six weapon sounds kept after
listening had 0 to 2.4 % of their energy in the high band and a `centre` between 215 and
1365 Hz. The catalogue `shotgun` and `gunshot` have 19 and 25 %, and a `centre` of 1800 and
2600 Hz; the owner called sounds of that kind "too high: glass, small bells". For a sound that
repeats during play, start with candidates under 5 % in the high band.

## What one listening showed

One owner, one sound, in 2026: a shotgun shot that repeats, compared on a listening page with
the sound the owner had chosen by ear for their game (a mix of recordings).

| Candidate | Shape | Heard as |
|---|---|---|
| The catalogue `shotgun` | `centre` 1812 Hz, high band 18.6 %, `ring` 0.62 s | bad |
| The same with a lower `lp` only | `centre` 477 Hz, high band 1.1 % | bad |
| The same, darker and shorter | high band near 1 %, `ring` 0.41 s | bad |
| A recipe shaped on the chosen sound (step 2 above): `${CLAUDE_PLUGIN_ROOT}/examples/sfx/shotgun-low.json` | `centre` 479 Hz, low band 65.5 %, middle band 33.8 %, high band 0.7 %, `ring` 0.29 s | the same as the chosen sound |

What it changes in the method:

- **A sound the user already chose is the best guide.** When one exists (in the game, or a
  reference they give), shape the recipe on its numbers before any round of single changes.
- **A change that moves the numbers the right way can still be refused.** Two candidates had
  the high band of the kept one and were refused: the low and middle bands and the `ring`
  differed. Compare the whole shape, never one line of it.
- **For a shot or a dry hit that repeats, start from `shotgun-low.json`** instead of the
  catalogue `shotgun` or `gunshot`: copy it into `audio/sfx/` of the project and change it
  from there. It is a band of noise from 250 to 1700 Hz that closes to 500 Hz, a `sine` that
  falls from 190 to 70 Hz, and a quiet band of `pink` noise around 800 Hz, with a short `verb`.

## What the user says, what to change

Change one thing per candidate, so that the answer says which change worked. The measured
examples are changes to the catalogue `shotgun`: they show how far a value moves the shape,
not sounds that were kept (see the listening above).

| Remark | Change | The shape must show |
|---|---|---|
| too high, thin, hissing, glass, bells | Add or lower `lp` on the noise layers (`lp` 8000 to 2500 and `lpTo` 1500 to 700: high band 18.6 % to 1.1 %, `centre` 1812 to 477 Hz). Lower `freq` and `to` of tones. Replace `noise` by `pink` or `brown`, and `metal` or `modal` by a filtered tone. Lower `drive`, remove `fm`. | lower `centre`, smaller high band |
| no weight, light, small | Add a body layer or raise its `gain`; lengthen its `d` (0.1 to 0.3). On a phone, a speaker plays little under 250 Hz: keep part of the body from 250 to 500 Hz. | larger low band, lower `centre` |
| muffled, dull, far away | Raise `lp`, or add a short crack layer. | higher `centre`, larger high band |
| no punch, soft start | Shorter `a` (0.001), a crack layer, `shape` -5 to -7 on the loud layer. | `attack` at 0.01 s or less |
| too hard, clicks, aggressive, buzzing | Longer `a` (0.005 to 0.02), less `drive`, `square` or `saw` to `triangle` or `sine`, lower `q`, add `lp`, remove `bits` and `rate`. | longer `attack`, or smaller high band |
| too long, blurry when it repeats | Shorten the `d` of the longest layer, lower the wet mix of `verb` (`d` 0.4 to 0.2 and `verb` wet 0.22 to 0.1: `ring` 0.62 to 0.41 s). | shorter `ring` |
| too dry, flat, stuck to the ear | Add `verb` with a small wet mix (0.1 to 0.25), or a quiet tail layer. | longer `ring` |
| tiring when it repeats | Shorter and darker first (the rows "too long" and "too high"), then `--variants` with `varyF` 1 to 2 and `varyG` 1 to 1.5, and `--category repeated`. | shorter `ring`, smaller high band |
| too loud, too quiet | The category of the render, and the volume the game plays it at. The recipe `gain` only for a `ui` or `impact` one-shot under 0.4 s, which the category does not level. | nothing: the shape does not hold the level |
| a toy, fake, not the right sound | The source is wrong, not a value: say that synthesis may not give this sound, and offer another source (a recording with a clear licence) instead of another round of values. | |

After two rounds on the same remark without a candidate the user keeps, say so plainly and
offer another source: values that keep moving without an accepted sound cost the user
listening time.
