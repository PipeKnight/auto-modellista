"""Check two local Linux player logs after launching the US Steam shortcut twice."""
import argparse
from pathlib import Path
import re


def check(log, scripted):
    text = log.read_text(errors="replace")

    def need(ok, message):
        if not ok:
            raise ValueError(f"{log.name}: {message}")

    need(text.count("[run] started with:") == 1 and text.count("[window] closed") == 1
         and "[crash]" not in text, "expected one complete session")
    start = next(line for line in text.splitlines() if line.startswith("[run] started with:"))
    need("SLUS_206.42" in start and "--fullscreen" in start and "--aspect 16:9" in start,
         "expected the US fullscreen preset")
    env = next((line.split() for line in text.splitlines() if line.startswith("[env] ")), [])
    for token in ("PS2_SCALE=3", "PS2_PAD_PROFILE=racing-triggers", "PS2_LOOK=4"):
        need(token in env, f"missing {token}")
    virtual = "on virtual controllers" in text or "(virtual) in port 1" in text
    virtual |= any(item.startswith("PS2_PAD_SCRIPT=") for item in env)
    need(virtual == scripted, "use --scripted only for virtual controller scripts")
    for token in ("[window] started fullscreen", "[window] presenting through WebGPU",
                  " on Vulkan", "at 3x", "port 1 poll: pad is in analog"):
        need(token in text, f"missing {token}")
    need(re.search(r"^\[pad\] .+ in port 1$", text, re.M), "no controller on port 1")
    need("this picture is dropped" not in text, "swap-chain image dropped; check the display and window manager")
    menu = text.find("[menu] the quick menu opens (Select + Start")
    need(menu >= 0 and text.find("[menu] the quick menu closes", menu) > menu,
         "open and close the quick menu with the pad")
    card = re.search(r"^\[mc\] card in slot 1: (.+/player/memorycard\.ps2)(?: |$)", text, re.M)
    need(card, "missing player card path")
    player = Path(card[1]).parent
    need(player.parent.name == "SLUS_206.42-62d6380687050d42", "unexpected disc build")
    for match in re.finditer(r"^\[state\] quick save (.+\.state) \(", text, re.M):
        state = Path(match[1])
        load = text.find(f"[state] quick load {state} (frame ", match.end())
        if (load > 0 and state.parent == player / "states"
                and "Saved (F5)" in text[match.end():load] and "Loaded (F8)" in text[load:]):
            return player, state.name
    raise ValueError(f"{log.name}: save with F5, then load that state with F8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first", type=Path)
    parser.add_argument("relaunch", type=Path)
    parser.add_argument("--scripted", action="store_true", help="accept only scripted QA sessions")
    args = parser.parse_args()
    try:
        first, a = check(args.first, args.scripted)
        second, b = check(args.relaunch, args.scripted)
        if first != second or a == b:
            parser.error("Expected two separate saves in the same profile")
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print("PASS: two US fullscreen 3x sessions, pad menu, F5/F8, same player directory")


if __name__ == "__main__":
    main()
