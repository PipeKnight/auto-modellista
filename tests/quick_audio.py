"""Verify SPU2 continuity across a quick save, including the first stereo sample."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile
import wave

from hud_race import REPLAYS, image, require, visible
from synthetic_disc import am


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--disc", required=True, type=Path)
    parser.add_argument("--runner", required=True, type=Path)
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

    def run(name, initial, *flags):
        folder = root / name
        folder.mkdir()
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SDL_", "PS2_", "AM_")) or
               k in ("PS2_VU_CXX", "PS2_EE_CXX", "PS2_GPU_BACKEND")}
        env.update(PS2_EE_LIVE=str(work / "ee"), PS2_VU_LIVE=str(work / "vu"), PS2_SCALE="1",
                   PS2_GS="gpu", PS2_NO_LOG_COPY="1", PS2_DUMP_AUDIO=str(folder / "chip.wav"),
                   PS2_ENHANCED_SETTINGS=str(folder / "graphics.ini"))
        if name == "replay":
            env["PS2_TEST_KEYS"] = f"{save}:save"
        cmd = [args.runner.resolve(), work / serial, "--disc", iso, "--load-state", initial,
               "--rtc", str(am.warmup.REPLAY_EPOCH), "--game-dir", folder, "--quick-dir", folder,
               "--memcard", folder / "test.ps2", "--frames-dir", folder, "--frame-every", "0",
               "--frames", str(end), "--frame-at", str(end), *flags]
        log = folder / "run.log"
        with log.open("xb") as out:
            subprocess.run(cmd, check=True, stdout=out, stderr=out, cwd=folder, env=env, timeout=600)
        text = log.read_text(errors="replace")
        stop = re.search(rf"stopped after {end} frames, (\d+) cycles", text)
        require(stop and ("[replay] same to the end" in text or name != "replay"), str(log))
        with wave.open(str(folder / "chip.wav"), "rb") as f:
            require((f.getframerate(), f.getnchannels(), f.getsampwidth()) == (48000, 2, 2), "Wrong SPU format")
            pcm = f.readframes(f.getnframes())
        frame = image(folder, end)
        require(visible(frame) and any(pcm), "Empty capture")
        return stop[1], frame, pcm

    original = run("record", state, "--press", f"{start+1}:cross:32", "--record", recording)
    require(original == run("replay", state, "--replay", recording), "F5 changed uninterrupted gameplay")
    quick, = (root / "replay/states").glob("quick_*.state")
    cycles, frame, tail = run("reload", quick, "--no-record")
    require((cycles, frame) == original[:2], "Cycles or final image changed")
    require(len(tail) // 4 in (64000, 76800), "Expected 80 vblanks at 60 or 50 Hz")
    expected = original[2][-len(tail):]
    if tail != expected:
        bad = [i // 4 for i in range(0, len(tail), 4) if tail[i:i+4] != expected[i:i+4]]
        raise ValueError(f"{len(bad)} changed stereo samples, first indices {bad[:8]}")
    print(f"PASS recording, F5, restart: {len(tail)//4} stereo samples, RGB, {cycles} cycles")


if __name__ == "__main__":
    main()
