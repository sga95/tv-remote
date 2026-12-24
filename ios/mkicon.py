#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Draw the app icon as an opaque RGB PNG, so no picture file has to live in the repository. Standard library only.
Usage: mkicon.py <size> <out.png>
       mkicon.py ico <closed|open> <out.ico>   a Windows icon (16, 32, 48 and 256 pixels) of the same picture; "open" is
                                               the TV with its eye open and a coral light, as in the app's opening animation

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
OPEN = False  # True: the eye open (ios/Intro.swift at k = 0): the upper lid and the lashes mirrored across y = 506, a pupil
EYE_UP = [(x, 1012 - y) for x, y in EYE]
LASHES_UP = tuple((ax, 1012 - ay, bx, 1012 - by) for ax, ay, bx, by in LASHES)
CORAL = (255, 92, 122)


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
        if OPEN:
            if (min(seg(x, y, *e[i], *e[i + 1]) for e in (EYE, EYE_UP) for i in range(48)) <= 16
                    or any(seg(x, y, *l) <= 12 for l in LASHES_UP) or math.hypot(x - 512, y - 506) <= 40):
                c = WHITE
        elif min(seg(x, y, *EYE[i], *EYE[i + 1]) for i in range(48)) <= 16 or any(seg(x, y, *l) <= 12 for l in LASHES):
            c = WHITE
        if math.hypot(x - 760, y - 690) <= 13:
            c = CORAL if OPEN else LED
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


def ico(out, sizes=(16, 32, 48, 256)):
    """A Windows .ico of the picture: the small sizes as plain 32-bit bitmaps, 256 as a PNG, the way Windows itself saves them."""
    images = []
    for size in sizes:
        px = [[pixel(i, j, size) for i in range(size)] for j in range(size)]
        if size == 256:
            rows = b"".join(b"\x00" + b"".join(p + b"\xff" for p in row) for row in px)
            ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)  # 8 bit, colour type 6 (RGBA): an icon's PNG is 32-bit
            data = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b"")
        else:  # header, rows bottom-up as blue green red alpha, then the 1-bit mask (all zero: every pixel shows)
            data = struct.pack("<IiiHHIIiiII", 40, size, size * 2, 1, 32, 0, 0, 0, 0, 0, 0)
            data += b"".join(bytes((p[2], p[1], p[0], 255)) for row in reversed(px) for p in row)
            data += bytes(((size + 31) // 32 * 4) * size)
        images.append((size, data))
    head, at = struct.pack("<HHH", 0, 1, len(images)), 6 + 16 * len(images)
    for size, data in images:
        head += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), at)
        at += len(data)
    with open(out, "wb") as f:
        f.write(head + b"".join(data for _, data in images))


if __name__ == "__main__":
    if sys.argv[1] == "ico":
        OPEN = sys.argv[2] == "open"
        ico(sys.argv[3])
    else:
        main(int(sys.argv[1]), sys.argv[2])
