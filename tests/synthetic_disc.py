"""Small synthetic ISO for packaged launcher tests. No extracted game data."""
from pathlib import Path
import struct
import sys
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import am


def image(serial, *, config=None, program=None, files=None):
    sector = 2048
    data = bytearray(32 * sector)
    descriptor = 16 * sector
    data[descriptor:descriptor+7] = b"\x01CD001\x01"
    data[17*sector:17*sector+7] = b"\xffCD001\x01"

    def number(pos, value):
        struct.pack_into("<I", data, pos, value)
        struct.pack_into(">I", data, pos+4, value)

    def record(pos, name, lba, size, flags):
        length = (34 + len(name)) & ~1
        data[pos] = length
        number(pos+2, lba)
        number(pos+10, size)
        data[pos+25] = flags
        data[pos+28:pos+32] = b"\x01\x00\x00\x01"
        data[pos+32] = len(name)
        data[pos+33:pos+33+len(name)] = name
        return pos + length

    number(descriptor+80, 32)
    struct.pack_into("<H", data, descriptor+128, sector)
    struct.pack_into(">H", data, descriptor+130, sector)
    record(descriptor+156, b"\0", 18, sector, 2)
    pos = record(18*sector, b"\0", 18, sector, 2)
    pos = record(pos, b"\1", 18, sector, 2)
    # A conditional branch to itself and a delay slot: the host must reach
    # the requested vblank count, even without a renderer or input.
    if program is None:
        program = bytearray(am.fixture()[1])
        struct.pack_into("<I", program, 0x100, 0x1000ffff)
    if config is None:
        config = f"BOOT2 = cdrom0:\\{serial};1\r\n".encode()
    if files is None:
        files = [(f"AFS0{i}.AFS", struct.pack("<4sIII", b"AFS\0", 1, 16, 1) + bytes([i])) for i in range(3)]
    for lba, (name, payload) in enumerate([("SYSTEM.CNF", config), (serial, program), *files], 19):
        assert len(payload) <= sector and lba < 32
        pos = record(pos, (name + ";1").encode(), lba, len(payload), 0)
        data[lba*sector:lba*sector+len(payload)] = payload
    return data


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    iso = folder / "test disc.iso"
    with iso.open("xb") as file:
        file.write(image(am.PAL))
    with zipfile.ZipFile(folder / "test disc.zip", "x", zipfile.ZIP_DEFLATED) as archive:
        archive.write(iso, "nested/test disc.iso")
