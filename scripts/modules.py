"""The program modules on the disc.

The American disc keeps parts of its program outside the boot program: memory card, race, options, theater and opening film, Garage Life, network. Each is
loaded to a fixed address when it is needed. The setup translates them together with the boot program. Otherwise each one is translated and compiled while the
game runs, the first time it is loaded. The archives of the European disc hold none.

Left out: modules that are only texts, the developers' debug module, which nothing calls, and the web browser for signing up to the online service. The browser is
larger than all others together. Whoever opens it gets it translated while the game runs, as before.
"""
import struct
import zlib

import disc

MAGIC = b"MWo3"  # the head of a CodeWarrior overlay: number, address, then the bytes of code, data and empty memory, two addresses, and at 32 its name
HEAD = 64
LARGEST = 4 << 20
STEP = 16 << 10
LEAST = 256  # bytes of code; a module with texts alone has 192
UNUSED = ("browser.bin", "debug.bin")


def find(image, files):
    """[(address, bytes)] of every module worth translating in the disc's archives. The game loads each one whole, its head included."""
    found = set()
    for name, (_, _, lba, size) in files.items():
        if not name.endswith(".AFS"):
            continue
        count, = struct.unpack("<I", disc.read_at(image, lba, 4, 4))
        for offset, length in struct.iter_unpack("<II", disc.read_at(image, lba, 8, count * 8)):
            if length < HEAD or disc.read_at(image, lba, offset, 4) != MAGIC:
                continue
            base, code, data = struct.unpack("<3I", disc.read_at(image, lba, offset + 8, 12))
            if base % 4 or not 0x100000 <= base <= 0x8000000 - LARGEST or code % 4 or HEAD + code + data > length or length > LARGEST:
                raise ValueError(f"Damaged program module in {name}")
            if code < LEAST or disc.read_at(image, lba, offset + 32, 32).split(b"\0")[0].decode("latin-1") in UNUSED:
                continue
            found.add((base, disc.read_at(image, lba, offset, length) + bytes(-length % 4)))
    return sorted(found)


def starts(base, data):
    """Where functions may begin, counted from the module's own beginning. The translator follows calls, but a module hands many functions to the game
    as pointers: after each return or jump and its delay slot, where a stack frame is made, and every place in the code that the data names."""
    end = HEAD + struct.unpack_from("<I", data, 12)[0]
    words = struct.unpack(f"<{len(data) // 4}I", data)
    places = {word - base for word in words[end // 4:] if word % 4 == 0 and base + HEAD <= word < base + end}
    at, after = HEAD // 4, True
    while at < end // 4:
        word = words[at]
        if word and after or word >> 16 == 0x27BD and word & 0x8000:  # addiu sp, sp, -N
            places.add(at * 4)
        after = after and not word
        if word & 0xFC1FFFFF == 0x08 or word >> 26 == 2:  # jr, j
            at, after = at + 1, True
        at += 1
    return sorted(places)


def files(found):
    """{name: bytes} for the translator: ADDRESS_CHECKSUM.bin for each module, and entries.txt with the functions of all. The modules of one address get
    the same size, in steps of 16 KiB: the engine looks at its memory in such steps, and a shorter module would not count as all of what lies there."""
    result, entries = {}, []
    for base, data in found:
        size = max(len(other) for address, other in found if address == base)
        data = data.ljust(-(-size // STEP) * STEP, b"\0")
        name = f"{base:08X}_{zlib.crc32(data):08X}"
        result[name + ".bin"] = data
        entries += [f"{name}:{place:X}" for place in starts(base, data)]
    result["entries.txt"] = "\n".join(entries + [""]).encode()
    return result
