"""Replay a private opening-film state and compare framing with native 4:3."""
import argparse
import os
from pathlib import Path
from synthetic_disc import am
import re
import subprocess
import sys
import tempfile

from hud_race import aspect_flags, image, require


def capture(work, folder, disc, state, aspect, frames):
    flags = aspect_flags(aspect)
    folder.mkdir()
    exe = work / ("build" + am.BUILD_SUFFIX) / ("ps2run.exe" if sys.platform == "win32" else "ps2run")
    env = dict(os.environ, PS2_EE_LIVE=str(work / ("live" + am.BUILD_SUFFIX) / "ee"), PS2_VU_LIVE=str(work / ("live" + am.BUILD_SUFFIX) / "vu"),
               PS2_SCALE="1", PS2_TRACE_DISPLAY="1", PS2_2D_LOG="draw",
               PS2_ENHANCED_SETTINGS=str(folder / "graphics.ini"), AM_PROFILE_PATH="")
    cmd = [exe, work / work.name.split("-")[0], "--disc", disc, "--load-state", state,
           "--game-dir", folder, "--quick-dir", folder, "--memcard", folder / "test.ps2",
           *flags, "--frames-dir", folder, "--frame-every", "0",
           "--frames", str(frames[-1]+1)]
    for frame in frames:
        cmd += ["--frame-at", str(frame)]
    with (folder / "run.log").open("xb") as log:
        subprocess.run(cmd, check=True, env=env, stdout=log, stderr=log, timeout=1200)


def compare(original, wide, inset):
    width = 640 - 2*inset
    error = 0
    for y in range(448):
        offset = y * 640 * 3
        row = wide[offset:offset+640*3]
        require(not any(row[:inset*3]) and not any(row[-inset*3:]), f"nonblack side bar at y={y}")
        for x in range(width):
            # Compare at corresponding pixel centers; the GS samples the movie
            # texture directly, rather than resizing the 4:3 capture.
            source = offset + ((2*x+1)*640//(2*width))*3
            target = (inset+x)*3
            for ch in range(3):
                error += abs(original[source+ch] - row[target+ch])
    return error / (448*width*3)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--disc", type=Path)
    parser.add_argument("--state", type=Path)
    parser.add_argument("--frames", type=int, nargs="+", default=[2280, 2340])
    parser.add_argument("--existing", type=Path)
    args = parser.parse_args()
    if not args.existing and not (args.disc and args.state):
        parser.error("provide a disc and mid-film state, or an existing capture")
    work = args.work.resolve()
    frames = sorted(set(args.frames))
    require(len(frames) >= 2, "need two different frames in motion")
    base = args.existing or Path(tempfile.mkdtemp(prefix="film-", dir=work / "qa"))
    print(base, flush=True)
    for aspect, inset in (("4:3", 0), ("16:9", 80), ("32:9", 200)):
        folder = base / aspect.replace(":", "x")
        if not args.existing:
            capture(work, folder, args.disc.resolve(), args.state.resolve(), aspect, frames)
        log = (folder / "run.log").read_text(errors="replace")
        stop = re.search(rf"stopped after {frames[-1]+1} frames, (\d+) cycles: frame limit reached", log)
        require(stop and "decode commands" in log, f"{folder}: incomplete movie replay")
        pictures = [image(folder, frame) for frame in frames]
        require(len(set(pictures)) == len(frames), f"{aspect}: frozen movie")
        if not inset:
            control, cycles = pictures, stop[1]
            # Some title cards are grayscale on a five-bit display.
            require(all(len(set(p)) >= 16 and max(p) - min(p) > 96 for p in pictures), "blank reference frame")
            continue
        require(stop[1] == cycles, f"{aspect}: changed guest timing")
        for frame, native, wide in zip(frames, control, pictures):
            delta = compare(native, wide, inset)
            require(delta < 6, f"{aspect}: image misaligned at {frame}, mean error {delta:.3f}")
            print(f"PASS {aspect} frame {frame}: {inset}px each side, mean RGB error {delta:.3f}", flush=True)
        # US uploads 16x16 blocks and draws from -1 to 639, so its sprite
        # already follows the normal interface rule. PAL uses 0 to 640.
        if work.name.startswith("SLUS_206.42-"):
            draw = r"class interface scene frontend corrected 1 .*?xy -1\.0,0\.0-639\.0,448\.0 .*?z 00FFFF28-00FFFF28"
        else:
            draw = r"class movie scene frontend corrected 1"
        require(re.search(draw, log) and "class full-surface scene frontend corrected 1" not in log,
                "incorrect draw selection")


if __name__ == "__main__":
    main()
