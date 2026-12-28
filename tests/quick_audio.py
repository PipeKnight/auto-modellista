"""Verify SPU2 continuity across a quick save, including the first stereo sample."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile
import wave

from field_audio import check_span, rewind
from hud_race import REPLAYS, image, require, visible
from synthetic_disc import am


def pcm(path):
    with wave.open(str(path), "rb") as f:
        require((f.getframerate(), f.getnchannels(), f.getsampwidth()) == (48000, 2, 2), f"Wrong format: {path}")
        return f.readframes(f.getnframes())


def device_pair(root, start, run, pal):
    """Run an F5-only control, then rewind 30 guest frames in a live window."""
    save, load = start + 60, start + 90
    results = []
    for restore in (False, True):
        folder = root / ("f8" if restore else "f5")
        folder.mkdir()
        pad = folder / "pad.txt"
        pad.write_text("0 plug 0\n")
        # SDL events can reach the emulation thread one vblank late.
        keys = f"{save}:save" + (f",{load}:load" if restore else "")
        text, cycles, chip = run(folder, PS2_PAD_SCRIPT=str(pad), PS2_TEST_KEYS=keys,
                                 PS2_AUDIO_PUSHLOG=str(folder / "pushes.txt"),
                                 PS2_NO_BEEP="1", PS2_TEST_HIDDEN_WINDOW="1",
                                 PS2_AUDIO_DUMP=str(folder / "device.wav"), PS2_AUDIO_HEARD=str(folder / "heard.wav"))
        require("Saved (F5)" in text and ("Loaded (F8)" in text) == restore and "[window] closed" in text, str(folder))
        if restore:
            require(f"(frame {save})" in text, "Wrong restored frame")
        device, heard = pcm(folder / "device.wav"), pcm(folder / "heard.wav")
        print(f"{folder.name}: {len(chip)//4} chip frames, {len(device)//4} device, {len(heard)//4} heard")
        require("queue ran dry 0 times" in text and ", 0 samples dropped" in text, f"Device underrun/drop: {folder}")
        # A stopped producer can leave a faded shutdown block in the heard tap.
        drain = re.search(r"\[audio\] ([0-9.]+) s of device callbacks after the final buffer drained", text)
        shutdown = float(drain[1]) if drain else 0
        tail = heard[len(device):]
        require(any(device) and heard.startswith(device) and not any(tail[96*4:]) and
                abs(len(tail) / (48000 * 4) - shutdown) <= .00051, f"Unexpected device gap: {folder}")
        results.append((cycles, chip))
    (before, reference), (after, restored) = results
    require(before == after, "F8 changed the final cycle count")
    with (root / "f5/pushes.txt").open() as first, (root / "f8/pushes.txt").open() as second:
        rewind(reference, restored, first, second, start, pal=pal)
    print(f"PASS F5/F8: exact source including the repeated 30 frames, no device gap, {after} cycles")


def recovery(root, quick, load, run, original):
    """Damage disposable copies only. A late error must undo partial deserialization."""
    data = quick.read_bytes()
    require(data[-8:] == b"end\0\0\0\0\0" and int.from_bytes(data[8:12], "little") == 14,
            "Expected a v14 state for the SIF reply queue check")
    # Keep the end marker and make the last queue claim more replies than
    # fit. A small count keeps this test safe even on the previous reader.
    cases = (("empty", b"", "newest quick save cannot be used"),
             ("short", data[:-1], "newest quick save cannot be used"),
             ("rollback", data[:-12] + (32).to_bytes(4, "little") + data[-8:], "the game goes on where it was"))
    for name, damaged, message in cases:
        folder = root / name
        (folder / "states").mkdir(parents=True)
        candidate = folder / "states/quick_test.state"
        candidate.write_bytes(damaged)
        text, result = run(folder, load)
        require(message in text and "Loaded (F8)" not in text and candidate.read_bytes() == damaged,
                f"Unexpected F8 handling: {folder}")
        require(result == original, f"Failed F8 changed PCM, picture or cycles: {folder}")
    print("PASS empty, truncated and late failure: guest audio, RGB and cycles unchanged")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--disc", required=True, type=Path)
    parser.add_argument("--runner", required=True, type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--device", action="store_true", help="check a live 1x window on a real-time host with a warm cache")
    mode.add_argument("--recovery", action="store_true", help="also check rejection and rollback of damaged quick saves")
    args = parser.parse_args()
    work = args.work.resolve(strict=True)
    iso = args.disc.resolve(strict=True)
    serial, elf = am.identify(iso)
    require(am.layout(serial, elf) != "generic" and (work / serial).read_bytes() == elf, "Disc mismatch")
    root = Path(tempfile.mkdtemp(prefix="quick-audio-", dir=work / "qa"))
    print(serial, root, flush=True)
    start = REPLAYS[serial].start
    save, end = start + 50, start + 130
    state = work / "qa/rolling.state"
    recording = root / "race.inputs"

    def launch(folder, initial, stop_frame, flags, **extra):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SDL_", "PS2_", "AM_")) or
               k in ("PS2_VU_CXX", "PS2_EE_CXX", "PS2_GPU_BACKEND", "SDL_AUDIODRIVER")}
        env.update(PS2_EE_LIVE=str(work / ("live" + am.BUILD_SUFFIX) / "ee"), PS2_VU_LIVE=str(work / ("live" + am.BUILD_SUFFIX) / "vu"), PS2_SCALE="1",
                   PS2_GS="gpu", PS2_NO_LOG_COPY="1", PS2_DUMP_AUDIO=str(folder / "chip.wav"),
                   PS2_ENHANCED_SETTINGS=str(folder / "graphics.ini"), **extra)
        cmd = [args.runner.resolve(), work / serial, "--disc", iso, "--load-state", initial,
               "--rtc", str(am.warmup.REPLAY_EPOCH), "--game-dir", folder, "--quick-dir", folder,
               "--memcard", folder / "test.ps2", "--frames", str(stop_frame), *flags]
        log = folder / "run.log"
        with log.open("xb") as out:
            subprocess.run(cmd, check=True, stdout=out, stderr=out, cwd=folder, env=env, timeout=600)
        text = log.read_text(errors="replace")
        stop = re.search(rf"stopped after {stop_frame} frames, (\d+) cycles", text)
        require(stop and f"[state] loaded frame {start if initial == state else save}\n" in text, str(log))
        return text, stop[1], pcm(folder / "chip.wav")

    if args.device:
        def window(folder, **extra):
            return launch(folder, state, start + 180, ["--window", "--widescreen"],
                          PS2_PAD_PROFILE="racing-triggers", **extra)
        return device_pair(root, start, window, serial == am.PAL)

    def capture(folder, initial, *flags, **extra):
        text, cycles, samples = launch(folder, initial, end, ["--frames-dir", folder, "--frame-every", "0",
                                                             "--frame-at", str(end), *flags], **extra)
        frame = image(folder, end)
        require(visible(frame) and any(samples), "Empty capture")
        return text, (cycles, frame, samples)

    def run(name, initial, *flags):
        folder = root / name
        folder.mkdir()
        extra = {"PS2_TEST_KEYS": f"{save}:save"} if name == "replay" else {}
        text, result = capture(folder, initial, *flags, **extra)
        require(name != "replay" or "[replay] same to the end" in text, str(folder))
        return result

    original = run("record", state, "--press", f"{start+1}:cross:32", "--record", recording)
    require(original == run("replay", state, "--replay", recording), "F5 changed uninterrupted gameplay")
    quick, = (root / "replay/states").glob("quick_*.state")
    cycles, frame, tail = run("reload", quick, "--no-record")
    require((cycles, frame) == original[:2], "Cycles or final image changed")
    # Measure the save boundary independently, so a dropped first batch
    # cannot pass by matching a shorter suffix of the continuous recording.
    prefix_dir = root / "prefix"
    prefix_dir.mkdir()
    _, _, prefix = launch(prefix_dir, state, save, ["--press", f"{start+1}:cross:32", "--no-record"])
    pal = serial == am.PAL
    check_span(prefix, first=start, last=save, pal=pal)
    check_span(tail, first=save, last=end, pal=pal)
    require(original[2].startswith(prefix), "Audio before F5 changed")
    expected = original[2][len(prefix):]
    require(len(tail) == len(expected), "Wrong sample count after F5")
    if tail != expected:
        bad = [i // 4 for i in range(0, len(tail), 4) if tail[i:i+4] != expected[i:i+4]]
        raise ValueError(f"{len(bad)} changed stereo samples, first indices {bad[:8]}")
    print(f"PASS recording, F5, restart: {len(tail)//4} stereo samples, RGB, {cycles} cycles")
    if args.recovery:
        def damaged_run(folder, load):
            return capture(folder, state, "--press", f"{start+1}:cross:32", "--no-record",
                           PS2_TEST_KEYS=f"{load}:load")
        recovery(root, quick, save + 30, damaged_run, original)


if __name__ == "__main__":
    main()
