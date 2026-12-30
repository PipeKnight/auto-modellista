"""Exercise the quick keys across processes with a disposable SIO2 card."""
import argparse
from pathlib import Path
from synthetic_disc import am
import os
import subprocess
import sys
import tempfile


def require(ok, message):
    if not ok:
        raise ValueError(message)


def run(work, disc, base, start, dirty, keys, end):
    env = dict(os.environ, PS2_EE_LIVE=str(work / ("live" + am.BUILD_SUFFIX) / "ee"), PS2_VU_LIVE=str(work / ("live" + am.BUILD_SUFFIX) / "vu"),
               AM_PROFILE_PATH="", PS2_ENHANCED_SETTINGS=str(base / "graphics.ini"),
               PS2_TEST_KEYS=keys, PS2_TEST_CARD_DIRTY=str(dirty) if dirty else "", PS2_CARD_TIMING="1")
    exe = work / ("build" + am.BUILD_SUFFIX) / ("ps2run.exe" if sys.platform == "win32" else "ps2run")
    boot = work / work.name.split("-")[0]
    cmd = [exe, boot, "--disc", disc, "--game-dir", base,
           "--memcard", base / "card.ps2", "--quick-dir", base, "--frames", str(end),
           "--load-state", work / "qa/rolling.state", "--press", f"{start+1}:cross:100"]
    path = base / f"{dirty}.log"
    with path.open("wb") as log:
        subprocess.run(cmd, check=True, env=env, stdout=log, stderr=log, timeout=600)
    text = path.read_text(errors="replace")
    require(f"[state] loaded frame {start}\n" in text and f"stopped after {end} frames" in text
            and "frame limit reached" in text, f"early stop: {path}")
    require(text.count("[mc] card file written:") == int(bool(dirty)), f"unexpected card writes: {path}")
    data = (base / "card.ps2").read_bytes()
    require(len(data) == 528 * 16384, f"wrong card size: {path}")
    if dirty:
        require(data.startswith(f"ps2-native-recomp card flush test, frame {dirty}\0".encode(),
                                4000 * 528), f"wrong card image: {path}")
    return text, data


def recovery(work, disc, base, start):
    # Damage a separate copy. The loader must restore a real backup, keep
    # the broken image for salvage and avoid changing the original files.
    dest = base / "recovery"
    backups = dest / "card.backups"
    backups.mkdir(parents=True)
    backup, = (base / "card.backups").glob("card_*.ps2")
    good = backup.read_bytes()
    damaged = (base / "card.ps2").read_bytes()[:-528]
    (backups / backup.name).write_bytes(good)
    (dest / "card.ps2").write_bytes(damaged)
    log, restored = run(work, disc, dest, start, 0, "", start+8)
    aside, = dest.glob("card.damaged-*.ps2")
    require("The card was restored from the backup" in log and restored == good
            and aside.read_bytes() == damaged and (backups / backup.name).read_bytes() == good,
            "recovery did not preserve both images")


def check(work, disc, start):
    base = Path(tempfile.mkdtemp(prefix="quick [QA] ", dir=work / "qa"))
    print(base, flush=True)
    # Quit before the periodic flush. F5 must snapshot the in-memory card.
    log, earlier = run(work, disc, base, start, start+2, f"{start+5}:save", start+8)
    require("[state] quick save " in log, "F5 did not save")
    state, = (base / "states").glob("quick_*.state")
    copy = state.with_suffix(".state.ps2")
    require(copy.read_bytes() == earlier, "stale F5 card")
    # Advance the card before F8, then allow the periodic writer to run.
    log, later = run(work, disc, base, start, start+3, f"{start+10}:load", start+70)
    require("[state] quick load " in log and f"{state.name} (frame {start+5})" in log
            and "The card was not changed" in log, "F8 did not detect the newer card")
    backup, = (base / "card.backups").glob("card_*.ps2")
    require(later != earlier and copy.read_bytes() == backup.read_bytes() == earlier,
            "F8 or periodic save damaged the earlier image")
    # Same input, same initial card, exit before 50 quiet frames to force
    # synchronous persistence. Compare all pages, including their ECC.
    sync = base / "sync"
    sync.mkdir()
    (sync / "card.ps2").write_bytes(earlier)
    _, control = run(work, disc, sync, start, start+3, "", start+8)
    require(control == later, "background and synchronous saves differ")
    recovery(work, disc, base, start)
    print(f"PASS F5 at {start+5}, exit flush, F8 in a new process, newer card retained, "
          f"backup exact, {len(control)} bytes match synchronous control, damaged copy recovered")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--disc", required=True, type=Path)
    parser.add_argument("--frame", type=int, default=4790, help="frame of WORK/qa/rolling.state")
    args = parser.parse_args()
    check(args.work.resolve(), args.disc.resolve(), args.frame)
