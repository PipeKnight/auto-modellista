"""Drop a swap-chain image during a private Suzuka replay and verify resumed presentation."""
import argparse
import os
from pathlib import Path
from synthetic_disc import am
import re
import subprocess
import sys
import tempfile

from hud_race import REPLAYS, image, require, visible


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--disc", type=Path)
    source.add_argument("--existing", type=Path, help="verify saved captures only; does not test process exit")
    parser.add_argument("--backend", choices=["vulkan", "dx12"], required=True)
    args = parser.parse_args()
    work = args.work.resolve()
    serial = work.name.split("-")[0]
    start = REPLAYS[serial].start
    end = start + 13
    shader = am.ps2nr_sdk.prepare(am.LOCAL / "sdk") / "runtime/src/gs/gpu/blit.wgsl"
    api = "Vulkan" if args.backend == "vulkan" else "Direct3D 12"
    exe = work / ("build" + am.BUILD_SUFFIX) / ("ps2run.exe" if sys.platform == "win32" else "ps2run")
    base = args.existing or Path(tempfile.mkdtemp(prefix="surface [QA] ", dir=work / "qa"))
    print(base, flush=True)

    def capture(folder, profile, code):
        folder.mkdir()
        env = dict(os.environ, PS2_TEST_HIDDEN_WINDOW="1", PS2_GPU_BACKEND=args.backend, PS2_SCALE="1",
                   PS2_PRESENT_SKIP="0", PS2_GPU_PROFILE=f"{start},{end+1},{profile}", PS2_GS="gpu",
                   PS2_BLIT_CHECK=str(shader),
                   PS2_EE_LIVE=str(work / ("live" + am.BUILD_SUFFIX) / "ee"), PS2_VU_LIVE=str(work / ("live" + am.BUILD_SUFFIX) / "vu"), SDL_AUDIODRIVER="dummy",
                   PS2_ENHANCED_SETTINGS=str(folder / "graphics.ini"), PS2_NO_LOG_COPY="1", AM_PROFILE_PATH="")
        env.pop("PS2_PRESENT_FAKE", None)
        if code:
            env["PS2_PRESENT_FAKE"] = f"{code}:8"
        cmd = [exe, work / serial, "--disc", args.disc.resolve(), "--window", "--no-record",
               "--game-dir", folder, "--quick-dir", folder, "--memcard", folder / "test.ps2",
               "--widescreen", "--load-state", work / "qa/rolling.state", "--press", f"{start+1}:cross:20",
               "--frames-dir", folder, "--frame-every", "0", "--frame-at", str(end), "--frames", str(end)]
        with (folder / "run.log").open("xb") as log:
            subprocess.run(cmd, check=True, env=env, stdout=log, stderr=log, timeout=600)

    for code, status in ((0, "Control"), (3, "Timeout"), (4, "Outdated"), (5, "Lost"), (6, "Error")):
        folder = base / status
        profile = folder / "gpu.txt"
        if not args.existing:
            capture(folder, profile, code)
        text = (folder / "run.log").read_text(errors="replace")
        require("[window] presenting through WebGPU" in text and f" on {api}\n" in text, f"{status}: no {api} swap chain")
        require(f"stopped after {end} frames" in text and "frame limit reached" in text, f"{status}: early stop")
        require(text.count("[window] closed") == 1, f"{status}: incomplete window shutdown")
        presented = [int(x) for x in re.findall(r"^(\d+) \d+ present ", profile.read_text(), re.M)]
        hashes = [(int(frame), digest) for frame, digest in re.findall(
            r"\[blit-check\] frame (\d+): 0 of \d+ window pixels differ .*?picture hash ([0-9a-f]+)", text)]
        require([frame for frame, _ in hashes] == presented, f"{status}: missing or mismatched blit readback")
        final = image(folder, end)
        if status == "Control":
            frames, reference, output = presented, final, hashes
            require(frames == list(range(start+1, end+1)) and visible(final), "insufficient control captures")
            require(len({digest for _, digest in output[8:]}) > 1, "frozen control output")
        else:
            require(text.count(f"status {status} after") == 1, f"{status}: missing simulated fault")
            require(("swap chain is made again" in text) == (code >= 4), f"{status}: incorrect reconfiguration")
            require(presented == frames[:7] + frames[8:], f"{status}: unexpected present list {presented}")
            require(hashes == output[:7] + output[8:], f"{status}: window pixels differ from uninterrupted run")
            require(final == reference, f"{status}: recovered image differs")
        print(f"PASS {args.backend} {status}: {len(presented)} presents through {presented[-1]}", flush=True)


if __name__ == "__main__":
    main()
