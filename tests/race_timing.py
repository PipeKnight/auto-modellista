"""Time a private Suzuka recording with real presentation and isolated live caches."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import statistics
import subprocess
import tempfile
import time

from hud_race import require
from synthetic_disc import am


def summary(folder, start, end):
    log = (folder / "run.log").read_text(errors="replace")
    stop = re.search(rf"stopped after {end} frames, (\d+) cycles", log)
    require(stop and "[window] closed" in log and "missing code at" not in log and
            "[crash]" not in log and "[gpu] error" not in log, str(folder))
    lines = (folder / "frames.txt").read_text().splitlines()
    require(lines[0].split() == "frame wall_ms cpu_ms wait_window_ms wait_sound_ms shapes interpreted audio_ms".split(),
            "Timing format changed")
    rows = [list(map(float, s.split())) for s in lines[1:]]
    require([r[0] for r in rows] == list(range(start+2, end+1)), "Timing rows skipped or duplicated")
    wall = [r[1] for r in rows]
    worst = sorted(wall, reverse=True)[:math.ceil(len(wall)/100)]
    audio = re.search(r"the device got ([\d.]+) s of sound in ([\d.]+) s; the queue ran dry (\d+) times "
                      r"\(about ([\d.]+) s of silence in between\), (\d+) samples dropped", log)
    stretch = re.search(r"stretching: [\d.]+ s of game sound played as [\d.]+ s, ([\d.]+) s of that stretched "
                        r"\(slowest tempo x[\d.]+; ([\d.]+) s at the limit", log)
    gpu = re.search(r"^\[gpu\] (.+) on (Vulkan|Direct3D 12|Metal)$", log, re.M)
    mode = re.search(r"presenting with (\w+) ", log)
    require(audio and stretch and gpu, "Missing device, stretch or GPU counters")
    require(not re.search(r"(?:compiler|linker) stopped|compile step failed|failed to compile|could not start the compiler|"
                          r"^\[(?:ee|vu)-live[^]]*\] (?:cannot start|cannot write|building failed twice|"
                          r"cannot move the library|the library made just now does not load)", log, re.I | re.M),
            "Compiler failed during measurement")
    trace = [(float(t), int(size), int(frame)) for t, size, _, frame in
             (line.split() for line in (folder / "pushes.txt").read_text().splitlines())]
    require(all(a[0] <= b[0] for a, b in zip(trace, trace[1:])), "Non-monotonic sound timestamps")
    pushes = [row for row in trace if row[1] < 100000]
    require(len(pushes) == (end-start)*25 and
            all(size == 32 and frame == start+i//25 for i, (_, size, frame) in enumerate(pushes)),
            "Expected 25 chip batches per NTSC frame")
    markers = [(size, frame) for _, size, frame in trace if size >= 100000]
    expected = [] if "PS2_NO_LIMIT is set" in log else [(100000, frame) for frame in range(start+1, end+1)]
    require(markers == expected, "Incorrect audio pacing markers")
    samples = sum(entry[1] for entry in pushes)
    # The device report rounds accepted seconds to hundredths (±240 frames).
    require(samples == (end-start)*800 and abs(samples - int(audio[5]) - round(float(audio[1])*48000)) <= 240,
            "Incomplete NTSC audio production")
    gap, after = max(((b[0]-a[0])*1000, b[2]) for a, b in zip(pushes, pushes[1:]))
    shutdown = re.search(r"([\d.]+) s of device callbacks after the final buffer drained", log)
    return dict(cycles=int(stop[1]), gpu=gpu[1], api=gpu[2], present=mode[1] if mode else "SDL",
                intervals=len(rows), fps=round(1000/statistics.mean(wall), 2),
                low1=round(1000/statistics.mean(worst), 2), worst_ms=max(wall),
                worst_frame=int(rows[wall.index(max(wall))][0]), stalls=sum(t > 100 for t in wall),
                wait_window_ms=round(statistics.mean(r[3] for r in rows), 2),
                chip_frames=samples, max_push_gap_ms=round(gap, 2), gap_ends_at=after,
                shutdown_s=float(shutdown[1]) if shutdown else 0,
                stalls_interpreted=sum(r[1] > 100 and r[6] > 0 for r in rows),
                stalls_window=sum(r[1] > 100 and r[3] > r[1]/2 for r in rows),
                interpreted=int(sum(r[6] for r in rows)), underruns=int(audio[3]),
                silence_s=float(audio[4]), dropped=int(audio[5]), stretched_s=float(stretch[1]),
                at_limit_s=float(stretch[2]), sound_s=float(audio[1]), device_s=float(audio[2]),
                vu_loaded=sum(map(int, re.findall(r"loaded (\d+) compiled vector programs", log))),
                vu_built=sum(map(int, re.findall(r"(\d+) new vector programs compiled", log))))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--disc", type=Path, required=True)
    parser.add_argument("--runner", type=Path, required=True)
    parser.add_argument("--inputs", type=Path, help="stock replay from race.state; omit for the 610-frame SDL trigger test")
    parser.add_argument("--frames", type=int, default=610)
    parser.add_argument("--modes", nargs="+", default=["fifo", "immediate"], choices=["fifo", "immediate", "sdl"])
    parser.add_argument("--cache", nargs="+", choices=["cold", "warm", "setup"], default=["cold", "warm"])
    parser.add_argument("--setup", type=Path, help="directory with verified Easy Setup cache")
    parser.add_argument("--integrated", action="store_true")
    parser.add_argument("--uncapped", action="store_true")
    parser.add_argument("--scale", type=int, choices=range(1, 5), default=1)
    parser.add_argument("--backend", choices=["vulkan", "dx12"], default="vulkan")
    parser.add_argument("--device", action="store_true", help="use default audio output instead of SDL dummy")
    args = parser.parse_args()
    work = args.work.resolve(strict=True)
    iso = args.disc.resolve(strict=True)
    exe = args.runner.resolve(strict=True)
    serial, elf = am.identify(iso)
    require(am.layout(serial, elf) == "us" and (work / serial).read_bytes() == elf, "US disc mismatch")
    live = work / ("live" + am.BUILD_SUFFIX)
    if "setup" in args.cache:
        setup = (args.setup or live).resolve(strict=True)
        record = setup / "easy-setup.json"
        manifest = json.loads(record.read_text())
        identity = manifest["identity"]
        frames, presses = am.warmup.preparation_route("us")
        require(identity["layout"] == "us" and identity["runner"] == am.warmup.sha256(exe)
                and identity["boot"] == hashlib.sha256(elf).hexdigest()
                and identity["frames"] == frames and identity["presses"] == list(presses)
                and identity["rtc"] == am.warmup.REPLAY_EPOCH and identity["iso"] == am.warmup.sha256(iso)
                and am.warmup.current(record, identity),
                "Unverified preparation cache")
    base = Path(tempfile.mkdtemp(prefix="timing-", dir=work / "qa"))
    print(base, flush=True)
    start, end = 4400, 4400 + args.frames
    flags = []
    checks = end//15 - start//15
    if args.inputs:
        rows = args.inputs.read_text(errors="replace").splitlines()
        require("start state race.state frame 4400" in rows and checks >= 20, "Expected grid recording")
        # Retain the original checkpoint chain, stopping at an identical input boundary.
        prefix = [s for s in rows if not s.startswith("e ") and
                  (not s.startswith(("p1 ", "p2 ", "h ")) or int(s.split()[1]) <= end)]
        require([int(s.split()[1]) for s in prefix if s.startswith("h ")] ==
                list(range((start//15 + 1)*15, end+1, 15)) and rows[-1].startswith("e ") and
                int(rows[-1].split()[1]) >= end, "Missing replay checkpoints")
        inputs = base / "route.inputs"
        inputs.write_bytes(("\n".join(prefix) + f"\ne {end}\n").encode())
        flags = ["--replay", inputs, "--rtc", str(am.warmup.REPLAY_EPOCH)]
    else:
        require(args.frames == 610 and args.modes == ["sdl"], "Use --modes sdl for the historic trigger test")
        (base / "input.txt").write_text("0 plug 0\n4460 axis 0 righttrigger 4096 410\n4870 axis 0 lefttrigger 32767 140\n")
    results = []
    for mode in args.modes:
        for cache in args.cache:
            path = base / f"{mode}-{cache}"
            path.mkdir()
            # The cold/warm pair shares the same EE inputs. For setup use
            # only the files on its inventory, excluding any later gameplay.
            for kind in ("ee", "vu"):
                (path / kind).mkdir()
                if cache == "setup":
                    for name in manifest["files"]:
                        if name.startswith(kind + "/"):
                            shutil.copy2(setup / name, path / name)
                    continue
                if kind == "vu" and cache == "cold":
                    continue
                for file in (live / kind).iterdir():
                    if file.is_file() and file.suffix in (".dll", ".so", ".dylib", ".mark"):
                        shutil.copy2(file, path / kind / file.name)
            env = {k: v for k, v in os.environ.items() if not k.startswith(("SDL_", "PS2_", "AM_")) or
                   k in ("PS2_VU_CXX", "PS2_EE_CXX")}
            env.update(PS2_GPU_BACKEND=args.backend, PS2_GS="gpu", PS2_SCALE=str(args.scale),
                       PS2_TEST_HIDDEN_WINDOW="1", PS2_FRAME_LOG=str(path / "frames.txt"),
                       PS2_AUDIO_PUSHLOG=str(path / "pushes.txt"),
                       PS2_HITCH_LOG="100", PS2_NO_LOG_COPY="1", PS2_VU_LIVE_JOBS="1", PS2_EE_LIVE_JOBS="1",
                       PS2_EE_LIVE=str(path / "ee"), PS2_VU_LIVE=str(path / "vu"),
                       PS2_KEYS=str(path / "keys.ini"), PS2_ENHANCED_SETTINGS=str(path / "graphics.ini"))
            if not args.device:
                env["SDL_AUDIODRIVER"] = "dummy"
            if args.uncapped:
                env["PS2_NO_LIMIT"] = "1"
            if args.integrated:
                env["PS2_GPU_LOW_POWER"] = "1"
            if mode == "sdl":
                env.update(PS2_SDL_RENDERER="1", SDL_VIDEODRIVER="dummy")
            else:
                env["PS2_PRESENT_MODE"] = mode
            if not args.inputs:
                env.update(PS2_PAD_PROFILE="racing-triggers", PS2_PAD_SCRIPT=str(base / "input.txt"),
                           PS2_PAD_LOG="1", PS2_TRACK="53428c,4")
                flags = ["--widescreen", "--frames-dir", path, "--frame-every", "0",
                         "--frame-at", "4860", "--frame-at", "5000", "--rtc", "1797967322"]
            cmd = [exe, work / serial, "--disc", iso, "--window", "--no-record", "--frames", str(end),
                   "--load-state", work / "qa/race.state", "--game-dir", path, "--quick-dir", path,
                   "--memcard", path / "test.ps2", *flags]
            started = time.monotonic()
            with (path / "run.log").open("xb") as out:
                subprocess.run(cmd, check=True, stdout=out, stderr=out, env=env, cwd=path, timeout=3600)
            data = summary(path, start, end)
            log = (path / "run.log").read_text(errors="replace")
            if args.device:
                device = re.search(r"^\[audio\] sound device .* \(([^()]+)\): (\d+) Hz, (\d+) channels;", log, re.M)
                require(device and device[1].lower() not in ("dummy", "disk"),
                        "Could not verify the default playback device")
                data.update(audio_driver=device[1], audio_hz=int(device[2]), audio_channels=int(device[3]))
            if end == 5010:
                require(data["cycles"] == 24627122176, "Unexpected US grid stop cycle")
            if args.inputs:
                require(f"{checks} checkpoints all equal" in log, "Replay mismatch")
                data["inputs"] = hashlib.sha256(inputs.read_bytes()).hexdigest()
            else:
                require("analog (id 73)" in log and "lt 0 rt 32" in log and "lt 255 rt 0" in log,
                        "Missing virtual throttle or brake")
                tracked = re.findall(r"^\[track\] frame \d+ 0053428C \w+$", log, re.M)
                require(len(tracked) > 200 and tracked[-1].endswith(" 00000000"), "No acceleration and stop")
                data["speed_trace"] = hashlib.sha256("\n".join(tracked).encode()).hexdigest()
                require(not results or results[0]["speed_trace"] == data["speed_trace"], "Speed trace mismatch")
            require(data["present"].lower() == mode, "Presentation mode not honored")
            require(data["api"] == {"dx12": "Direct3D 12", "vulkan": "Vulkan"}[args.backend]
                    and f"ms at {args.scale}x" in log, "Unexpected graphics backend or scale")
            require(("PS2_NO_LIMIT is set" in log) == args.uncapped, "Unexpected frame cap")
            require((data["vu_loaded"] > 0) == (cache != "cold"), "Unexpected VU cache")
            if cache == "cold":
                require(data["vu_built"] > 0, "No live translation completed")
            if cache == "setup":
                data["setup_frames"] = identity["frames"]
            require(not results or results[0]["cycles"] == data["cycles"], "Different guest execution")
            data.update(cache=cache, capped=not args.uncapped, scale=args.scale, default_audio=args.device,
                        elapsed=round(time.monotonic()-started, 2), runner=hashlib.sha256(exe.read_bytes()).hexdigest())
            print(data, flush=True)
            results.append(data)
            (base / "results.json").write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()
