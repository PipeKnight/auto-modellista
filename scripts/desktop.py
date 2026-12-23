#!/usr/bin/env python3
"""Common package CLI for AppRun and the Apple Silicon launcher."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def install(source, data):
    # AppImage mount paths change every time. Keep CMake's source path stable
    # and avoid touching unchanged files, including across package upgrades.
    import fcntl
    data.mkdir(parents=True, exist_ok=True)
    lock = (data / "package.lock").open("a+b")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        sys.exit("Auto Modellista is already preparing or running")
    root = data / "application"
    for path in source.rglob("*"):
        if not path.is_file():
            continue
        dest = root / path.relative_to(source)
        if dest.is_file() and dest.read_bytes() == path.read_bytes() and (
                bool(dest.stat().st_mode & 0o111) == bool(path.stat().st_mode & 0o111)):
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
            copy = Path(tmp) / path.name
            shutil.copyfile(path, copy)
            copy.chmod(0o755 if path.stat().st_mode & 0o111 else 0o644)
            copy.replace(dest)
    return root, lock


def pick():
    if shutil.which("zenity"):
        cmd = ["zenity", "--file-selection", "--title=Select your Auto Modellista ISO or ZIP"]
    elif shutil.which("kdialog"):
        cmd = ["kdialog", "--getopenfilename", str(Path.home()), "*.iso *.ISO *.zip *.ZIP"]
    else:
        sys.exit("Pass --disc PATH or install zenity or kdialog to select your ISO.")
    result = subprocess.run(cmd, text=True, stdout=subprocess.PIPE)
    if result.returncode or not result.stdout.strip():
        sys.exit(0)
    return Path(result.stdout.rstrip("\n"))


def main():
    here = Path(__file__).resolve().parent
    mac = sys.platform == "darwin"
    default = (Path(os.environ["AM_WORK_DIR"]) if mac else
               Path(os.getenv("XDG_DATA_HOME") or Path.home() / ".local/share") / "auto-modellista")
    parser = argparse.ArgumentParser(description="Auto Modellista — prepare or play your PS2 disc locally")
    parser.add_argument("--version", action="store_true")
    parser.add_argument("image", nargs="?", type=Path)
    parser.add_argument("--disc", type=Path)
    parser.add_argument("--data-dir", type=Path, default=os.getenv("RECOMPLAUNCHER_DATA") or default)
    action = parser.add_mutually_exclusive_group()
    for key, value in (("prepare", "prepare"), ("direct", "play"), ("inspect-disc", "inspect")):
        action.add_argument("--" + key, dest="action", action="store_const", const=value)
    parser.add_argument("--frame-limit", type=int)
    parser.add_argument("--render-scale", choices=("auto", "1", "2", "3", "4"))
    parser.add_argument("--aspect", choices=("auto", "4:3", "16:9", "16:10", "21:9", "32:9"))
    parser.add_argument("--controller-layout", choices=("classic", "racing-triggers", "wheel"))
    parser.add_argument("--wheel-ffb")
    flags = ["low-spec", "fullscreen", "windowed", "headless", "mouse", "ally", "pal-480p", "wheel-invert"]
    if not mac:
        flags.extend(["container", "native"])
    for key in flags:
        parser.add_argument("--" + key, action="store_true")
    args = parser.parse_args()
    if args.version:
        print("Auto Modellista " + (here / "VERSION").read_text().strip())
        return 0
    if args.disc and args.image:
        parser.error("Choose one disc")
    data = args.data_dir.expanduser().resolve()
    if mac:
        root = here.parent
        os.environ["AM_WORK_DIR"] = str(data)
        work = data
    else:
        root, lock = install(here / "source", data)
        work = root / "local/linux"
        os.environ.pop("LD_PRELOAD", None)
    disc = args.disc or args.image
    if not disc and (work / "disc.txt").is_file():
        disc = Path((work / "disc.txt").read_text(encoding="utf-8"))
    if not disc or not disc.is_file():
        if args.action or args.disc or args.image:
            parser.error("Choose a readable ISO or single-disc ZIP with --disc")
        disc = pick()
    cmd = [sys.executable, "-I", "-B", root / "am.py", args.action or "play", disc.resolve(), "--remember"]
    cmd.extend("--" + flag for flag in flags if getattr(args, flag.replace("-", "_")))
    if args.controller_layout == "racing-triggers":
        cmd.extend(["--racing", "--progressive"])
    elif args.controller_layout == "wheel":
        cmd.append("--wheel")
    for key, value in (("--aspect", args.aspect), ("--scale", args.render_scale), ("--wheel-ffb", args.wheel_ffb)):
        if value:
            cmd.extend([key, value])
    if args.frame_limit is not None:
        if args.frame_limit <= 0:
            parser.error("Expected a positive frame limit")
        cmd.extend(["--", "--frames", str(args.frame_limit)])
    return subprocess.call(cmd)


if __name__ == "__main__":
    sys.exit(main())
