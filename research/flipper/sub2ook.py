#!/usr/bin/env python3
"""Convert a Flipper SubGhz RAW file (.sub) to rtl_433 OOK text input.

Flipper RAW_Data convention: signed microsecond durations, strictly alternating;
negative = space (RF off), positive = mark (RF on). Verified against the frame
structure: 12 short positive pulses (~420us) = preamble, negative ~4036us = the
intra-burst gap, negative 16-90ms = inter-burst gaps.

rtl_433's pulse_data_load() wants unsigned "<mark_us> <space_us>" pairs, one
per line, optionally preceded by ";freq1 <hz>" headers. A ";" line after data
ends the block, so we emit one block per RAW_Data line: each captured burst
becomes one pulse_data_load chunk (max 256 pairs << PD_MAX_PULSES=1200),
keeping bursts from being split across chunks.

Captures typically start mid-transmission (leading space), which we drop: the
PWM slicer splits rows on gaps, so losing the leading space only shifts the
absolute position of the first burst.

Playback (protocol number is positional in rtl_433_devices.h; confirm with
`rtl_433 -R`):

    python3 sub2ook.py capture.sub capture.ook
    rtl_433 -r ook:capture.ook -R 322                    # encrypted only
    rtl_433 -r ook:capture.ook -R 322:<m0>,...,<m5>      # + serial/button/counter

Usage: sub2ook.py <input.sub> <output.ook>
"""
import sys

inp, out = sys.argv[1], sys.argv[2]

freq = None
blocks = []
with open(inp) as f:
    for line in f:
        line = line.strip()
        if line.lower().startswith("frequency:"):
            freq = line.split(":", 1)[1].strip()
        elif line.startswith("RAW_Data:"):
            vals = [int(v) for v in line[len("RAW_Data:"):].split()]
            if vals:
                blocks.append(vals)

if freq is None:
    sys.exit("no Frequency header found")

n_pairs = 0
with open(out, "w") as f:
    for bi, vals in enumerate(blocks):
        # sanity: signs must strictly alternate (mark/space transition list)
        for a, b in zip(vals, vals[1:]):
            if (a < 0) == (b < 0):
                sys.exit(f"block {bi}: signs not alternating at {a} {b}")
        # drop leading space (capture starts mid-transmission)
        if vals[0] < 0:
            vals = vals[1:]
        f.write(f";freq1 {freq}\n")
        for i in range(0, len(vals) - 1, 2):
            mark, space = vals[i], -vals[i + 1]
            if mark <= 0 or space <= 0:
                sys.exit(f"block {bi}: bad pair at {i}: {vals[i]} {vals[i+1]}")
            f.write(f"{mark} {space}\n")
            n_pairs += 1

print(f"{len(blocks)} blocks, {n_pairs} mark/space pairs -> {out}")
