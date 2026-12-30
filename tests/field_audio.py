"""Locate the exact 32-frame SPU2 batches at each VBlank in a continuous recording."""
import math


def field_lengths(events, fields):
    """Count stereo bytes at each refresh, including both visits after a rewind."""
    sequence = iter(fields)
    target, count, previous = next(sequence, None), 0, 0.0
    for line in events:
        wall, size, queued, frame = line.split()
        wall, queued, frame = float(wall), float(queued), int(frame)
        if not (math.isfinite(wall) and wall >= previous and math.isfinite(queued) and queued >= 0):
            raise ValueError(f"Bad SPU2 timestamp or queue: {line}")
        previous = wall
        if target is None:
            raise ValueError("Trailing SPU2 event")
        if size == "32" and frame == target-1:
            count += 128
        elif size == "100000" and frame == target:
            yield target, count
            target, count = next(sequence, None), 0
        else:
            raise ValueError(f"Unexpected SPU2 event for field {target}: {line}")
    if target is not None:
        raise ValueError("Incomplete field log")


def field_offsets(events, pcm, *, first, last):
    """Map the last completed guest field to its byte offset in stereo S16 PCM."""
    if not 0 <= first < last:
        raise ValueError("Invalid field interval")
    offsets = {first: 0}
    for frame, count in field_lengths(events, range(first+1, last+1)):
        offsets[frame] = offsets[frame-1]+count
    if offsets[last] != len(pcm):
        raise ValueError("Incomplete field log or chip recording")
    return offsets


def check_span(pcm, *, first, last, pal):
    """Check a running chip's duration; batch phase is unknown at each endpoint."""
    fifths = 4800 if pal else 4004
    if (not 0 <= first < last or len(pcm) % 128 or not any(pcm) or
            abs(5*len(pcm) - 4*(last-first)*fifths) > 4*5*32):
        raise ValueError(f"Unexpected SPU2 recording for fields {first} to {last}")


def active_tail(reference, offsets, *, start, last, pal):
    """Bound each measured position relative to a field after oscillator startup."""
    if not 0 <= start < last or offsets[last] != len(reference) or not 0 <= offsets[start] < len(reference):
        raise ValueError("Missing audio segment")
    tail = reference[offsets[start]:]
    check_span(tail, first=start, last=last, pal=pal)
    fifths = 4800 if pal else 4004
    for frame in range(start+1, last+1):
        for origin in (start, frame-1):
            diff = offsets[frame]-offsets[origin]
            if diff % 128 or abs(5*diff - 4*(frame-origin)*fifths) > 4*5*32:
                raise ValueError(f"Unexpected SPU2 clock at field {frame}")
    return tail


def check_clock(samples, fields, *, pal=False):
    """The chip emits full batches only. Endpoint phases can differ by one batch."""
    fifths = 4800 if pal else 4004
    if fields <= 0 or samples <= 0 or samples % 32 or abs(5*samples - fields*fifths) > 160:
        raise ValueError(f"Unexpected {samples} samples in {fields} fields")


def push_count(events, first, last, *, capped):
    """Uncapped runs omit VBlank markers but still label every chip batch."""
    if capped:
        lengths = field_lengths(events, range(first+1, last+1))
    else:
        counts = [0] * (last-first)
        previous, current = 0.0, first
        for line in events:
            wall, size, queued, frame = line.split()
            wall, queued, frame = float(wall), float(queued), int(frame)
            if not (math.isfinite(wall) and wall >= previous and math.isfinite(queued) and queued >= 0
                    and size == "32" and current <= frame < last):
                raise ValueError(f"Unexpected uncapped SPU2 event: {line}")
            previous, current = wall, frame
            counts[frame-first] += 128
        lengths = enumerate(counts, first+1)
    total = low = high = 0
    for frame, size in lengths:
        if size not in (800*4, 832*4):
            raise ValueError(f"Unexpected chip batch count at field {frame}")
        total += size//4
        check_clock(total, frame-first)
        residual = 5*total - (frame-first)*4004
        low, high = min(low, residual), max(high, residual)
        if high-low > 160:
            raise ValueError(f"Inconsistent SPU2 phase at field {frame}")
    check_clock(total, last-first)
    return total


def rewind(reference, restored, first_events, rewind_events, start, *, pal):
    save, load, end = start+60, start+90, start+180
    offsets = field_offsets(first_events, reference, first=start, last=end)
    active_tail(reference, offsets, start=start, last=end, pal=pal)
    if restored != reference[:offsets[load]] + reference[offsets[save]:]:
        raise ValueError("F8 changed the source mix")
    sequence = [*range(start+1, load+1), *range(save+1, end+1)]
    for frame, size in field_lengths(rewind_events, sequence):
        if size != offsets[frame] - offsets[frame-1]:
            raise ValueError(f"F8 changed the chip batch count at field {frame}")
