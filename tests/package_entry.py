"""Exercise a release's actual prepare and start commands in an isolated data folder."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

from synthetic_disc import am, image


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("--parent", type=Path, required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--tools", type=Path, help="Reuse a verified Windows compiler download")
    parser.add_argument("--dependencies", type=Path, help="Reuse a prepared Windows third_party directory")
    args = parser.parse_args()
    folder = Path(tempfile.mkdtemp(prefix="Package QA ", dir=args.parent.resolve()))
    print(folder, flush=True)
    package = args.package.resolve(strict=True)
    data = folder / "Local Data"
    data.mkdir()
    if package.suffix == ".zip":
        with zipfile.ZipFile(package) as archive:
            if archive.namelist() != ["AutoModellista.exe", "recomplauncher.json"]:
                raise ValueError("Unexpected Easy Setup contents")
            archive.extractall(folder)
        exe = folder / "AutoModellista.exe"
        assert exe.read_bytes() == (package.parent / exe.name).read_bytes()
        profile = folder / "recomplauncher.json"
        if args.tools:
            shutil.copytree(args.tools, data / "local/portable")
        if args.dependencies:
            shutil.copytree(args.dependencies, data / "local/windows/third_party")
    elif package.suffix == ".app":
        exe = package / "Contents/MacOS/AutoModellista"
        profile = package / "Contents/Resources/recomplauncher.json"
    else:
        exe = package
        profile = package.parent / "recomplauncher.json"
        if package.suffix == ".AppImage":
            subprocess.run([exe, "--appimage-extract", "recomplauncher.json"], cwd=folder, check=True)
            profile = folder / "squashfs-root/recomplauncher.json"
    assert profile.read_bytes() == (am.ROOT / profile.name).read_bytes()
    spec = json.loads(profile.read_text(encoding="utf-8"))
    assert spec["start"]["opens"] == "game"
    assert spec["start"]["args"][:3] == ["--direct", "--disc", "{input:game}"]
    disc = folder / "test disc.iso"
    disc.write_bytes(image(am.PAL))
    pad = folder / "input.txt"
    pad.write_text("0 plug 0\n4 key 0 F11 2\n12 key 0 F5 2\n24 key 0 F8 2\n")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("SDL_", "PS2_", "RECOMPLAUNCHER_"))}
    env.pop("PSModulePath", None)  # The Windows launcher invokes Windows PowerShell, including under pwsh.
    env.update(SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", SDL_RENDER_DRIVER="software",
               PS2_GS="cpu", PS2_IOP_LIVE="0",
               PS2_ONE_THREAD="1", PS2_SDL_RENDERER="1", PS2_PAD_SCRIPT=str(pad),
               APPIMAGE_EXTRACT_AND_RUN="1", AM_WORK_DIR=str(data))
    assert subprocess.check_output([exe, "--version"], env=env, text=True).strip() == "Auto Modellista " + args.version
    settings = {s["id"]: s["choices"] for s in spec["settings"]}

    def expand(s):
        return s.replace("{data}", str(data)).replace("{input:game}", str(disc))

    def run(step, *extra, fail=False):
        command = spec[step]
        assert package.name in command["program"] or exe.name in command["program"] or (
            package.suffix == ".AppImage" and "AutoModellista.AppImage" in command["program"])
        variables = {k: expand(v) for k, v in command.get("env", {}).items()}
        result = subprocess.run([exe, *map(expand, command["args"]), *extra], cwd=folder,
                                env=dict(env, **variables), capture_output=True, timeout=3600)
        text = (result.stdout + result.stderr).decode(errors="replace")
        if (data / "launcher.log").exists():
            text += (data / "launcher.log").read_text(encoding="utf-8", errors="replace")
        if bool(result.returncode) != fail:
            raise RuntimeError(f"{step}: exit {result.returncode}\n{text[-2500:]}")
        return text

    receipt, = [Path(expand(item)) for item in spec["prepare"]["done"]]
    receipt.parent.mkdir(parents=True, exist_ok=True)
    receipt.write_text("stale")
    disc.write_bytes(image("SLXX_111.11"))
    failure = run("prepare", fail=True)
    assert "unrecognized boot file" in failure and "wrong-input game " in failure and not receipt.exists()
    disc.write_bytes(image(am.PAL))
    for marker in ("EE drained, VU drained", "Verified warm cache"):
        prepared = run("prepare")
        assert marker in prepared and "progress 1.0 " in prepared, marker
        manifest, = data.rglob("easy-setup.json")
        assert receipt.read_bytes() == manifest.read_bytes()
        print("PASS", marker, flush=True)
    saves, = map(lambda item: Path(expand(item)), spec["saves"])
    assert not saves.exists()
    options = [arg for key, index in (("display", 2), ("aspect", 2), ("render-scale", 4),
                                      ("controller-layout", 1)) for arg in settings[key][index]["args"]]
    output = run("start", *options, "--frame-limit", "50")
    for marker in ("started fullscreen", "switched to windowed", "PS2_SCALE=3",
                   "PS2_PAD_PROFILE=racing-triggers", "--widescreen", "Saved (F5)", "Loaded (F8)",
                   "stopped after 50 frames", "[window] closed"):
        assert marker in output, (marker, output[-1500:])
    log_dir = Path(expand(spec["folders"]["logs"][0]["path"]))
    logs = list(log_dir.glob("*.log"))
    assert logs and any("stopped after 50 frames" in p.read_text(errors="replace") for p in logs)
    player, = saves.glob(am.PAL + "-*")
    assert (player / "keys.ini").is_file() and (player / "graphics.ini").is_file()
    # ps2nr shortens the home directory in player logs. Still require the
    # exact slot, per-disc folder and filename for this installation.
    card_path = player / "memorycard.ps2"
    logged = [str(card_path)]
    if card_path.is_relative_to(Path.home()):
        logged.append(str(Path("~") / card_path.relative_to(Path.home())))
    assert any("[mc] card in slot 1: " + name in output for name in logged), [
        line for line in output.splitlines() if "[mc]" in line]
    assert all(p.suffix in (".ps2", ".ini", ".bin") or p.name == "memorycard.ps2.lock" for p in player.iterdir())
    assert list(data.rglob("*.state")) and not list(saves.rglob("*.state"))
    # The synthetic program never writes a card. Seed one from the test's
    # own F5 card snapshot so the second launch must open a restored card.
    card, = data.rglob("*.state.ps2")
    assert card.stat().st_size == 8650752
    shutil.copyfile(card, player / "memorycard.ps2")
    backup = folder / "backup"
    saves.rename(backup)
    shutil.copytree(backup, saves)
    before = {p: p.read_bytes() for p in player.iterdir() if p.suffix != ".lock"}
    pad.write_text("0 plug 0\n")
    assert "Verified warm cache" in run("prepare")
    assert "stopped after 15 frames" in run("start", "--frame-limit", "15")
    assert all(p.read_bytes() == contents for p, contents in before.items())
    print("PASS packaged CLI, input rejection, profile, settings, log, F5/F8, backup restore and reuse")


if __name__ == "__main__":
    main()
