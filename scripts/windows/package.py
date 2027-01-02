"""Build the portable Windows launcher from tracked, game-free inputs."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import zipfile


ROOT = Path(__file__).resolve().parents[2]
PRODUCT = "AutoModellista.exe"
SETUP = "AutoModellista-Setup.exe"
ICON = ROOT / "store-art/icon.ico"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", default="0.1.0")
    parser.add_argument("--out", type=Path, default=ROOT / "local/windows-package")
    args = parser.parse_args()
    if not re.fullmatch(r"\d+\.\d+\.\d+", args.version):
        parser.error("Use a three-part numeric version")
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    compiler = Path(os.environ["SystemRoot"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    files = subprocess.check_output(["git", "ls-files", "-z", "--", "LICENSE",
        "Start.ps1", "am.py", "scripts/disc.py", "scripts/modules.py", "scripts/warmup.py",
        "scripts/fetch_*.sh", "scripts/portable.ps1"], cwd=ROOT).decode().split("\0")
    with tempfile.TemporaryDirectory(dir=out) as stage:
        folder = Path(stage)
        import sys
        subprocess.run([sys.executable, ROOT / "scripts/ps2nr_sdk.py", folder / "ps2nr-sdk.zip"], check=True)
        with zipfile.ZipFile(folder / "ps2nr-sdk.zip") as sdk:  # the first look at a disc image is ps2nr's, as it is
            name, = (n for n in sdk.namelist() if n.endswith("/scripts/DiscImage.cs"))
            (folder / "DiscImage.cs").write_bytes(sdk.read(name))
        with zipfile.ZipFile(folder / "support.zip", "w", zipfile.ZIP_DEFLATED) as archive:
            archive.write(folder / "ps2nr-sdk.zip", "ps2nr-sdk.zip")
            archive.write(ROOT / "scripts/ps2nr_sdk.py", "scripts/ps2nr_sdk.py")
            for name in filter(None, files):
                if Path(name).suffix.lower() not in ("", ".py", ".sh", ".ps1", ".cpp", ".hpp", ".h",
                                                      ".inc", ".wgsl", ".cmake", ".txt", ".in", ".md"):
                    raise ValueError(f"Unexpected support file: {name}")
                archive.write(ROOT / name, name)
            archive.write(ROOT / "scripts/VerifiedTools.ps1", "scripts/VerifiedTools.ps1")
        (folder / "Version.cs").write_text(
            f'[assembly: System.Reflection.AssemblyVersion("{args.version}.0")]\n'
            f'[assembly: System.Reflection.AssemblyInformationalVersion("{args.version}")]\n'
            f'internal static class Release {{ public const string Version = "{args.version}"; }}\n')
        subprocess.run([compiler, "/nologo", "/target:winexe", "/platform:x64", "/optimize+",
                        "/reference:System.IO.Compression.dll", "/reference:System.Windows.Forms.dll",
                        "/reference:System.Drawing.dll", "/resource:support.zip,support.zip,private",
                        f"/win32icon:{ICON}", f"/out:{PRODUCT}", "Version.cs", "DiscImage.cs", ROOT / "scripts/windows/Launcher.cs",
                        ROOT / "scripts/windows/ToolIntegrity.cs"],
                       check=True, cwd=folder)
        built = folder / PRODUCT
        info = subprocess.check_output([built, "--version"], text=True).strip()
        if info != f"Auto Modellista {args.version}":
            raise RuntimeError(f"Unexpected version: {info!r}")
        subprocess.run([compiler, "/nologo", "/target:winexe", "/platform:x64", "/optimize+",
                        "/reference:System.Windows.Forms.dll", "/reference:System.Drawing.dll",
                        f"/resource:{PRODUCT},{PRODUCT},private", f"/win32icon:{ICON}", f"/out:{SETUP}", "Version.cs",
                        ROOT / "scripts/windows/Installer.cs"], check=True, cwd=folder)
        installer = folder / SETUP
        if subprocess.check_output([installer, "--version"], text=True).strip() != f"Auto Modellista Setup {args.version}":
            raise RuntimeError("Installer version mismatch")
        profile = ROOT / "recomplauncher.json"
        manifest = json.loads(profile.read_text(encoding="utf-8"))
        if any(manifest[step]["program"][0] != PRODUCT for step in ("start", "prepare")):
            raise RuntimeError("The Easy Setup profile must reference the packaged EXE")
        bundle = folder / f"AutoModellista-v{args.version}-Windows-x64.zip"
        with zipfile.ZipFile(bundle, "x", zipfile.ZIP_DEFLATED) as archive:
            for path in (built, profile):
                archive.write(path, path.name)
        with zipfile.ZipFile(bundle) as archive:
            if archive.namelist() != [PRODUCT, profile.name] or any(
                    archive.read(path.name) != path.read_bytes() for path in (built, profile)):
                raise RuntimeError("Easy Setup ZIP verification failed")
        bundle.replace(out / bundle.name)
        installer.replace(out / SETUP)
        built.replace(out / PRODUCT)
    print(out / PRODUCT)
    print(out / SETUP)
    print(out / bundle.name)


if __name__ == "__main__":
    main()
