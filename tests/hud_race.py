"""Verify race HUD movement on a private US or PAL state."""
import argparse
from collections import Counter
from dataclasses import dataclass
import os
from pathlib import Path
from synthetic_disc import am
import re
import subprocess
import sys
import tempfile


DRAW = re.compile(r"\[2d-draw\] f(\d+) prim (\d+) class (\S+) scene (\S+) corrected (\d).*?"
                  r"tbp (\w+) hud (\w+) edges (\d) margin (\d+) shift ([+-]\d+) outx ([-.\d]+),([-.\d]+)")


@dataclass(frozen=True)
class Replay:
    start: int
    camera: int
    atlas: int
    triangles: tuple

    @property
    def frames(self):
        return tuple(self.start + offset for offset in (5, 15, 30))


# The animated tachometer and gear change use different meshes in each run.
REPLAYS = {"SLUS_206.42": Replay(4790, 0x5403a4, 0x2d00, (43, 43, 41)),
           "SLES_511.91": Replay(5040, 0x511304, 0x2b00, (100, 64, 64))}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def aspect_flags(aspect):
    if aspect == "4:3":
        return []
    if aspect == "16:9":
        return ["--widescreen"]
    raise ValueError(f"{aspect} capture requires the enhanced renderer. Use --existing to verify prior captures.")


def capture(work, disc, folder, aspect, edges, replay, scale=1):
    flags = aspect_flags(aspect)
    folder.mkdir()
    settings = folder / "graphics.ini"
    settings.write_text(f"hud_edge_anchored = {int(edges)}\nhud_margin = 16\n")
    env = dict(os.environ, PS2_ENHANCED_SETTINGS=str(settings), PS2_2D_LOG="draw",
               PS2_SCALE=str(scale), PS2_TRACK=f"{replay.camera:x},4", PS2_EE_LIVE=str(work / ("live" + am.BUILD_SUFFIX) / "ee"),
               PS2_VU_LIVE=str(work / ("live" + am.BUILD_SUFFIX) / "vu"), AM_METRIC="1", AM_PROFILE_PATH="")
    exe = work / ("build" + am.BUILD_SUFFIX) / ("ps2run.exe" if sys.platform == "win32" else "ps2run")
    cmd = [exe, work / work.name.split("-")[0], "--disc", disc, "--game-dir", folder,
           "--quick-dir", folder, "--memcard", folder / "test.ps2", *flags,
           "--frames-dir", folder, "--frame-every", "0", "--load-state", work / "qa/rolling.state",
           "--press", f"{replay.start+1}:cross:50", "--frames", str(replay.frames[-1]+1)]
    for frame in replay.frames:
        cmd += ["--frame-at", str(frame)]
    with (folder / "run.log").open("wb") as log:
        subprocess.run(cmd, check=True, env=env, stdout=log, stderr=log, timeout=600)


def image(folder, frame, scale=1):
    header = f"P6\n{640*scale} {448*scale}\n255\n".encode()
    raw = (folder / f"frame_{frame:05}.ppm").read_bytes()
    require(raw.startswith(header) and len(raw) == len(header) + 640*448*3*scale*scale,
            f"{folder}: expected a {640*scale}x{448*scale} frame")
    return raw[len(header):]


def visible(data):
    # A PSMCT16 capture has at most 32 different values per channel.
    # Sample whole RGB pixels, not individual bytes.
    return len({data[i:i+3] for i in range(0, len(data), 3*127)}) > 64


def check_draws(folder, expected, projection, replay):
    start, frames, camera, atlas = replay.start, replay.frames, replay.camera, replay.atlas
    log = (folder / "run.log").read_text(errors="replace")
    require(f"[state] loaded frame {start}\n" in log and f"stopped after {frames[-1]+1} frames" in log
            and "frame limit reached" in log, f"{folder}: wrong starting state or early exit")
    require(f"[track] frame {start+1} {camera:08X} {projection}" in log, f"{folder}: wrong camera")
    if expected is None:
        require("[2d-draw]" not in log, "4:3 used widescreen correction")
        return
    counts = Counter()
    for match in DRAW.finditer(log):
        frame, prim, kind, scene, corrected, page, group, edges, margin, shift, x0, x1 = match.groups()
        if int(frame) not in frames:
            continue
        if group == "none":
            require(int(shift) == 0, "shifted a non-HUD draw")
            continue
        require((kind, scene, corrected) == ("interface", "gameplay", "1"), match[0])
        require(int(margin) == 16 and int(edges) == bool(expected), match[0])
        require(int(shift) == (-expected if group == "left" else expected), match[0])
        require(all(16 <= float(x) <= 624 for x in (x0, x1)), match[0])
        counts[int(frame), group, prim, int(page, 16)] += 1
    # Check each component, including the km/h label.
    for frame, triangles in zip(frames, replay.triangles):
        for group, prim, page, expected_count in (
                ("left", "6", atlas, 40), ("right", "6", atlas, 11),
                ("right", "6", atlas+0x300, 1), ("right", "6", atlas+0x100, 1),
                ("speedometer", "4", atlas+0x200, triangles),
                ("speedometer", "6", atlas, 5)):
            actual = counts[frame, group, prim, page]
            require(actual == expected_count,
                    f"{folder}: {group} page {page:X} at {frame}: {actual} draws, expected {expected_count}")
    return counts


def compare(base, replay):
    center, edge = base / "hud-center", base / "hud-edge"
    check_draws(base / "hud43", None, "3FAAAAAB", replay)
    counts = check_draws(center, 0, "3FE38E39", replay)
    require(counts == check_draws(edge, 64, "3FE38E39", replay), "inconsistent draw groups")
    require(counts == check_draws(base / "hud-ultra", 184, "40638E39", replay), "inconsistent ultrawide groups")
    for frame in replay.frames:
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


def scale_matrix(base, work, disc, replay):
    counts = None
    for aspect, scale, shift, projection in (
            ("4:3", 1, None, "3FAAAAAB"), ("16:9", 2, 64, "3FE38E39"),
            ("16:10", 3, 37, "3FCCCCCD"), ("21:9", 4, 121, "40155555"),
            ("32:9", 4, 184, "40638E39")):
        folder = base / f"{aspect.replace(':', 'x')}-{scale}"
        if disc:
            capture(work, disc, folder, aspect, bool(shift), replay, scale)
        draws = check_draws(folder, shift, projection, replay)
        if counts is not None:
            require(draws == counts, f"{folder}: inconsistent draw groups")
        counts = draws
        previous = None
        for frame in replay.frames:
            data = image(folder, frame, scale)
            require(visible(data) and data != previous, f"{folder}: blank or frozen at {frame}")
            previous = data
        print(f"PASS {aspect} {scale}x {640*scale}x{448*scale} projection {projection}, frames {replay.frames}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path, help="ps2nr build directory for the chosen disc")
    parser.add_argument("--disc", type=Path, help="disc for a fresh capture")
    parser.add_argument("--existing", type=Path, help="verify an existing capture directory")
    parser.add_argument("--scales", action="store_true", help="check the five fixed aspects across scales 1 to 4")
    args = parser.parse_args()
    work = args.work.resolve()
    replay = REPLAYS[work.name.split("-")[0]]
    if args.scales:
        if not (args.existing or args.disc):
            parser.error("provide --disc or --existing")
        base = args.existing or Path(tempfile.mkdtemp(prefix="scales-", dir=work / "qa"))
        print(base, flush=True)
        scale_matrix(base, work, None if args.existing else args.disc.resolve(), replay)
    elif args.existing:
        compare(args.existing, replay)
    else:
        if not args.disc:
            parser.error("provide --disc or --existing")
        base = Path(tempfile.mkdtemp(prefix="hud-", dir=work / "qa"))
        print(base, flush=True)
        for name, aspect, edges in (("hud43", "4:3", False), ("hud-center", "16:9", False),
                                    ("hud-edge", "16:9", True), ("hud-ultra", "32:9", True)):
            capture(work, args.disc.resolve(), base / name, aspect, edges, replay)
        compare(base, replay)
