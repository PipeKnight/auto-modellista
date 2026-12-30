"""Verify that F8 cannot resurrect a held pedal with input recording disabled."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile

from synthetic_disc import am
from hud_race import REPLAYS, require


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--disc", type=Path, required=True)
    parser.add_argument("--runner", type=Path)
    args = parser.parse_args()
    work = args.work.resolve(strict=True)
    serial, elf = am.identify(args.disc)
    require((work / serial).read_bytes() == elf and am.layout(serial, elf) != "generic", "Disc mismatch")
    frame = REPLAYS[serial].start
    address = 0x534238 if serial == am.US else 0x505748
    folder = Path(tempfile.mkdtemp(prefix="live-restore-", dir=work / "qa"))
    print(folder, flush=True)
    script = folder / "pad.txt"
    script.write_text(f"0 plug 0\n{frame+4} button 0 a 24\n{frame+22} key 0 F5 1\n{frame+56} key 0 F8 1\n")
    env = dict(os.environ, PS2_EE_LIVE=str(work / ("live" + am.BUILD_SUFFIX) / "ee"), PS2_VU_LIVE=str(work / ("live" + am.BUILD_SUFFIX) / "vu"),
               PS2_PAD_PROFILE="classic", PS2_PAD_SCRIPT=str(script), PS2_PAD_LOG="1",
               PS2_TRACK=f"{address:x},4", PS2_ONE_THREAD="1", PS2_SDL_RENDERER="1",
               PS2_KEYS=str(folder / "keys.ini"), PS2_ENHANCED_SETTINGS=str(folder / "graphics.ini"),
               PS2_NO_LOG_COPY="1", AM_PROFILE_PATH="", PS2_SCALE="1", PS2_GS="software",
               SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
    exe = args.runner or work / ("build" + am.BUILD_SUFFIX) / ("ps2run" + am.EXE)
    cmd = [exe, work / serial, "--disc", args.disc.resolve(), "--load-state", work / "qa/rolling.state",
           "--window", "--no-record", "--frames", str(frame + 70), "--quick-dir", folder,
           "--game-dir", folder, "--memcard", folder / "test.ps2"]
    log = folder / "run.log"
    with log.open("xb") as stream:
        subprocess.run(cmd, check=True, stdout=stream, stderr=stream, env=env, timeout=900)
    text = log.read_text(errors="replace")
    before, marker, after = text.partition("[state] quick load ")
    require(marker and "buttons 4000 cross" in before and "buttons 0000 none" in before.split("buttons 4000 cross")[1]
            and f"(frame {frame+22})" in after and "[window] closed" in after and
            f"stopped after {frame+70} frames" in after and "[crash]" not in text, "Incomplete save/load")
    require("buttons 4000 cross" not in after, "Controller pressed Cross again")
    demand = [(int(f) - frame, (int(v, 16) >> 16) & 255) for f, v in
              re.findall(rf"\[track\] frame (\d+) {address:08X} ([0-9A-F]+)", after)]
    print("Throttle after F8:", demand, flush=True)
    require(demand and demand[0][1] == 127 and demand[-1][1] == 0 and demand[-1][0] <= 40,
            "Saved throttle survived neutral host input")
    print("PASS", serial, "F8 restored the race and released the saved throttle")


if __name__ == "__main__":
    main()
