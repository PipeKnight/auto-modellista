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


def check_effects(text, packets, boot_only, address, start, mirrored):
    # Use the USB clock throughout. Direction changes at speed delimit the
    # racing sample independently of the length of the boot sequence.
    fx = [(int(t), int(level), bool(blocked)) for t, level, blocked in packets]
    sweep = [(t, level) for t, level, blocked in fx if blocked and abs(level) > 100]
    require(sweep and min(level for _, level in sweep) < 0 < max(level for _, level in sweep),
            "Missing blocked two-direction startup sweep")
    first = next((t for t, _, blocked in fx if not blocked), None)
    require(first is None or first >= 10000 and sweep[-1][0] < first, "Calibration escaped guard")
    print("Blocked sweep:", sweep[0][0], "to", sweep[-1][0], "first unblocked:", first)
    if boot_only:
        return
    changes = [(int(t), int(x), int(gas), int(brake)) for t, x, gas, brake in
               re.findall(r"\[wheel-usb\] (\d+) IN x=(\d+) gas=(\d+) brake=(\d+)", text)]
    turns = [(t, x) for t, x, gas, brake in changes if x in (0, 1023) and gas == 255 and not brake]
    require([x for _, x in turns] == ([1023, 0] if mirrored else [0, 1023]), "Missing left/right steering under power")
    first_turn, second_turn = (t for t, _ in turns)
    braking = next((t for t, _, _, b in changes if t > second_turn and b == 255), None)
    require(braking and any(t > braking and (x, g, b) == (511, 0, 0) for t, x, g, b in changes),
            "Brake or final neutral report missing")
    speed = frame = 0
    active = []
    for line in text.splitlines():
        if line.startswith("[track] frame ") and " pointer " not in line:
            _, _, tick, addr, word = line.split()
            if int(addr, 16) == address:
                frame = int(tick)
                speed = struct.unpack("<f", struct.pack("<I", int(word, 16)))[0]
        elif " FX " in line and " blocked" not in line and frame > start - 300 and 10 < speed < 400:
            value = int(line.partition("level=")[2])
            if abs(value) > 1:
                active.append((frame, value))
    if active:
        print("Moving car: non-idle commands at frames", active[0][0], "to", active[-1][0],
              Counter(v for _, v in active))
    print("Signed racing output beyond idle:", any(v > 1 for _, v in active) and any(v < -1 for _, v in active))
    directions = ("right", "left") if mirrored else ("left", "right")
    for label, lo, hi in ((directions[0], first_turn, second_turn), (directions[1], second_turn, braking),
                          ("brake", braking, fx[-1][0] + 1)):
        segment = [value for t, value, blocked in fx if lo <= t < hi and not blocked]
        require(segment, f"No post-calibration commands during {label}")
        print(label, "USB ticks", lo, hi, "packets", len(segment), "range", min(segment), max(segment))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--disc", type=Path, required=True)
    parser.add_argument("--runner", type=Path)
    parser.add_argument("--existing", type=Path)
    parser.add_argument("--boot-only", action="store_true")
    parser.add_argument("--mirror", action="store_true", help="reverse only the two steering inputs")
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
    players = 0x53f170 if us else 0x5105c0
    if not args.existing:
        env = {k: v for k, v in os.environ.items() if not k.startswith(("AM_", "SDL_", "PS2_"))}
        compiler = shutil.which(os.environ.get("CXX", "clang++"))
        require(compiler, "Set CXX to Clang")
        env.update(PS2_EE_LIVE=str(work / ("live" + am.BUILD_SUFFIX) / "ee"), PS2_VU_LIVE=str(work / ("live" + am.BUILD_SUFFIX) / "vu"),
                   PS2_EE_CXX=compiler, PS2_VU_CXX=compiler, PS2_VU_LIVE_JOBS="1", PS2_EE_LIVE_JOBS="1",
                   PS2_GS=os.environ.get("PS2_GS", "software"), PS2_GPU_BACKEND="vulkan",
                   PS2_PAD_PROFILE="wheel", PS2_WHEEL_FFB="trace", PS2_TRACK=f"@{players:x}+17c,4",
                   PS2_EE_LIVE_DRAIN="1", PS2_VU_LIVE_DRAIN="1", PS2_NO_LOG_COPY="1", AM_PAL_480P="0" if us else "1")
        presses = list(am.warmup.ROUTES[variant][1])
        presses.extend(f"{i}:cross:6" for i in range(2120 if us else 2260, 4361, 160))
        turn1, turn2 = ("lright", "lleft") if args.mirror else ("lleft", "lright")
        presses.extend([f"{4401 if us else 4351}:cross:{start+80-(4401 if us else 4351)}",
                        f"{start+10}:{turn1}:6", f"{start+32}:{turn2}:6", f"{start+95}:square:65"])
        runner = args.runner or work / ("build" + am.BUILD_SUFFIX) / ("ps2run" + am.EXE)
        cmd = [runner.resolve(), work / serial, "--disc", iso, "--memcard", folder / "test.ps2",
               "--game-dir", folder, "--quick-dir", folder, "--trace-iop", "--no-record",
               "--rtc", str(am.warmup.REPLAY_EPOCH), "--frames", str(frames), "--frames-dir", folder, "--frame-every", "0",
               *(arg for frame in (frames, start, start + 80) if frame <= frames for arg in ("--frame-at", str(frame))),
               *(arg for p in presses for arg in ("--press", p))]
        with log.open("xb") as out:
            subprocess.run(cmd, check=True, cwd=folder, env=env, stdout=out, stderr=out, timeout=3600)
    text = log.read_text(errors="replace")
    require(f"stopped after {frames} frames" in text and "frame limit reached" in text and
            "timed out draining pending translations" not in text and "[crash]" not in text and "F7 armed" not in text, str(log))
    packets = re.findall(r"\[wheel-usb\] (\d+) FX .*?level=(-?\d+)( blocked)?", text)
    print("connected:", text.count("Driving Force connected"), "IN changes:", text.count(" IN x="),
          "FX:", len(packets), "blocked:", sum(bool(b) for _, _, b in packets),
          "unblocked levels:", Counter(int(f) for _, f, b in packets if not b).most_common(10), flush=True)
    for line in text.splitlines():
        if " IN x=" in line or "lgdev.irx" in line.lower():
            print(line[:180])
    require("Driving Force connected" in text, "No USB connection observed")
    pointers = re.findall(rf"\[track\] frame (\d+) pointer {players:08X} -> ([0-9A-F]+)", text)
    if pointers:
        require(int(pointers[-1][0]) < start, "Player changed during measurement")
        address = int(pointers[-1][1], 16)
        print(f"Player car: {address-0x17c:08X}, speed: {address:08X}")
    else:
        require(args.existing or args.boot_only, "Runner lacks indirect PS2_TRACK")
        address = 0x53428c if us else 0x50579c
    check_effects(text, packets, args.boot_only, address, start, args.mirror)
    if args.boot_only:
        return
    changes = {int(f): struct.unpack("<f", struct.pack("<I", int(word, 16)))[0] for f, word in
               re.findall(rf"\[track\] frame (\d+) {address:08X} ([0-9A-F]+)", text)}
    require(any(start-300 < i <= start for i in changes), "Missing active speed trace")
    speeds = [changes[max(i for i in changes if i <= frame)] for frame in (start, start + 80, start + 160)]
    print("speed (km/h):", speeds)
    require(10 < speeds[0] < speeds[1] and speeds[2] < speeds[1], "Did not drive and brake")
    print("PASS guest USB input and startup guard")


if __name__ == "__main__":
    main()
