"""Disc selection, import and translation checks. Private discs are optional."""
import argparse
from contextlib import redirect_stderr
import hashlib
import io
from pathlib import Path
import struct
import sys
import tempfile
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from synthetic_disc import am, image


def refuse(call, message):
    try:
        call()
    except ValueError as error:
        if message not in str(error):
            raise
    else:
        raise AssertionError(f"Expected rejection: {message}")


def selection(root):
    iso = root / "direct.iso"
    for serial in (am.US, am.PAL):
        iso.write_bytes(image(serial, config=f"\ufeff boot2 = CDROM0:/{serial.lower()};1\r\n".encode()))
        found, elf = am.identify(iso)
        assert found == serial and am.layout(found, elf) == "generic"
    for cnf in ("BOOT2=cdrom0:\\LOADER.ELF;1", "BOOT2=cdrom0:\\DIR\\SLES_511.91;1",
                "BOOT2=cdrom0:\\SLES_511.91;1\nBOOT2=host:custom.elf", "BOOT=cdrom0:\\SLES_511.91;1"):
        iso.write_bytes(image(am.PAL, config=cnf.encode()))
        refuse(lambda: am.identify(iso), "custom loader")
    for at, value, reason in ((18, 3, "PS2 executable"), (24, 0, "entry point"),
                              (28, 0x7fffffff, "header table"), (72, 1, "load segment")):
        bad = bytearray(elf)
        struct.pack_into("<I", bad, at, value)
        iso.write_bytes(image(am.PAL, program=bad))
        refuse(lambda: am.identify(iso), reason)
    sample = image(am.PAL)
    for payload, reason in ((sample[:-2048], "volume"), (sample[:32772], "primary volume"),
                            (sample.replace(b"AFS02.AFS", b"AFS01.AFS"), "Duplicate"),
                            (sample.replace(b"AFS00.AFS", b"OTHER.AFS"), "Missing"),
                            (sample.replace(b"AFS\0", b"BAD\0"), "AFS index")):
        iso.write_bytes(payload)
        refuse(lambda: am.identify(iso), reason)
    for field, value, reason in ((4, 65537, "index"), (8, 15, "extent"), (12, 2, "extent"), (12, 0, "Empty")):
        broken = sample.copy()
        struct.pack_into("<I", broken, 21 * 2048 + field, value)
        iso.write_bytes(broken)
        refuse(lambda: am.identify(iso), reason)
    iso.write_bytes(sample)
    for args, reason in ((["--pal-480p"], "PAL layout"), (["--metric"], "US layout"),
                         (["--", "--disc", str(iso)], "second --disc")):
        err = io.StringIO()
        with patch.object(am, "LOCAL", root), patch.object(sys, "argv", ["am.py", "inspect", str(iso), "--remember", *args]), redirect_stderr(err):
            try:
                am.main()
            except SystemExit as error:
                assert error.code == 2 and reason in err.getvalue(), err.getvalue()
            else:
                raise AssertionError(f"Accepted {args}")
        assert not (root / "disc.txt").exists()
    print("PASS serial variants, loaders, malformed executables, AFS tables, hook guards and asset selection")


def archives(root):
    archive = root / "nested.zip"
    sample = image(am.US)
    def pack(*names, data=sample):
        with zipfile.ZipFile(archive, "w") as out:
            for name in names:
                out.writestr(name, data)
    with patch.object(am, "ROOT", root):
        for names in ((), ("readme",), ("a.iso", "b.Iso")):
            pack(*names)
            refuse(lambda: am.source_image(archive), "one PS2 ISO")
        pack("bad.iso", data=b"not a disc")
        refuse(lambda: am.source_image(archive), "primary volume")
        pack("corrupt.iso")
        archive.write_bytes(archive.read_bytes().replace(b"CD001", b"CD002", 1))
        refuse(lambda: am.source_image(archive), "CRC")
        archive.write_bytes(archive.read_bytes()[:-32])
        refuse(lambda: am.source_image(archive), "disc ZIP")
        assert not list((root / "local/images").iterdir())
        pack("../../nested/Игры [test].ISO")
        first = am.source_image(archive)
        assert first.parent == root / "local/images" and first.read_bytes() == sample
        stamp = first.stat().st_mtime_ns
        assert am.source_image(archive).stat().st_mtime_ns == stamp
        first.write_bytes(b"partial")
        assert am.source_image(archive).read_bytes() == sample
        changed = sample.copy()
        changed[21 * 2048 + 16] ^= 1
        pack("alternate.iso", data=changed)
        second = am.source_image(archive)
        assert first != second and am.identify(first) == am.identify(second)
        assert first.read_bytes() == sample and second.read_bytes() == changed
        assert set(first.parent.iterdir()) == {first, second}
    print("PASS ZIP validation, CRC, failed import cleanup, stable reuse, repair and asset-only change")


def translation(root, tool):
    boot = root / am.PAL
    boot.write_bytes(am.identify(root / "direct.iso")[1])
    target = root / "generated"
    def build():
        am.generate(tool, boot, target, "generic")
    build()
    unit = target / "unit_0000.cpp"
    original = unit.read_bytes()
    with patch.object(am, "run", side_effect=AssertionError("Unnecessary retranslation")):
        build()
    unit.write_bytes(b"!" + original[1:])
    build()
    assert unit.read_bytes() == original
    changed = bytearray(boot.read_bytes())
    struct.pack_into("<I", changed, 0x104, 0x24020049)  # addiu v0, zero, 73
    boot.write_bytes(changed)
    build()
    assert unit.read_bytes() != original
    print("PASS unchanged translations reused, same-size damage and changed boot code regenerated")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tool", type=Path)
    parser.add_argument("iso", type=Path, nargs="*")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        selection(root)
        archives(root)
        if args.tool:
            translation(root, args.tool.resolve(strict=True))
    for iso in args.iso:
        serial, elf = am.identify(iso)
        variant = am.layout(serial, elf)
        assert variant == {am.US: "us", am.PAL: "pal"}[serial]
        changed = bytearray(elf)
        changed[0x820] ^= 1
        changed[0x824] ^= 1
        assert am.layout(serial, changed) == "generic"
        print("PASS", serial, variant, hashlib.sha256(elf).hexdigest(), "altered revision generic")


if __name__ == "__main__":
    main()
