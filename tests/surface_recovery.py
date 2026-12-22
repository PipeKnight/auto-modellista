"""Drop a swap-chain image during a private Suzuka replay and verify resumed presentation."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from hud_race import REPLAYS, image, require


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--disc", type=Path, required=True)
    parser.add_argument("--backend", choices=["vulkan", "dx12"], required=True)
    args = parser.parse_args()
    work = args.work.resolve()
    serial = work.name.split("-")[0]
    start = REPLAYS[serial].start
    end = start + 13
    exe = work / "build" / ("ps2run.exe" if sys.platform == "win32" else "ps2run")
    base = Path(tempfile.mkdtemp(prefix="surface [QA] ", dir=work / "qa"))
    print(base, flush=True)
    for code, status in enumerate(("Control", "Timeout", "Outdated", "Lost", "Error"), 2):
        folder = base / status
        folder.mkdir()
        profile = folder / "gpu.txt"
        env = dict(os.environ, PS2_TEST_HIDDEN_WINDOW="1", PS2_GPU_BACKEND=args.backend, PS2_SCALE="1",
                   PS2_PRESENT_SKIP="0", PS2_GPU_PROFILE=f"{start},{end+1},{profile}", PS2_GS="gpu",
                   PS2_EE_LIVE=str(work / "ee"), PS2_VU_LIVE=str(work / "vu"), SDL_AUDIODRIVER="dummy",
                   PS2_ENHANCED_SETTINGS=str(folder / "graphics.ini"), PS2_NO_LOG_COPY="1", AM_PROFILE_PATH="")
        env.pop("PS2_PRESENT_FAKE", None)
        if status != "Control":
            env["PS2_PRESENT_FAKE"] = f"{code}:8"
        cmd = [exe, work / serial, "--disc", args.disc.resolve(), "--windowed", "--no-record",
               "--game-dir", folder, "--quick-dir", folder, "--memcard", folder / "test.ps2",
               "--aspect", "16:9", "--load-state", work / "qa/rolling.state", "--press", f"{start+1}:cross:20",
               "--frames-dir", folder, "--frame-every", "0", "--frame-at", str(end), "--frames", str(end)]
        with (folder / "run.log").open("xb") as log:
            subprocess.run(cmd, check=True, env=env, stdout=log, stderr=log, timeout=600)
        text = (folder / "run.log").read_text(errors="replace")
        require("[window] presenting through WebGPU" in text, f"{status}: no swap chain")
        require(f"stopped after {end} frames" in text and "frame limit reached" in text, f"{status}: early stop")
        presented = [int(x) for x in re.findall(r"^(\d+) \d+ present ", profile.read_text(), re.M)]
        final = image(folder, end)
        if status == "Control":
            frames, reference = presented, final
            require(len(frames) >= 12 and len(set(final)) > 64, "insufficient control captures")
        else:
            require(text.count(f"status {status} after") == 1, f"{status}: missing simulated fault")
            require(("swap chain is made again" in text) == (code >= 4), f"{status}: incorrect reconfiguration")
            require(presented == frames[:7] + frames[8:], f"{status}: unexpected present list {presented}")
            require(final == reference, f"{status}: recovered image differs")
        print(f"PASS {args.backend} {status}: {len(presented)} presents through {presented[-1]}", flush=True)


if __name__ == "__main__":
    main()
