"""Cold-boot a private disc with a trace-only USB device, never an SDL motor."""
import argparse
from collections import Counter
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile

from synthetic_disc import am
from hud_race import REPLAYS, require


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--disc", type=Path, required=True)
    parser.add_argument("--runner", type=Path)
    parser.add_argument("--existing", type=Path)
    parser.add_argument("--boot-only", action="store_true")
    args = parser.parse_args()
    iso = args.disc.resolve(strict=True)
    work = args.work.resolve(strict=True)
    serial, elf = am.identify(iso)
    variant = am.layout(serial, elf)
    require(variant != "generic" and (work / serial).read_bytes() == elf, "Disc mismatch")
    folder = args.existing or Path(tempfile.mkdtemp(prefix="usb-", dir=work / "qa"))
    log = folder / "run.log"
    print(serial, folder, flush=True)
    us = serial == am.US
    start = REPLAYS[serial].start
    frames = 800 if args.boot_only else start + 180
    address = 0x53428c if us else 0x50579c
    if not args.existing:
        env = {k: v for k, v in os.environ.items() if not k.startswith(("AM_", "SDL_", "PS2_"))}
        compiler = shutil.which(os.environ.get("CXX", "clang++"))
        require(compiler, "Set CXX to Clang")
        env.update(PS2_EE_LIVE=str(work / "ee"), PS2_VU_LIVE=str(work / "vu"),
                   PS2_EE_CXX=compiler, PS2_VU_CXX=compiler, PS2_VU_LIVE_JOBS="1", PS2_EE_LIVE_JOBS="1",
                   PS2_GS=os.environ.get("PS2_GS", "software"), PS2_GPU_BACKEND="vulkan",
                   PS2_PAD_PROFILE="wheel", PS2_WHEEL_FFB="trace", PS2_TRACK=f"{address:x},4",
                   AM_DRAIN_LIVE="1", PS2_NO_LOG_COPY="1", AM_PAL_480P="0" if us else "1")
        presses = list(am.warmup.ROUTES[variant][1])
        presses.extend(f"{i}:cross:6" for i in range(2120 if us else 2260, 4361, 160))
        presses.extend([f"{4401 if us else 4351}:cross:{start+80-(4401 if us else 4351)}",
                        f"{start+10}:lleft:6", f"{start+32}:lright:6", f"{start+95}:square:65"])
        runner = args.runner or work / "build" / ("ps2run" + am.EXE)
        cmd = [runner.resolve(), work / serial, "--disc", iso, "--memcard", folder / "test.ps2",
               "--game-dir", folder, "--quick-dir", folder, "--trace-iop", "--no-record",
               "--frames", str(frames), "--frames-dir", folder,
               *(arg for frame in (frames, start, start + 80) if frame <= frames for arg in ("--frame-at", str(frame))),
               *(arg for p in presses for arg in ("--press", p))]
        with log.open("xb") as out:
            subprocess.run(cmd, check=True, cwd=folder, env=env, stdout=out, stderr=out, timeout=3600)
    text = log.read_text(errors="replace")
    require(f"stopped after {frames} frames" in text and "frame limit reached" in text and
            "[setup] EE drained, VU drained" in text and "[crash]" not in text and "F7 armed" not in text, str(log))
    packets = re.findall(r"\[wheel-usb\] (\d+) FX .*?level=(-?\d+)( blocked)?", text)
    print("connected:", text.count("Driving Force connected"), "IN changes:", text.count(" IN x="),
          "FX:", len(packets), "blocked:", sum(bool(b) for _, _, b in packets),
          "unblocked levels:", Counter(int(f) for _, f, b in packets if not b).most_common(10), flush=True)
    for line in text.splitlines():
        if " IN x=" in line or "lgdev.irx" in line.lower():
            print(line[:180])
    require("Driving Force connected" in text, "No USB connection observed")
    if args.boot_only:
        return
    changes = {int(f): struct.unpack("<f", struct.pack("<I", int(word, 16)))[0] for f, word in
               re.findall(rf"\[track\] frame (\d+) {address:08X} ([0-9A-F]+)", text)}
    speeds = [changes[max(i for i in changes if i <= frame)] for frame in (start, start + 80, start + 160)]
    print("speed (km/h):", speeds)
    require(10 < speeds[0] < speeds[1] and speeds[2] < speeds[1], "Did not drive and brake")
    require(all(marker in text for marker in ("IN x=0 ", "IN x=1023 ", "gas=255", "brake=255")),
            "The guest did not read every USB input")
    print("PASS guest USB input; inspect post-calibration FX separately")


if __name__ == "__main__":
    main()
