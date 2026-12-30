"""Cold boots with isolated US cards: Garage Life, PROFILE1 upgrade and fallback."""
import argparse
import os
from pathlib import Path
from synthetic_disc import am
import struct
import subprocess
import sys
import tempfile

from hud_race import image, require, visible


ENTER = [(i, "start") for i in (1280, 1450, 1640, 1810, 1980)] + [(2110, "up"), (2200, "cross")]
NEW = (ENTER + [(2420, "cross"), (2680, "cross"), (2730, "right"), (2770, "cross")]
       + [(i, "right") for i in range(2820, 3180, 40)]
       + [(i, "cross") for i in range(3200, 4401, 200)]
       + [(i, "right") for i in range(4650, 5050, 40)]
       + [(5080, "cross"), (5280, "cross"), (5480, "cross")]
       + [(i, "right") for i in range(6640, 7040, 40)]
       + [(7080, "cross"), (7280, "cross")])
GARAGE = 0x210cc
TIME = GARAGE + 0x670
OLD = GARAGE + 0x650
SETTINGS = b"fullscreen = off\nhud_margin = 19\nhud_edge_anchored = on\n"


def validate(raw, version=b"PROFILE2"):
    require(len(raw) == 40 + 0x22c80 and raw[:8] == version, "invalid profile size or version")
    check = 14695981039346656037
    for b in raw[:32] + raw[40:]:
        check = ((check ^ b) * 1099511628211) & 0xffffffffffffffff
    require(check == int.from_bytes(raw[32:40], "little"), "invalid profile checksum")


def garage(raw):
    g = raw[GARAGE:GARAGE + 0x704]
    return (g[:3] == b"ad\0" and g[0x28] == 1 and g[0x2c:0x2e] == b"\xc2\x01" and
            g[0x66:0x6c] == b"AAAAa\0" and g[0xa8] == ord("A"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--disc", type=Path, required=True)
    parser.add_argument("--legacy", type=Path, help="directory with the same route's Ally memorycard.ps2 and garage-progress.bin")
    parser.add_argument("--existing", type=Path, help="recheck existing output only")
    args = parser.parse_args()
    work = args.work.resolve()
    require(work.name.startswith("SLUS_206.42-62d6380687050d42"), "expected verified US work directory")
    root = args.existing or Path(tempfile.mkdtemp(prefix="garage [QA] ", dir=work / "qa"))
    print(root, flush=True)

    def run(name, end, steps, card=None, progress=None, restored=False, shots=()):
        folder = root / name
        native = folder / "memorycard.ps2"
        profile = folder / "garage-progress.bin"
        ini = folder / "graphics.ini"
        if not args.existing:
            folder.mkdir()
            ini.write_bytes(SETTINGS)
            if card is not None:
                native.write_bytes(card)
            if progress is not None:
                profile.write_bytes(progress)
            env = dict(os.environ, PS2_EE_LIVE=str(work / ("live" + am.BUILD_SUFFIX) / "ee"), PS2_VU_LIVE=str(work / ("live" + am.BUILD_SUFFIX) / "vu"),
                       AM_PROFILE_PATH=str(profile), PS2_ENHANCED_SETTINGS=str(ini),
                       PS2_SCALE="1", PS2_NO_LOG_COPY="1", PS2_PAD_PROFILE="classic")
            exe = work / ("build" + am.BUILD_SUFFIX) / ("ps2run.exe" if sys.platform == "win32" else "ps2run")
            cmd = [exe, work / "SLUS_206.42", "--disc", args.disc.resolve(),
                   "--game-dir", folder, "--quick-dir", folder, "--memcard", native,
                   "--frames-dir", folder, "--frame-every", "0", "--frames", str(end)]
            for frame, button in steps:
                cmd.extend(("--press", f"{frame}:{button}:6"))
            for frame in shots:
                cmd.extend(("--frame-at", str(frame)))
            with (folder / "run.log").open("xb") as log:
                subprocess.run(cmd, check=True, stdout=log, stderr=log, env=env, timeout=5400)
        text = (folder / "run.log").read_text(errors="replace")
        require(f"stopped after {end} frames" in text and "frame limit reached" in text, f"{name}: early stop")
        require("[progress] automatic profile saved" in text and "[state] loaded" not in text, f"{name}: no cold save")
        require(ini.read_bytes() == SETTINGS, f"{name}: changed user graphics settings")
        output = native.read_bytes()
        require(len(output) == 8650752 and b"BASLUS-20642SYS" in output, f"{name}: no US system data")
        if card is not None:
            require(output == card and "0 page writes, 0 block erases" in text, f"{name}: native card changed")
            require(text.count("[progress] automatic profile restored") == int(restored) and
                    text.count("[progress] native card loaded") == int(not restored), f"{name}: wrong load source")
            previous = folder / "garage-progress.bin.previous"
            if restored and progress[:8] == b"PROFILE2":
                require(not previous.exists(), f"{name}: matched profile rejected")
            elif progress is not None:
                require(previous.read_bytes() == progress, f"{name}: rejected profile not preserved")
        result = profile.read_bytes()
        validate(result)
        for frame in shots:
            require(visible(image(folder, frame)), f"{name}: empty capture at {frame}")
        print(f"{name}: {end} frames, play counter {struct.unpack_from('<I', result, TIME)[0]}", flush=True)
        return output, result

    def create(name, frames):
        return run(name, 1050, zip(frames, ("left", "cross", "left", "cross")))

    def reload(name, card, data):
        legacy = name == "upgrade"
        validate(data, b"PROFILE1" if legacy else b"PROFILE2")
        require(garage(data), f"{name}: missing garage or Viper")
        _, after = run(name, 2750, ENTER, card, data, True, (2480, 2620))
        if legacy:
            require("[progress] upgraded PROFILE1" in (root / name / "run.log").read_text(errors="replace"),
                    "missing legacy migration")
            data = bytearray(data)
            data[TIME:TIME+4] = data[OLD:OLD+4]
            data[OLD:OLD+4] = empty[OLD:OLD+4]
        require(after[40:TIME] == data[40:TIME] and after[TIME+4:] == data[TIME+4:],
                f"{name}: profile changed outside play time")
        require(struct.unpack_from("<I", after, TIME)[0] > struct.unpack_from("<I", data, TIME)[0],
                f"{name}: play counter failed to advance")

    card, empty = create("create", (150, 185, 370, 405))
    require(not garage(empty), "initial card already owns car")
    _, changed = run("career", 7600, NEW, card, empty, True, (3900, 7470))
    reload("restart", card, changed)
    if args.legacy:
        reload("upgrade", (args.legacy / "memorycard.ps2").read_bytes(),
               (args.legacy / "garage-progress.bin").read_bytes())
        for frame in (2480, 2620):
            require(image(root / "restart", frame) == image(root / "upgrade", frame),
                    f"migrated garage differs from current profile at {frame}")
    other, second = create("other", (230, 260, 460, 490))
    require(other != card and second[16:24] != empty[16:24], "second native profile is not distinct")
    invalid = bytearray(changed)
    invalid[GARAGE + 0x35] ^= 1
    for name, native, old, baseline in (("mismatch", other, changed, second),
                                       ("checksum", card, invalid, empty),
                                       ("truncated", card, changed[:-1], empty)):
        _, result = run(name, 250, (), native, old)
        require(not garage(result) and result[8:16] == baseline[16:24] and
                result[40:TIME] == baseline[40:TIME] and result[TIME+4:] == baseline[TIME+4:],
                f"{name}: fallback does not match native profile")
    print("PASS US Garage Life creation, restart, settings, replacement card and damaged snapshots")


if __name__ == "__main__":
    main()
