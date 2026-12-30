"""Check port 1 controls in a private PS2_PAD_LOG=1 session."""
import argparse
from pathlib import Path
import re


def check(text, profile, scripted=False):
    def need(ok, message):
        if not ok:
            raise ValueError(message)

    need(text.count("[run] started with:") == 1 and text.count("[window] closed") == 1
         and "[crash]" not in text and "not a step" not in text, "Expected one complete window session")
    env = next((line.split() for line in text.splitlines() if line.startswith("[env] ")), [])
    need(f"PS2_PAD_PROFILE={profile}" in env and "PS2_PAD_LOG=1" in env,
         "Check the selected layout and set PS2_PAD_LOG=1")
    virtual = any(key.startswith("PS2_PAD_SCRIPT=") for key in env) or "on virtual controllers" in text
    virtual |= "(virtual) in port 1" in text
    need(virtual == scripted, "Use --scripted only for virtual input tests")
    if profile != "wheel":
        need(re.search(r"^\[pad\] .+ in port 1$", text, re.M), "No controller on port 1")
    need("port 1 poll: pad is in analog" in text, "No guest analog poll")
    rows = [(int(mask, 16), int(x), int(lt), int(rt)) for mask, x, lt, rt in re.findall(
        r"^\[pad\] frame \d+ port 1 buttons ([0-9A-F]{4}) [^,]+, left stick (\d+) \d+, "
        r"right stick \d+ \d+, l[2t] (\d+) r[2t] (\d+)$", text, re.M)]
    need(rows, "No port 1 input changes")
    need(min(row[1] for row in rows) <= 16 and max(row[1] for row in rows) >= 239,
         "Turn fully left and right")
    buttons = (0x100, 0x200) if profile == "classic" else (0x8000, 0x4000)
    last_release = 0
    for axis, button, label in zip((2, 3), buttons, ("brake / LT", "gas / RT")):
        # Require a single stroke. A separate digital press after a partial
        # release must not count as reaching full pressure.
        partial = full = released = False
        for i, row in enumerate(rows):
            pressure = row[axis]
            if row[0] & button:
                partial |= 32 <= pressure <= 223
                full |= partial and pressure == 255
            else:
                if full and not pressure:
                    released = True
                    last_release = max(last_release, i)
                    break
                partial = full = False
        need(released, f"Missing partial → full → release sequence: {label}")
    need(any(mask == 0 and abs(x - 128) <= 16 and not lt and not rt
             for mask, x, lt, rt in rows[last_release:]), "No return to neutral after both releases")
    return len(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=["classic", "racing-triggers", "wheel"])
    parser.add_argument("log", type=Path)
    parser.add_argument("--scripted", action="store_true", help="Check a virtual test run instead")
    args = parser.parse_args()
    try:
        count = check(args.log.read_text(errors="replace"), args.profile, args.scripted)
    except ValueError as error:
        parser.error(str(error))
    source = "scripted" if args.scripted else "unscripted"
    print(f"PASS {source} {args.profile}: {count} port 1 changes, steering and pressure sequences")
