"""Verify first sectors delivered to the game against the original ISO (private)."""
import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from synthetic_disc import am


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--disc", type=Path, required=True)
    args = parser.parse_args()
    iso = args.disc.resolve(strict=True)
    work = args.work.resolve(strict=True)
    serial, elf = am.identify(iso)
    variant = am.layout(serial, elf)
    if variant == "generic" or (work / serial).read_bytes() != elf:
        parser.error("Use a matching, supported ps2nr build")
    frames, presses = am.warmup.ROUTES[variant]
    profile = Path(tempfile.mkdtemp(prefix="assets [QA] ", dir=work))
    print(variant, profile, flush=True)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("AM_", "PS2_", "SDL_"))}
    compiler = shutil.which(os.environ.get("CXX", "clang++"))
    if not compiler:
        parser.error("Set CXX to Clang")
    env.update(PS2_EE_LIVE_DRAIN="1", PS2_VU_LIVE_DRAIN="1", PS2_GS="cpu", PS2_TRACE_DISC="assets",
               PS2_EE_LIVE=str(profile / "ee"), PS2_VU_LIVE=str(profile / "vu"),
               PS2_EE_CXX=compiler, PS2_VU_CXX=compiler, PS2_VU_LIVE_JOBS="1", PS2_EE_LIVE_JOBS="1",
               PS2_VU_LIVE_PRIORITY="normal")
    # A same-named loose file must not shadow the disc data.
    (profile / "AFS00.AFS").write_bytes(b"unexpected" * 2048)
    log = profile / "run.log"
    with log.open("xb") as stream:
        subprocess.run([work / ("build" + am.BUILD_SUFFIX) / ("ps2run" + am.EXE), work / serial, "--disc", iso,
                        "--game-dir", profile, "--quick-dir", profile, "--memcard", profile / "fresh.ps2",
                        "--no-record", "--frames", str(frames), *(x for p in presses for x in ("--press", p))],
                       cwd=profile, env=env, stdout=stream, stderr=stream, timeout=1200, check=True)
    text = log.read_text(errors="replace")
    if (f"stopped after {frames} frames" not in text or "timed out draining pending translations" in text
            or "[crash]" in text or "short read:" in text):
        raise RuntimeError(f"Incomplete run; see {log}")
    disc = am.disc.Image(iso)
    seen = set()
    sectors = set()
    try:
        archives = [(name, lba, lba + size // 2048) for name, _, lba, size in disc.files()
                    if name.upper().endswith(".AFS")]
        for lba, count, actual in re.findall(r"\[asset\] sector (\d+) count (\d+) first-fnv1a ([0-9a-f]+)", text):
            lba = int(lba)
            if (lba + int(count)) * 2048 > disc.size:
                raise RuntimeError("Read outside the selected image")
            data = disc.read(lba, 1)
            checksum = 0xcbf29ce484222325
            for byte in data:
                checksum = ((checksum ^ byte) * 0x100000001b3) & 0xffffffffffffffff
            if len(data) != 2048 or int(actual, 16) != checksum:
                raise RuntimeError(f"Unexpected data at sector {lba}")
            sectors.add(lba)
            if any(data):
                seen.update(name for name, start, end in archives if start < lba < end)
    finally:
        disc.file.close()
    if not seen or "AFS00.AFS" not in seen:
        raise RuntimeError("No AFS00 payload observed")
    print(f"PASS {frames} frames, {len(sectors)} distinct first sectors, nonempty payloads in {sorted(seen)}")


if __name__ == "__main__":
    main()
