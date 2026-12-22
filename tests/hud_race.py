"""Verify race HUD movement on a private US state. No game files in the tree."""
import argparse
from collections import Counter
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile


FRAMES = (4795, 4805, 4820)
DRAW = re.compile(r"\[2d-draw\] f(\d+) prim (\d+) class (\S+) scene (\S+) corrected (\d).*?"
                  r"tbp (\w+) hud (\w+) edges (\d) margin (\d+) shift ([+-]\d+) outx ([-.\d]+),([-.\d]+)")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def capture(work, disc, state, folder, aspect, edges):
    folder.mkdir()
    settings = folder / "graphics.ini"
    settings.write_text(f"hud_edge_anchored = {int(edges)}\nhud_margin = 16\n")
    env = dict(os.environ, PS2_ENHANCED_SETTINGS=str(settings), PS2_2D_LOG="draw",
               PS2_SCALE="1", PS2_TRACK="5403a4,4", PS2_EE_LIVE=str(work / "ee"),
               PS2_VU_LIVE=str(work / "vu"), AM_METRIC="1", AM_PROFILE_PATH="")
    exe = work / "build" / ("ps2run.exe" if sys.platform == "win32" else "ps2run")
    cmd = [exe, work / "SLUS_206.42", "--disc", disc, "--game-dir", folder,
           "--quick-dir", folder, "--memcard", folder / "test.ps2", "--aspect", aspect,
           "--frames-dir", folder, "--frame-every", "0", "--load-state", state,
           "--press", "4791:cross:50", "--frames", "4821"]
    for frame in FRAMES:
        cmd += ["--frame-at", str(frame)]
    with (folder / "run.log").open("wb") as log:
        subprocess.run(cmd, check=True, env=env, stdout=log, stderr=log, timeout=180)


def image(folder, frame):
    header = b"P6\n640 448\n255\n"
    raw = (folder / f"frame_{frame:05}.ppm").read_bytes()
    require(raw.startswith(header) and len(raw) == len(header) + 640*448*3,
            f"{folder}: expected an unscaled NTSC frame")
    return raw[len(header):]


def check_draws(folder, expected, projection):
    log = (folder / "run.log").read_text(errors="replace")
    require("[state] loaded frame 4790" in log and "stopped after 4821 frames" in log
            and "frame limit reached" in log, f"{folder}: wrong starting state or early exit")
    require(f"[track] frame 4791 005403A4 {projection}" in log, f"{folder}: wrong camera")
    if expected is None:
        require("[2d-draw]" not in log, "4:3 used widescreen correction")
        return
    counts = Counter()
    for match in DRAW.finditer(log):
        frame, prim, kind, scene, corrected, page, group, edges, margin, shift, x0, x1 = match.groups()
        if int(frame) not in FRAMES:
            continue
        if group == "none":
            require(int(shift) == 0, "shifted a non-HUD draw")
            continue
        require((kind, scene, corrected) == ("interface", "gameplay", "1"), match[0])
        require(int(margin) == 16 and int(edges) == bool(expected), match[0])
        require(int(shift) == (-expected if group == "left" else expected), match[0])
        require(all(16 <= float(x) <= 624 for x in (x0, x1)), match[0])
        counts[int(frame), group, prim, page] += 1
    # Check each component, including the km/h label. The animated dial
    # has two fewer triangles at frame 4820.
    for frame in FRAMES:
        for group, prim, page, expected_count in (
                ("left", "6", "2D00", 40), ("right", "6", "2D00", 11),
                ("right", "6", "3000", 1), ("right", "6", "2E00", 1),
                ("speedometer", "4", "2F00", 41 if frame == 4820 else 43),
                ("speedometer", "6", "2D00", 5)):
            actual = counts[frame, group, prim, page]
            require(actual == expected_count,
                    f"{folder}: {group} page {page} at {frame}: {actual} draws, expected {expected_count}")
    return counts


def compare(base):
    center, edge = base / "hud-center", base / "hud-edge"
    check_draws(base / "hud43", None, "3FAAAAAB")
    counts = check_draws(center, 0, "3FE38E39")
    require(counts == check_draws(edge, 64, "3FE38E39"), "inconsistent draw groups")
    require(counts == check_draws(base / "hud-ultra", 184, "40638E39"), "inconsistent ultrawide groups")
    for frame in FRAMES:
        a, b = image(center, frame), image(edge, frame)
        regions = Counter()
        for i in range(0, len(a), 3):
            if a[i:i+3] == b[i:i+3]:
                continue
            y, x = divmod(i // 3, 640)
            if y < 215 and 16 <= x < 205:
                regions["left"] += 1
            elif y < 215 and 430 <= x < 624:
                regions["right"] += 1
            elif 235 <= y < 435 and 350 <= x < 624:
                regions["speedometer"] += 1
            else:
                raise ValueError(f"{frame}: scene changed outside HUD at {x},{y}")
        require(len(regions) == 3 and min(regions.values()) > 100, f"{frame}: {regions}")
        require(image(base / "hud43", frame) != a, "4:3 and wide pictures identical")
        require(image(base / "hud-ultra", frame) != b, "ultrawide and wide pictures identical")
        print(f"{frame}: changed RGB pixels {dict(regions)}, outside HUD 0")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path, help="local/<host>/SLUS_206.42-... directory")
    parser.add_argument("--disc", type=Path, help="US disc for a fresh capture")
    parser.add_argument("--existing", type=Path, help="verify an existing capture directory")
    args = parser.parse_args()
    work = args.work.resolve()
    if args.existing:
        compare(args.existing)
    else:
        if not args.disc:
            parser.error("provide --disc or --existing")
        base = Path(tempfile.mkdtemp(prefix="hud-", dir=work / "qa"))
        print(base, flush=True)
        for name, aspect, edges in (("hud43", "4:3", False), ("hud-center", "16:9", False),
                                    ("hud-edge", "16:9", True), ("hud-ultra", "32:9", True)):
            capture(work, args.disc.resolve(), work / "qa/rolling.state", base / name, aspect, edges)
        compare(base)
