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
    script.write_text("0 plug 0\n3 key 0 F11 2\n")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PS2_", "AM_", "SDL_"))}
    env.update(PS2_ENHANCED_SETTINGS=str(ini), PS2_EE_LIVE="0", PS2_VU_LIVE="0",
               PS2_NO_LOG_COPY="1", PS2_ONE_THREAD="1", SDL_AUDIODRIVER="dummy", SDL_VIDEODRIVER="dummy",
               PS2_GS="cpu", PS2_SDL_RENDERER="1", SDL_RENDER_DRIVER="software", PS2_IOP_LIVE="0")
    cmd = [work / ("build" + am.BUILD_SUFFIX) / ("ps2run" + am.EXE), work / serial, "--disc", args.disc.resolve(),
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
        if ("--window" in flags or "--fullscreen" in flags) and (text.count("[window] closed") != 1 or "[crash]" in text or
                                    "SDL renderer software on dummy" not in text):
            raise ValueError(f"{name}: expected a clean software-only window session; check {log}")
        return text

    ini.write_text("# preserve this line\nfullscreen = on\nhud_margin = 16\n")
    for name, initial, final in (("saved-on", "fullscreen", "off"), ("saved-off", "windowed", "on")):
        log = launch(name, "--window", PS2_PAD_SCRIPT=str(script))
        if ("switched to " not in log or f"started {initial}" not in log
                or not all(line in ini.read_text() for line in
                           ("# preserve this line", "hud_margin = 16", f"fullscreen = {final}"))):
            raise ValueError(f"Fullscreen toggle failed: {name}")
    for flag, option in (("windowed", "--window"), ("fullscreen", "--fullscreen")):
        if f"started {flag}" not in launch(flag, option, AM_WINDOWED=str(int(flag == "windowed"))):
            raise ValueError(f"Override failed: {flag}")
    if "fullscreen = on" not in ini.read_text():
        raise ValueError("A command-line override changed the saved preference")
    print("PASS saved fullscreen on/off, F11 toggles and overrides", flush=True)
    # Private SDL event script. The menu holds guest frames while its own clock runs.
    graphics = root / "enhanced.ini"
    graphics.write_text("picture_look = 2  ; player preference\naspect = 4:3\n"
                        "image_filter = original\nsharpening = 0.35\nfuture_option = custom\n")
    legacy = root / "old-keys.ini"
    legacy.write_text("look = sharp_edges\ncross = W\n")
    events = ["F10", "Right", "E", "Right", "Down", "Down", "Right",
              "Down", "Right", "Down", "Down", "Right", "F3", "F10"]
    script.write_text("0 plug 0\n" + "".join(f"{2 + 6*i} key 0 {key} 1\n" for i, key in enumerate(events)))
    private = dict(PS2_ENHANCED_SETTINGS=str(graphics), PS2_KEYS=str(legacy), PS2_PAD_SCRIPT=str(script))
    text = launch("enhanced", "--window", **private)
    saved = graphics.read_text()
    for token in ("aspect = 16:9", "picture_look = 3  ; player preference", "image_filter = cas",
                  "sharpening = 0.400000", "crt_profile = 1", "performance_overlay = on", "future_option = custom"):
        if token not in saved:
            raise ValueError(f"Missing enhanced preference {token}: {root}")
    if "quick menu opens (key F10)" not in text or "quick menu closes" not in text or "cross = W" not in legacy.read_text():
        raise ValueError(f"Enhanced menu damaged shared bindings or failed to close: {root}")
    # With session overrides, repeat the same menu edits. Only the unlocked values change.
    launch("enhanced-overrides", "--window", "--aspect", "21:9", "--image-filter", "original",
           "--sharpening", "85", **private)
    saved = graphics.read_text()
    for token in ("aspect = 16:9", "image_filter = cas", "sharpening = 0.400000",
                  "picture_look = 4  ; player preference", "performance_overlay = off", "crt_profile = 2"):
        if token not in saved:
            raise ValueError(f"Enhanced override or relaunch failed for {token}: {root}")
    print("PASS F10, F3, CRT and CAS preferences, legacy bindings and session overrides", flush=True)
    keys = root / "keys.ini"
    keys.write_text("# preserve this line\ncross = W\n")
    # Open Change keys and assign X to Cross. The script clock keeps
    # advancing while the emulation is held in the quick menu.
    steps = ["0 plug 0", "2 key 0 F1 1", "9 key 0 Up 1", "15 key 0 Up 1", "21 button 0 a 2"]
    # One input-mode row, then the twelve direction and stick bindings.
    steps.extend(f"{30 + 5*i} key 0 Down 1" for i in range(13))
    steps.extend(["96 key 0 Right 1", "104 button 0 a 3", "117 button 0 x 3", "135 key 0 F1 2"])
    script.write_text("\n".join(steps) + "\n")
    log = launch("remap", "--window", PS2_KEYS=str(keys), PS2_PAD_SCRIPT=str(script))
    saved = keys.read_text()
    if "Cross now has X." not in log or any(line not in saved for line in
            ("# preserve this line", "cross = W", "pad_cross = x", "pad_square = a")):
        raise ValueError(f"Remap did not persist: {root}")
    script.write_text("0 plug 0\n2 button 0 a 5\n2 key 0 W 8\n5 unplug 0\n11 plug 0\n12 button 0 x 2\n")
    log = launch("reconnect", "--window", PS2_KEYS=str(keys), PS2_PAD_SCRIPT=str(script), PS2_PAD_LOG="1")
    for marker in ("buttons C000 cross square", "unplugged from port 1", "buttons 4000 cross",
                   "buttons 0000 none", "buttons 4000 cross"):
        if marker not in log:
            raise ValueError(f"Missing {marker} in {root}/reconnect.log")
        log = log.split(marker, 1)[1]
    print("PASS gamepad capture, file preservation, keyboard fallback and reconnect", flush=True)
    if not args.dx12:
        return
    if am.HOST != "windows":
        parser.error("--dx12 requires Windows")
    env["PS2_GPU_SOFTWARE_ADAPTER"] = "1"  # these phases also run where Windows only offers its Basic Render Driver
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
