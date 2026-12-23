"""Use a prepared synthetic or retail build to test window startup in an isolated profile."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import am


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--disc", type=Path, required=True)
    parser.add_argument("--dx12", action="store_true", help="inject Windows startup and in-game crashes")
    parser.add_argument("--compiler", choices=("dxc", "fxc"), help="select the shader compiler for the D3D12 checks")
    args = parser.parse_args()
    if args.compiler and not args.dx12:
        parser.error("--compiler requires --dx12")
    work = args.work.resolve()
    serial, elf = am.identify(args.disc)
    if (work / serial).read_bytes() != elf:
        parser.error("Prepared runner does not match this disc")
    root = Path(tempfile.mkdtemp(dir=work, prefix="window-qa-"))
    print(root, flush=True)
    ini = root / "graphics.ini"
    script = root / "pad.txt"
    script.write_text("0 plug 0\n2 button 0 back 5\n3 button 0 leftstick 3\n16 button 0 dpdown 3\n"
                      "28 button 0 dpdown 3\n40 button 0 a 4\n55 button 0 b 3\n")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PS2_", "AM_", "SDL_"))}
    env.update(PS2_ENHANCED_SETTINGS=str(ini), PS2_EE_LIVE="0", PS2_VU_LIVE="0",
               PS2_NO_LOG_COPY="1", PS2_ONE_THREAD="1", SDL_AUDIODRIVER="dummy", SDL_VIDEODRIVER="dummy",
               PS2_GS="software", PS2_SDL_RENDERER="1")
    cmd = [work / "build" / ("ps2run" + am.EXE), work / serial, "--disc", args.disc.resolve(),
           "--game-dir", root, "--quick-dir", root, "--memcard", root / "test.ps2", "--no-record", "--frames", "15"]

    def launch(name, *flags, fail=False, **variables):
        log = root / (name + ".log")
        with log.open("xb") as out:
            try:
                am.run_player(*cmd, *flags, env=dict(env, **variables), stdout=out, stderr=out, timeout=600)
            except subprocess.CalledProcessError as error:
                if not fail or error.returncode & 0xffffffff != 0xc0000005:
                    raise
            else:
                if fail:
                    raise ValueError(f"{name}: expected the failure to propagate")
        text = log.read_text(errors="replace")
        if not fail and ("stopped after 15 frames" not in text or "frame limit reached" not in text):
            raise ValueError(f"{name}: unexpected stop; check {log}")
        if "--window" in flags and (text.count("[window] closed") != 1 or "[crash]" in text or
                                    "SDL renderer software on dummy" not in text):
            raise ValueError(f"{name}: expected a clean software-only window session; check {log}")
        return text

    ini.write_text("fullscreen = on\n")
    for name, initial, final in (("saved-on", "fullscreen", "off"), ("saved-off", "windowed", "on")):
        log = launch(name, "--window", PS2_PAD_SCRIPT=str(script))
        if ("the enhanced menu opens (Select + L3" not in log or f"started {initial}" not in log
                or f"fullscreen = {final}" not in ini.read_text()):
            raise ValueError(f"Fullscreen toggle failed: {name}")
    for flag in ("windowed", "fullscreen"):
        if f"started {flag}" not in launch(flag, "--window", "--" + flag):
            raise ValueError(f"Override failed: {flag}")
    if "fullscreen = on" not in ini.read_text():
        raise ValueError("A command-line override changed the saved preference")
    print("PASS saved fullscreen on/off, controller toggles and overrides", flush=True)
    if not args.dx12:
        return
    if am.HOST != "windows":
        parser.error("--dx12 requires Windows")
    if args.compiler:
        env["PS2_DX12_COMPILER"] = args.compiler
    for phase in ("probe", "startup"):
        recovered = launch(phase, PS2_GS="gpu", PS2_CRASH_TEST=f"dx12-{phase}:access")
        if (f"fails on purpose now at dx12-{phase}" not in recovered or "on Vulkan" not in recovered
                or recovered.count("[run] started with:") != 2 or recovered.count("[mc] card in slot") != 1):
            raise ValueError(f"{phase}: expected one pre-boot failure, one Vulkan retry and one card open")
    explicit = launch("explicit", fail=True, PS2_GS="gpu", PS2_GPU_BACKEND="dx12",
                      PS2_CRASH_TEST="dx12-startup:access")
    if ("fails on purpose now at dx12-startup" not in explicit or "on Vulkan" in explicit
            or explicit.count("[run] started with:") != 1 or "[mc] card in slot" in explicit):
        raise ValueError("An explicit D3D12 startup failure must propagate without opening a card or retrying")
    late = launch("late", fail=True, PS2_GS="gpu", PS2_CRASH_TEST="game:access:5")
    if "on Direct3D 12" not in late or "fails on purpose now, frame 5" not in late or late.count("[run] started with:") != 1:
        raise ValueError("Expected uninterrupted Direct3D startup and one fault at frame 5; check late.log")
    if args.compiler and f"shader compiler: {args.compiler.upper()}" not in late:
        raise ValueError("Requested D3D12 shader compiler was not used")
    print("PASS automatic D3D12 retried once on Vulkan; explicit and in-game failures propagated")


if __name__ == "__main__":
    main()
