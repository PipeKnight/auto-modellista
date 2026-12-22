"""Verify a private Auto Modellista disc boot through the desktop entry point."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
REFERENCES = {
    "us": (300, 310, 1525678116, "782c79defb849d2b574aa3d96bed702cf46b748584c67c7ba8d4214e9a6dff82"),
    "pal": (675, 675, 3651017518, "2f6576a4f8dc7776770281b1a1e15fe03ea21091a9ebcee4110edc072be5a2be"),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("iso", type=Path)
    parser.add_argument("--app", type=Path, help="installed Apple Silicon .app")
    parser.add_argument("--output", type=Path, default=ROOT / "local")
    args = parser.parse_args()
    iso = args.iso.resolve(strict=True)
    args.output.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="boot-", dir=args.output.resolve()))
    print("Private boot log and capture:", folder, flush=True)
    env = dict(os.environ, PS2_GS="gpu", PS2_TRACE_DISPLAY="1")
    if args.app:
        app = args.app.resolve(strict=True)
        cli = [app / "Contents/MacOS/AutoModellista"]
        env["AM_WORK_DIR"] = str(folder / "Application Support")
        subprocess.run(["codesign", "--verify", "--deep", "--strict", app], check=True)
    else:
        cli = [sys.executable, "-B", ROOT / "am.py"]
    info = subprocess.check_output([*cli, "inspect", iso], env=env, text=True)
    match = re.search(r": layout=(us|pal),", info)
    if not match:
        raise ValueError("No matching reference for this boot revision")
    layout = match[1]
    capture, end, cycles, expected = REFERENCES[layout]
    cmd = [*cli, "play", iso, "--headless", "--aspect", "16:9", "--scale", "1"]
    if layout == "pal":
        cmd += ["--pal-480p"]
    cmd += ["--", "--frames", str(end), "--frame-every", "0", "--frame-at", str(capture),
            "--frames-dir", folder, "--game-dir", folder, "--quick-dir", folder,
            "--memcard", folder / "test.ps2"]
    if args.app:
        # Keep the isolated QA profile but exercise SDL's Metal view.
        cmd += ["--window", "--no-record"]
    if layout == "pal":
        for key in ("160:cross:6", "310:down:6", "335:cross:6"):
            cmd += ["--press", key]
    log = folder / "run.log"
    with log.open("xb") as stream:
        subprocess.run(cmd, check=True, env=env, stdout=stream, stderr=stream)
    text = log.read_text(errors="replace")
    device = re.search(r"^\[gpu\] .* on (Metal|Vulkan|Direct3D 12)$", text, re.M)
    if not device or "using the software renderer" in text or (args.app and device[1] != "Metal"):
        raise ValueError("Expected accelerated rendering; check run.log")
    if args.app and "[window] presenting through WebGPU" not in text:
        raise ValueError("No accelerated Metal presentation; check run.log")
    if f"stopped after {end} frames, {cycles} cycles: frame limit reached" not in text:
        raise ValueError("Guest stopped early or timing differs; check run.log")
    if layout == "pal" and "[gs] SetGsCrt interlace 0 mode 0x50 field 1" not in text:
        raise ValueError("Missing progressive mode")
    digest = hashlib.sha256((folder / f"frame_{capture:05}.ppm").read_bytes()).hexdigest()
    if digest != expected:
        raise ValueError(f"Frame {capture} differs: {digest}")
    if args.app:
        subprocess.run(["codesign", "--verify", "--deep", "--strict", app], check=True)
    print(f"PASS {layout} {device[1]}: {end} frames, {cycles} cycles, frame {capture} SHA-256 {digest}")


if __name__ == "__main__":
    main()
