"""Compare private US race and intro captures with ADX and MPEG on the same disc.

Analysis only: requires PyAV, NumPy and Pillow. No extracted assets are written.
"""
import argparse
import io
from pathlib import Path
import re
import struct
import wave

import av
import numpy as np
from PIL import Image

from field_audio import check_clock
from hud_race import require
from synthetic_disc import am


def asset(disc, index):
    _, _, sector, length = disc.find("AFS00.AFS")
    offset, size = struct.unpack("<II", am.disc.read_at(disc, sector, 8 + 8*index, 8))
    require(0 < offset < offset + size <= length, "Bad AFS extent")
    return am.disc.read_at(disc, sector, offset, size)


def audio(disc, index):
    # Batch whole ADX blocks instead of asking the demuxer for 32 samples at a time.
    blob = asset(disc, index)
    require(blob[:2] == b"\x80\x00" and blob[4:7] == b"\x03\x12\x04", "Unexpected ADX format")
    start = int.from_bytes(blob[2:4], "big") + 4
    rate, count = struct.unpack_from(">II", blob, 8)
    require(rate == 48000 and blob[7] in (1, 2), "Unexpected audio format")
    block = 18 * blob[7]
    stop = start + (count // 32) * block
    frames = []
    with av.open(io.BytesIO(blob), format="adx") as adx:
        codec = adx.streams.audio[0].codec_context
        step = 1500 * block
        for pos in range(start, stop, step):
            for frame in codec.decode(av.Packet(blob[pos:min(pos+step, stop)])):
                frames.append(frame.to_ndarray())
    return np.concatenate(frames, axis=1).mean(axis=0)


def capture(folder):
    with wave.open(str(folder / "chip.wav"), "rb") as wav:
        require((wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) == (48000, 2, 2), "Bad SPU dump")
        return np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2").reshape(-1, 2).mean(axis=1)


def locate(sound, ref, second):
    # Normalized cross-correlation with the *mixed* waveform, not just file reads.
    start = round(second * 48000)
    clip = ref[start:start+48000]
    clip = clip - clip.mean()
    require(len(clip) >= 24000 and clip.std() > 10, "No usable source audio")
    n = 1 << (len(sound) + len(clip) - 2).bit_length()
    raw = np.fft.irfft(np.fft.rfft(sound, n) * np.fft.rfft(clip[::-1], n), n)
    power = np.cumsum(np.r_[0., sound*sound])
    norm = np.sqrt(np.maximum(1., power[len(clip):] - power[:-len(clip)]) * (clip*clip).sum())
    corr = raw[len(clip)-1:len(sound)] / norm
    i = int(corr.argmax())
    return (i-start)*5/4004, round(float(corr[i]), 4)


def grid(disc, folder, idle):
    sound = capture(folder)
    check_clock(len(sound), 920)
    for index, frame in zip((70, 69, 68, 53), (48, 108, 168, 228)):
        offset, strength = locate(sound, audio(disc, index), .1)
        print("countdown", index, offset, strength)
        require(abs(frame-offset) < 1 and strength > .2, "Countdown lost or shifted")
    music = audio(disc, 8)
    for t in (5, 6, 7, 8, 9, 10):
        offset, strength = locate(sound, music, t)
        print("music", t, offset, strength)
        require(abs(offset-230)*4004 <= 32*5 and strength > .2, "Music lost or shifted")
    text = (folder / "run.log").read_text(errors="replace")
    for sample in ("63068", "331B0", "E0000", "E5C70", "F4988", "0F0B0"):
        voices = [(int(p), int(peak)) for p, peak in
                  re.findall(rf"\d+\.\d+:{sample},(\d+),\d+,\d+,(\d+)", text)]
        peak = max((v for _, v in voices), default=0)
        print("voice", sample, len(voices), "peak", peak)
        if sample == "0F0B0":
            require(peak > 10000, "Missing start effect")
        elif idle:
            require(peak == 0, "Unexpected driving sound at rest")
        else:
            require(peak > 1000 and len({p for p, _ in voices}) > 1, "Missing variable-pitch sound")


def film(disc, folder):
    sound = capture(folder)
    text = (folder / "run.log").read_text(errors="replace")
    require("stopped after 4810 frames" in text, "Expected cold US run through frame 4810")
    # The sound file begins when the chip is enabled, after power-on.
    first = 4810 - len(sound)*5/4004
    music = audio(disc, 240)
    starts = []
    for t in (1, 6, 12, 25, 40, 47):
        offset, strength = locate(sound, music, t)
        starts.append(first + offset)
        print("intro audio", t, round(starts[-1], 3), strength)
        require(strength > .98, "Weak movie audio match")
    require(max(starts) - min(starts) < .1, "Movie audio drift")
    with av.open(io.BytesIO(asset(disc, 241)), format="mpeg") as movie:
        frames = np.asarray([f.reformat(width=40, height=28, format="gray").to_ndarray().flatten()
                             for f in movie.decode(video=0)], dtype="f")
    frames -= frames.mean(axis=1, keepdims=True)
    frames /= frames.std(axis=1, keepdims=True) + .01
    anchored, checked = [], []
    for tick in range(1770, 4801, 30):
        file = folder / f"frame_{tick:05}.ppm"
        with Image.open(file) as src:
            img = np.asarray(src.convert("L").resize((40, 28)), dtype="f").flatten()
        if img.std() < 12:
            continue
        scores = (frames * ((img-img.mean())/img.std())).mean(axis=1)
        best = int(scores.argmax())
        # A held title or a repeated picture cannot tell us the offset.
        # Require a good match at the expected time even for these.
        expected = (tick-1738)//2
        checked.append(float(scores[expected]))
        require(scores[expected] > .95, f"Wrong image at {tick}: best {best}, expected {expected}")
        if scores[best] - scores[np.abs(np.arange(len(scores)) - best) > 3].max() > .02:
            anchored.append(tick)
            require(tick - 2*best == 1738, f"Movie timing changed at {tick}")
    print("intro images", len(checked), "min correlation", round(min(checked), 4),
          "unambiguous", len(anchored), "audio minus video (vblanks)", round(starts[0]-1738, 3))
    require(len(anchored) >= 40 and anchored[0] < 1900 and anchored[-1] > 4600, "Too few motion anchors")
    require(abs(starts[0] - 1738) <= 2, "Audio and video starts differ by over one picture")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--disc", type=Path, required=True)
    parser.add_argument("--grid", type=Path)
    parser.add_argument("--idle", type=Path)
    parser.add_argument("--film", type=Path)
    args = parser.parse_args()
    require(args.grid or args.idle or args.film, "Provide captures")
    require(am.layout(*am.identify(args.disc)) == "us", "Expected supported US disc")
    disc = am.disc.Image(args.disc)
    try:
        if args.grid:
            grid(disc, args.grid, False)
        if args.idle:
            grid(disc, args.idle, True)
        if args.film:
            film(disc, args.film)
    finally:
        disc.file.close()
