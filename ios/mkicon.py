#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Draw the app icon as an opaque RGB PNG, so no picture file has to live in the repository. Standard library only.
Usage: mkicon.py <size> <out.png>

The picture ("neon violet"): a television whose screen shows a closed eye, the TV that does not watch you.
Violet line on near black, with a soft violet glow and a small green light, in the colours of SGA OS.
Shapes are measured on a 1024 x 1024 grid; each pixel averages 4 x 4 samples, so the edges are smooth."""
import math, struct, sys, zlib

BG, BODY, WHITE, LED = (11, 13, 16), (15, 16, 22), (236, 236, 242), (63, 224, 163)
GLOW = (139, 92, 246)                              # violet of the glow
LINE_A, LINE_B = (212, 196, 255), (139, 92, 246)   # the line goes from light lilac (top left) to violet (bottom right)


def line_colour(x, y):
    t = min(1.0, max(0.0, ((x - 196) + (y - 196)) / 1240))
    return tuple(round(a + (b - a) * t) for a, b in zip(LINE_A, LINE_B))


def seg(px, py, ax, ay, bx, by):  # distance from a point to a segment
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def rrect(px, py, x, y, w, h, r):  # signed distance to a rounded rectangle (negative inside)
    qx, qy = abs(px - (x + w / 2)) - (w / 2 - r), abs(py - (y + h / 2)) - (h / 2 - r)
    return math.hypot(max(qx, 0), max(qy, 0)) + min(max(qx, qy), 0) - r


# The closed eye: a quadratic curve from (352, 506) through control (512, 616) to (672, 506), cut into short segments.
EYE = [((1 - t) ** 2 * 352 + 2 * (1 - t) * t * 512 + t * t * 672, (1 - t) ** 2 * 506 + 2 * (1 - t) * t * 616 + t * t * 506)
       for t in (i / 48 for i in range(49))]
LASHES = ((390, 546, 362, 594), (450, 572, 438, 626), (512, 580, 512, 636), (574, 572, 586, 626), (634, 546, 662, 594))
ANTENNAS = ((440, 300, 372, 206), (584, 300, 652, 206))


def sample(x, y):
    """The colour at one point of the 1024 grid, painted back to front."""
    d = math.hypot(x - 512, y - 563) / 563  # violet glow, strongest behind the TV, gone at the edges
    a = 0.45 * max(0.0, 1 - d)
    c = tuple(round(b + (g - b) * a) for b, g in zip(BG, GLOW))
    if any(seg(x, y, *s) <= 15 for s in ANTENNAS):
        c = line_colour(x, y)
    tv = rrect(x, y, 196, 300, 632, 440, 110)
    if tv <= 17:  # the frame: a 34-wide line on the edge of the TV, dark screen inside
        c = line_colour(x, y) if tv >= -17 else BODY
    if tv < -17:
        if min(seg(x, y, *EYE[i], *EYE[i + 1]) for i in range(48)) <= 16 or any(seg(x, y, *l) <= 12 for l in LASHES):
            c = WHITE
        if math.hypot(x - 760, y - 690) <= 13:
            c = LED
    if rrect(x, y, 452, 772, 120, 22, 11) <= 0:  # the stand
        c = line_colour(x, y)
    return c


def pixel(i, j, size, n=4):
    acc = [0, 0, 0]
    for sy in range(n):
        for sx in range(n):
            c = sample((i + (sx + 0.5) / n) * 1024 / size, (j + (sy + 0.5) / n) * 1024 / size)
            acc[0] += c[0]; acc[1] += c[1]; acc[2] += c[2]
    return bytes(round(v / (n * n)) for v in acc)


def chunk(tag, data):
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


def main(size, out):
    rows = bytearray()
    for j in range(size):
        rows.append(0)  # filter type 0 for this scanline
        for i in range(size):
            rows.extend(pixel(i, j, size))
    ihdr = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)  # 8 bit, colour type 2 (RGB), no alpha
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(rows), 9)) + chunk(b"IEND", b"")
    with open(out, "wb") as f:
        f.write(png)


if __name__ == "__main__":
    main(int(sys.argv[1]), sys.argv[2])
