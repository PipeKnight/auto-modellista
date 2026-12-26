"""Use an existing private rolling state to compare SPU2 and verify an F9 report."""
import argparse
from array import array
import os
from pathlib import Path
import re
import subprocess
import tempfile
import wave

from hud_race import REPLAYS, require
from synthetic_disc import am


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--disc", type=Path, required=True)
    parser.add_argument("--control", type=Path, required=True)
    parser.add_argument("--runner", type=Path)
    parser.add_argument("--resume", type=Path, help="reuse completed captures from this test")
    args = parser.parse_args()
    work = args.work.resolve(strict=True)
    iso = args.disc.resolve(strict=True)
    serial, elf = am.identify(iso)
    require(am.layout(serial, elf) != "generic" and (work / serial).read_bytes() == elf, "Disc mismatch")
    start = REPLAYS[serial].start
    root = args.resume.resolve(strict=True) if args.resume else Path(tempfile.mkdtemp(prefix="diagnostics-", dir=work / "qa"))
    print(serial, root, flush=True)

    def run(exe, name, db, report=False):
        folder = root / name
        log = folder / "run.log"
        env = dict(os.environ, PS2_EE_LIVE=str(work / ("live" + am.BUILD_SUFFIX) / "ee"), PS2_VU_LIVE=str(work / ("live" + am.BUILD_SUFFIX) / "vu"),
                   PS2_VU_LIVE_JOBS="1", PS2_VU_LIVE_DELAY_MS="600000", PS2_ONE_THREAD="1",
                   PS2_SCALE="1", PS2_GS="software", PS2_SDL_RENDERER="1", PS2_PAD_PROFILE="classic",
                   PS2_KEYS=str(folder / "keys.ini"), PS2_ENHANCED_SETTINGS=str(folder / "graphics.ini"),
                   PS2_PAD_SCRIPT=str(folder / "pad.txt"), AM_PROFILE_PATH="", PS2_NO_LOG_COPY="",
                   PS2_VOICE_TRACE="1", PS2_VOICE_BUS="0:0-23", PS2_DUMP_AUDIO=str(folder / "chip.wav"),
                   PS2_FRAME_LOG=str(folder / "frames.txt"), PS2_AUDIO_HEARD=str(folder / "device.wav"),
                   SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
        cmd = [exe.resolve(), work / serial, "--disc", iso, "--load-state", work / "qa/rolling.state",
               "--window", "--frames", str(start + 105), "--game-dir", folder, "--quick-dir", folder,
               "--memcard", folder / "test.ps2"]
        if not log.exists():
            folder.mkdir()
            (folder / "keys.ini").write_text(f"mix_headroom_db = {db}\n")
            (folder / "pad.txt").write_text(f"0 plug 0\n{start+4} button 0 a 44\n" +
                                            (f"{start+64} key 0 F9 1\n" if report else ""))
            with log.open("xb") as stream:
                subprocess.run(cmd, check=True, stdout=stream, stderr=stream, env=env, cwd=folder, timeout=600)
        text = log.read_text(errors="replace")
        require(exe.name in text and f"stopped after {start+105} frames" in text and "[window] closed" in text and
                "[crash]" not in text and "[audio] the device got" in text, str(log))
        rows = [line.split() for line in (folder / "frames.txt").read_text().splitlines()[1:]]
        require(len(rows) >= 100 and all(len(row) == 8 and all(0 <= float(v) < 1e9 for v in row)
                                       for row in rows), "Bad timing counters")
        require(all(int(b[0]) == int(a[0]) + 1 for a, b in zip(rows, rows[1:])), "Skipped timings")
        for source in ("device", "chip"):
            with wave.open(str(folder / f"{source}.wav"), "rb") as wav:
                require((wav.getnchannels(), wav.getframerate(), wav.getsampwidth()) == (2, 48000, 2), source)
                pcm = array("h", wav.readframes(wav.getnframes()))
                require(len(pcm) > 96000 and max(pcm) > 1000 and min(pcm) < -1000, "Empty " + source)
        print(name, len(rows), "timings", len(pcm)//2, "stereo frames", min(pcm), max(pcm), flush=True)
        if report:
            info, = (folder / "reports").glob("*/info.txt")
            directory = info.parent
            require("[keys] report written:" in text and "a file failed" not in text, str(info))
            for file in ("log.txt", "picture.png", "report.state", "report.state.ps2"):
                require((directory / file).stat().st_size > 1024, file)
            # An untouched virtual card isn't flushed to the specified save
            # path. The recording holds its start-of-session snapshot.
            card, = (folder / "states").glob("*.inputs.ps2")
            require((directory / "report.state.ps2").read_bytes() == card.read_bytes(),
                    "Report card mismatch")
            require((directory / "recording.state").read_bytes() == (work / "qa/rolling.state").read_bytes(),
                    "Report recording starts from a different state")
            require((directory / "picture.png").read_bytes().startswith(b"\x89PNG\r\n\x1a\n"), "Bad PNG")
            require("frames a second" in info.read_text(errors="replace") and
                    "[audio]" in (directory / "log.txt").read_text(errors="replace"), "Empty diagnostics")
        return pcm, re.findall(r"^\[bus(?:-state)?\] .+$", text, re.M)

    original, _ = run(args.control, "before", 0)
    if not args.runner:
        return
    current, buses = run(args.runner, "after", 0, True)
    lower, lower_buses = run(args.runner, "minus6", 6)
    require(len(buses) >= 30 and buses == lower_buses, "Headroom changed voice activity")
    require(len(original) == len(current) == len(lower), "SPU2 sample count changed")
    require(current == original, "Default SPU2 output changed on the race route")
    ratios = [b / a for a, b in zip(current[480:], lower[480:]) if 2000 < abs(a) < 32000]
    require(len(ratios) > 1000 and min(ratios) > .499 and max(ratios) < .503, "Unexpected output gain")
    print("PASS F9, timing counters, default PCM,", len(buses)//2, "voice windows,", len(ratios), "gain samples")


if __name__ == "__main__":
    main()
