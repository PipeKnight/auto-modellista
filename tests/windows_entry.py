"""Install and exercise a game-free Windows EXE in a private folder."""
import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import zipfile

from synthetic_disc import am, image
from wheel_race import CALIBRATED, calibration_steps, check_calibration, released_file, script_text


def mark(program, wanted=True):
    """The mark that Windows gives a file from a browser."""
    if os.name == "nt":
        stream = f"{program}:Zone.Identifier"
        if wanted:
            with open(stream, "w") as file:
                file.write("[ZoneTransfer]\nZoneId=3\n")
        elif os.path.exists(stream):
            os.remove(stream)


def explain_hang(data):
    """Where a start stands that does not end: both logs, the processes, and what each thread of the game waits for."""
    def show(title, cmd):
        print(f"--- {title}", flush=True)
        try:
            text = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60).stdout.decode(errors="replace")
        except (OSError, subprocess.TimeoutExpired) as error:
            text = str(error)
        print(text[-20000:], flush=True)
        return text

    games = sorted((data / "local").rglob("ps2run_*.log"), key=lambda p: p.stat().st_mtime_ns)
    for path in [data / "launcher.log", *games[-1:]]:
        print(f"--- {path.name}", flush=True)
        if path.is_file():
            print(path.read_text(encoding="utf-8", errors="replace")[-6000:], flush=True)
    query = ("Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'AutoModellista|am\\.py|ps2run|clang|lld' } | "
             "ForEach-Object { '{0} (child of {1}) {2}' -f $_.ProcessId, $_.ParentProcessId, $_.CommandLine }")
    found = show("processes", ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", query])
    debugger = data / "local/portable/llvm-mingw/bin/lldb.exe"
    for number in re.findall(r"^(\d+) \(child of \d+\) \"?[^\"\r\n]*ps2run\.exe", found, re.M)[:1]:
        show("threads of the game", [debugger, "--batch", "-p", number, "-o", "thread backtrace all", "-o", "detach"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exe", type=Path)
    parser.add_argument("--update", type=Path, help="another launcher version")
    parser.add_argument("--parent", type=Path, default=am.ROOT / "local")
    parser.add_argument("--tools", type=Path, help="copy an already verified portable toolchain for a repeat test")
    args = parser.parse_args()
    base = Path(tempfile.mkdtemp(prefix="AM [QA] ", dir=args.parent.resolve()))
    print(base, flush=True)
    install = base / "Game"
    target = install / "AutoModellista.exe"
    link = base / "Play.lnk"
    data = install / "AutoModellistaData"
    log = data / "launcher.log"
    remembered = data / "local/windows/disc.txt"
    env = {k: v for k, v in os.environ.items() if not k.startswith(("SDL_", "PS2_", "RECOMPLAUNCHER_"))}
    env.update(SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", PS2_SDL_RENDERER="1",
               PS2_ONE_THREAD="1", PS2_GS="software", PS2_PAD_LOG="1", PS2_NO_LOG_COPY="1")

    def run(*cmd, fail=False, limit=150):
        # Into files: a pipe stays open for as long as any grandchild lives, and a hang would then have no end.
        with (base / "out.txt").open("wb") as out, (base / "err.txt").open("wb") as err:
            process = subprocess.Popen(cmd, cwd=base, stdin=subprocess.DEVNULL, stdout=out, stderr=err, env=env)
            try:
                code = process.wait(limit)
            except subprocess.TimeoutExpired:
                explain_hang(data)
                process.kill()  # Windows ends the game with the launcher, see Launcher.cs
                raise RuntimeError(f"{cmd}: still running after {limit} s")
        if bool(code) != fail:
            if log.is_file():
                print(log.read_text(errors="replace")[-2400:])
            raise RuntimeError(f"{cmd}: {code} {(base / 'out.txt').read_bytes()[-300:]} {(base / 'err.txt').read_bytes()[-600:]}")

    def deploy(exe):
        setup = exe.resolve().with_name("AutoModellista-Setup.exe")
        run(setup, "--install", install, "--shortcut", link)
        if exe.read_bytes() != target.read_bytes() or not link.exists():
            raise RuntimeError("Installer did not copy the portable launcher or write the shortcut")

    def read(name, *markers):
        text = log.read_text(encoding="utf-8", errors="replace")
        (base / (name + ".log")).write_bytes(log.read_bytes())
        for marker in markers:
            if marker not in text:
                raise RuntimeError(f"{name}: missing {marker}, see {log}")
        return text

    deploy(args.exe)
    for bad in ("0", "5", "2x"):
        run(target, "--direct", "--render-scale", bad, fail=True)
    if args.tools:
        shutil.copytree(args.tools, data / "local/portable")
    invalid = base / "wrong.iso"
    invalid.write_bytes(image("SLXX_111.11"))
    run(target, "--inspect-disc", "--disc", invalid, fail=True)
    read("wrong", "unrecognized boot file")
    if remembered.exists():
        raise RuntimeError("Rejected disc remembered")
    archive = base / "test disc.zip"
    with zipfile.ZipFile(archive, "x", zipfile.ZIP_DEFLATED) as out:
        out.writestr("nested/game [test].iso", image(am.PAL))
    mark(target)  # the first setup has to work with a program that a browser saved
    run(target, "--disc", archive, "--prepare", limit=2400)  # downloads the tools and compiles
    read("prepare", "SLES_511.91: layout=generic", "[setup] EE drained, VU drained")
    iso = Path(remembered.read_text(encoding="utf-8"))
    if iso.read_bytes() != image(am.PAL):
        raise RuntimeError("Wrong imported disc")
    work, = (data / "local/windows").glob("SLES_511.91-*")
    runner = work / ("build" + am.BUILD_SUFFIX) / "ps2run.exe"
    stamp = runner.stat().st_mtime_ns
    if (work / "player").exists():
        raise RuntimeError("Preparation created a player profile")
    run(target, "--prepare")
    read("warm", "[setup] Verified warm cache")
    print("PASS install, rejected disc, ZIP, local preparation", flush=True)
    script = base / "keyboard.txt"
    script.write_text("0 plug 0\n2 key 0 W 4\n2 key 0 A 4\n8 key 0 S 4\n8 key 0 D 4\n"
                      "14 key 0 Space 3\n18 key 0 C 3\n22 key 0 F11 2\n"
                      + "".join(f"{n} motion 0 400 0\n" for n in range(26, 42))
                      + "46 key 0 F5 2\n54 key 0 F8 2\n65 key 0 F1 2\n84 key 0 F1 2\n"
                      + "95 button 0 y 5\n")
    env["PS2_PAD_SCRIPT"] = str(script)
    # This test loads the program into PowerShell by its path, as no player does, and .NET refuses that for a marked file. Loaded from its bytes
    # it would not know its folder. An installed copy has no mark anyway.
    mark(target, False)
    run("powershell.exe", "-NoProfile", "-STA", "-ExecutionPolicy", "Bypass", "-File",
        am.ROOT / "tests/windows_form.ps1", "-Exe", target, "-Shortcut", link, limit=300)
    text = read("play", "started fullscreen", "mouse stick left", "4000 cross, left stick 0 128",
                "8000 square, left stick 255 128", "2000 circle", "0200 r2", "switched to windowed",
                "Saved (F5)", "Loaded (F8)", "quick menu opens (key F1)", "quick menu closes (its key)",
                 "1000 triangle", "stopped after 100 frames", "SDL renderer software on dummy", "[window] closed")
    if "[crash]" in text:
        raise RuntimeError("Crash during launch")
    if not any(int(x) > 128 for x in re.findall(r"buttons 0000 none, left stick (\d+) 128", text)):
        raise RuntimeError("Mouse did not steer to the right")
    env.pop("PS2_PAD_SCRIPT")
    player = work / "player"
    state, = (player / "states").glob("*.state")
    files = [remembered, state, player / "graphics.ini", player / "keys-mouse.ini"]
    before = [f.read_bytes() for f in files]
    print("PASS shortcut, WinForms, driving keys, mouse, F1/F5/F8/F11", flush=True)
    if args.update:
        deploy(args.update)
    mark(target)
    # Damage only this test's private copy of the support files.
    (data / "am.py").write_text("raise RuntimeError('unrepaired')")
    (data / "local/portable/env.ps1").unlink()
    run(target, "--direct", "--frame-limit", "15")
    read("again", "started windowed", "stopped after 15 frames", "[window] closed")
    if runner.stat().st_mtime_ns != stamp or before != [f.read_bytes() for f in files]:
        raise RuntimeError("Runner rebuilt or player data changed")
    if not (data / "local/portable/env.ps1").is_file():
        raise RuntimeError("Missing portable environment after repair")
    print("PASS remembered image, repair, runner reuse, settings and quick state retention", flush=True)
    for opts, expected in ((["--low-spec"], 1), (["--low-spec", "--render-scale", "auto"], 2),
                           (["--low-spec", "--render-scale", "4"], 4)):
        run(target, "--direct", *opts, "--frame-limit", "15")
        read(f"scale-{expected}", f"PS2_SCALE={expected}", "stopped after 15 frames", "[window] closed")
        if before != [f.read_bytes() for f in files]:
            raise RuntimeError("Temporary preset modified player files")
    print("PASS Low Spec, Auto, manual override and invalid scales", flush=True)
    env["PS2_PAD_SCRIPT"] = str(script)
    wheel = player / "wheel.ini"

    def pedals(name, first, before=()):
        script.write_text(script_text([*before, (first, "axis 0 lefty -16936 5"), (first + 12, "axis 0 righty 32767 5")]))
        run(target, "--direct", "--controller-layout", "wheel", "--frame-limit", "50")
        read(name, "4000 cross", "lt 0 rt 128", "8000 square", "lt 255 rt 0", "stopped after 50 frames", "[window] closed")

    pedals("wheel", CALIBRATED + 10, calibration_steps())
    check_calibration(wheel.read_text())
    # A player's file from 1.0.2 has only the first part. It counts as it is, without a new calibration.
    complete, old = wheel.read_text(), released_file(wheel.read_text())
    wheel.write_text(old)
    pedals("wheel-old", 15)
    if wheel.read_text() != old:
        raise RuntimeError("The old wheel calibration was changed")
    wheel.write_text(complete)
    print("PASS installed wheel layout, F6 calibration, proportional pedals and the calibration of 1.0.2", flush=True)


if __name__ == "__main__":
    main()
