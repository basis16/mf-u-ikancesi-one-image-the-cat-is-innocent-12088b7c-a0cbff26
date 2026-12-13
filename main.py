#!/usr/bin/env python3
"""One Image: The Cat Is Innocent.

Draws a single 1024x1024 PNG with nothing but the Python standard library:
a perfectly composed orange cat -- eyes serenely closed, front paws folded
neatly, a slightly tilted halo -- sitting beside a pink cake that has a
giant paw-shaped scoop taken out of it. A trail of white frosting pawprints
leads in a clean curve from the cake straight to the cat's one frosting-
coated paw, and the cake's cherry is stuck on top of its head.

The scene is rasterised at 2x and box-downsampled for smooth edges, then
written as a PNG with a small hand-rolled encoder (zlib + struct).
"""

import math
import os
import struct
import sys
import zlib

SIZE = 1024          # final image is SIZE x SIZE
SS = 2               # supersampling factor
W = H = SIZE * SS    # raster size

# ---------------------------------------------------------------- palette
WALL = (247, 231, 199)
WALL_GLOW = (253, 243, 219)
FLOOR = (38, 122, 113)
FLOOR_DARK = (30, 100, 93)
SHADOW = (27, 90, 84)
INK = (74, 44, 32)            # warm dark brown outlines
ORANGE = (243, 146, 52)
ORANGE_DARK = (214, 106, 33)
CREAM = (255, 240, 214)
PINK_EAR = (250, 183, 168)
NOSE = (232, 106, 122)
CAKE = (244, 130, 160)
CAKE_DARK = (214, 92, 128)
CAKE_DEEP = (188, 70, 108)
FROSTING = (255, 250, 240)
PLATE = (196, 216, 222)
PLATE_DARK = (150, 178, 188)
CHERRY = (205, 32, 54)
CHERRY_HI = (255, 150, 150)
STEM = (96, 64, 38)
GOLD = (250, 196, 60)
GOLD_DARK = (224, 160, 32)
WHITE = (255, 253, 248)

buf = bytearray(W * H * 3)


def _set(x, y, color):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        buf[i:i + 3] = bytes(color)


def rect(x0, y0, x1, y1, color):
    x0, y0, x1, y1 = (int(v * SS) for v in (x0, y0, x1, y1))
    row = bytes(color) * max(0, x1 - x0)
    for y in range(max(0, y0), min(H, y1)):
        i = (y * W + x0) * 3
        buf[i:i + len(row)] = row


def ellipse(cx, cy, rx, ry, color, rot=0.0):
    """Filled ellipse, optionally rotated (degrees)."""
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    r = math.radians(rot)
    cosr, sinr = math.cos(r), math.sin(r)
    ext = math.hypot(rx, ry) + 2
    x0, x1 = int(cx - ext), int(cx + ext)
    y0, y1 = int(cy - ext), int(cy + ext)
    for y in range(max(0, y0), min(H, y1)):
        dy = y - cy
        for x in range(max(0, x0), min(W, x1)):
            dx = x - cx
            u = (dx * cosr + dy * sinr) / rx
            v = (-dx * sinr + dy * cosr) / ry
            if u * u + v * v <= 1.0:
                _set(x, y, color)


def polygon(points, color):
    pts = [(x * SS, y * SS) for x, y in points]
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    for y in range(max(0, int(min(ys))), min(H, int(max(ys)) + 1)):
        for x in range(max(0, int(min(xs))), min(W, int(max(xs)) + 1)):
            inside = False
            j = len(pts) - 1
            for i in range(len(pts)):
                xi, yi = pts[i]
                xj, yj = pts[j]
                if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
                    inside = not inside
                j = i
            if inside:
                _set(x, y, color)


def capsule(x1, y1, x2, y2, radius, color):
    """Thick line segment with round caps."""
    x1, y1, x2, y2, radius = (v * SS for v in (x1, y1, x2, y2, radius))
    dx, dy = x2 - x1, y2 - y1
    length2 = dx * dx + dy * dy or 1.0
    for y in range(max(0, int(min(y1, y2) - radius - 1)),
                   min(H, int(max(y1, y2) + radius + 2))):
        for x in range(max(0, int(min(x1, x2) - radius - 1)),
                       min(W, int(max(x1, x2) + radius + 2))):
            t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / length2))
            px, py = x1 + t * dx, y1 + t * dy
            if (x - px) ** 2 + (y - py) ** 2 <= radius * radius:
                _set(x, y, color)


def polyline(points, radius, color):
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        capsule(x1, y1, x2, y2, radius, color)


def arc(cx, cy, rx, ry, start_deg, end_deg, radius, color, steps=40):
    pts = []
    for i in range(steps + 1):
        a = math.radians(start_deg + (end_deg - start_deg) * i / steps)
        pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
    polyline(pts, radius, color)


def ellipse_ring(cx, cy, rx, ry, radius, color, rot=0.0, steps=72):
    r = math.radians(rot)
    pts = []
    for i in range(steps + 1):
        a = 2 * math.pi * i / steps
        u, v = rx * math.cos(a), ry * math.sin(a)
        pts.append((cx + u * math.cos(r) - v * math.sin(r),
                    cy + u * math.sin(r) + v * math.cos(r)))
    polyline(pts, radius, color)


def pawprint(cx, cy, scale, rot, color):
    """One frosting pawprint: a pad plus four toes, rotated as a unit."""
    r = math.radians(rot)

    def place(u, v):
        return (cx + (u * math.cos(r) - v * math.sin(r)) * scale,
                cy + (u * math.sin(r) + v * math.cos(r)) * scale)

    px, py = place(0, 10)
    ellipse(px, py, 26 * scale, 20 * scale, color, rot)
    for u, v in ((-30, -14), (-11, -24), (11, -24), (30, -14)):
        tx, ty = place(u, v)
        ellipse(tx, ty, 10.5 * scale, 14 * scale, color, rot)


# ---------------------------------------------------------------- scene
def draw():
    # Room: warm wall, teal floor, a pale spotlight disc behind the cat.
    rect(0, 0, SIZE, 690, WALL)
    ellipse(688, 470, 360, 360, WALL_GLOW)
    rect(0, 690, SIZE, SIZE, FLOOR)
    rect(0, 678, SIZE, 694, FLOOR_DARK)
    for y in (770, 860, 950):
        rect(0, y, SIZE, y + 5, FLOOR_DARK)

    # A picture of a fish, hanging crooked after some earlier incident.
    frame = [(96, 150), (356, 104), (392, 330), (132, 376)]
    polygon(frame, INK)
    polygon([(116, 162), (344, 122), (374, 318), (146, 358)], (214, 236, 238))
    ellipse(238, 238, 74, 38, FLOOR, -10)                 # fish body
    polygon([(306, 222), (348, 192), (344, 252)], FLOOR, )
    ellipse(196, 228, 9, 9, WHITE)
    ellipse(196, 228, 4.5, 4.5, INK)

    # Ground shadows.
    ellipse(255, 892, 215, 34, SHADOW)
    ellipse(688, 948, 270, 40, SHADOW)

    # ---------------------------------------------------------- the cake
    # Plate and a toppled cake stand stem peeking out behind it.
    ellipse(255, 872, 212, 40, PLATE_DARK)
    ellipse(255, 862, 212, 40, PLATE)
    ellipse(255, 858, 168, 30, (222, 236, 240))
    # Cake body with a dark outline, two layers and frosting on top.
    rect(108, 648, 402, 858, INK)
    rect(116, 656, 394, 850, CAKE)
    rect(116, 742, 394, 758, CAKE_DARK)
    ellipse(255, 656, 139, 34, INK)
    ellipse(255, 652, 139, 34, FROSTING)
    for x, drip in ((150, 34), (205, 52), (268, 38), (330, 56), (378, 30)):
        ellipse(x, 656 + drip // 2, 17, drip // 2 + 12, FROSTING)
    # Sprinkles that survived.
    for x, y, c in ((170, 700, GOLD), (215, 790, FLOOR), (160, 812, CHERRY),
                    (300, 700, FLOOR), (352, 806, GOLD), (205, 706, CHERRY)):
        capsule(x - 9, y, x + 9, y - 6, 5, c)
    # The crime scene on the cake itself: one huge paw-shaped scoop,
    # pressed deep into the front, frosting smeared around it.
    pawprint(278, 762, 1.85, 16, FROSTING)
    pawprint(278, 762, 1.62, 16, CAKE_DEEP)
    pawprint(278, 762, 1.30, 16, CAKE_DARK)
    # Frosting smeared over the plate's rim where the paw climbed down.
    ellipse(392, 866, 34, 15, FROSTING, 18)
    ellipse(362, 884, 20, 10, FROSTING, 24)

    # ---------------------------------------------------------- the cat
    # Tail wrapped primly around the front of the base (drawn after the
    # haunches below, so it reads as a tail and not a third foot).

    # Haunches and upright body.
    ellipse(512, 848, 92, 118, INK, 18)
    ellipse(864, 848, 92, 118, INK, -18)
    ellipse(512, 848, 84, 110, ORANGE, 18)
    ellipse(864, 848, 84, 110, ORANGE, -18)
    ellipse(688, 712, 218, 268, INK)
    ellipse(688, 712, 208, 258, ORANGE)
    ellipse(688, 756, 122, 186, CREAM)
    # Body stripes.
    for x, y, rot in ((512, 640, 24), (500, 716, 12), (864, 640, -24),
                      (876, 716, -12)):
        capsule(x - 26, y, x + 26, y + (18 if rot > 0 else -18), 11,
                ORANGE_DARK)

    # Tail wrapped around the front, its tip dipped in frosting.
    tail = [(884, 908), (846, 958), (742, 982), (632, 984), (556, 968)]
    polyline(tail, 33, INK)
    polyline(tail, 26, ORANGE)
    for x, y in ((838, 950), (768, 972), (694, 980)):
        capsule(x, y - 24, x + 8, y + 22, 9, ORANGE_DARK)
    ellipse(548, 966, 36, 25, FROSTING, -14)

    # Front legs, folded with exaggerated neatness. The viewer's-left
    # paw -- the end of the pawprint trail -- is coated in frosting.
    for x in (608, 768):
        capsule(x, 742, x, 916, 47, INK)
        capsule(x, 742, x, 916, 39, ORANGE)
    ellipse(608, 934, 58, 36, INK)
    ellipse(768, 934, 58, 36, INK)
    ellipse(768, 932, 50, 29, ORANGE)
    ellipse(608, 932, 50, 29, FROSTING)          # the guilty paw
    capsule(608, 902, 608, 924, 39, FROSTING)    # frosting up the leg
    for x in (584, 608, 632):
        capsule(x, 916, x, 944, 4, INK)
    for x in (744, 768, 792):
        capsule(x, 916, x, 944, 4, INK)
    # A frosting blob dropped between the paws.
    ellipse(688, 962, 30, 15, WHITE)
    ellipse(664, 950, 14, 9, WHITE)

    # ---------------------------------------------- the incriminating trail
    # Big white frosting pawprints in the foreground, alternating like a
    # walk, from the cake plate straight to the frosting-coated paw.
    # Drawn over the floor and the base of the cat so the path is the
    # first thing the eye follows, even at thumbnail size.
    # Toes point in the direction of travel: away from the cake, east
    # toward the cat, each print rotated a little more upright as the
    # walk curves in to the guilty paw.
    trail = [(372, 930, 62), (438, 972, 72), (498, 932, 80),
             (552, 970, 86)]
    for x, y, rot in trail:
        pawprint(x, y, 0.98, rot, WHITE)

    # Ears.
    polygon([(540, 330), (512, 168), (662, 244)], INK)
    polygon([(836, 330), (864, 168), (714, 244)], INK)
    polygon([(548, 316), (528, 192), (646, 254)], ORANGE)
    polygon([(828, 316), (848, 192), (730, 254)], ORANGE)
    polygon([(556, 292), (544, 218), (618, 260)], PINK_EAR)
    polygon([(820, 292), (832, 218), (758, 260)], PINK_EAR)

    # Head: big, round, and radiating innocence.
    ellipse(688, 408, 196, 182, INK)
    ellipse(688, 408, 186, 172, ORANGE)
    for x in (632, 688, 744):                     # forehead stripes
        capsule(x, 252, x, 302, 11, ORANGE_DARK)
    ellipse(688, 478, 104, 74, CREAM)             # muzzle
    # Serenely closed eyes.
    arc(596, 408, 44, 34, 200, 340, 9, INK)
    arc(780, 408, 44, 34, 200, 340, 9, INK)
    # Nose and a tiny, blameless smile.
    polygon([(668, 452), (708, 452), (688, 476)], NOSE)
    arc(664, 478, 26, 20, 15, 150, 6, INK)
    arc(712, 478, 26, 20, 30, 165, 6, INK)
    # Whiskers, one with a frosting crumb still stuck to it.
    for x1, y1, x2, y2 in ((560, 462, 452, 442), (560, 492, 458, 502),
                           (816, 462, 924, 442), (816, 492, 918, 502)):
        capsule(x1, y1, x2, y2, 5, INK)
    ellipse(900, 447, 13, 10, FROSTING)
    # Frosting dust on one cheek.
    ellipse(574, 502, 19, 13, FROSTING, 20)
    ellipse(596, 518, 11, 8, FROSTING, -10)

    # The cake's cherry, stuck on top of the cat's head.
    capsule(772, 196, 812, 140, 7, STEM)
    ellipse(772, 224, 40, 40, INK)
    ellipse(772, 224, 34, 34, CHERRY)
    ellipse(758, 210, 11, 8, CHERRY_HI, -30)

    # A halo, tilted just enough to give the game away.
    ellipse_ring(664, 138, 118, 30, 13, GOLD_DARK, rot=-11)
    ellipse_ring(664, 134, 118, 30, 9, GOLD, rot=-11)


# ---------------------------------------------------------------- output
def downsample():
    """Box-downsample the supersampled raster to SIZE x SIZE."""
    out = bytearray(SIZE * SIZE * 3)
    for y in range(SIZE):
        for x in range(SIZE):
            r = g = b = 0
            for dy in range(SS):
                base = ((y * SS + dy) * W + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    r += buf[i]
                    g += buf[i + 1]
                    b += buf[i + 2]
            o = (y * SIZE + x) * 3
            n = SS * SS
            out[o], out[o + 1], out[o + 2] = r // n, g // n, b // n
    return bytes(out)


def write_png(path, pixels):
    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    raw = bytearray()
    stride = SIZE * 3
    for y in range(SIZE):
        raw.append(0)  # filter: none
        raw += pixels[y * stride:(y + 1) * stride]
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)


def main(argv):
    out = argv[1] if len(argv) > 1 else "/output/entry.png"
    draw()
    write_png(out, downsample())
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
