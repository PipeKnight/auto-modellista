"""Verify a ps2nr runner's warmup, repair and relaunch with no player data."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch

from synthetic_disc import am
import warmup


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--disc", type=Path, required=True)
    parser.add_argument("--runner", type=Path)
    parser.add_argument("--cxx", default=os.environ.get("CXX", "clang++"))
    args = parser.parse_args()
    iso = args.disc.resolve(strict=True)
    serial, elf = am.identify(iso)
    variant = am.layout(serial, elf)
    original = args.work.resolve(strict=True)
    if (original / serial).read_bytes() != elf:
        parser.error("Prepared runner does not match the disc")
    runner = args.runner.resolve(strict=True) if args.runner else original / ("build" + am.BUILD_SUFFIX) / ("ps2run" + am.EXE)
    if not shutil.which(args.cxx):
        parser.error("Pass --cxx with the path to clang++")
    compiler = Path(shutil.which(args.cxx)).absolute()
    work = Path(tempfile.mkdtemp(prefix="warm [QA] ", dir=original))
    print(variant, work, flush=True)
    boot = work / serial
    boot.write_bytes(elf)
    record = work / "easy-setup.json"
    log = work / "easy-setup.log"
    player = work / "player"
    player.mkdir()
    for name in ("memorycard.ps2", "garage-progress.bin", "graphics.ini", "slot.state"):
        (player / name).write_bytes(os.urandom(96))

    def snapshot():
        return {p.name: (p.stat().st_mtime_ns, p.read_bytes()) for p in player.iterdir()}

    before = snapshot()
    os.environ.update(PS2_DUMP=str(player / "memorycard.ps2"), AM_PROFILE_PATH=str(player / "garage-progress.bin"),
                      PS2_ENHANCED_SETTINGS=str(player / "graphics.ini"), PS2_THREADS="1")

    def prepare(cxx=compiler):
        with warmup.session_lock(work):
            warmup.prepare(work, runner, boot, iso, variant, cxx, {})
        if snapshot() != before:
            raise RuntimeError("Warmup touched the player profile")

    with warmup.session_lock(work):
        blocked = subprocess.run([sys.executable, "-B", "-c",
                                  "import am,sys; am.warmup.session_lock(am.Path(sys.argv[1]))", work],
                                 cwd=am.ROOT, capture_output=True, timeout=30)
        if not blocked.returncode or b"already preparing or running" not in blocked.stderr:
            raise RuntimeError("Second session was not blocked")
    print("PASS second process rejected", flush=True)
    if variant == "us":
        try:
            prepare(Path(sys.executable))
        except ValueError:
            if record.exists() or "missing code at 0x00644890" not in log.read_text(errors="replace"):
                raise
            log.rename(work / "failed-compiler.log")
        else:
            raise RuntimeError("Failed compiler reported success")
        print("PASS early stop rejected after failed compiler", flush=True)

    # Interrupt the real run on its first output, before it can finish.
    def interrupt(lines, stream, end):
        stream.write(next(lines))
        raise KeyboardInterrupt

    with patch.object(warmup, "forward_progress", interrupt):
        try:
            prepare()
        except KeyboardInterrupt:
            if record.exists() or list(work.glob("setup-*")) or snapshot() != before:
                raise RuntimeError("Interrupted run left completed or private data")
        else:
            raise RuntimeError("Interrupted setup unexpectedly succeeded")
    log.rename(work / "interrupted.log")
    prepare()
    shutil.copyfile(log, work / "cold.log")
    state = json.loads(record.read_text())
    print("PASS interrupted, retried and built", sorted(state["files"]), flush=True)
    for key in ("iso", "boot", "runner", "compiler", "builder", "presses", "rtc"):
        if warmup.current(record, dict(state["identity"], **{key: "changed"})):
            raise RuntimeError(f"Ignored changed {key}")
    times = (record.stat().st_mtime_ns, log.stat().st_mtime_ns)
    prepare()
    if times != (record.stat().st_mtime_ns, log.stat().st_mtime_ns):
        raise RuntimeError("Rebuilt a valid cache")
    print("PASS verified cache reuse and identity", flush=True)

    def launch(folder, cache, marker_only=False):
        folder.mkdir()
        env = {k: v for k, v in os.environ.items() if not k.startswith(("AM_", "PS2_", "SDL_"))}
        env.update(PS2_EE_LIVE_DRAIN="1", PS2_VU_LIVE_DRAIN="1", PS2_EE_LIVE_QUICK="off",
                   PS2_GS="software", PS2_VU_CXX=str(compiler), PS2_EE_CXX=str(compiler),
                   PS2_EE_LIVE=str(cache / "ee"), PS2_VU_LIVE=str(cache / "vu"),
                   PS2_VU_LIVE_JOBS="1", PS2_EE_LIVE_JOBS="1", PS2_VU_LIVE_DELAY_MS="600000",
                   PS2_VU_LIVE_PRIORITY="normal")
        frames = 310 if marker_only else state["identity"]["frames"]
        cmd = [runner, boot, "--disc", iso, "--no-record", "--rtc", str(state["identity"]["rtc"]),
               "--frames", str(frames),
               "--memcard", folder / "test.ps2", "--game-dir", folder, "--quick-dir", folder]
        for key in state["identity"]["presses"]:
            cmd.extend(["--press", key])
        output = folder / "play.log"
        with output.open("xb") as stream:
            subprocess.run(cmd, env=env, cwd=folder, stdout=stream, stderr=stream, timeout=1800, check=True)
        text = output.read_text(errors="replace")
        stop = f"[ee] stopped after {frames} frames,"
        if not marker_only:
            stop, = (s for s in log.read_text(errors="replace").splitlines() if s.startswith("[ee] stopped"))
        if stop not in text or "timed out draining pending translations" in text or "[crash]" in text:
            raise RuntimeError("Cold/warm stop mismatch")
        return text

    text = launch(work / "warm", work)
    if "no translated code at" in text or "new vector programs compiled" in text:
        raise RuntimeError("Warm launch compiled again")
    print("PASS warm runner reached the same frame and cycle without translation", flush=True)
    if variant == "us":
        marker, = (work / "ee").glob("*-whole-00640000_2B6DF8A5.mark")
        library = marker.parent / marker.read_text().split()[1]
        library.unlink()
        if warmup.current(record, state["identity"]):
            raise RuntimeError("Accepted missing library")
        stale = work / "stale"
        (stale / "ee").mkdir(parents=True)
        shutil.copy2(marker, stale / "ee")
        text = launch(stale / "run", stale, marker_only=True)
        if "10980 instructions" not in text or "made with the normal flags" not in text:
            raise RuntimeError("Missing library's marker suppressed full translation")
        print("PASS stale marker did not suppress the full EE translation", flush=True)
        prepare()
        if not (marker.parent / marker.read_text().split()[1]).is_file():
            raise RuntimeError("Missing library was not restored")
        print("PASS missing library repaired", flush=True)
    state = json.loads(record.read_text())
    files = [work / name for name in state["files"] if not name.endswith(".mark")]
    if files:
        stale = files[-1].with_name("12345678-setup9999" + files[-1].suffix)
        stale.write_bytes(b"obsolete batch")
        files[-1].write_bytes(b"damaged")
    else:
        record.write_text("{")
    prepare()
    if files and stale.exists():
        raise RuntimeError("Retained obsolete setup library")
    text = launch(work / "repaired", work)
    if "no translated code at" in text or "new vector programs compiled" in text or snapshot() != before:
        raise RuntimeError("Repair failed")
    print("PASS damaged cache repaired; player files unchanged")


if __name__ == "__main__":
    main()
