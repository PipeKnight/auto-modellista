"""Verify the Steam entry point in a disposable Linux checkout using an original test program."""
import argparse
import ctypes
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile

from synthetic_disc import am, image


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", action="store_true")
    args = parser.parse_args()
    root = am.ROOT
    launcher = root / "play.sh"
    local = am.LOCAL
    local.mkdir(parents=True, exist_ok=True)
    profile = local / "steam.txt"
    if profile.exists():
        parser.error("Use a disposable checkout without a remembered disc")
    folder = Path(tempfile.mkdtemp(prefix="Steam [QA] ", dir=local))
    disc = folder / "test disc.iso"
    disc.write_bytes(image(am.PAL))
    checksum = hashlib.sha256(am.identify(disc)[1]).hexdigest()
    work = local / f"{am.PAL}-{checksum[:16]}"
    mode = "container" if args.container else "native"
    build = work / (("build-container" if args.container else "build") + am.BUILD_SUFFIX)
    for expected in ("EE drained, VU drained", "Verified warm cache"):
        log = subprocess.check_output(["python3", "-B", root / "am.py", "prepare", "--" + mode, disc],
                                      text=True, cwd=folder)
        if expected not in log or (work / "player").exists():
            raise RuntimeError("Unexpected preparation result: " + log)
        print("PASS " + expected, flush=True)
    pad = folder / "pad.txt"
    pad.write_text("0 plug 0\n2 button 0 back 7\n3 button 0 start 5\n30 button 0 b 4\n")
    env = dict(os.environ, SDL_AUDIODRIVER="dummy", SDL_VIDEODRIVER="dummy", PS2_SDL_RENDERER="1",
               PS2_PAD_SCRIPT=str(pad), PS2_GS="software", PS2_ONE_THREAD="1", PS2_NO_LOG_COPY="1")
    tail = ["--fullscreen", "--scale", "3", "--", "--no-record", "--frames", "15"]

    def launch(first):
        prefix = ["--" + mode, disc] if first else []
        with subprocess.Popen([launcher, *prefix, *tail], env=env, cwd=folder, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True) as proc:
            output = ""
            for line in proc.stdout:
                output += line
                if first and line.startswith("SLES_511.91:"):
                    blocked = subprocess.run([launcher, disc, *tail], env=env, cwd=folder,
                                             capture_output=True, text=True, timeout=30)
                    if not blocked.returncode or "already preparing or running" not in blocked.stderr:
                        raise RuntimeError(f"Second session was not blocked: {blocked}")
            print(output, flush=True)
            if proc.wait():
                raise RuntimeError("Linux entry point failed")
        for expected in ("started fullscreen", "PS2_SCALE=3", "the quick menu opens (Select + Start",
                         "the quick menu closes", "stopped after 15 frames", "[window] closed",
                         str(work / "player/memorycard.ps2")):
            if expected not in output:
                raise RuntimeError("Missing: " + expected)
        if profile.read_text() != mode + "\n" + str(disc):
            raise RuntimeError("Did not remember the selected image or toolchain")
        return (build / "ps2run").stat().st_mtime_ns

    if launch(True) != launch(False):
        raise RuntimeError("Unmodified runner was rebuilt")
    if args.container:
        recipe = root / "scripts/linux/Containerfile"
        tag = "localhost/auto-modellista-builder:" + hashlib.sha256(recipe.read_bytes()).hexdigest()[:16]
        cache = work / ("live-container" + am.BUILD_SUFFIX)
        for subdir in ("ee", "vu"):
            source = cache / subdir / "live test.cpp"
            source.write_text('extern "C" int probe() { return 73; }\n')
            library = folder / (subdir + ".so")
            built = source.with_suffix(".so")
            subprocess.run([root / "scripts/linux/live-compiler.sh", "-shared", "-fPIC", source, "-o", built],
                           check=True, env=dict(env, AM_LIVE_CACHE=str(cache), AM_BUILDER_IMAGE=tag))
            built.rename(library)
            if ctypes.CDLL(str(library)).probe() != 73:
                raise RuntimeError("Compiler output could not run on the host")
    print(f"PASS {mode}: lock, fullscreen 3x, quick menu, profile, disc reuse and relaunch")


if __name__ == "__main__":
    main()
