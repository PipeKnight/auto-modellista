"""The program modules of a made-up archive: found, refused when damaged, and made ready for the translator. No disc is needed."""
from pathlib import Path
import struct
import sys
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

RETURN, FRAME, JUMP = b"\x08\0\xe0\x03", b"\xf0\xff\xbd\x27", b"\x10\0\x19\x08"  # jr ra, addiu sp, j 0x640040
code = RETURN + bytes(12) + b"abcd" + FRAME + JUMP + bytes(4) + b"efgh" + b"ijkl" * 60
small = module(0x640000, code, data=struct.pack("<4I", 0x640060, 0x640062, 0x640010, 0x640000 + modules.HEAD + len(code)))
assert modules.starts(0x640000, small) == [0x40, 0x50, 0x54, 0x60]  # after the return past the empty words, the stack frame, after the jump and named by the data
large = module(0x640000, RETURN * 5000)
made = modules.files([(0x640000, small), (0x640000, large), (0x680000, first)])
names = sorted(made)
assert [n[:9] for n in names] == ["00640000_", "00640000_", "00680000_", "entries.t"] and [len(made[n]) for n in names[:3]] == [0x8000, 0x8000, 0x4000]
assert all(made[n][:4] == modules.MAGIC and int(n[9:17], 16) == modules.zlib.crc32(made[n]) for n in names[:3])
one = next(n for n in names if made[n].startswith(small))
assert one[:-4] + ":54\n" in made["entries.txt"].decode() and made[one][len(small):].strip(b"\0") == b""
print("program modules: found, refused and given to the translator as they should be")
