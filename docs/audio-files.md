# Audio files

A project that uses the plugin keeps `audio-files.json`, its manifest, at its root: the source
of every audio file and SoundFont, and how to measure and rebuild each file.

A project that only has the former `audio-licences.json` is read from it, and the first write
renames it, keeping every entry and field. With both files, `audio-files.json` is used, the old
one is left alone and one line says so.

```json
{
  "files": [
    {
      "path": "FluidR3_GM.sf2",
      "kind": "soundfont",
      "source": "Debian package fluid-soundfont-gm"
    },
    {
      "path": "assets/audio/loop.ogg",
      "kind": "music",
      "source": "audio/src/loop.py",
      "soundfonts": ["FluidR3_GM.sf2"]
    }
  ]
}
```

| Field | What it holds |
|---|---|
| `path` | relative to the project root, with `/`; only the file name for a file outside the project (an installed SoundFont) |
| `kind` | `sfx`, `music`, `soundfont`, or `recording` (an excerpt a layered sound effect is mixed from) |
| `source` | where the file comes from: recipe or score, pack, URL, package; empty when nobody stated it |
| `soundfonts` | only on a file rendered through SoundFonts: their `path` values |
| `category` | optional: the category of `scripts/measure_targets.json` the file is measured against (`ui`, `repeated`, `impact`, `music`) |
| `loop` | optional, `true` when the file loops; absent means it does not |

Other fields you add are kept, also when the file is rendered or added again.

`render_music.py` renders with a SoundFont that has no entry. After a render that passes, it
adds the missing SoundFont entry with no source; an existing entry is never changed.

The process scripts write `category` and `loop`. A layer of a layered song has `loop` but no
`category`: it is quieter than the mix by design, so it has no loudness target.

## Commands

```sh
python3 scripts/audio_files.py add <project> <file> --kind music --source <text> \
    [--soundfont <file>]... [--category <name>] [--loop]
python3 scripts/audio_files.py check <project>
python3 scripts/measure.py --all <project>
```

`<file>` is absolute or relative to the project. `add` replaces the entry with the same path.

`measure.py --all` measures each `sfx` and `music` entry that has a `category`, with its `loop`
value, and prints one row per file, then one line per category: number of files, lowest and
highest loudness, and each `outlier`, a file more than 2 LU from the median of its category.
An entry without a `category` is listed as `not measured: no category`. It exits 1 when a file
has a defect, is an outlier or cannot be measured (missing, unreadable, unknown category), 2
when the manifest is missing or broken, and 0 otherwise.

`check` exits 1, and names each problem on its own line, when:

- an audio file or SoundFont under `assets/audio/` or `audio/` has no entry;
- a SoundFont listed in an entry's `soundfonts` has no entry of its own;
- an entry of a kind other than `soundfont` has a `path` that is not a file of the project (a
  `soundfont` entry may name a file installed outside it);
- an entry's `source` is a file of the project that is missing: a relative path ending in `.json`
  or `.py`, without spaces (a URL or free text is never checked);
- the manifest is not valid JSON, or is not an object with a `files` list;
- an entry is not an object or has no `path` (named by its position in `files`, from 0), or its
  `soundfonts` is not a list of paths.

An unreadable manifest and entries without a usable `path` are named first, then the other
problems, sorted by path.

## Rebuilding

```sh
python3 scripts/rebuild.py <project> [--check] [--only <path or pattern>]
```

`rebuild.py` renders each `sfx` and `music` entry again from its recorded source, with the script
that made it, and needs these keys:

| Entry | Key | What it must hold |
|---|---|---|
| `sfx` | `source` | `plinkfx sound <name>` (catalogue name), or the path of a recipe `.json` file of the project |
| `sfx` | `category` | `ui`, `repeated` or `impact` |
| `music` | `source` | the path of a song `.py` file of the project |
| `music` | `category` | `music` |
| `music` | `soundfonts` | exactly one SoundFont |

A `music` entry with `loop` is rendered as a loop, one without it as a piece
([score format](score-format.md#loop-or-piece)).

An entry missing one of them is skipped with the name of the key: nothing is guessed. Its `path`
must be relative to the project. The file name of a sound effect must be the one its source gives
(`<name>.ogg` or `.wav`, `<name>-N` for a variant). Adaptive music sets (a song with layers or
variants) are not rebuilt. The song file is run as Python code, with `--check` too.

It prints one line per file:

- `same`: the render gives the same bytes;
- `changed`: with duration, true peak and loudness before and after. Without `--check`, the file
  is replaced and its entry written again;
- `skipped: <reason>`: the file and its entry are left alone.

`--only` takes a `path` of the manifest, or a pattern with `*` and `?` (quote it). `--check`
renders to a temporary folder and changes nothing in the project.

It exits 1 when a file fails to render (a missing tool, SoundFont or source file, or a defect in
the result): a failed file is listed as `skipped: <reason>`. With `--check`, it also exits 1 when
a file would change; without it, a run that replaced changed files successfully exits 0. A file it
cannot rebuild (a missing key, an adaptive set, a sound from a third-party pack) is listed as
`skipped: <reason>` too but does not count. It exits 2 when the manifest is missing or broken, or
when `--only` matches nothing, and 0 otherwise.

Bytes can also differ between two machines with other versions of FluidSynth, ffmpeg or the
SoundFont: `changed` does not mean the sound is audibly different. Listen before committing.
