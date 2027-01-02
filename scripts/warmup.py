"""Prepare boot-time live translations without opening the player's profile."""
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import tempfile


# A private warmup replay must see the same guest clock even on a later repair.
REPLAY_EPOCH = 1797984000

# Decline card creation and reach Arcade. The prompts alone never queue
# vector programs. Unknown revisions get a boot check without scripted input.
ROUTES = {
    "us": (2100, ("150:cross:6", "1280:start:6", "1450:start:6", "1640:start:6",
                  "1800:cross:6", "1960:cross:6")),
    "pal": (2250, ("160:cross:6", "310:down:6", "335:cross:6", "410:cross:6",
                   "1450:start:6", "1600:start:6", "1760:start:6", "1940:cross:6", "2100:cross:6")),
    "generic": (15, ()),
}


def preparation_route(variant):
    frames, presses = ROUTES[variant]
    if variant == "generic":
        return frames, presses
    # The menus do not exercise the racing VU programs. Continue with the
    # default car and automatic transmission, then accelerate on Suzuka.
    us = variant == "us"
    start, end = (4401, 5010) if us else (4351, 5260)
    select = tuple(f"{i}:cross:6" for i in range(2120 if us else 2260, start, 160))
    # The US straight alone misses a VU program used on the first brake.
    drive = ("4401:cross:349", "4750:square:13", "4763:cross:247") if us else (f"{start}:cross:{end-start}",)
    return end, (*presses, *select, *drive)


def reached_race(text, end):
    # PS2_TRACK follows the player object, which can move between boots.
    speeds = [struct.unpack(">f", bytes.fromhex(word))[0] for frame, word in
              re.findall(r"^\[track\] frame (\d+) [0-9A-F]{8} ([0-9A-F]{8})$", text, re.M)
              if end-240 <= int(frame) <= end]
    return sum(30 < speed < 400 for speed in speeds) >= 60


def reporting():
    """True in a setup step whose launcher shows "progress PART TEXT" lines."""
    return os.getenv("AM_PROGRESS") == "1"


def progress(part, text):
    if reporting():
        part_text = "1.0" if part == 1 else f"{part:.3f}"  # tests/package_entry.py waits for the last one
        print(f"progress {part_text} {text}", flush=True)


def forward_progress(lines, stream, end):
    # Keep raw output private and forward short milestones to the launcher.
    compiled = 0
    reached = 0
    shown = 0.55
    finishing = False
    for line in lines:
        stream.write(line)
        # Late in the route no new program may be found for minutes. The log names the picture it has reached.
        frame = re.match(rb"\[(?:track\] frame |ee-live \+[\d.]+s f)(\d+)", line)
        if frame and not finishing and int(frame[1]) >= reached + 100:
            reached = int(frame[1])
            shown = max(shown, 0.55 + 0.40 * min(reached / end, 1))
            progress(shown, f"Preparing the first race, picture {reached} of {end}")
        batch = re.search(rb"\[vu-live [^]]+\] (\d+) new vector programs compiled", line)
        if batch:
            compiled += int(batch[1])
            print(f"[setup] Compiled {compiled} vector programs...", flush=True)
            if not finishing:
                shown = max(shown, 0.55 + 0.35 * min(compiled / 340, 1))
                progress(shown, f"Compiled {compiled} vector programs")
            else:  # minutes, when most of the programs come from the boot program
                progress(0.96, f"Finishing background compilation, {compiled} vector programs so far")
        elif line.startswith(b"[ee] stopped after ") and b"frame limit reached" in line:
            print("[setup] Finishing background compilation...", flush=True)
            finishing = True
            progress(0.96, "Finishing background compilation")


def run_warmup(cmd, stage, env, log, end):
    with log.open("wb") as stream, subprocess.Popen(
            cmd, cwd=stage, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as proc:
        try:
            forward_progress(proc.stdout, stream, end)
            return proc.wait()
        except BaseException:
            proc.kill()
            raise


def session_lock(local):
    local.mkdir(parents=True, exist_ok=True)
    session = (local / "session.lock").open("a+b")
    try:
        if os.name == "nt":
            import msvcrt
            session.seek(0)
            msvcrt.locking(session.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(session, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as error:
        session.close()
        raise ValueError("Auto Modellista is already preparing or running") from error
    return session


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(4 << 20):
            digest.update(chunk)
    return digest.hexdigest()


def compiler_identity(cxx):
    # LLVM-MinGW's clang++.exe is only a target selector. Two versions
    # can ship the same wrapper while changing the compiler behind it.
    path = Path(cxx)
    if path.name.lower() not in ("clang.exe", "clang++.exe"):
        return sha256(path)
    tools = {path, *(p for p in path.parent.iterdir() if re.fullmatch(
        r"clang-\d+\.exe|libLLVM(?:-\d+)?\.dll|libclang-cpp(?:-\d+)?\.dll|ld\.lld\.exe", p.name, re.I))}
    return {p.name: sha256(p) for p in sorted(tools)}


def complete(files, variant):
    if variant != "generic" and not any(name.startswith("vu/") for name in files):
        return False
    return True  # no "ee": the setup translates the program modules of the American disc together with the boot program (modules.py)


def current(record, identity):
    try:
        state = json.loads(record.read_text(encoding="utf-8"))
        if state["identity"] != identity or not isinstance(state["files"], dict):
            return False
        files = state["files"]
        if not complete(files, identity["layout"]):
            return False
        if state["inventory"] != hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest():
            return False
        return all(re.fullmatch(r"(ee|vu)/[0-9a-f]{8}-[\w-]+\.(dll|so|dylib|mark)", name)
                   and sha256(record.parent / name) == digest for name, digest in files.items())
    except (OSError, KeyError, TypeError, ValueError):
        return False


def publish(stage, work, variant):
    # Keep unrelated translations from gameplay. Reserve stable names for
    # setup's libraries so repeated repairs cannot accumulate duplicates.
    outputs = {}
    for unit in ("ee", "vu"):
        libraries = {}
        for path in sorted((stage / unit).iterdir()):
            if path.suffix not in (".dll", ".so", ".dylib"):
                continue
            # The loader reads the quick and whole-image flags from the filename.
            rank = "".join(flag for flag in "qw" if flag in path.stem[9:])
            name = f"{path.name[:8]}-setup{len(libraries):04d}{rank}{path.suffix}"
            libraries[path.name] = name
            outputs[f"{unit}/{name}"] = path
        for marker in (stage / unit).glob("*.mark"):
            kind, library = marker.read_text().split()
            if kind != "whole" or library not in libraries:
                raise ValueError("Incomplete live translation: " + marker.name)
            marker.write_text("whole " + libraries[library] + "\n")
            outputs[f"{unit}/{marker.name}"] = marker
    if not complete(outputs, variant):
        raise ValueError(f"Missing boot-time translations; see {work / 'easy-setup.log'}")
    files = {name: sha256(path) for name, path in outputs.items()}
    for name, path in outputs.items():
        dest = work / name
        dest.parent.mkdir(exist_ok=True)
        path.replace(dest)
    return files


def prepare(work, runner, boot, iso, variant, cxx, compiler_env):
    frames, presses = preparation_route(variant)
    record = work / "easy-setup.json"
    print("[setup] Checking disc and build...", flush=True)
    identity = dict(version=5, layout=variant, frames=frames, rtc=REPLAY_EPOCH, presses=list(presses), iso=sha256(iso), boot=sha256(boot),
                    runner=sha256(runner), compiler=compiler_identity(cxx), builder=compiler_env.get("AM_BUILDER_IMAGE"))
    if current(record, identity):
        print("[setup] Verified warm cache", flush=True)
        return
    record.unlink(missing_ok=True)
    print(f"[setup] Warming up {frames} frames in a temporary profile...", flush=True)
    with tempfile.TemporaryDirectory(prefix="setup-", dir=work) as folder:
        stage = Path(folder)
        for name in ("ee", "vu", "profile"):
            (stage / name).mkdir()
        data = stage / "profile"
        # Do not inherit recording, state, profile, crash or controller overrides.
        env = {k: v for k, v in os.environ.items() if not k.startswith(("PS2_", "AM_", "SDL_"))}
        env.update(compiler_env)
        env.update(PS2_VU_LIVE_DRAIN="1", PS2_EE_LIVE_DRAIN="1", PS2_EE_LIVE_DRAIN_SECONDS="1800", PS2_EE_LIVE_QUICK="off",
                   AM_LIVE_CACHE=str(stage), PS2_GS="cpu",
                   PS2_VU_CXX=str(cxx), PS2_EE_CXX=str(cxx), PS2_EE_LIVE=str(stage / "ee"),
                   PS2_VU_LIVE=str(stage / "vu"), PS2_ENHANCED_SETTINGS=str(data / "graphics.ini"),
                   PS2_VU_LIVE_JOBS="1", PS2_EE_LIVE_JOBS="2", PS2_VU_LIVE_PRIORITY="normal",
                   PS2_NO_LOG_COPY="1",
                   # All vector programs in the boot program, so that no other course or mode has to compile one. The race brings along what a
                   # search cannot see: Rumble Racing has three programs of that kind.
                   PS2_VU_PREPARE="boot")
        if variant != "generic":
            env["PS2_TRACK"] = "@53f170+17c,4" if variant == "us" else "@5105c0+17c,4"
        flags = [arg for key in presses for arg in ("--press", key)]
        cmd = [runner, boot, "--disc", iso, "--game-dir", data, "--memcard", data / "scratch.ps2",
               "--quick-dir", data, "--no-record", "--rtc", str(REPLAY_EPOCH), "--frames", str(frames), *flags]
        log = work / "easy-setup.log"
        code = run_warmup(cmd, stage, env, log, frames)
        text = log.read_text(errors="replace")
        # VU drain failures set the process status. EE drain timeouts are logged.
        if (code or "[crash]" in text or "timed out draining pending translations" in text or
                "could not write the whole image marker" in text or
                "setup did not finish compiling" in text or
                not re.search(rf"stopped after {frames} frames, \d+ cycles: frame limit reached", text)):
            raise ValueError(f"Disc warmup failed ({code}); see {log}")
        if variant != "generic" and not reached_race(text, frames):
            raise ValueError(f"Disc warmup did not reach the race; see {log}")
        files = publish(stage, work, variant)
        state = {"identity": identity, "files": files,
                 "inventory": hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()}
        pending = stage / record.name
        pending.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
        # A previous run may have divided VU programs into more batches.
        for unit in ("ee", "vu"):
            for path in (work / unit).glob("????????-setup*"):
                if (re.fullmatch(r"[0-9a-fA-F]{8}-setup\d{4}q?w?\.(dll|so|dylib)", path.name)
                        and f"{unit}/{path.name}" not in files):
                    path.unlink()
        if any(sha256(work / name) != digest for name, digest in files.items()):
            raise ValueError(f"Could not verify warmup results; see {log}")
        pending.replace(record)
        print(f"[setup] EE drained, VU drained; {len(files)} cache files verified", flush=True)
