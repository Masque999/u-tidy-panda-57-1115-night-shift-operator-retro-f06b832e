#!/usr/bin/env python3
"""Night Shift Operator - retro-futuristic mission patch.

Draws one 1024x1024 high-contrast mission patch with the standard
library only: a small supersampling rasteriser plus a PNG encoder.
The emblem is an autonomous robot operator under a crescent moon,
ringed by an orbit swoosh, over mid-century horizon stripes.
"""

import math
import os
import struct
import zlib

SIZE = 1024
SS = 2                      # supersampling factor
W = SIZE * SS
H = SIZE * SS

# Mid-century screen-print palette: ink navy, warm cream, signal
# orange, retro teal and a muted gold.  Everything sits on one of
# these few flat colours so the patch reads at sleeve size.
INK = (7, 13, 36)
NAVY = (16, 27, 60)
NAVY_DEEP = (10, 18, 44)
CREAM = (244, 232, 200)
PAPER = (250, 243, 220)
ORANGE = (228, 87, 46)
EMBER = (240, 120, 52)
GOLD = (238, 178, 76)
TEAL = (42, 157, 143)
TEAL_DARK = (24, 102, 98)
RED = (190, 52, 44)

canvas = bytearray(bytes(INK) * (W * H))


def _span(y, x0, x1, colour):
    """Fill one horizontal run on row y (supersampled coords)."""
    if y < 0 or y >= H:
        return
    x0 = max(0, int(math.ceil(x0)))
    x1 = min(W - 1, int(math.floor(x1)))
    if x1 < x0:
        return
    start = (y * W + x0) * 3
    canvas[start:start + (x1 - x0 + 1) * 3] = bytes(colour) * (x1 - x0 + 1)


def rect(x0, y0, x1, y1, colour):
    for y in range(int(y0 * SS), int(y1 * SS) + 1):
        _span(y, x0 * SS, x1 * SS, colour)


def circle(cx, cy, r, colour):
    for y in range(int((cy - r) * SS), int((cy + r) * SS) + 1):
        dy = y / SS - cy
        if abs(dy) > r:
            continue
        dx = math.sqrt(r * r - dy * dy)
        _span(y, (cx - dx) * SS, (cx + dx) * SS, colour)


def ellipse(cx, cy, rx, ry, colour):
    for y in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
        dy = (y / SS - cy) / ry
        if abs(dy) > 1:
            continue
        dx = rx * math.sqrt(1 - dy * dy)
        _span(y, (cx - dx) * SS, (cx + dx) * SS, colour)


def polygon(points, colour):
    """Scanline polygon fill; points are (x, y) in output coords."""
    ys = [p[1] for p in points]
    for y in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
        py = y / SS
        nodes = []
        for i in range(len(points)):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % len(points)]
            if (y1 <= py < y2) or (y2 <= py < y1):
                nodes.append(x1 + (py - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            _span(y, nodes[i] * SS, nodes[i + 1] * SS, colour)


def rounded_rect(x0, y0, x1, y1, r, colour):
    rect(x0 + r, y0, x1 - r, y1, colour)
    rect(x0, y0 + r, x1, y1 - r, colour)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        circle(cx, cy, r, colour)


def thick_line(x0, y0, x1, y1, width, colour):
    steps = max(2, int(math.hypot(x1 - x0, y1 - y0) * 2))
    for i in range(steps + 1):
        t = i / steps
        circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, width / 2, colour)


def arc(cx, cy, rx, ry, start_deg, end_deg, width, colour, tilt=0.0):
    """Stamp circles along an elliptical arc, optionally tilted."""
    steps = max(8, int(abs(end_deg - start_deg) * 2))
    cos_t, sin_t = math.cos(tilt), math.sin(tilt)
    for i in range(steps + 1):
        a = math.radians(start_deg + (end_deg - start_deg) * i / steps)
        ex, ey = rx * math.cos(a), ry * math.sin(a)
        circle(cx + ex * cos_t - ey * sin_t,
               cy + ex * sin_t + ey * cos_t, width / 2, colour)


def star(cx, cy, r_outer, r_inner, colour, points=5, rot=-math.pi / 2):
    pts = []
    for i in range(points * 2):
        r = r_outer if i % 2 == 0 else r_inner
        a = rot + i * math.pi / points
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    polygon(pts, colour)


def sparkle(cx, cy, r, colour):
    polygon([(cx, cy - r), (cx + r * 0.22, cy - r * 0.22),
             (cx + r, cy), (cx + r * 0.22, cy + r * 0.22),
             (cx, cy + r), (cx - r * 0.22, cy + r * 0.22),
             (cx - r, cy), (cx - r * 0.22, cy - r * 0.22)], colour)


def clipped_band(y0, y1, colour, cx=512, cy=512, r=428):
    """Horizontal band clipped to the patch's inner circle."""
    for y in range(int(y0 * SS), int(y1 * SS) + 1):
        dy = y / SS - cy
        if abs(dy) > r:
            continue
        dx = math.sqrt(r * r - dy * dy)
        _span(y, (cx - dx) * SS, (cx + dx) * SS, colour)


# --- 5x7 block lettering -------------------------------------------
# Bold, square, correctly spelled: drawn as filled cells and softened
# by the supersampling downscale, like lettering on a printed patch.
FONT = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "V": ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "0": ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    "2": ("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
    "7": ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    "8": ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    " ": ("00000",) * 7,
    ".": ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    "-": ("00000", "00000", "00000", "01110", "00000", "00000", "00000"),
}


def text_width(text, cell, tracking):
    return len(text) * (5 * cell + tracking) - tracking


def draw_text(text, cx, top, cell, tracking, colour):
    x = cx - text_width(text, cell, tracking) / 2
    for ch in text:
        glyph = FONT[ch]
        for row in range(7):
            for col in range(5):
                if glyph[row][col] == "1":
                    rect(x + col * cell, top + row * cell,
                         x + (col + 1) * cell, top + (row + 1) * cell,
                         colour)
        x += 5 * cell + tracking


def draw_stars(seed, count, cx, cy, r_max, r_min=0):
    """Deterministic starfield inside an annulus (no randomness)."""
    state = seed
    placed = 0
    while placed < count:
        state = (state * 1103515245 + 12345) % (2 ** 31)
        fx = state / 2 ** 31
        state = (state * 1103515245 + 12345) % (2 ** 31)
        fy = state / 2 ** 31
        x, y = fx * SIZE, fy * SIZE
        d = math.hypot(x - cx, y - cy)
        if r_min <= d <= r_max:
            circle(x, y, 2.2 if placed % 3 else 3.4,
                   CREAM if placed % 4 else GOLD)
            placed += 1


def draw_patch():
    # Ground: deep ink with a sparse starfield outside the patch.
    rect(0, 0, SIZE, SIZE, INK)
    draw_stars(20261217, 90, 512, 512, 720, r_min=492)

    # Patch body: cream rim, orange keyline, navy field.
    circle(512, 512, 478, CREAM)
    circle(512, 512, 462, ORANGE)
    circle(512, 512, 448, NAVY_DEEP)
    circle(512, 512, 430, NAVY)

    # Stitched seam: cream dashes just inside the rim.
    for i in range(72):
        a = i * 2 * math.pi / 72
        if i % 2 == 0:
            circle(512 + 455 * math.cos(a), 512 + 455 * math.sin(a),
                   3.2, PAPER)

    # Stars inside the field, kept clear of the emblem's centre.
    draw_stars(987654, 70, 512, 470, 418)

    # Retro horizon stripes across the lower field.
    clipped_band(648, 676, TEAL_DARK)
    clipped_band(676, 700, TEAL)
    clipped_band(700, 720, GOLD)
    clipped_band(720, 738, EMBER)
    clipped_band(738, 754, ORANGE)

    # Crescent moon rising behind the operator, upper left.
    circle(352, 356, 150, GOLD)
    circle(408, 322, 138, NAVY)
    sparkle(268, 268, 26, CREAM)
    sparkle(756, 300, 20, GOLD)
    sparkle(716, 452, 14, CREAM)

    # Orbit swoosh around the head, tilted like a Saturn ring.
    arc(512, 486, 300, 108, 168, 372, 15, ORANGE, tilt=-0.32)

    # --- The operator ------------------------------------------------
    # Shoulders / torso: a teal trapezoid with an orange collar.
    polygon([(398, 742), (626, 742), (668, 648), (356, 648)], TEAL_DARK)
    polygon([(452, 648), (572, 648), (540, 706), (484, 706)], ORANGE)
    circle(512, 726, 17, GOLD)
    circle(512, 726, 9, RED)

    # Ear caps first so the head overlaps their inner edge.
    rounded_rect(330, 452, 376, 548, 16, ORANGE)
    rounded_rect(648, 452, 694, 548, 16, ORANGE)
    circle(353, 500, 13, GOLD)
    circle(671, 500, 13, GOLD)

    # Head: warm cream dome with a navy outline feel from the field.
    rounded_rect(362, 336, 662, 646, 92, CREAM)
    # Cheek vents.
    for i in range(3):
        thick_line(404, 560 + i * 22, 452, 560 + i * 22, 9, TEAL_DARK)
        thick_line(572, 560 + i * 22, 620, 560 + i * 22, 9, TEAL_DARK)

    # Visor: deep navy band, two glowing amber eyes, grille mouth.
    rounded_rect(394, 402, 630, 522, 52, NAVY_DEEP)
    circle(466, 456, 27, EMBER)
    circle(558, 456, 27, EMBER)
    circle(466, 456, 13, GOLD)
    circle(558, 456, 13, GOLD)
    circle(474, 448, 6, PAPER)
    circle(566, 448, 6, PAPER)
    for i in range(5):
        x = 472 + i * 20
        thick_line(x, 492, x, 508, 8, TEAL)

    # Brow light strip above the visor.
    rounded_rect(452, 366, 572, 386, 10, ORANGE)

    # Antenna up to a gold star.
    thick_line(512, 336, 512, 262, 13, CREAM)
    star(512, 228, 42, 17, GOLD)
    star(512, 228, 26, 11, EMBER)

    # Front half of the orbit ring, crossing the torso.
    arc(512, 486, 300, 108, 8, 172, 15, EMBER, tilt=-0.32)
    # A little satellite riding the ring, lower right: two teal
    # panels either side of a cream bus with an orange eye.
    rect(654, 584, 692, 612, TEAL)
    rect(720, 584, 758, 612, TEAL)
    rect(662, 592, 684, 604, TEAL_DARK)
    rect(728, 592, 750, 604, TEAL_DARK)
    circle(706, 598, 17, CREAM)
    circle(706, 598, 9, ORANGE)

    # --- Lettering ---------------------------------------------------
    # Sized to sit inside the navy field's chord at each height, so
    # no letter ever touches the rim.
    draw_text("NIGHT SHIFT", 512, 132, 8, 6, CREAM)
    thick_line(316, 214, 428, 214, 7, ORANGE)
    thick_line(596, 214, 708, 214, 7, ORANGE)

    draw_text("OPERATOR", 512, 766, 11, 10, CREAM)
    draw_text("AUTONOMOUS UNIT 07", 512, 858, 4.5, 4, GOLD)
    star(224, 804, 15, 6, ORANGE)
    star(800, 804, 15, 6, ORANGE)


def downscale():
    """Box-average the supersampled canvas to the output size."""
    out = bytearray(SIZE * SIZE * 3)
    n = SS * SS
    for y in range(SIZE):
        for x in range(SIZE):
            r = g = b = 0
            base = ((y * SS) * W + x * SS) * 3
            for dy in range(SS):
                row = base + dy * W * 3
                for dx in range(SS):
                    i = row + dx * 3
                    r += canvas[i]
                    g += canvas[i + 1]
                    b += canvas[i + 2]
            o = (y * SIZE + x) * 3
            out[o] = r // n
            out[o + 1] = g // n
            out[o + 2] = b // n
    return bytes(out)


def encode_png(rgb):
    def chunk(kind, data):
        body = kind + data
        return (struct.pack(">I", len(data)) + body +
                struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    raw = bytearray()
    stride = SIZE * 3
    for y in range(SIZE):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
            chunk(b"IEND", b""))


def main():
    draw_patch()
    png = encode_png(downscale())
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as fh:
        fh.write(png)
    # Read back and verify: whole PNG, right size, under the 1 MiB cap.
    with open(path, "rb") as fh:
        data = fh.read()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "not a PNG"
    width, height = struct.unpack(">II", data[16:24])
    assert (width, height) == (SIZE, SIZE), (width, height)
    assert len(data) <= 1048576, len(data)
    assert data == png, "read-back mismatch"
    print(f"wrote {path}: {width}x{height}, {len(data)} bytes")


if __name__ == "__main__":
    main()
