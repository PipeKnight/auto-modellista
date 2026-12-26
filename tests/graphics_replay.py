"""Compare two local desktop builds at identical points in a private race."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile

from hud_race import REPLAYS, image, require, visible
from synthetic_disc import am


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--disc", type=Path, required=True)
    parser.add_argument("--control", type=Path, required=True, help="old runner or a previous capture directory")
    parser.add_argument("--runner", type=Path, help="new runner; omit to capture only the control")
    parser.add_argument("--scale", type=int, choices=range(1, 5), default=1)
    args = parser.parse_args()
    work = args.work.resolve()
    iso = args.disc.resolve(strict=True)
    serial, elf = am.identify(iso)
    require(am.layout(serial, elf) != "generic" and (work / serial).read_bytes() == elf, "Disc mismatch")
    start = REPLAYS[serial].start
    frames = [start + i for i in (2, 5, 15, 30, 45, 59, 75, 89)]
    address = 0x534238 if serial == am.US else 0x505748

    def run(runner):
        if runner.is_dir():
            folder = runner
        else:
            folder = Path(tempfile.mkdtemp(prefix="graphics-", dir=work / "qa"))
            print(serial, runner.name, folder, flush=True)
            env = dict(os.environ, PS2_EE_LIVE=str(work / ("live" + am.BUILD_SUFFIX) / "ee"), PS2_VU_LIVE=str(work / ("live" + am.BUILD_SUFFIX) / "vu"),
                       PS2_GS="gpu", PS2_GPU_BACKEND=os.getenv("PS2_GPU_BACKEND", "vulkan"),
                       PS2_TRACK=f"{address:x},58", PS2_ENHANCED_SETTINGS=str(folder / "graphics.ini"),
                       PS2_VU_LIVE_JOBS="1", PS2_VU_LIVE_DELAY_MS="600000", PS2_NO_LOG_COPY="1",
                       PS2_SCALE=str(args.scale), PS2_GPU_WGPU_TIME="10", PS2_BATCH_LOG="1",
                       PS2_PAD_PROFILE="classic", PS2_EXACT_SELFTEST="1", AM_PROFILE_PATH="")
            cmd = [runner.resolve(), work / serial, "--disc", iso, "--load-state", work / "qa/rolling.state",
                   "--widescreen", "--no-record", "--frames", str(start + 90), "--game-dir", folder,
                   "--quick-dir", folder, "--memcard", folder / "test.ps2", "--frames-dir", folder,
                   "--frame-every", "0", "--press", f"{start+1}:cross:55", "--press", f"{start+16}:lleft:4",
                   "--press", f"{start+31}:lright:4", "--press", f"{start+60}:square:28",
                   *(arg for frame in frames for arg in ("--frame-at", str(frame)))]
            with (folder / "run.log").open("xb") as log:
                subprocess.run(cmd, check=True, stdout=log, stderr=log, env=env, cwd=folder, timeout=1200)
        text = (folder / "run.log").read_text(errors="replace")
        stop = re.search(rf"stopped after {start+90} frames, (\d+) cycles: frame limit reached", text)
        require(stop and f"loaded frame {start}" in text and "[exact-selftest] PASS" in text and
                not any(s in text for s in ("[crash]", "[gpu] error", "[gpu] map failed")), str(folder))
        tracked = re.findall(r"\[track\] frame \d+ \w+ \w+", text)
        require(len(tracked) > 90, "Insufficient guest trace")
        total = re.search(r"\[gpu\] (\d+) submits,", text)
        submits = re.findall(r"\[wgpu-time\] .*? ([\d.]+) submits,", text)
        batches = re.findall(r"\[batch\] frame \d+: (\d+) runs", text)
        require(total and submits and len(batches) == 90, "Incomplete GPU measurements")
        print("Cycles", stop[1], "tracked changes", len(tracked), "submits/vblank", submits,
              "total submits", total[1], "batches", sum(map(int, batches)), flush=True)
        pictures = [image(folder, frame, args.scale) for frame in frames]
        require(all(visible(p) for p in pictures) and len(set(pictures)) == len(frames), "Missing race motion")
        return stop[1], tracked, pictures

    cycles, changes, images = run(args.control)
    if args.runner:
        new_cycles, new_changes, new_images = run(args.runner)
        require(cycles == new_cycles and changes == new_changes, "Guest execution changed")
        for frame, before, after in zip(frames, images, new_images):
            require(before == after, f"Frame {frame} RGB changed")
        print(f"PASS {serial} {args.scale}x: identical cycles, tracked guest words and {len(images)} RGB frames")


if __name__ == "__main__":
    main()
