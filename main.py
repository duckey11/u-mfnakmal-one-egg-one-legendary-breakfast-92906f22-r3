#!/usr/bin/env python3
"""One Egg, One Legendary Breakfast - round 3 final.

THE SKILLET: one soft-poached egg, yolk just broken, its golden flow
running into smoky tomato-pepper shakshuka sauce in a small black cast
iron skillet on an old wooden table, torn crusty bread leaning on the
rim, one piece dipped, thin steam, warm low morning light from the left,
dark slate backdrop. Pure Python stdlib, no network, deterministic.
Writes one 1024x1024 PNG to /output/entry.png (or ENTRY_OUTPUT_DIR).
"""
import binascii
import math
import os
import struct
import zlib

os.umask(0o022)

W = 1024
H = 1024
OUTDIR = os.environ.get("ENTRY_OUTPUT_DIR") or os.environ.get("OUTPUT_DIR") or "/output"

# ---------------------------------------------------------------- LCG (deterministic)
_state = [987654321]


def rnd():
    _state[0] = (1103515245 * _state[0] + 12345) & 0x7FFFFFFF
    return _state[0] / 2147483648.0


def rint(a, b):
    return a + int(rnd() * (b - a + 1))


# ---------------------------------------------------------------- pixel buffer
buf = bytearray(W * H * 3)


def _i(x, y):
    return (y * W + x) * 3


def set_px(x, y, r, g, b):
    if 0 <= x < W and 0 <= y < H:
        j = _i(x, y)
        buf[j] = r
        buf[j + 1] = g
        buf[j + 2] = b


def blend_px(x, y, r, g, b, a):
    """Blend colour over pixel, a = 0..255."""
    if a <= 0 or not (0 <= x < W and 0 <= y < H):
        return
    if a >= 255:
        set_px(x, y, r, g, b)
        return
    j = _i(x, y)
    ia = 255 - a
    buf[j] = (r * a + buf[j] * ia) // 255
    buf[j + 1] = (g * a + buf[j + 1] * ia) // 255
    buf[j + 2] = (b * a + buf[j + 2] * ia) // 255


def fill_rect(x0, y0, x1, y1, col, a=255):
    r, g, b = col
    x0 = max(0, x0)
    y0 = max(0, y0)
    x1 = min(W, x1)
    y1 = min(H, y1)
    for y in range(y0, y1):
        for x in range(x0, x1):
            blend_px(x, y, r, g, b, a)


def ellipse(cx, cy, rx, ry, col, a=255):
    r, g, b = col
    if rx <= 0 or ry <= 0:
        return
    for y in range(max(0, cy - ry), min(H, cy + ry + 1)):
        dy = (y - cy) / ry
        rem = 1.0 - dy * dy
        if rem < 0:
            continue
        dx = int(rx * math.sqrt(rem))
        for x in range(max(0, cx - dx), min(W, cx + dx + 1)):
            blend_px(x, y, r, g, b, a)


def circle(cx, cy, rad, col, a=255):
    ellipse(cx, cy, rad, rad, col, a)


def disc(x, y, rad, col, a=255):
    circle(x, y, rad, col, a)


def thick_line(x0, y0, x1, y1, w, col, a=255):
    dx = x1 - x0
    dy = y1 - y0
    dist = math.hypot(dx, dy)
    steps = max(1, int(dist / 2) + 1)
    rad = max(1, w // 2)
    for s in range(steps + 1):
        t = s / steps
        disc(int(x0 + dx * t), int(y0 + dy * t), rad, col, a)


def poly(points, col, a=255):
    """Scanline fill of a simple polygon."""
    if len(points) < 3:
        return
    r, g, b = col
    ys = [p[1] for p in points]
    y0 = max(0, min(ys))
    y1 = min(H - 1, max(ys))
    n = len(points)
    for y in range(y0, y1 + 1):
        xs = []
        for k in range(n):
            x1, y1p = points[k]
            x2, y2p = points[(k + 1) % n]
            if (y1p <= y < y2p) or (y2p <= y < y1p):
                t = (y - y1p) / (y2p - y1p)
                xs.append(x1 + t * (x2 - x1))
        xs.sort()
        for k in range(0, len(xs) - 1, 2):
            xa = max(0, int(math.ceil(xs[k])))
            xb = min(W - 1, int(math.floor(xs[k + 1])))
            for x in range(xa, xb + 1):
                blend_px(x, y, r, g, b, a)


def leaf(cx, cy, ang_deg, size, col, a=255):
    """Pointed leaf: tip, two sides, base."""
    ang = math.radians(ang_deg)
    ux, uy = math.cos(ang), math.sin(ang)
    px, py = -uy, ux
    tip = (cx + int(ux * size), cy + int(uy * size))
    base = (cx - int(ux * size * 0.7), cy - int(uy * size * 0.7))
    wdt = size * 0.42
    s1 = (cx + int(px * wdt) + int(ux * size * 0.1),
          cy + int(py * wdt) + int(uy * size * 0.1))
    s2 = (cx - int(px * wdt) + int(ux * size * 0.1),
          cy - int(py * wdt) + int(uy * size * 0.1))
    poly([tip, s1, base, s2], col, a)
    # centre vein
    thick_line(base[0], base[1], tip[0], tip[1], 2, (200, 220, 170), 90)


def lerp_col(c0, c1, t):
    return (int(c0[0] + (c1[0] - c0[0]) * t),
            int(c0[1] + (c1[1] - c0[1]) * t),
            int(c0[2] + (c1[2] - c0[2]) * t))


# ---------------------------------------------------------------- base: slate + wood table
for y in range(H):
    # slate gradient (top) and warm wood (table from y=600)
    for x in range(W):
        if y < 600:
            t = y / 600.0
            r = int(38 + 14 * t)
            g = int(42 + 14 * t)
            b = int(48 + 16 * t)
        else:
            plank = y // 95
            shade = (plank * 37) % 23 - 11
            # wood grain wave
            gv = math.sin(x * 0.018 + plank * 1.7 + math.sin(y * 0.05) * 0.8)
            gr = int(gv * 9)
            r = 122 + shade + gr
            g = 82 + int(shade * 0.7) + int(gr * 0.7)
            b = 46 + int(shade * 0.5) + int(gr * 0.5)
            if y % 95 < 3:
                r, g, b = 58, 38, 20
        # warm morning light from the left
        d2 = (x - 170) * (x - 170) + (y - 280) * (y - 280)
        warm = 1.0 / (1.0 + d2 / 260000.0)
        r = min(255, int(r + 46 * warm))
        g = min(255, int(g + 26 * warm))
        b = min(255, int(b + 6 * warm))
        # vignette: darken corners
        dcx = (x - 512) / 512.0
        dcy = (y - 512) / 512.0
        v = dcx * dcx + dcy * dcy
        if v > 0.55:
            f = max(0.62, 1.0 - (v - 0.55) * 0.55)
            r, g, b = int(r * f), int(g * f), int(b * f)
        # faint deterministic grain
        n = ((x * 374761393) ^ (y * 668265263)) & 0xFF
        if n < 14:
            r = max(0, r - 5)
            g = max(0, g - 5)
            b = max(0, b - 5)
        j = _i(x, y)
        buf[j] = r
        buf[j + 1] = g
        buf[j + 2] = b

# table top edge highlight
fill_rect(0, 598, W, 602, (198, 150, 96), 110)

# ---------------------------------------------------------------- shadow under skillet
ellipse(548, 818, 372, 64, (0, 0, 0), 70)
ellipse(540, 812, 350, 56, (0, 0, 0), 90)

# ---------------------------------------------------------------- skillet handle (upper right) + helper (left)
thick_line(822, 478, 986, 398, 56, (16, 17, 19))
thick_line(822, 462, 978, 388, 10, (74, 78, 84), 170)
disc(958, 410, 11, (52, 36, 22))
thick_line(196, 500, 128, 468, 42, (16, 17, 19))
thick_line(196, 488, 132, 460, 8, (70, 74, 80), 150)

# ---------------------------------------------------------------- skillet body + sauce
ellipse(512, 545, 348, 278, (22, 23, 25))
ellipse(512, 545, 332, 262, (38, 39, 42))
# rim highlight arc, top-left (smooth, overlapping segments)
_prev = None
for k in range(81):
    _t = math.pi * (1.02 + 0.0072 * k)
    _ax = int(512 + 340 * math.cos(_t))
    _ay = int(545 + 270 * math.sin(_t))
    if _prev is not None:
        thick_line(_prev[0], _prev[1], _ax, _ay, 10, (88, 92, 98), 90)
    _prev = (_ax, _ay)
# sauce
ellipse(512, 545, 308, 240, (176, 58, 30))
# sauce depth: darker edge bottom, lighter centre-left
ellipse(512, 620, 250, 120, (126, 36, 16), 110)
ellipse(440, 480, 180, 110, (205, 80, 42), 120)
ellipse(560, 560, 150, 100, (196, 72, 38), 90)
# glossy highlight on sauce, top-left
ellipse(398, 428, 118, 42, (224, 110, 62), 110)
ellipse(390, 424, 60, 20, (240, 150, 95), 130)

# roasted pepper strips (curved thick arcs over the sauce)
def pepper_arc(cx, cy, rx, ry, a0, a1, col, w):
    steps = 26
    prev = None
    for s in range(steps + 1):
        t = a0 + (a1 - a0) * s / steps
        px = int(cx + rx * math.cos(t))
        py = int(cy + ry * math.sin(t))
        if prev is not None:
            thick_line(prev[0], prev[1], px, py, w, col)
        prev = (px, py)


pepper_arc(512, 545, 240, 180, math.pi * 1.15, math.pi * 1.75, (224, 123, 42), 18)
pepper_arc(512, 545, 200, 150, math.pi * 0.15, math.pi * 0.55, (232, 168, 60), 16)
pepper_arc(512, 545, 260, 195, math.pi * 0.55, math.pi * 0.95, (201, 58, 30), 16)
pepper_arc(512, 545, 150, 115, math.pi * 1.55, math.pi * 1.95, (232, 168, 60), 14)
# onion slivers
pepper_arc(512, 545, 225, 168, math.pi * 0.75, math.pi * 1.05, (232, 201, 168), 6)
pepper_arc(512, 545, 175, 132, math.pi * 1.85, math.pi * 2.15, (232, 201, 168), 6)
# cumin specks on the sauce
for _ in range(46):
    ang = rnd() * 2 * math.pi
    rr = math.sqrt(rnd())
    sx = int(512 + 285 * rr * math.cos(ang))
    sy = int(545 + 218 * rr * math.sin(ang))
    disc(sx, sy, rint(2, 4), (58, 28, 10), 200)

# ---------------------------------------------------------------- torn bread, leaning on the rim
# right piece (dipped): crust, crumb, holes, sauce smear at its tip
poly([(738, 588), (878, 626), (872, 700), (848, 782), (714, 746), (726, 660)], (176, 106, 40))
poly([(752, 612), (862, 644), (852, 700), (836, 758), (730, 728), (740, 664)], (240, 220, 176))
for (hx, hy, hr) in [(790, 668, 9), (815, 700, 7), (775, 712, 6), (830, 668, 5)]:
    disc(hx, hy, hr, (201, 164, 106), 200)
# dipped tip: sauce stain where it meets the sauce
ellipse(772, 748, 52, 22, (176, 58, 30), 210)
ellipse(778, 742, 30, 12, (205, 80, 42), 200)
# left piece
poly([(168, 642), (302, 600), (330, 680), (338, 742), (206, 786), (180, 710)], (168, 100, 38))
poly([(186, 660), (292, 624), (314, 682), (320, 724), (220, 762), (198, 700)], (238, 218, 172))
for (hx, hy, hr) in [(245, 672, 8), (268, 700, 6), (232, 706, 5)]:
    disc(hx, hy, hr, (198, 160, 102), 200)

# ---------------------------------------------------------------- poached egg: white, then broken yolk + flow
# soft shadow of the white on the sauce
ellipse(512, 538, 168, 112, (120, 40, 18), 120)
# white: organic blob of overlapping ellipses
ellipse(498, 522, 158, 106, (246, 239, 221))
ellipse(428, 548, 82, 58, (246, 239, 221))
ellipse(578, 540, 78, 54, (242, 234, 214))
ellipse(500, 478, 110, 62, (250, 244, 230))
# white shading: warm shadow lower-right, cool gloss upper-left
ellipse(560, 575, 96, 52, (216, 203, 178), 110)
ellipse(440, 480, 84, 40, (255, 250, 240), 120)
# yolk flow: golden stream running down-right into the sauce
flow_pts = [(556, 556), (598, 592), (636, 626), (662, 656)]
for k in range(len(flow_pts) - 1):
    thick_line(flow_pts[k][0], flow_pts[k][1],
               flow_pts[k + 1][0], flow_pts[k + 1][1],
               46 - k * 6, (249, 168, 37))
ellipse(668, 662, 56, 28, (249, 168, 37))
ellipse(668, 656, 34, 14, (255, 194, 77), 180)
thick_line(566, 560, 640, 632, 12, (255, 205, 90), 170)
# yolk: broken, glossy, golden (smooth radial gradient, per-pixel in bbox)
for _yy in range(512 - 82, 512 + 83):
    for _xx in range(505 - 82, 505 + 83):
        _d = math.hypot(_xx - 505, _yy - 512) / 82.0
        if _d <= 1.0:
            _c = lerp_col((232, 137, 12), (255, 210, 62), 1.0 - _d)
            set_px(_xx, _yy, _c[0], _c[1], _c[2])
# white flap folding over the broken yolk (top-left)
ellipse(452, 468, 56, 28, (246, 239, 221))
ellipse(452, 464, 34, 16, (252, 246, 234))
# yolk gloss highlight
ellipse(478, 482, 26, 12, (255, 240, 190), 210)
ellipse(540, 540, 18, 8, (255, 232, 160), 170)
# a few yolk drips on the white
disc(588, 566, 7, (249, 168, 37))
disc(602, 582, 5, (249, 168, 37))

# ---------------------------------------------------------------- feta crumbles
feta_spots = [(330, 470, 12), (368, 640, 10), (640, 430, 11), (700, 560, 12),
              (300, 560, 9), (660, 660, 10), (420, 660, 11), (600, 420, 9),
              (720, 470, 9), (350, 420, 8), (690, 620, 8), (430, 430, 9),
              (620, 700, 9), (330, 610, 8)]
for (fx, fy, fs) in feta_spots:
    ang = rnd() * 3.14159
    ca, sa = math.cos(ang), math.sin(ang)
    pts = []
    for (dx, dy) in [(-1, -1), (1, -1), (1, 1), (-1, 1)]:
        pts.append((int(fx + (dx * ca - dy * sa) * fs),
                    int(fy + (dx * sa + dy * ca) * fs * 0.8)))
    poly(pts, (214, 206, 190))
    poly([(p[0] - 2, p[1] - 2) for p in pts], (251, 247, 238))

# ---------------------------------------------------------------- fresh herbs (parsley / coriander)
herb_spots = [(356, 500, 40, 26), (640, 500, 130, 24), (470, 660, 200, 26),
              (580, 680, 290, 22), (700, 620, 70, 24), (320, 600, 300, 22),
              (660, 440, 210, 24), (420, 420, 330, 22), (560, 420, 20, 22),
              (380, 690, 120, 24), (730, 540, 250, 20), (300, 500, 160, 20)]
greens = [(46, 107, 52), (63, 138, 61), (34, 90, 44), (74, 150, 70)]
for k, (hx, hy, ha, hs) in enumerate(herb_spots):
    leaf(hx, hy, ha, hs, greens[k % len(greens)])
    leaf(hx + 14, hy + 10, ha + 55, hs - 6, greens[(k + 1) % len(greens)])

# chilli flakes
for _ in range(24):
    ang = rnd() * 2 * math.pi
    rr = math.sqrt(rnd())
    sx = int(512 + 280 * rr * math.cos(ang))
    sy = int(545 + 212 * rr * math.sin(ang))
    fill_rect(sx, sy, sx + rint(3, 6), sy + rint(2, 4), (122, 20, 8), 220)

# thin steam above the skillet (smooth wavy ribbons)
for (bx, ph) in [(420, 0.0), (512, 1.3), (606, 2.6)]:
    _prev = None
    for s in range(49):
        t = s / 48.0
        sy = int(392 - t * 215)
        sx = int(bx + 20 * math.sin(t * 5.2 + ph) + 8 * math.sin(t * 11.0 + ph))
        if _prev is not None:
            thick_line(_prev[0], _prev[1], sx, sy, 13, (255, 250, 240), 30)
            thick_line(_prev[0], _prev[1], sx, sy, 5, (255, 252, 245), 38)
        _prev = (sx, sy)

# warm glow, top-left
ellipse(190, 230, 330, 220, (255, 202, 122), 13)
ellipse(190, 230, 200, 130, (255, 214, 150), 11)

# ---------------------------------------------------------------- text band (below the food, not over it)
fill_rect(0, 936, W, H, (20, 16, 12))
fill_rect(0, 936, W, 939, (201, 138, 61))

# 5x7 bitmap font
FONT = {
    'A': ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    'B': ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    'C': ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    'D': ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    'E': ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    'F': ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    'G': ["01110", "10001", "10000", "10111", "10001", "10001", "01111"],
    'H': ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    'I': ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    'J': ["00111", "00010", "00010", "00010", "00010", "10010", "01100"],
    'K': ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    'L': ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    'M': ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    'N': ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    'O': ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    'P': ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    'Q': ["01110", "10001", "10001", "10001", "10101", "10010", "01101"],
    'R': ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    'S': ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    'T': ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    'U': ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    'V': ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    'W': ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    'X': ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    'Y': ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    'Z': ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    ',': ["00000", "00000", "00000", "00000", "00100", "00100", "01000"],
    ' ': ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
}


def draw_text(text, y, scale, col):
    adv = 6 * scale
    total = len(text) * adv - scale
    x = (W - total) // 2
    for ch in text:
        glyph = FONT.get(ch, FONT[' '])
        for row in range(7):
            for c in range(5):
                if glyph[row][c] == '1':
                    fill_rect(x + c * scale, y + row * scale,
                              x + (c + 1) * scale, y + (row + 1) * scale, col)
        x += adv


draw_text("ONE EGG, ONE SKILLET", 948, 4, (247, 234, 208))
draw_text("THE WHOLE KITCHEN IN ONE PAN", 984, 3, (203, 178, 122))

# ---------------------------------------------------------------- PNG encoder (filter 0, zlib level 9)
raw = bytearray()
for y in range(H):
    raw.append(0)
    raw.extend(buf[y * W * 3:(y + 1) * W * 3])
png = bytearray(b"\x89PNG\r\n\x1a\n")


def chunk(typ, data):
    c = struct.pack(">I", len(data)) + typ + data
    c += struct.pack(">I", binascii.crc32(typ + data) & 0xFFFFFFFF)
    return c


png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
png += chunk(b"IEND", b"")

# ---------------------------------------------------------------- write /output/entry.png
outdir = OUTDIR
os.makedirs(outdir, exist_ok=True)
if os.path.abspath(outdir) != "/output":
    os.chmod(outdir, 0o755)
path = os.path.join(outdir, "entry.png")
with open(path, "wb") as f:
    f.write(png)
os.chmod(path, 0o644)
print("wrote %s %d bytes" % (path, len(png)))
