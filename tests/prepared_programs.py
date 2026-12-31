"""Did the setup bring every translated program along? One missing program is one too many: it runs 30 to 55 % slower until it is compiled.

    python tests/prepared_programs.py LOG FOLDER [--programs N]

LOG: what the finished installation wrote while it played with --frames and PS2_FRAME_LOG=FILE. FOLDER: the installation, with vu/ and, where the game uses it, ee/.
N: how many vector programs the setup makes for this disc."""
import argparse
from pathlib import Path
import re

LIBRARIES = (".so", ".dll", ".dylib")
LOADED = re.compile(r"^\[vu-live [^]]*\] loaded (\d+) compiled vector programs from (\d+) files in ", re.M)


def problems(log, folder, expected=None):
    found, vectors = [], [p for p in (folder / "vu").glob("*") if p.suffix in LIBRARIES]
    loaded = LOADED.findall(log)
    if len(loaded) != 1:
        found.append("the run did not say once how many vector programs it loaded")
    else:
        programs, files = map(int, loaded[0])
        if files != len(vectors):
            found.append(f"{files} vector libraries loaded, {len(vectors)} are there")
        if expected is not None and programs != expected:
            found.append(f"{programs} of {expected} vector programs loaded")
    if not re.search(r"^\[ee\] stopped after \d+ frames, \d+ cycles: frame limit reached", log, re.M):
        found.append("the run did not reach its end")
    calls = re.findall(r"^\[vu1\] (\d+) interpreted calls at exit", log, re.M)
    if not calls:
        found.append("missing programs were not counted (PS2_FRAME_LOG)")
    elif sum(map(int, calls)):
        found.append(f"{calls[0]} calls of vector programs that were not there")
    late = sum(map(int, re.findall(r"\] (\d+) new vector programs compiled in ", log)))
    if late:
        found.append(f"{late} vector programs compiled during play")
    for text in ("translating it now", "translating them now", "made again with the normal flags", "making it again with the normal flags",
                 "making them again with the normal flags"):
        if text in log:
            found.append(f"code of the main processor during play: {text}")
    quick = [p.name for p in (folder / "ee").glob("*") if p.suffix in LIBRARIES and "q" in p.stem[9:]]
    if quick:  # built without optimisation, 4 to 5 % slower
        found.append(f"{len(quick)} quick translations left: {quick[0]}")
    return found


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("log", type=Path)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--programs", type=int)
    args = parser.parse_args()
    wrong = problems(args.log.read_text(errors="replace"), args.folder, args.programs)
    for line in wrong:
        print("MISSING:", line)
    if not wrong:
        print("Every program was there")
    raise SystemExit(bool(wrong))
