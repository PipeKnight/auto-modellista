"""Replay the SLES-51191 frequency selector with and without progressive scan."""
import argparse
import os
from pathlib import Path
from synthetic_disc import am
import re
import subprocess
import sys
import tempfile


def run(work, disc, state, folder, keys, progressive, frame):
    folder.mkdir()
    exe = work / ("build" + am.BUILD_SUFFIX) / ("ps2run.exe" if sys.platform == "win32" else "ps2run")
    env = dict(os.environ, PS2_EE_LIVE=str(work / ("live" + am.BUILD_SUFFIX) / "ee"), PS2_VU_LIVE=str(work / ("live" + am.BUILD_SUFFIX) / "vu"),
               AM_PAL_480P=str(int(progressive)), PS2_TRACK="11e1f9c,4", PS2_SCALE="1", PS2_TRACE_DISPLAY="1",
               PS2_ENHANCED_SETTINGS=str(folder / "graphics.ini"))
    cmd = [exe, work / "SLES_511.91", "--disc", disc, "--load-state", state,
           "--game-dir", folder, "--quick-dir", folder, "--memcard", folder / "test.ps2",
           "--widescreen", "--frames-dir", folder, "--frame-every", "0",
           "--frames", str(frame), "--frame-at", str(frame)]
    for key in keys:
        cmd += ["--press", key]
    with (folder / "run.log").open("wb") as log:
        subprocess.run(cmd, check=True, env=env, stdout=log, stderr=log, timeout=600)


def read_result(folder, frame, expected):
    text = (folder / "run.log").read_text(errors="replace")
    stopped = re.search(rf"stopped after {frame} frames, (\d+) cycles: frame limit reached", text)
    loaded = re.search(r"\[state\] loaded frame (\d+)", text)
    resets = re.findall(r"SetGsCrt interlace (\d+) mode (0x[\dA-F]+) field (\d+)", text)
    if not loaded or not stopped or not resets or resets[-1] != expected:
        raise ValueError(f"{folder}: expected {expected} at {frame}, got {resets}; check run.log")
    if expected[1] == "0x50":
        after = text.rsplit("[gs] SetGsCrt", 1)[-1]
        changes = re.findall(r"\[gs\] smode2 0x([0-9A-F]+)", after)
        if not changes or any(int(v, 16) & 3 != 2 for v in changes):
            raise ValueError(f"{folder}: progressive SMODE2 lost: {changes}")
    image = (folder / f"frame_{frame:05}.ppm").read_bytes()
    magic, dims, peak, data = image.split(b"\n", 3)
    width, height = map(int, dims.split())
    if (magic, peak) != (b"P6", b"255") or width != 640 or height < 448 or len(data) != width*height*3:
        raise ValueError(f"{folder}: unexpected display size {width}x{height}")
    if len(set(data)) < 16:
        raise ValueError(f"{folder}: expected a visible picture")
    print(folder.name, resets, f"{width}x{height}", stopped[1], "cycles")
    return int(loaded[1]), int(stopped[1]), image


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--disc", type=Path)
    parser.add_argument("--state", type=Path)
    parser.add_argument("--hz50", nargs="+", default=["335:cross"], help="runner presses for 50 Hz")
    parser.add_argument("--hz60", nargs="+", default=["310:down", "335:cross"], help="runner presses for 60 Hz")
    parser.add_argument("--frame", default=675, type=int)
    parser.add_argument("--existing", type=Path)
    args = parser.parse_args()
    work = args.work.resolve()
    if not args.existing and not (args.disc and args.state and args.hz50 and args.hz60):
        parser.error("provide the disc, state and both press sequences, or --existing")
    base = args.existing or Path(tempfile.mkdtemp(prefix="video-", dir=work / "qa"))
    print(base, flush=True)
    results = {}
    for name, keys, progressive, expected in (
            ("pal", args.hz50, False, ("1", "0x3", "0")),
            ("pal-option", args.hz50, True, ("1", "0x3", "0")),
            ("ntsc", args.hz60, False, ("1", "0x2", "0")),
            ("progressive", args.hz60, True, ("0", "0x50", "1"))):
        folder = base / name
        if not args.existing:
            run(work, args.disc.resolve(), args.state.resolve(), folder, keys, progressive, args.frame)
        results[name] = read_result(folder, args.frame, expected)
    if results["pal"] != results["pal-option"]:
        raise ValueError("the progressive option changed the 50 Hz run")
    if results["ntsc"] != results["progressive"]:
        raise ValueError("different 60 Hz start frame, guest duration or card prompt")
    if results["pal"][0] != results["ntsc"][0] or results["pal"][1] <= results["ntsc"][1]:
        raise ValueError("expected the same starting state and a longer 50 Hz guest duration")


if __name__ == "__main__":
    main()
