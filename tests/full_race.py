"""Replay private Suzuka pad inputs, then reload the finish in a fresh process."""
import argparse
from array import array
import hashlib
import os
from pathlib import Path
import re
import struct
import subprocess
import tempfile
import wave

from field_audio import check_clock
from synthetic_disc import am
from hud_race import image, require, visible


def check_laps(text, save):
    # Independent of the on-screen lap number: check that the player's
    # car actually visits the east end, hairpin, west end, then the grid.
    gates = [(2209, 512), (822, 153), (85, 306), (1880, 262)]
    passed = []
    position = {}
    base = None
    pattern = r"^\[track\] frame (\d+) (pointer 0053F170 -> |[0-9A-F]{8} )([0-9A-F]{8})$"
    for frame, address, word in re.findall(pattern, text, re.M):
        frame = int(frame)
        if frame >= save or len(passed) == 12:
            break
        if address.startswith("pointer"):
            base = int(word, 16)
            position.clear()
            continue
        require(base is not None, "Missing car pointer in trace")
        position[int(address, 16)-base] = struct.unpack(">f", bytes.fromhex(word))[0]
        if 0 not in position or 8 not in position:
            continue
        x, z = gates[len(passed) % 4]
        if (position[0]-x)**2 + (position[8]-z)**2 < 40**2:
            passed.append(frame)
    print("Suzuka sector visits:", passed)
    require(len(passed) == 12, "Did not drive three complete laps")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--disc", type=Path, required=True)
    parser.add_argument("--runner", type=Path, required=True)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--start", type=Path, help="default: WORK/qa/race.state")
    parser.add_argument("--save", type=int, required=True, help="F5 frame on the results screen")
    parser.add_argument("--card", type=Path, help="copy this private card before starting")
    parser.add_argument("--existing", type=Path)
    args = parser.parse_args()
    work = args.work.resolve(strict=True)
    disc = args.disc.resolve(strict=True)
    serial, elf = am.identify(disc)
    require(am.layout(serial, elf) == "us" and (work / serial).read_bytes() == elf, "US disc mismatch")
    state = (args.start or work / "qa/race.state").resolve(strict=True)
    inputs = args.inputs.resolve(strict=True)
    data = inputs.read_text(errors="replace")
    begin = int(re.search(r"^start state .* frame (\d+)$", data, re.M)[1])
    end = int(re.search(r"^e (\d+)$", data, re.M)[1])
    save = args.save
    require(begin < save - 600 and save + 60 <= end, "Need at least one second of results after F5")
    require(all(int(f) <= save for f in re.findall(r"^p[12] (\d+) ", data, re.M)), "Input after save")
    checks = list(range((begin//15 + 1)*15, end+1, 15))
    require([int(f) for f in re.findall(r"^h (\d+) ", data, re.M)] == checks, "Incomplete recording")
    root = args.existing.resolve(strict=True) if args.existing else Path(tempfile.mkdtemp(prefix="finish-", dir=work / "qa"))
    print(root, hashlib.sha256(inputs.read_bytes()).hexdigest(), flush=True)
    card = root / "test.ps2"
    if not args.existing:
        initial = args.card or inputs.with_suffix(inputs.suffix + ".ps2")
        require(initial.stat().st_size == 8650752, "Need the recorded card or --card")
        card.write_bytes(initial.read_bytes())
    matched = [save + 5, save + 30, save + 60, end]

    def run(name, start, loaded, flags, shots):
        folder = root / name
        log = folder / "run.log"
        sound = folder / "chip.wav"
        if not args.existing:
            folder.mkdir()
            env = {k: v for k, v in os.environ.items() if not k.startswith(("SDL_", "PS2_", "AM_")) or
                   k in ("PS2_VU_CXX", "PS2_EE_CXX")}
            env.update(PS2_GPU_BACKEND="vulkan", PS2_GS="gpu", PS2_SCALE="1", PS2_DUMP_AUDIO=str(sound),
                       PS2_TRACK="@53f170+60,c", PS2_NO_LOG_COPY="1", PS2_VU_LIVE_JOBS="1", PS2_EE_LIVE_JOBS="1",
                       PS2_EE_LIVE=str(work / ("live" + am.BUILD_SUFFIX) / "ee"), PS2_VU_LIVE=str(work / ("live" + am.BUILD_SUFFIX) / "vu"),
                       PS2_ENHANCED_SETTINGS=str(root / "graphics.ini"), PS2_PAD_PROFILE="classic")
            if name == "race":
                env["PS2_TEST_KEYS"] = f"{save}:save"
            captures = sorted(set(shots + (transitions if name == "race" else [])))
            cmd = [args.runner.resolve(), work / serial, "--disc", disc, "--game-dir", root, "--quick-dir", root,
                   "--memcard", card, "--load-state", loaded, "--frames", str(end), "--frames-dir", folder,
                   "--frame-every", "0", "--rtc", str(am.warmup.REPLAY_EPOCH), *flags,
                   *(a for frame in captures for a in ("--frame-at", str(frame)))]
            with log.open("xb") as out:
                subprocess.run(cmd, check=True, cwd=folder, env=env, stdout=out, stderr=out, timeout=5400)
        text = log.read_text(errors="replace")
        stop = re.search(rf"stopped after {end} frames, (\d+) cycles", text)
        require(stop and f"loaded frame {start}" in text and " on Vulkan" in text and
                not any(s in text for s in ("[crash]", "[gpu] error", "missing code at", "[gpu] map failed")), str(log))
        if name == "race":
            require(f"{len(checks)} checkpoints all equal" in text and "[state] quick save " in text,
                    "Missing replay checkpoints or save")
            check_laps(text, save)
        for frame in shots:
            require(visible(image(folder, frame)), f"Empty capture {name} {frame}")
        with wave.open(str(sound), "rb") as f:
            require((f.getframerate(), f.getnchannels(), f.getsampwidth()) == (48000, 2, 2), "Wrong SPU format")
            pcm = array("h", f.readframes(f.getnframes()))
        check_clock(len(pcm)//2, end-start)
        if name == "race":
            # Check both channels independently during play. The game can mute
            # its soundtrack while switching to the results or replay.
            for tick in range(0, save-start-600, 60):
                second = pcm[2*round(tick*4004/5):2*round((tick+60)*4004/5)]
                require(any(second[::2]) and any(second[1::2]), f"Silent channel near {start+tick}")
        print(name, stop[1], "cycles,", len(pcm)//2, "stereo frames,", min(pcm), max(pcm), flush=True)
        return stop[1], pcm

    moving = list(range(begin + 600, save - 600, 600))
    shots = moving + [save, *matched]
    # Also capture the scrolling standings, fades and automatic replay.
    # Black is legitimate during the scene change.
    transitions = list(range(save - 420, min(end, save + 540), 15))
    original, audio = run("race", begin, state, ["--replay", inputs], shots)
    require(len({hashlib.sha256(image(root / "race", f)).digest() for f in moving}) >= 5, "Insufficient race motion")
    quick, = (root / "states").glob("quick_*.state")
    copy = quick.with_suffix(".state.ps2").read_bytes()
    require(len(copy) == 8650752 and card.read_bytes() == copy, "Card mismatch")
    resumed, after = run("resume", save, quick, ["--no-record"], matched)
    require(original == resumed and card.read_bytes() == copy, "Clock or card changed")
    for frame in matched:
        require(image(root / "race", frame) == image(root / "resume", frame), f"Results changed at {frame}")
    require(after and audio[-len(after):] == after, "Results sound changed after reload")
    print("PASS independent results reload: card, RGB, PCM and cycles. Inspect laps and finishing order in captures.")


if __name__ == "__main__":
    main()
