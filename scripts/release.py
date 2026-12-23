"""Verify the exact package inventory and bind platform checksums to one revision."""
import argparse
import hashlib
import json
from pathlib import Path
import plistlib
import re
import stat
import subprocess
import zipfile


ROOT = Path(__file__).resolve().parents[1]


def inventory(version):
    base = f"AutoModellista-v{version}"
    return {
        "windows": ["AutoModellista.exe", "AutoModellista-Setup.exe", base + "-Windows-x64.zip"],
        "linux": [base + "-Linux-x64.AppImage", base + "-Linux-x64.tar.gz"],
        "macos": [base + "-macOS-arm64.dmg", base + "-macOS-arm64.zip"],
    }


def check_mac_zip(archive, name):
    root = "Auto Modellista.app/"
    contents = root + "Contents/"
    profile = (ROOT / "recomplauncher.json").read_bytes()
    files = archive.namelist()
    if len(set(files)) != len(files) or any(
        (f != "recomplauncher.json" and not f.startswith(root)) or ".." in f.split("/") for f in files
    ):
        raise ValueError("Unexpected macOS ZIP layout")
    if (archive.read("recomplauncher.json") != profile or
            archive.read(contents + "Resources/recomplauncher.json") != profile):
        raise ValueError("Mismatched macOS launcher profile")
    info = plistlib.loads(archive.read(contents + "Info.plist"))
    if (info["CFBundleExecutable"] != "AutoModellista" or
            name != f"AutoModellista-v{info['CFBundleShortVersionString']}-macOS-arm64.zip"):
        raise ValueError("Wrong macOS app or version")
    mode = archive.getinfo(contents + "MacOS/AutoModellista").external_attr >> 16
    if not stat.S_ISREG(mode) or not mode & stat.S_IXUSR:
        raise ValueError("Missing macOS executable permission")
    framework = contents + "Frameworks/SDL2.framework/"
    for link, target in (("Versions/Current", b"A"), ("SDL2", b"Versions/Current/SDL2")):
        if (not stat.S_ISLNK(archive.getinfo(framework + link).external_attr >> 16) or
                archive.read(framework + link) != target):
            raise ValueError(f"Broken SDL2 framework link: {link}")
    if not archive.getinfo(framework + "Versions/A/SDL2").file_size:
        raise ValueError("Empty SDL2 library")


def hashes(folder, names, receipt=None):
    actual = sorted(path.name for path in folder.iterdir() if path != receipt)
    if actual != sorted(names):
        raise ValueError(f"{folder}: expected {names}, got {actual}")
    result = {}
    for name in names:
        path = folder / name
        if not path.is_file() or path.is_symlink() or not path.stat().st_size:
            raise ValueError(f"Invalid asset: {name}")
        result[name] = hashlib.sha256(path.read_bytes()).hexdigest()
        if name.endswith(".zip"):
            with zipfile.ZipFile(path) as archive:
                if name.endswith("-macOS-arm64.zip"):
                    check_mac_zip(archive, name)
                elif (archive.namelist() != ["AutoModellista.exe", "recomplauncher.json"] or
                      archive.read("AutoModellista.exe") != (folder / "AutoModellista.exe").read_bytes() or
                      archive.read("recomplauncher.json") != (ROOT / "recomplauncher.json").read_bytes()):
                    raise ValueError("Unexpected Easy Setup contents")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=("windows", "linux", "macos", "combine"))
    parser.add_argument("version")
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    if not re.fullmatch(r"\d+\.\d+\.\d+", args.version):
        parser.error("Expected a numeric three-part version")
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    assets = inventory(args.version)
    combined = args.step == "combine"
    result = {}
    directory = args.folder
    for system, names in assets.items():
        if not combined and args.step != system:
            continue
        folder = directory / system if combined else directory
        receipt = folder / (system + ".json")
        # Upload a separate receipt so only release assets enter SHA256SUMS.
        computed = hashes(folder, names, receipt if combined else None)
        record = {"commit": revision, "version": args.version, "sha256": computed}
        if combined:
            if json.loads(receipt.read_text(encoding="utf-8")) != record:
                raise ValueError(f"{system}: different source, version or SHA-256")
        else:
            receipt.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
        result.update(computed)
    sums = "".join(f"{digest}  {name}\n" for name, digest in sorted(result.items()))
    print(revision, args.version)
    print(sums, end="")
    if combined:
        for system, names in assets.items():
            for name in names:
                (directory / system / name).rename(directory / name)
        (directory / "SHA256SUMS").write_text(sums, encoding="utf-8")


if __name__ == "__main__":
    main()
