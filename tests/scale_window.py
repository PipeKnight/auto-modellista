"""Use the real F10 menu and a private race state to change resolution."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile

from hud_race import REPLAYS, image, require, visible
from synthetic_disc import am


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--disc", type=Path, required=True)
    parser.add_argument("--runner", type=Path, required=True)
    parser.add_argument("--sdl", action="store_true")
    parser.add_argument("--auto", action="store_true", help="use a constrained adapter to trigger Auto")
    args = parser.parse_args()
    work = args.work.resolve(strict=True)
    iso = args.disc.resolve(strict=True)
    serial, elf = am.identify(iso)
    require(am.layout(serial, elf) != "generic" and (work / serial).read_bytes() == elf, "Disc mismatch")
    start = REPLAYS[serial].start
    root = Path(tempfile.mkdtemp(prefix="scale-window-", dir=work / "qa"))
    print(serial, root, flush=True)
    saved = root / "graphics.ini"
    saved.write_text("scale = 4\n")
    script = root / "pad.txt"
    script.write_text("".join(f"{start+t} key 0 {key} 1\n" for t, key in
                              [(5, "F10"), (15, "Down"), (25, "Right"), (35, "Right"),
                               (45, "Left"), (55, "F10")]))
    env = {k: v for k, v in os.environ.items() if not k.startswith(("SDL_", "PS2_", "AM_")) or
           k in ("PS2_GPU_LOW_POWER", "PS2_VU_CXX", "PS2_EE_CXX")}
    env.update(PS2_TEST_HIDDEN_WINDOW="1", PS2_GPU_BACKEND="vulkan", PS2_GS="gpu",
               PS2_EE_LIVE=str(work / ("live" + am.BUILD_SUFFIX) / "ee"), PS2_VU_LIVE=str(work / ("live" + am.BUILD_SUFFIX) / "vu"), PS2_VU_LIVE_DELAY_MS="600000",
               PS2_ENHANCED_SETTINGS=str(saved), PS2_KEYS=str(root / "keys.ini"), PS2_NO_LOG_COPY="1",
               PS2_GPU_SUBMIT_THREAD="1", SDL_AUDIODRIVER="dummy", PS2_ONE_THREAD="1")
    if args.sdl:
        env.update(PS2_SDL_RENDERER="1", SDL_VIDEODRIVER="dummy")

    def run(name, scale, duration=30, threaded=False, **options):
        folder = root / name
        folder.mkdir()
        end = start + duration
        cmd = [args.runner.resolve(), work / serial, "--disc", iso, "--window", "--no-record",
               "--load-state", work / "qa/rolling.state", "--game-dir", folder, "--quick-dir", folder,
               "--memcard", folder / "test.ps2", "--frames", str(end)]
        launch = dict(env, **options)
        if threaded:
            # --frames-dir forces single-threaded emulation. Exercise the
            # render ring separately and verify a quick state across scales.
            launch.pop("PS2_ONE_THREAD")
            launch.update(PS2_TILE_THREAD="1", PS2_TEST_KEYS=f"{start+2}:save,{start+35}:load")
        else:
            cmd.extend(["--frames-dir", folder, "--frame-every", "0", "--frame-at", str(end)])
        log = folder / "run.log"
        with log.open("xb") as out:
            subprocess.run(cmd, check=True, env=launch, cwd=folder, stdout=out, stderr=out, timeout=600)
        text = log.read_text(errors="replace")
        route = "SDL" if args.sdl else "WebGPU"
        require(f"presenting through {route}" in text and " on Vulkan" in text and
                f"stopped after {end} frames" in text and "[window] closed" in text and
                not any(marker in text for marker in ("[crash]", "[gpu] error", "[gpu] map failed")), str(log))
        if threaded:
            before, loaded, after = text.partition("[state] quick load ")
            require(loaded and f"(frame {start+2})" in after and f"[video] manual resolution {scale}x" in before
                    and f"stopped after {end} frames" in after, "Failed threaded cross-scale quick load")
        else:
            require(visible(image(folder, end, scale)), f"Invalid {scale}x output")
        print(name, re.findall(r"^\[scale\].*$", text, re.M), flush=True)
        return text

    automatic = am.render_options("auto", False, False)
    if args.auto:
        text = run("automatic", 1, 200, **automatic)
        require(text.count("[video] automatic resolution 1x") == 1 and saved.read_text() == "scale = 4\n",
                "Expected one transient 2x -> 1x change")
        return
    for reason in ("allocation", "bindings", "shader"):
        text = run("boot-" + reason, 1, **automatic, PS2_TEST_SCALE_FAIL="boot:" + reason)
        require("2x unavailable at startup, retrying at 1x" in text and saved.read_text() == "scale = 4\n",
                "Startup fallback changed settings")
        text = run(reason, 2, **automatic, PS2_PAD_SCRIPT=str(script), PS2_TEST_SCALE_FAIL="live:" + reason)
        require("3x unavailable, retained 2x" in text and saved.read_text() == "scale = 4\n", "Failed rollback")
    text = run("manual", 3, **automatic, PS2_PAD_SCRIPT=str(script))
    require("Auto scale starts at 2x" in text and text.count("[scale]") == 1 and
            "[video] manual resolution 3x" in text and "scale = 3\n" in saved.read_text(), "Manual scale")
    text = run("restart", 3)
    require("resolution 3x from" in text and "[scale]" not in text, "Manual choice lost")
    text = run("low", 1, **am.render_options(None, True, True))
    require("Auto scale starts" not in text and "scale = 3\n" in saved.read_text(), "Low Spec changed saved scale")
    run("threaded", 3, 60, threaded=True, **automatic, PS2_PAD_SCRIPT=str(script))
    print("PASS retained resources on failure, menu override, relaunch, Low Spec and threaded F5/F8")


if __name__ == "__main__":
    main()
