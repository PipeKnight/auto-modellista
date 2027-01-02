"""The program modules of a made-up archive: found, refused when damaged, and written for the translator. No disc is needed."""
from pathlib import Path
import struct
import sys
import tempfile
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import modules


def module(base, code=b"\x08\0\xe0\x03" * 99, data=b"data", stated=None, name=b"game.bin"):
    head = struct.pack("<4s7I", b"MWo3", 1, base, len(code) if stated is None else stated, len(data), 256, 0, 0)
    return (head + name).ljust(modules.HEAD, b"\0") + code + data


def found(*entries):
    at, table, body = 8 + 8 * len(entries), b"", b""
    for entry in entries:
        table += struct.pack("<II", at + len(body), len(entry))
        body += entry
    archive = b"AFS\0" + struct.pack("<I", len(entries)) + table + body
    with mock.patch.object(modules.disc, "read_at", lambda image, lba, at, size: archive[at:at + size]):
        return modules.find(None, {"AFS01_PU.AFS": (0, 0, 0, len(archive)), "BOOT.ELF": (0, 0, 0, 9)})


first, second = module(0x640000), module(0x680000, data=b"odd")
assert found(b"", b"music" * 99, second, first, first) == [(0x640000, first), (0x680000, second + b"\0")]
assert found(module(0x640000, name=b"browser.bin"), module(0x640000, name=b"debug.bin"), module(0x640000, code=bytes(192))) == []
assert found(b"MWo3") == [] and found(b"music" * 99) == []
for broken in (module(0x640002), module(0x10), module(0x640000, stated=4096), module(0x640000, stated=2)):
    try:
        found(broken)
    except ValueError as error:
        assert "program module" in str(error)
    else:
        raise AssertionError("a damaged module was taken")
with tempfile.TemporaryDirectory() as folder:
    modules.write(found(first, second), Path(folder) / "new")
    names = sorted(p.name for p in (Path(folder) / "new").iterdir())
    assert [n[:9] for n in names] == ["00640000_", "00680000_"] and all(len(n) == 21 and n.endswith(".bin") for n in names)
print("program modules: found, refused and written as they should be")
