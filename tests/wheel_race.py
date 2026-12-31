"""Use raw virtual joystick axes, calibrate via F6, then drive a private race."""
import argparse
import os
from pathlib import Path
import re
import struct
import subprocess
import tempfile

from hud_race import REPLAYS, require
from synthetic_disc import am


CALIBRATED = 690  # the step that closes the page "Steering wheel"


def calibration_steps():
    """What a player does on the page "Steering wheel": F6, Enter on "Ask for all", hands off for a second, then hold full left, full right,
    accelerator and brake for about a second each and let go. Esc ends the questions before the optional buttons, F6 closes the page.

    The game waits meanwhile, but the clock of the script goes on, 60 steps a second. Each part has half as much time again as the page needs.
    Negative left Y accelerates, positive right Y brakes."""
    return [(3, "key 0 F6 1"), (15, "key 0 Return 1"),
            (120, "axis 0 leftx -32768 90"), (250, "axis 0 leftx 32767 90"),
            (380, "axis 0 lefty -32768 90"), (510, "axis 0 righty 32767 90"),
            (670, "key 0 Escape 1"), (CALIBRATED, "key 0 F6 1")]


def check_calibration(text):
    """wheel.ini after calibration_steps(): both parts, with the axes and directions that were moved."""
    lines = text.splitlines()
    require(lines[0] == "wheel-v1 3 100" and "wheel-v2 3 100" in lines, f"wheel.ini: {lines[:1]}")
    found = [(int(axis), int(end)) for _, axis, _, end in (line.split() for line in lines[1:5])]
    require(found == [(0, -32768), (0, 32767), (1, -32768), (3, 32767)], f"wheel.ini, left, right, accelerator, brake: {found}")


def released_file(text):
    """The same calibration as 1.0.2 and older wrote it: the first part alone."""
    return text[:text.index("wheel-v2 ")]


def script_text(steps, start=0):
    return "0 plug 0\n" + "".join(f"{start+t} {s}\n" for t, s in sorted(steps))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--disc", type=Path, required=True)
    parser.add_argument("--runner", type=Path)
    parser.add_argument("--existing", type=Path)
    args = parser.parse_args()
    work = args.work.resolve()
    serial, elf = am.identify(args.disc)
    require((work / serial).read_bytes() == elf and am.layout(serial, elf) != "generic", "Disc mismatch")
    start = REPLAYS[serial].start
    car = {am.US: 0x534110, am.PAL: 0x505620}[serial]
    root = args.existing or Path(tempfile.mkdtemp(prefix="wheel-", dir=work / "qa"))
    print(root, flush=True)
    runner = args.runner or work / ("build" + am.BUILD_SUFFIX) / ("ps2run" + am.EXE)
    # The stock throttle ramp decays by 12 per tick. Observe the release
    # before reconnecting and starting the brake ramp.
    drive = [(32, "axis 0 lefty -16936 22"), (54, "axis 0 lefty -32768 28"),
             (76, "unplug 0"), (91, "plug 0"), (95, "axis 0 righty 32767 44")]
    turns = [(35, "axis 0 leftx -32768 4"), (42, "axis 0 leftx 32767 4")]

    def run(name, steps):
        folder = root / name
        log = folder / "run.log"
        if not args.existing:
            folder.mkdir()
            script = folder / "wheel.txt"
            script.write_text(script_text(steps, start))
            env = dict(os.environ, PS2_EE_LIVE=str(work / ("live" + am.BUILD_SUFFIX) / "ee"), PS2_VU_LIVE=str(work / ("live" + am.BUILD_SUFFIX) / "vu"),
                       PS2_PAD_PROFILE="wheel", PS2_PAD_LOG="1", PS2_PAD_SCRIPT=str(script),
                       PS2_KEYS=str(root / "keys.ini"), PS2_TRACK=f"{car:x},200", PS2_ONE_THREAD="1",
                       PS2_SDL_RENDERER="1", SDL_AUDIODRIVER="dummy", SDL_VIDEODRIVER="dummy",
                       PS2_ENHANCED_SETTINGS=str(folder / "graphics.ini"), PS2_NO_LOG_COPY="1",
                       PS2_GS="software", PS2_SCALE="1", AM_PROFILE_PATH="")
            cmd = [runner, work / serial, "--disc", args.disc.resolve(), "--load-state", work / "qa/rolling.state",
                   "--window", "--game-dir", folder, "--quick-dir", folder, "--memcard", folder / "test.ps2",
                   "--no-record", "--frames", str(start + 155)]
            with log.open("xb") as stream:
                subprocess.run(cmd, check=True, env=env, stdout=stream, stderr=stream, timeout=600)
        text = log.read_text(errors="replace")
        for marker in (f"loaded frame {start}", f"stopped after {start + 155} frames", "frame limit reached",
                       "[window] closed", "pad is in analog (id 73)"):
            require(marker in text, f"{log}: missing {marker}")
        require("[crash]" not in text and "not a step" not in text and "failed to compile" not in text, str(log))
        check_calibration((root / "wheel.ini").read_text())
        changes = {}
        for f, address, word in re.findall(r"\[track\] frame (\d+) (\w+) (\w+)", text):
            changes.setdefault(int(f) - start, {})[int(address, 16) - car] = int(word, 16)
        samples = {}
        state = {}
        for i in range(1, 156):
            state.update(changes.get(i, {}))
            speed = struct.unpack("<f", struct.pack("<I", state.get(0x17c, 0)))[0]
            pedals = state.get(0x128, 0) >> 16
            samples[i] = (pedals & 255, pedals >> 8, speed)
        print(name, {i: (*samples[i][:2], round(samples[i][2], 3)) for i in (32, 52, 74, 90, 137, 155)}, flush=True)
        require(90 < samples[1][2] < 140 and samples[32][:2] == (0, 0), "saved gas did not release")
        if name == "neutral":
            require(all(samples[i][:2] == (0, 0) for i in range(20, 156)) and samples[52][2] < samples[1][2],
                    "uncommanded acceleration after loading a state")
        if name != "neutral":
            require("lt 0 rt 128" in text and "lt 0 rt 255" in text and "lt 255 rt 0" in text, "missing pedal levels")
            for frame, demand in ((52, (64, 0)), (74, (127, 0)), (90, (0, 0)), (137, (0, 127)), (155, (0, 0))):
                require(samples[frame][:2] == demand, f"{name}: demand at +{frame}: {samples[frame]}")
            require(samples[74][2] > samples[52][2] and samples[137][2] < samples[90][2], "wrong speed response")
        if name == "turn":
            for value in (0, 255, 128):
                require(f"left stick {value} 128" in text, "missing steering position")
        return samples

    neutral = run("neutral", calibration_steps())
    saved = (root / "wheel.ini").read_bytes()
    straight = run("straight", drive)
    turn = run("turn", drive + turns)
    require(straight[52][2] > neutral[52][2] and straight[137][2] < neutral[137][2], "pedals vs neutral")
    require(straight[34] == turn[34] and any(straight[i] != turn[i] for i in range(40, 75)), "no guest response to steering")
    require(saved == (root / "wheel.ini").read_bytes(), "reconnect changed calibration")
    print("PASS", serial, "F6, steering, analog throttle, disconnect, brake on reconnect and release")


if __name__ == "__main__":
    main()
