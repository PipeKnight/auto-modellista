"""Play the extracted macOS release via a disposable RecompLauncher library."""
import json
import os
from pathlib import Path
import plistlib
import subprocess
import sys
import tempfile

from synthetic_disc import am, image


def main():
    game, launcher = (Path(arg).resolve(strict=True) for arg in sys.argv[1:])
    app = game / "Auto Modellista.app"
    exe = app / "Contents/MacOS/AutoModellista"
    profile = json.loads((game / "recomplauncher.json").read_bytes())
    assert app.name in profile["start"]["program"] and app.name in profile["prepare"]["program"]
    info = plistlib.loads((app / "Contents/Info.plist").read_bytes())
    version = info["CFBundleShortVersionString"]
    folder = Path(tempfile.mkdtemp(prefix="Launcher QA ", dir=os.environ["RUNNER_TEMP"]))
    disc = folder / "test disc.iso"
    disc.write_bytes(image(am.PAL))
    data = game / "recompdata"
    data.mkdir()
    env = dict(os.environ, SDL_AUDIODRIVER="dummy", PS2_GS="gpu")
    for expected in ("EE drained, VU drained", "Verified warm cache"):
        result = subprocess.run([exe, "--prepare", "--disc", disc, "--data-dir", data],
                                env=dict(env, AM_LAUNCHER_DATA=str(data)), text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False)
        if result.returncode or expected not in result.stdout:
            raise RuntimeError(result.stdout[-2500:])
        print("PASS", expected, flush=True)
    receipt = data / "setup/auto-modellista.json"
    manifest, = data.glob(f"SLES_511.91-*/live{am.BUILD_SUFFIX}/easy-setup.json")
    before = manifest.read_bytes()
    assert receipt.read_bytes() == before

    # Use the launcher's portable mode on a disposable copy, never a user's library.
    library = launcher.parent / "data"
    library.mkdir()
    (launcher.parent / "portable").touch(exist_ok=False)
    game_id = "auto-modellista-qa"
    entry = dict(id=game_id, name=profile["name"], repo=profile["repo"], tag="v" + version,
                 version=version, path=str(game), exe=app.name, args="--frame-limit 60",
                 pinned=True, set_up="v" + version, setup_inputs={"game": str(disc)},
                 picks={"display": 1, "aspect": 2, "render-scale": 2, "controller-layout": 1})
    settings = dict(library_dir=str(folder / "Games"), setup_done=True, check_updates=False,
                    asked_location=True, share_usage=False, share_stats=False, notify=False,
                    discord=False, sounds=False, minimize_playing=False, ui={})
    (library / "library.json").write_text(json.dumps(
        dict(format=4, installed={game_id: entry}, settings=settings)))
    pad = folder / "pad.txt"
    pad.write_text("0 plug 0\n30 axis 0 righttrigger 16448 5\n42 axis 0 lefttrigger 32767 5\n")
    env.update(PS2_PAD_SCRIPT=str(pad), PS2_PAD_LOG="1", PS2_TEST_KEYS="12:save,24:load")
    try:
        subprocess.run([launcher, "--play", game_id, "--handoff"], env=env, cwd=folder,
                       check=True, timeout=180)
        # The manifest is inside the revision-specific live cache. The
        # launcher keeps one log per disc and saves under the same disc ID.
        work = manifest.parents[1]
        log = data / "logs" / (work.name + ".log")
        session, = (work / "player/logs").glob("ps2run_*.log")
        assert log.read_bytes() == session.read_bytes()
        text = log.read_text(errors="replace")
        for marker in (" on Metal", "presenting through WebGPU", "--widescreen", "PS2_SCALE=1",
                       "PS2_PAD_PROFILE=racing-triggers", "Saved (F5)", "Loaded (F8)",
                       "lt 0 rt 128", "lt 255 rt 0", "stopped after 60 frames, 353894520 cycles",
                       "[window] closed"):
            assert marker in text, (marker, text[-1800:])
        assert before == manifest.read_bytes() == receipt.read_bytes()
        assert (data / "saves" / work.name / "keys.ini").is_file()
        assert list(data.rglob("*.state")) and not list((data / "saves").rglob("*.state"))
    finally:
        trail = library / "launcher-trail.log"
        if trail.is_file():
            print(trail.read_text(errors="replace")[-1400:])
    print("PASS RecompLauncher macOS ZIP", version, "Metal, settings, triggers, logs, F5/F8, 60 frames")


if __name__ == "__main__":
    main()
