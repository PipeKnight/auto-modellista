"""Compare digital and proportional pedals on the same private Suzuka rolling start."""
import argparse
import os
from pathlib import Path
from synthetic_disc import am
import re
import struct
import subprocess
import sys
import tempfile

from hud_race import REPLAYS, require


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--disc", type=Path, required=True)
    parser.add_argument("--virtual", action="store_true", help="also drive both triggers through a virtual SDL pad")
    parser.add_argument("--runner", type=Path, help="use a side-by-side QA build")
    parser.add_argument("--existing", type=Path)
    args = parser.parse_args()
    work = args.work.resolve()
    serial = work.name.split("-")[0]
    start = REPLAYS[serial].start
    car = {"SLUS_206.42": 0x534110, "SLES_511.91": 0x505620}[serial]
    state = work / "qa/rolling.state"
    end = start + 75
    root = args.existing or Path(tempfile.mkdtemp(prefix="pedals-", dir=work / "qa"))
    print(root, flush=True)

    def run(name, gas=0, brake=0, classic=False, virtual=False):
        folder = root / name
        if not args.existing:
            folder.mkdir()
            env = dict(os.environ, PS2_EE_LIVE=str(work / ("live" + am.BUILD_SUFFIX) / "ee"), PS2_VU_LIVE=str(work / ("live" + am.BUILD_SUFFIX) / "vu"),
                       PS2_PAD_PROFILE="classic" if classic else "racing-triggers", PS2_PAD_LOG="1",
                       PS2_TRACK=f"{car+0x128:x},58", PS2_ENHANCED_SETTINGS=str(folder / "graphics.ini"),
                       PS2_NO_LOG_COPY="1", AM_PROFILE_PATH="", PS2_SCALE="1")
            exe = args.runner or work / ("build" + am.BUILD_SUFFIX) / ("ps2run.exe" if sys.platform == "win32" else "ps2run")
            cmd = [exe, work / serial, "--disc", args.disc.resolve(), "--load-state", state, "--widescreen",
                   "--game-dir", folder, "--quick-dir", folder, "--memcard", folder / "test.ps2"]
            if virtual:
                # The virtual controller polls once per frame. Use a single
                # process to catch a stuck pedal when going from gas to brake.
                script = folder / "pad.txt"
                script.write_text(f"0 plug 0\n{start+2} axis 0 righttrigger 16448 28\n"
                                  f"{start+34} axis 0 lefttrigger 8192 26\n")
                env.update(PS2_PAD_SCRIPT=str(script), SDL_AUDIODRIVER="dummy", SDL_VIDEODRIVER="dummy",
                           PS2_ONE_THREAD="1", PS2_SDL_RENDERER="1")
                cmd += ["--window", "--no-record", "--frames", str(end)]
            else:
                replay = folder / "run.inputs"
                mask = 0x4000 if gas else 0x8000 if brake else 0
                replay.write_text(f"ps2-inputs 1\nstart state rolling.state frame {start}\n"
                                  f"p1 {start+1} {mask:04X} 128 128 128 128 255 255 1 {gas or 255} {brake or 255}\n"
                                  f"p1 {start+56} 0000 128 128 128 128 255 255 1 255 255\ne {end}\n")
                cmd += ["--replay", replay]
            with (folder / "run.log").open("xb") as log:
                subprocess.run(cmd, check=True, env=env, stdout=log, stderr=log, timeout=1200)
        text = (folder / "run.log").read_text(errors="replace")
        require(f"loaded frame {start}" in text and f"stopped after {end} frames" in text, f"{name}: short run")
        require("port 1 poll: pad is in analog (id 73)" in text, f"{name}: expected mode 73")
        if virtual:
            require("lt 0 rt 128" in text and "lt 64 rt 0" in text and "[window] closed" in text,
                    f"{name}: missing virtual inputs or incomplete shutdown")
        else:
            require("[replay] same to the end" in text, f"{name}: incomplete replay")
        changes = {}
        for frame, address, value in re.findall(r"\[track\] frame (\d+) (\w+) (\w+)", text):
            changes[int(frame) - start, int(address, 16) - car] = int(value, 16)
        samples = []
        pedals = speed = 0
        for i in range(1, end-start+1):
            pedals = changes.get((i, 0x128), pedals)
            speed = changes.get((i, 0x17c), speed)
            samples.append(((pedals >> 16) & 255, pedals >> 24, struct.unpack("<f", struct.pack("<I", speed))[0]))
        require(90 < samples[0][2] < 140, f"{name}: invalid initial speed")
        print(f"{name}: +25 {samples[24][:2]}, +55 {samples[54][:2]}, {samples[54][2]:.3f} km/h, "
              f"+75 {samples[-1][:2]}", flush=True)
        require(samples[-1][:2] == (0, 0), f"{name}: pedal stuck after release")
        return samples

    coast = run("coast")
    require(coast[54][:2] == (0, 0), "unexpected neutral demand")
    for pedal in ("gas", "brake"):
        speeds = [coast[54][2]]
        for pressure, demand in ((32, 16), (128, 64), (255, 127)):
            trace = run(f"{pedal}-{pressure}", **{pedal: pressure})
            expected = (demand, 0) if pedal == "gas" else (0, demand)
            require(all(t[:2] == expected for t in trace[30:55]), f"{pedal} {pressure}: wrong guest demand")
            speeds.append(trace[54][2])
        control = run(f"{pedal}-classic", classic=True, **{pedal: 32})
        require(control == trace, f"{pedal}: full pressure differs from stock digital response")
        order = 1 if pedal == "gas" else -1
        require(all((b-a)*order > 0.01 for a, b in zip(speeds, speeds[1:])), f"{pedal}: speeds {speeds}")
    if args.virtual:
        trace = run("virtual", virtual=True)
        require(trace[24][:2] == (64, 0) and trace[54][:2] == (0, 32), "virtual demand mismatch")
        require(trace[24][2] > coast[24][2] and trace[54][2] < trace[34][2], "virtual speed mismatch")
    print(f"PASS {serial} throttle, brake, release and digital reference")


if __name__ == "__main__":
    main()
