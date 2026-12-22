# Reading `measure.py --describe`

`python3 scripts/measure.py <file> --category ui|repeated|impact --describe` prints these values after
the usual lines. They describe a sound effect of 10 s at most. They do not change the exit
code, and they have no target. `sfx_plinkfx.py` prints them for each sound it renders.

| Line | What is measured | What it means for the listener |
|---|---|---|
| `attack` | Time from the first sample above the silence threshold (-60 dBFS) to the loudest 10 ms. | A short attack starts as a hit or a click. A long attack swells: the loudest moment comes after the sound has started. |
| `ring` | Time from the start of the loudest 10 ms to the end of the last 10 ms less than 40 dB under it. | A long ring stays audible longer after its loudest moment, like struck metal or a reverb tail. A short ring stops dry. A file cut while it still sounds has its ring stop at the end of the file. |
| `centre` | Spectral centroid: the mean frequency of the whole sound, weighted by energy. | A high centre is heard as brighter and thinner, a low centre as darker and heavier. |
| `low band`, `middle band`, `high band` | Share of the energy under 250 Hz, from 250 to 4000 Hz, and from 4000 Hz. | Low: thud and weight. Middle: body and most pitched tones. High: hiss, sizzle and sparkle. |

- The level is the RMS over blocks of 10 ms, all channels together: `attack` and `ring` move
  in steps of 10 ms.
- `ring` is measured on the whole mix: a quiet layer that lasts longer than the others counts
  only while it is less than 40 dB under the loudest moment.
- The same file always gives the same numbers, so a change between two renders of a recipe
  comes from the recipe.
