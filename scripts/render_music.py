"""Render a song module to an OGG loop or piece: one FluidSynth stem per instrument, mixed by ffmpeg.

A song with LAYERS also gives one loop per layer, <output name>-<layer>.ogg, and one with
VARIANTS one loop per variant, <output name>-<variant>.ogg.

With --piece the song is not a loop: it plays once, to the end of what rings after its last note.
With --presets nothing is rendered: it lists the bank 0 presets of the SoundFont.

A file that defines SET instead of SONG is a track set, for a game that switches tracks on a bar
line: -o names its JSON manifest, and each track gives the loop <output name>-<track>.ogg.
    SET = {"tempo": 120, "metre": (4, 4), "key": "Am", "switch_bars": 1,
           "tracks": {"stage": "stage.py", "boss": "boss.py"}}
The manifest holds "sample_rate" and, per track of "tracks", "file" (next to the manifest),
"loop_samples", "tempo" and "switch_points" (samples from the start of the loop).

Exit code: 0 every file is written and recorded, 1 one has a defect, 2 it could not be rendered.
"""

import argparse
import json
import math
import os
import re
import runpy
import shutil
import struct
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from pathlib import Path

import audio_files
import measure
import score
import setup_check
import tools

mido = tools.module("mido")

SAMPLE_RATE = 48000
# Rendered after the end of the song, then mixed back onto its start: what still rings at the
# end of the loop is heard at the next turn, and the seam does not click.
TAIL_SECONDS = 3
# The same for a piece, which keeps its tail, and for a loop with REVERB: long enough for nearly
# any release and the largest room to die away. What still rings then in a piece is faded out over
# the last seconds, and the silence after the sound is cut.
LONG_TAIL_SECONDS = 30
PIECE_FADE_SECONDS = 5
# Kept after the last sound of a piece, faded to zero: under the trailing silence limit of music.
PIECE_END_SECONDS = 0.25
OGG_QUALITY = 5
# Kept under the true peak limit of measure.py in a preview, which no measurement checks
# afterwards: the Vorbis encoder can raise the peak a little.
PREVIEW_HEADROOM_DB = 0.5
# For a song with layers, loop and layers alike: the layers only sum to the loop as closely as
# Vorbis keeps each of them, so it gets its highest quality (files about 3 times larger).
LAYERED_OGG_QUALITY = 10
# Each FluidSynth process holds the whole SoundFont: this bounds the memory of a render.
MAX_PARALLEL_STEMS = 4
# The room of a REVERB that does not give it. FluidSynth's own size (0.2) is hardly audible.
REVERB_SIZE = 0.7
REVERB_LEVEL = 0.9
# FluidSynth's stereo spread of the reverb: 1 keeps its two sides apart, 0 makes it mono.
REVERB_WIDTH = 1
# ebur128 gives this loudness to silence.
SILENCE_LUFS = -70.0


def run(command):
    result = subprocess.run(command, capture_output=True, encoding="utf-8", errors="replace")
    if result.returncode:
        raise ValueError(f"{command[0]} failed:\n{result.stderr.strip()}")


def find_soundfont(project, soundfont):
    """Return the path of the SoundFont to use.

    A path is kept as it is. A bare file name is searched in the SoundFont folders. Without
    either, the only SoundFont of the manifest is used.
    """
    omitted = soundfont is None
    if omitted:
        paths = [entry["path"] for entry in audio_files.soundfont_entries(project)]
        if len(paths) != 1:
            raise ValueError(
                f"--soundfont is needed: {audio_files.manifest_file(project).name} has {len(paths)} "
                f"SoundFonts: {', '.join(paths) or 'none'}"
            )
        soundfont = paths[0]
    # A file at the root of the project is a relative path, not a name to search for.
    if Path(soundfont).name == soundfont and not (project / soundfont).is_file():
        found = setup_check.installed_soundfonts(project, soundfont)
        if not found:
            folders = ", ".join(map(str, setup_check.soundfont_folders(project)))
            others = ", ".join(map(str, setup_check.installed_soundfonts(project)))
            raise ValueError(
                f"{soundfont}: no SoundFont of that name in {folders}. "
                f"SoundFonts found there: {others or 'none'}"
            )
        if len(found) > 1:
            matches = ", ".join(map(str, found))
            raise ValueError(f"{soundfont}: several SoundFonts, give a full path: {matches}")
        soundfont = found[0]
    if omitted:
        print(f"SoundFont: {project / soundfont}")
    return soundfont


def bank_0_presets(soundfont):
    """The (number, name) of each preset of bank 0, the only one a song selects a program from."""
    try:
        with open(soundfont, "rb") as file:
            riff, _, form = struct.unpack("<4sI4s", file.read(12))
            if (riff, form) != (b"RIFF", b"sfbk"):
                raise ValueError("not a SoundFont")
            while True:
                chunk, size = struct.unpack("<4sI", file.read(8))
                if chunk == b"phdr":
                    # Name, number and bank of each preset; the last record only ends the list.
                    records = list(struct.iter_unpack("<20sHH14x", file.read(size)))[:-1]
                    break
                if chunk == b"LIST":
                    if file.read(4) == b"pdta":  # the list that holds phdr: read its chunks
                        continue
                    size -= 4
                file.seek(size + size % 2, os.SEEK_CUR)
    except (OSError, ValueError, struct.error) as error:
        raise ValueError(f"{soundfont}: cannot read its presets ({error})") from error
    presets = []
    for raw, number, bank in records:
        if bank == 0:
            name = raw.split(b"\0")[0].decode("latin-1").strip()
            presets.append((number, "".join(c if c.isprintable() else "?" for c in name)))
    return sorted(presets)


def reverb_setup(reverb, track):
    """The FluidSynth options and first MIDI messages that give a track its reverb."""
    if not reverb:
        return [], []
    send = reverb["send"].get(track.name, 0)
    if not send:  # controller 91 at 0 would leave the send that the SoundFont itself may hold
        return ["-o", "synth.reverb.active=0"], []
    options = []
    for name, value in (
        ("room-size", reverb.get("size", REVERB_SIZE)),
        ("level", reverb.get("level", REVERB_LEVEL)),
        ("width", REVERB_WIDTH),
    ):
        options += ["-o", f"synth.reverb.{name}={value:f}"]
    channel = next(m.channel for m in track if m.type == "program_change")
    value = round(127 * send)
    return options, [mido.Message("control_change", channel=channel, control=91, value=value)]


def render_stems(midi, soundfont, folder, tail_seconds=TAIL_SECONDS, reverb=None):
    """Render each instrument track of the song to its own WAV file, and return the files."""
    conductor = [m for m in midi.tracks[0] if m.type in ("set_tempo", "key_signature")]
    tempo = next(m.tempo for m in conductor if m.type == "set_tempo")
    tail = round(mido.second2tick(tail_seconds, midi.ticks_per_beat, tempo))
    fluidsynth = tools.require("fluidsynth")
    commands, stems = [], []
    for number, track in enumerate(midi.tracks):
        end = track[-1].copy(time=track[-1].time + tail)  # end_of_track
        stem = mido.MidiFile(ticks_per_beat=midi.ticks_per_beat)
        options, first = reverb_setup(reverb, track)
        stem.tracks += [mido.MidiTrack(conductor), mido.MidiTrack([*first, *track[:-1], end])]
        source, wav = folder / f"stem{number}.mid", folder / f"stem{number}.wav"
        stem.save(source)
        command = [fluidsynth, "-ni", "-F", str(wav), "-O", "float", "-r", str(SAMPLE_RATE)]
        commands.append(command + options + [str(soundfont), str(source)])
        stems.append(wav)

    def render_stem(command, wav, track):
        run(command)
        if not wav.is_file():
            raise ValueError(f"fluidsynth wrote no audio for the instrument {track.name!r}")
        return wav

    # On a failure, map cancels the stems not started yet and the pool waits for the others.
    with ThreadPoolExecutor(min(MAX_PARALLEL_STEMS, os.cpu_count() or 1)) as pool:
        return list(pool.map(render_stem, commands, stems, midi.tracks))


def balance(position):
    """The ffmpeg filter that places a stereo stem: -1 all left, 1 all right (the far side fades)."""
    # FluidSynth stems are always stereo, so c0 and c1 exist.
    return f",pan=stereo|c0={min(1, 1 - position):g}*c0|c1={min(1, 1 + position):g}*c1"


def mix(stems, gains, positions, samples, output, piece=False, long_tail=False):
    """Sum the stems with their gain in dB and position, cut at the loop length, wrap the tail.

    A long tail is wrapped as many times as it holds the loop; the usual one only once.
    A piece keeps its tail after its last sample instead.
    """
    command = [tools.require("ffmpeg"), "-nostdin", "-v", "error"]
    for stem in stems:
        command += ["-i", str(stem)]
    graph = [
        f"[{i}:a]aformat=sample_fmts=flt,volume={gain}dB{balance(position) if position else ''}"
        f"[s{i}]"
        for i, (gain, position) in enumerate(zip(gains, positions))
    ]
    inputs = "".join(f"[s{i}]" for i in range(len(stems)))
    total = f"{inputs}amix=inputs={len(stems)}:duration=longest:normalize=0"
    if piece:
        end, fade = samples + LONG_TAIL_SECONDS * SAMPLE_RATE, PIECE_FADE_SECONDS * SAMPLE_RATE
        graph.append(f"{total},atrim=end_sample={end},afade=t=out:ss={end - fade}:ns={fade}[out]")
    else:
        wraps = math.ceil(LONG_TAIL_SECONDS * SAMPLE_RATE / samples) if long_tail else 1
        turns = range(1, wraps + 1)
        graph += [
            f"{total},asplit={wraps + 1}[a]{''.join(f'[b{k}]' for k in turns)}",
            f"[a]atrim=end_sample={samples}[head]",
            # Each part goes on to the end of the tail: the last amix cuts it at the loop length.
            *(
                f"[b{k}]atrim=start_sample={k * samples},asetpts=PTS-STARTPTS[tail{k}]"
                for k in turns
            ),
            f"[head]{''.join(f'[tail{k}]' for k in turns)}"
            f"amix=inputs={wraps + 1}:duration=first:normalize=0[out]",
        ]
    command += ["-filter_complex", ";".join(graph), "-map", "[out]", "-c:a", "pcm_f32le"]
    run(command + [str(output)])


def cut_final_silence(threshold_dbfs):
    """The ffmpeg filter that ends a piece just after its last sound: the start of it reversed."""
    return (
        f",areverse,silenceremove=start_periods=1:start_threshold={threshold_dbfs}dB"
        f":start_silence={PIECE_END_SECONDS}:detection=peak:window=0"
        f",afade=d={PIECE_END_SECONDS},areverse"
    )


def encode(source, gain, output, quality, ending=""):
    command = [tools.require("ffmpeg"), "-nostdin", "-v", "error", "-i", str(source)]
    command += ["-af", f"volume={gain:.2f}dB{ending}", "-c:a", "libvorbis", "-q:a", str(quality)]
    # bitexact: no random stream serial number, so the same song gives the same file.
    run(command + ["-fflags", "+bitexact", "-flags:a", "+bitexact", str(output)])


def named_outputs(output, kind, names):
    """The OGG file of each layer or variant, next to the loop."""
    path = Path(output)
    for name in names:
        # The name goes into a file name: lower case, so that two names never share a file.
        if not re.fullmatch(r"[a-z0-9_-]+", str(name)):
            raise ValueError(
                f"{kind.upper()}S: {kind} name {name!r} must only use a-z, 0-9, _ and -"
            )
    return {name: path.with_name(f"{path.stem}-{name}.ogg").as_posix() for name in names}


def check_layers(layers, instruments):
    """Refuse layers that cannot sum back to the loop."""
    score.check_layers(layers, instruments)
    if not layers:
        return
    for layer, names in layers.items():
        if not names:
            raise ValueError(f"LAYERS: layer {layer!r} has no instrument")
    left_out = set(instruments).difference(*layers.values())
    if left_out:
        raise ValueError(f"LAYERS: instruments in no layer: {sorted(left_out)}")


def report_cut_tails(midi, stems, gains, targets, folder):
    """Say which instruments still sound at the end of the rendered tail of a loop."""
    for track, stem, gain in zip(midi.tracks, stems, gains):
        end = folder / "end.wav"
        command = [tools.require("ffmpeg"), "-nostdin", "-v", "error", "-y", "-sseof", "-1"]
        command += ["-i", str(stem), "-af", f"volume={gain:.2f}dB", "-c:a", "pcm_s16le", str(end)]
        run(command)
        peak = measure.measure(end, False, targets)[0]["sample peak"]
        if peak > targets["silence_threshold_dbfs"]:
            print(
                f"REVERB: {track.name!r} still rings {LONG_TAIL_SECONDS} s after the end of the "
                "loop: the rest is cut"
            )


def render_loop(midi, soundfont, folder, gains, pans, reverb, targets, quality, piece=False):
    """Render the song to folder/loop.ogg, at the music loudness target; a piece does not loop.

    Return that file and what a layer needs to sum back to it: the stems, their levels and
    positions, the length in samples and the overall gain.
    """
    samples = round(midi.length * SAMPLE_RATE)
    tail = LONG_TAIL_SECONDS if piece or reverb else TAIL_SECONDS
    stems = render_stems(midi, soundfont, folder, tail, reverb)
    mixed, loop = folder / "mix.wav", folder / "loop.ogg"
    levels = [gains.get(track.name, 0) for track in midi.tracks]
    positions = [pans.get(track.name, 0) for track in midi.tracks]
    mix(stems, levels, positions, samples, mixed, piece, bool(reverb))
    loudness = measure.measure(mixed, False, targets)[0]["integrated loudness"]
    target = targets["categories"]["music"]["loudness_lufs"]
    volume = 0 if loudness is None else target - loudness
    if reverb and not piece:
        report_cut_tails(midi, stems, [level + volume for level in levels], targets, folder)
    ending = cut_final_silence(targets["silence_threshold_dbfs"]) if piece else ""
    encode(mixed, volume, loop, quality, ending)
    return loop, stems, levels, positions, samples, volume


def print_levels(lead, loudness):
    """Print the {instrument: LUFS in the mix}, the loudest first, each with its distance to the lead."""
    print(f"levels in the mix, against {lead!r}:")
    for name, level in sorted(loudness.items(), key=lambda item: -item[1]):
        if level <= SILENCE_LUFS:
            print(f"  {name!r}: silent")
        elif name == lead or loudness[lead] <= SILENCE_LUFS:
            print(f"  {name!r}: {level:.1f} LUFS")
        else:
            print(f"  {name!r}: {level:.1f} LUFS, {level - loudness[lead]:+.1f} LU")


class AdaptiveMusic(ValueError):
    """A track set, or a song with layers or variants, given where only one file can be rendered."""


def load_file(project, file):
    """Run a song or set file; return its variables, MIX, PAN, REVERB, LAYERS and VARIANTS."""
    path = project / file
    if not path.exists():
        raise ValueError(f"{path}: no such song file (relative paths start at the project folder)")
    # The song is trusted code (docs/score-format.md): it can fail in any way.
    try:
        module = runpy.run_path(str(path))
        gains = dict(module.get("MIX", {}))
        pans = dict(module.get("PAN", {}))
        reverb = dict(module.get("REVERB", {}))
        layers = {name: list(part) for name, part in module.get("LAYERS", {}).items()}
        options = {name: dict(chosen) for name, chosen in module.get("VARIANTS", {}).items()}
    except Exception as error:
        raise ValueError(f"{file}: cannot load the song ({error!r})") from error
    return module, gains, pans, reverb, layers, options


def score_midi(module, file, where, **chosen):
    """The MIDI file of the SONG of a loaded file; `where` starts the message of a mistake."""
    if "SONG" not in module:
        raise ValueError(f"{where}: defines no SONG")
    try:
        return score.render(module["SONG"], **chosen)
    except tools.MissingTool:  # mido: its own line, not a fault of the song
        raise
    except ValueError as error:
        raise ValueError(f"{where}: {error}") from error
    except Exception as error:
        raise ValueError(f"{file}: cannot load the song ({error!r})") from error


def check_mix(gains, instruments):
    unknown = gains.keys() - set(instruments)
    if unknown:
        raise ValueError(f"MIX: unknown instruments {sorted(unknown)}")


def check_pan(pans, instruments):
    unknown = pans.keys() - set(instruments)
    if unknown:
        raise ValueError(f"PAN: unknown instruments {sorted(unknown)}")
    for name, position in pans.items():
        if isinstance(position, bool) or not isinstance(position, (int, float)):
            raise ValueError(f"PAN: {name!r}: {position!r} is not a number")
        if not -1 <= position <= 1:
            raise ValueError(f"PAN: {name!r}: {position} is outside -1 (left) to 1 (right)")


def check_reverb(reverb, instruments):
    if not reverb:
        return
    unknown = reverb.keys() - {"send", "size", "level"}
    if unknown:
        raise ValueError(f"REVERB: unknown keys {sorted(unknown, key=repr)}")
    sends = reverb.get("send")
    if not isinstance(sends, dict):
        raise ValueError("REVERB: 'send' must be a dictionary of instrument name: send")
    unknown = sends.keys() - set(instruments)
    if unknown:
        raise ValueError(f"REVERB: unknown instruments {sorted(unknown, key=repr)}")
    room = {name: value for name, value in reverb.items() if name != "send"}
    for name, value in [*sends.items(), *room.items()]:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"REVERB: {name!r}: {value!r} is not a number")
        if not 0 <= value <= 1:
            raise ValueError(f"REVERB: {name!r}: {value} is outside 0 to 1")


def record(project, destination, file, source, soundfont, category="music", loop=True):
    audio_files.add(
        destination,
        file,
        "music",
        audio_files.manifest_path(project, source),
        [soundfont],
        category=category,
        loop=loop,
    )


def record_soundfont(project, destination, soundfont):
    """Add the SoundFont to the manifest of the project, if it has no entry.

    Nothing for a render into another folder (rebuild): the project is left as it is.
    """
    if destination != project:
        return
    path = audio_files.manifest_path(project, soundfont)
    if all(entry["path"] != path for entry in audio_files.soundfont_entries(project)):
        audio_files.add(project, soundfont, "soundfont", "")


def load_set(project, source, declared):
    """Check a track set and all its tracks, before anything is rendered.

    SET holds "tempo", "tracks" ({name: song file, relative to the folder of the set file}) and
    optionally "metre" (4/4 when absent, as for a song), "key" (leave it out for a key per
    track) and "switch_bars" (a switch point every that many bars, 1 when absent).

    Return {name: (midi, gains, pans, reverb, bar count)}, the length of a bar in beats and
    switch_bars.
    """
    if not isinstance(declared, dict):
        raise ValueError(f"{source}: SET must be a dictionary")
    unknown = declared.keys() - {"tempo", "metre", "key", "switch_bars", "tracks"}
    if unknown:
        raise ValueError(f"{source}: SET: unknown keys {sorted(unknown, key=repr)}")
    for name in ("tempo", "tracks"):
        if name not in declared:
            raise ValueError(f"{source}: SET is missing {name!r}")
    files = declared["tracks"]
    if not (isinstance(files, dict) and files and all(isinstance(f, str) for f in files.values())):
        raise ValueError(f"{source}: SET['tracks'] must be a dictionary of name: song file")
    switch_bars = declared.get("switch_bars", 1)
    if not (isinstance(switch_bars, int) and switch_bars > 0):
        raise ValueError(f"{source}: SET['switch_bars'] must be a whole number of bars, 1 or more")
    metre = declared.get("metre", score.DEFAULT_METRE)
    bar = score.bar_beats(metre, f"{source}: SET['metre']")
    metre = tuple(metre)

    tracks = {}
    for name, file in files.items():
        where = f"{source}: track {name!r}"
        path = (project / source).parent / file
        module, gains, pans, reverb, layers, options = load_file(project, path)
        midi = score_midi(module, path, where)
        song = module["SONG"]
        if song["tempo"] != declared["tempo"]:
            raise ValueError(f"{where}: tempo is {song['tempo']}, the set says {declared['tempo']}")
        own = tuple(song.get("metre", score.DEFAULT_METRE))
        if own != metre:
            raise ValueError(
                f"{where}: metre is {own[0]}/{own[1]}, the set says {metre[0]}/{metre[1]}"
            )
        if "key" in declared and song["key"] != declared["key"]:
            raise ValueError(
                f"{where}: key is {song['key']!r}, the set says {declared['key']!r} "
                "(leave SET['key'] out for a key per track)"
            )
        lengths = score.section_lengths(song)
        beats = sum(lengths[section] for section in song["form"])
        bars = beats / bar
        if bars.denominator != 1:
            raise ValueError(
                f"{where}: bar length: the loop lasts {beats} beats, "
                f"not a whole number of bars of {bar} beats"
            )
        if layers or options:
            raise ValueError(f"{where}: LAYERS and VARIANTS are not rendered in a track set")
        try:
            instruments = [track.name for track in midi.tracks]
            check_mix(gains, instruments)
            check_pan(pans, instruments)
            check_reverb(reverb, instruments)
        except ValueError as error:
            raise ValueError(f"{where}: {error}") from error
        tracks[name] = midi, gains, pans, reverb, int(bars)
    return tracks, bar, switch_bars


def render_set(project, source, declared, soundfont, output, destination):
    """Write one loop per track, then the manifest the game reads, if all the loops pass.

    Return the exit code of the measurement.
    """
    tracks, bar, switch_bars = load_set(project, source, declared)
    files = named_outputs(output, "track", tracks)
    targets = measure.load_targets()

    with tempfile.TemporaryDirectory() as temporary:
        written, manifest = {}, {}
        for number, (name, file) in enumerate(files.items()):
            midi, gains, pans, reverb, bars = tracks[name]
            folder = Path(temporary) / f"track{number}"
            folder.mkdir()
            loop, *_, samples, _ = render_loop(
                midi, soundfont, folder, gains, pans, reverb, targets, OGG_QUALITY
            )
            print(f"track {name}:")
            code = measure.main([str(loop), "--category", "music", "--loop"])
            if code:
                return code
            written[file] = loop
            # From the tempo as MIDI stores it (whole microseconds per beat), which the audio
            # follows. A bar need not be a whole number of samples: each offset is rounded alone.
            tempo = next(m.tempo for m in midi.tracks[0] if m.type == "set_tempo")
            bar_samples = Fraction(tempo, 1_000_000) * bar * SAMPLE_RATE
            manifest[name] = {
                "file": Path(file).name,  # next to the manifest
                "loop_samples": samples,
                "tempo": declared["tempo"],
                "switch_points": [round(k * bar_samples) for k in range(0, bars, switch_bars)],
            }
        (destination / output).parent.mkdir(parents=True, exist_ok=True)
        for file, ogg in written.items():
            shutil.move(ogg, destination / file)

    text = json.dumps({"sample_rate": SAMPLE_RATE, "tracks": manifest}, indent=2)
    (destination / output).write_text(text + "\n", encoding="utf-8")
    record_soundfont(project, destination, soundfont)
    for file in written:
        record(project, destination, file, source, soundfont)
    return 0


def render_preview(midi, soundfont, output):
    """Write a melody alone, once through with its ring: not a loop, not checked, not recorded."""
    if len(midi.tracks) != 1:
        raise ValueError("a preview takes a song with one instrument, the melody alone")
    targets = measure.load_targets()
    with tempfile.TemporaryDirectory() as temporary:
        folder = Path(temporary)
        [stem] = render_stems(midi, soundfont, folder)
        result = measure.measure(stem, False, targets)[0]
        loudness = result["integrated loudness"]
        target = targets["categories"]["music"]["loudness_lufs"]
        wanted = 0 if loudness is None else target - loudness
        room = measure.MAX_TRUE_PEAK_DBTP - PREVIEW_HEADROOM_DB - result["true peak"]
        ogg = folder / "preview.ogg"
        encode(stem, min(wanted, room), ogg, OGG_QUALITY)
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(ogg, output)
    return 0


def render(
    project, song, soundfont, output, destination=None, piece=False, preview=False, lead=None
):
    """Write the loop, its layers, its variants and their manifest entries if all of them pass.

    A file that defines SET is a track set: see render_set. A piece is a single file.
    With `preview`, only the melody is written, with no manifest entry: see render_preview.
    With `lead`, an instrument, the level of each one is printed: information, never a failure.
    With `destination`, they go to that folder instead of the project.
    Return the exit code of the measurement.
    """
    destination = destination or project
    soundfont = find_soundfont(project, soundfont)
    audio_files.load(project)  # a broken manifest must fail before anything is rendered
    soundfont = project / soundfont
    if not soundfont.is_file():
        raise ValueError(f"{soundfont}: no such SoundFont")
    module, gains, pans, reverb, layers, options = load_file(project, song)
    if piece:
        adaptive = [
            name
            for name, declared in (("SET", "SET" in module), ("LAYERS", layers), ("VARIANTS", options))
            if declared
        ]
        if adaptive:
            raise AdaptiveMusic(
                f"{song}: defines {' and '.join(adaptive)}, which are loops: "
                "--piece only renders a song without them"
            )
    if "SET" in module and not preview:
        if not output.lower().endswith(".json"):
            raise AdaptiveMusic(f"{song}: a track set: the output is its manifest, a .json file")
        if lead is not None:
            raise ValueError(f"{song}: a track set: --lead: give the song file of one track")
        return render_set(project, song, module["SET"], soundfont, output, destination)

    midi = score_midi(module, song, song)
    if not output.lower().endswith(".ogg"):
        raise ValueError(f"{output}: the output of a song must be an .ogg file")
    if preview:
        return render_preview(midi, soundfont, destination / output)
    variants = {
        name: score_midi(module, song, f"{song}: variant {name}", **chosen)
        for name, chosen in options.items()
    }
    instruments = [track.name for track in midi.tracks]
    check_mix(gains, instruments)
    check_pan(pans, instruments)
    check_reverb(reverb, instruments)
    check_layers(layers, instruments)
    if lead is not None and lead not in instruments:
        raise ValueError(f"--lead: unknown instrument {lead!r}, the song has {instruments}")
    layer_files = named_outputs(output, "layer", layers)
    variant_files = named_outputs(output, "variant", variants)
    both = sorted(layer_files.keys() & variant_files.keys())
    if both:
        raise ValueError(f"VARIANTS: {both[0]!r} is also a layer name: they would share a file")
    targets = measure.load_targets()

    with tempfile.TemporaryDirectory() as temporary:
        folder = Path(temporary)
        quality = LAYERED_OGG_QUALITY if layer_files else OGG_QUALITY
        loop, stems, levels, positions, samples, volume = render_loop(
            midi, soundfont, folder, gains, pans, reverb, targets, quality, piece
        )
        code = measure.main([str(loop), "--category", "music"] + ([] if piece else ["--loop"]))
        if lead is not None:
            loudness = {}
            for i, name in enumerate(instruments):
                wav = folder / f"level{i}.wav"
                gain = levels[i] + volume
                mix([stems[i]], [gain], [positions[i]], samples, wav, piece, bool(reverb))
                level = measure.measure(wav, False, targets)[0]["integrated loudness"]
                loudness[name] = SILENCE_LUFS if level is None else level
            print_levels(lead, loudness)
        if code:
            return code
        written = {output: loop}
        for number, (layer, file) in enumerate(layer_files.items()):
            part = [i for i, name in enumerate(instruments) if name in layers[layer]]
            wav, ogg = folder / f"layer{number}.wav", folder / f"layer{number}.ogg"
            mix(
                [stems[i] for i in part], [levels[i] for i in part],
                [positions[i] for i in part], samples, wav, long_tail=bool(reverb),
            )
            encode(wav, volume, ogg, quality)  # same gain as the loop: the layers sum to it
            failures = list(measure.defects(*measure.measure(ogg, True, targets)))
            for failure in failures:
                print(f"FAIL layer {layer}: {failure}")
            if failures:
                return 1
            written[file] = ogg
        for number, (name, file) in enumerate(variant_files.items()):
            part = folder / f"variant{number}"
            part.mkdir()
            ogg = render_loop(
                variants[name], soundfont, part, gains, pans, reverb, targets, OGG_QUALITY
            )[0]
            print(f"variant {name}:")
            code = measure.main([str(ogg), "--category", "music", "--loop"])
            if code:
                return code
            written[file] = ogg
        (destination / output).parent.mkdir(parents=True, exist_ok=True)
        for file, ogg in written.items():
            shutil.move(ogg, destination / file)

    record_soundfont(project, destination, soundfont)
    for file in written:
        # A layer is quieter than the mix by design: no category, so no loudness target.
        category = "music" if file == output else None
        record(project, destination, file, song, soundfont, category, loop=not piece)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("project", help="folder of the game project")
    relative = "absolute, or relative to the project folder"
    parser.add_argument(
        "song", nargs="?",
        help=f"Python file that defines SONG, optionally MIX, PAN, REVERB, LAYERS, VARIANTS, or "
        f"SET for a track set; {relative}",
    )
    parser.add_argument(
        "--soundfont",
        help=f"SoundFont: a file name, with or without extension, or a path, {relative}. "
        "Optional when the manifest has one SoundFont",
    )
    parser.add_argument(
        "-o", "--output",
        help=f"OGG file to write, or the .json manifest of a track set; {relative}",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--piece", action="store_true",
        help="the song has an ending and does not loop: keep what rings after its last note",
    )
    mode.add_argument(
        "--preview", action="store_true",
        help="write a one-instrument melody alone, once through: no loop checks, no manifest entry",
    )
    mode.add_argument(
        "--presets", action="store_true",
        help="only list the bank 0 presets of the SoundFont, one number and name per line: "
        "no song, no output",
    )
    parser.add_argument(
        "--lead", metavar="INSTRUMENT",
        help="also print the loudness of each instrument in the mix, and its distance to this one",
    )
    args = parser.parse_args(argv)
    if args.presets:
        if args.song or args.output or args.lead is not None:
            parser.error("--presets takes no song, --output or --lead")
    elif not (args.song and args.output):
        parser.error("the song and --output are required")
    elif not args.output.lower().endswith((".ogg", ".json")):
        parser.error("the output must be an .ogg file, or a .json file for a track set")
    if args.preview and args.lead is not None:
        parser.error("--preview has one instrument: no --lead")

    project = Path(args.project).resolve()
    try:
        if args.presets:
            for number, name in bank_0_presets(project / find_soundfont(project, args.soundfont)):
                print(number, name)
            return 0
        return render(
            project, args.song, args.soundfont, args.output,
            piece=args.piece, preview=args.preview, lead=args.lead,
        )
    except (tools.MissingTool, ValueError) as error:
        print(error, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
