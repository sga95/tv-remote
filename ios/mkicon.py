#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Draw the app icon as an opaque RGB PNG, so no picture file has to live in the repository. Standard library only.
Usage: mkicon.py <size> <out.png>"""
import struct, sys, zlib

def chunk(tag, data):
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

def pixel(x, y):  # x, y in 0..1
    bg, body, dot = (10, 10, 15), (28, 34, 32), (143, 208, 163)
    if 0.34 <= x <= 0.66 and 0.14 <= y <= 0.86:
        if (x - 0.5) ** 2 + (y - 0.30) ** 2 <= 0.07 ** 2:
            return dot
        if (x - 0.5) ** 2 + (y - 0.58) ** 2 <= 0.11 ** 2 and (x - 0.5) ** 2 + (y - 0.58) ** 2 >= 0.07 ** 2:
            return dot
        return body
    return bg

def main(size, out):
    rows = bytearray()
    for j in range(size):
        rows.append(0)  # filter type 0 for this scanline
        for i in range(size):
            rows.extend(pixel((i + 0.5) / size, (j + 0.5) / size))
    ihdr = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)  # 8 bit, colour type 2 (RGB), no alpha
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(rows), 9)) + chunk(b"IEND", b"")
    with open(out, "wb") as f:
        f.write(png)

if __name__ == "__main__":
    main(int(sys.argv[1]), sys.argv[2])
