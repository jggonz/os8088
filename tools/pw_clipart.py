#!/usr/bin/env python3
"""pw_clipart.py - 64 original retro pixel-art clipart items (8 categories x 8),
18 toolbar/toolbox icons, 9 project-chooser thumbnails, and 16 decorative borders
for PrintWorks XT.

Pure Python stdlib only (no Pillow required at build time).
Every clipart item produces:
  - 4bpp EGA/VGA pixel grid (indices 0..15, 13 = transparent)
  - Explicit 1bpp monochrome (mask + ink) with crisp outlines and deliberate
    ordered stipple shading suitable for CGA, Hercules, ESC/P, and PBM output.
"""
import math

# EGA palette indices matching os8088 (apps/cc/os88.h)
K = 0   # Black
B = 1   # Blue (navy)
G = 2   # Green
C = 3   # Cyan (teal)
R = 4   # Red (dark)
M = 5   # Magenta
O = 6   # Brown / Orange-brown
L = 7   # Light Gray
D = 8   # Dark Gray
LB = 9  # Light Blue
LG = 10 # Light Green
LC = 11 # Light Cyan
LR = 12 # Light Red
T = 13  # Light Magenta = TRANSPARENT KEY
Y = 14  # Yellow
W = 15  # White

# Per-color 2x2 Bayer density (0=white, 1=25%, 2=50%, 3=75%, 4=black) for
# intentional monochrome stippling when generating explicit 1bpp twins.
MONO_LEVEL = {
    K: 4, B: 3, G: 2, C: 2, R: 3, M: 2, O: 3, L: 1,
    D: 3, LB: 2, LG: 1, LC: 1, LR: 2, T: 0, Y: 1, W: 0,
}

# 2x2 Bayer pattern bits per level 0..4
def bayer_bit(x, y, lvl):
    if lvl <= 0:
        return 0
    if lvl >= 4:
        return 1
    b = ((y & 1) << 1) | (x & 1)
    # Threshold order: (0,0)=0, (1,1)=3, (1,0)=1, (0,1)=2
    rank = (0, 2, 3, 1)[b]
    return 1 if rank < lvl else 0


class Canvas:
    """Tiny pure-Python pixel canvas that ALSO records resolution-independent
    PWV1 vector primitives for high-definition rendering on PrintWorks XT."""
    def __init__(self, w, h, bg=T):
        self.w = w
        self.h = h
        self.px = [[bg] * w for _ in range(h)]
        self.ops = []
        self._in_prim = 0

    def set(self, x, y, c):
        ix, iy = int(round(x)), int(round(y))
        if 0 <= ix < self.w and 0 <= iy < self.h:
            self.px[iy][ix] = c
        if self._in_prim == 0 and c != T:
            self.ops.append(("dot", x, y, c))

    def get(self, x, y):
        if 0 <= x < self.w and 0 <= y < self.h:
            return self.px[y][x]
        return T

    def rect(self, x1, y1, x2, y2, fill=None, edge=None):
        if x1 > x2: x1, x2 = x2, x1
        if y1 > y2: y1, y2 = y2, y1
        if self._in_prim == 0:
            self.ops.append(("rect", x1, y1, x2, y2, fill, edge))
        self._in_prim += 1
        for y in range(max(0, int(round(y1))), min(self.h, int(round(y2)) + 1)):
            for x in range(max(0, int(round(x1))), min(self.w, int(round(x2)) + 1)):
                on_edge = (x == int(round(x1)) or x == int(round(x2)) or
                           y == int(round(y1)) or y == int(round(y2)))
                if on_edge and edge is not None:
                    self.px[y][x] = edge
                elif fill is not None:
                    self.px[y][x] = fill
        self._in_prim -= 1

    def line(self, x0, y0, x1, y1, c, thick=1):
        if self._in_prim == 0 and c != T:
            self.ops.append(("line", x0, y0, x1, y1, c, thick))
        self._in_prim += 1
        x0, y0, x1, y1 = int(round(x0)), int(round(y0)), int(round(x1)), int(round(y1))
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        while True:
            self.set(x0, y0, c)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy
        self._in_prim -= 1

    def ellipse(self, cx, cy, rx, ry, fill=None, edge=None):
        if rx <= 0 or ry <= 0:
            return
        if self._in_prim == 0:
            self.ops.append(("ell", cx, cy, rx, ry, fill, edge))
        self._in_prim += 1
        for y in range(max(0, int(cy - ry - 1)), min(self.h, int(cy + ry + 2))):
            for x in range(max(0, int(cx - rx - 1)), min(self.w, int(cx + rx + 2))):
                nx = (x - cx) / float(rx)
                ny = (y - cy) / float(ry)
                d = nx * nx + ny * ny
                if d <= 1.0:
                    if fill is not None:
                        self.px[y][x] = fill
        if edge is not None:
            steps = max(24, int(2 * math.pi * max(rx, ry) * 2))
            for i in range(steps):
                a = 2.0 * math.pi * i / steps
                self.set(cx + math.cos(a) * rx, cy + math.sin(a) * ry, edge)
        self._in_prim -= 1

    def poly(self, pts, fill=None, edge=None):
        if self._in_prim == 0 and len(pts) >= 3:
            self.ops.append(("poly", list(pts), fill, edge))
        self._in_prim += 1
        if fill is not None and len(pts) >= 3:
            ys = [p[1] for p in pts]
            ymin = max(0, int(min(ys)))
            ymax = min(self.h - 1, int(max(ys)))
            n = len(pts)
            for y in range(ymin, ymax + 1):
                xs = []
                for i in range(n):
                    x1, y1 = pts[i]
                    x2, y2 = pts[(i + 1) % n]
                    if (y1 <= y < y2) or (y2 <= y < y1):
                        xs.append(x1 + (y - y1) * (x2 - x1) / float(y2 - y1))
                xs.sort()
                for i in range(0, len(xs) - 1, 2):
                    xa = max(0, int(math.ceil(xs[i])))
                    xb = min(self.w - 1, int(math.floor(xs[i + 1])))
                    for x in range(xa, xb + 1):
                        self.px[y][x] = fill
        if edge is not None and len(pts) >= 2:
            n = len(pts)
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                self.line(x1, y1, x2, y2, edge)
        self._in_prim -= 1

    def to_pwv1(self):
        """Encode recorded high-precision primitives into compact PWV1 bytecode (0..255)."""
        out = bytearray()
        sx = 255.0 / float(max(1, self.w - 1))
        sy = 255.0 / float(max(1, self.h - 1))
        def u8x(v): return max(0, min(255, int(round(v * sx))))
        def u8y(v): return max(0, min(255, int(round(v * sy))))
        def u8c(c): return 0xFF if (c is None or c == T) else (int(c) & 0x0F)

        dot_count = 0
        for op in self.ops:
            kind = op[0]
            if kind == "rect":
                _, x1, y1, x2, y2, fill, edge = op
                if u8c(fill) == 0xFF and u8c(edge) == 0xFF:
                    continue
                out.extend([1, u8x(x1), u8y(y1), u8x(x2), u8y(y2), u8c(fill), u8c(edge)])
            elif kind == "ell":
                _, cx, cy, rx, ry, fill, edge = op
                if u8c(fill) == 0xFF and u8c(edge) == 0xFF:
                    continue
                out.extend([2, u8x(cx), u8y(cy),
                            max(1, min(255, int(round(rx * sx)))),
                            max(1, min(255, int(round(ry * sy)))),
                            u8c(fill), u8c(edge)])
            elif kind == "line":
                _, x0, y0, x1, y1, col, th = op
                if u8c(col) == 0xFF:
                    continue
                out.extend([3, u8x(x0), u8y(y0), u8x(x1), u8y(y1), u8c(col), max(1, min(4, int(th)))])
            elif kind == "poly":
                _, pts, fill, edge = op
                if u8c(fill) == 0xFF and u8c(edge) == 0xFF:
                    continue
                if len(pts) > 24:
                    step = len(pts) / 24.0
                    pts = [pts[int(i * step)] for i in range(24)]
                out.extend([4, len(pts), u8c(fill), u8c(edge)])
                for px, py in pts:
                    out.extend([u8x(px), u8y(py)])
            elif kind == "dot":
                _, x, y, col = op
                dot_count += 1
                if dot_count <= 28 and u8c(col) != 0xFF:
                    ux, uy = u8x(x), u8y(y)
                    out.extend([1, max(0, ux - 2), max(0, uy - 2),
                                min(255, ux + 2), min(255, uy + 2), u8c(col), 0xFF])
        out.append(0)  # PV_END
        return bytes(out)

    def outline(self, c=K):
        """Add crisp 1px black outline around all non-transparent pixels."""
        to_set = []
        for y in range(self.h):
            for x in range(self.w):
                if self.px[y][x] == T:
                    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                        nx, ny = x + dx, y + dy
                        if 0 <= nx < self.w and 0 <= ny < self.h and self.px[ny][nx] != T:
                            to_set.append((x, y))
                            break
        for x, y in to_set:
            self.px[y][x] = c

    def scale_nearest(self, nw, nh):
        out = Canvas(nw, nh, T)
        for y in range(nh):
            sy = (y * self.h) // nh
            for x in range(nw):
                sx = (x * self.w) // nw
                out.px[y][x] = self.px[sy][sx]
        return out

    def to_mono_grid(self):
        """Return explicit 1bpp (mask, ink) grids with strong outlines & ordered stipple."""
        mask = [[0] * self.w for _ in range(self.h)]
        ink = [[0] * self.w for _ in range(self.h)]
        for y in range(self.h):
            for x in range(self.w):
                c = self.px[y][x]
                if c == T:
                    continue
                mask[y][x] = 1
                if c == K:
                    ink[y][x] = 1
                else:
                    # Preserve dark silhouettes on boundaries of colored shapes
                    lvl = MONO_LEVEL.get(c, 2)
                    ink[y][x] = bayer_bit(x, y, lvl)
        return mask, ink

    def to_mono_4bpp(self):
        """Return 4bpp canvas using only K (0), W (15), T (13) for 1bpp thumbnails."""
        mask, ink = self.to_mono_grid()
        out = Canvas(self.w, self.h, T)
        for y in range(self.h):
            for x in range(self.w):
                if mask[y][x]:
                    out.px[y][x] = K if ink[y][x] else W
        return out


def star_pts(cx, cy, r_out, r_in, n=5, start_deg=-90):
    pts = []
    for i in range(n * 2):
        r = r_out if (i % 2 == 0) else r_in
        a = math.radians(start_deg + i * (180.0 / n))
        pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    return pts


def heart_canvas(c, cx, cy, s, fill=LR, edge=K):
    # Smooth 16-vertex parametric heart polygon (crisp vector at every scale!)
    pts = []
    for i in range(16):
        t = 2.0 * math.pi * i / 16.0
        hx = 16.0 * (math.sin(t) ** 3)
        hy = -(13.0 * math.cos(t) - 5.0 * math.cos(2 * t) - 2.0 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((cx + hx * s / 16.0, cy + hy * s / 16.0))
    c.poly(pts, fill=fill, edge=edge)


# =============================================================================
# 64 CLIPART ITEMS (8 CATEGORIES x 8 ITEMS) - High-def PWV1 vectors + thumbs
# =============================================================================

CATEGORIES = [
    "Celebrations",
    "Holidays",
    "Nature",
    "Home & School",
    "Business",
    "Food & Party",
    "Animals",
    "Symbols",
]


def draw_cake():
    # Iconic 3-tier birthday cake with 3 striped candles, scalloped pink icing,
    # yellow cake layers, colorful sprinkles & blue platter!
    c = Canvas(40, 40)
    # Blue platter
    c.ellipse(20, 35.5, 17.5, 3.3, fill=LB, edge=K)
    c.ellipse(20, 34.5, 15.0, 2.0, fill=LC)
    # Bottom tier
    c.rect(7, 25, 33, 34, fill=Y, edge=K)
    c.rect(7.3, 25, 32.7, 27.2, fill=LR, edge=K)
    for x in (9.5, 13.7, 17.9, 22.1, 26.3, 30.5):
        c.ellipse(x, 27.6, 2.1, 1.5, fill=LR, edge=R)
    c.rect(7.6, 25.4, 32.4, 27.1, fill=LR)
    # Middle tier
    c.rect(10, 18, 30, 25, fill=Y, edge=K)
    c.rect(10.3, 18, 29.7, 20.1, fill=LR, edge=K)
    for x in (12.2, 16.1, 20.0, 23.9, 27.8):
        c.ellipse(x, 20.5, 1.9, 1.4, fill=LR, edge=R)
    c.rect(10.6, 18.4, 29.4, 20.0, fill=LR)
    # Top tier
    c.rect(13, 12, 27, 18, fill=Y, edge=K)
    c.rect(13.3, 12, 26.7, 13.9, fill=LR, edge=K)
    for x in (15.0, 18.3, 21.7, 25.0):
        c.ellipse(x, 14.3, 1.6, 1.2, fill=LR, edge=R)
    c.rect(13.6, 12.4, 26.4, 13.8, fill=LR)
    # Colorful sprinkles on tiers
    for sx, sy, sc in [(10, 31, LB), (15, 32, LG), (20, 30.5, R), (25, 32, LB), (30, 30.5, LR),
                       (13, 23, LB), (19, 23, R), (25.5, 22.8, LG), (16, 16, LB), (23, 16, LG)]:
        c.rect(sx - 0.6, sy - 0.5, sx + 0.6, sy + 0.5, fill=sc)
    # 3 striped candles + glowing yellow/red teardrop flames
    for cx in (15, 20, 25):
        c.rect(cx - 1.2, 6, cx + 1.2, 12, fill=W, edge=K)
        c.line(cx - 1, 7.5, cx + 1, 6.8, LB)
        c.line(cx - 1, 9.5, cx + 1, 8.8, LB)
        c.line(cx - 1, 11.3, cx + 1, 10.6, LB)
        c.ellipse(cx, 3.6, 1.5, 2.3, fill=LR, edge=R)
        c.ellipse(cx, 4.0, 0.9, 1.4, fill=Y)
    return c


def draw_balloons():
    c = Canvas(36, 36)
    # Strings & blue ribbon bow
    c.line(11, 21, 18, 33, K)
    c.line(19, 17, 18, 33, K)
    c.line(25, 22, 18, 33, K)
    c.ellipse(15.5, 29, 2.5, 1.4, fill=B, edge=K)
    c.ellipse(20.5, 29, 2.5, 1.4, fill=B, edge=K)
    c.ellipse(18, 29, 1.2, 1.2, fill=LB, edge=K)
    # Yellow balloon (right) + glossy specular highlight
    c.ellipse(25, 15, 6.2, 7.4, fill=Y, edge=K)
    c.ellipse(23, 11.5, 1.3, 2.0, fill=W)
    # Blue balloon (top center) + specular highlight
    c.ellipse(19, 10, 6.4, 7.6, fill=LB, edge=K)
    c.ellipse(17, 6.5, 1.3, 2.0, fill=W)
    # Red balloon (left) + specular highlight
    c.ellipse(11, 14, 6.4, 7.6, fill=LR, edge=K)
    c.ellipse(9, 10.5, 1.3, 2.0, fill=W)
    return c


def draw_gift():
    c = Canvas(36, 36)
    # Blue box with yellow diamond accents
    c.rect(6, 13, 29, 32, fill=LB, edge=K)
    for dy in (18, 28):
        for dx in (10, 25):
            c.poly([(dx, dy - 2), (dx + 2, dy), (dx, dy + 2), (dx - 2, dy)], fill=Y)
    # Lid
    c.rect(5, 11, 30, 15, fill=B, edge=K)
    # Red ribbon bands
    c.rect(15, 11, 20, 32, fill=LR, edge=K)
    c.rect(6, 21, 29, 24, fill=LR, edge=K)
    # Red bow on top
    c.ellipse(13, 8, 4.6, 3.2, fill=LR, edge=K)
    c.ellipse(22, 8, 4.6, 3.2, fill=LR, edge=K)
    c.ellipse(17.5, 9, 2.5, 2.5, fill=R, edge=K)
    return c


def draw_partyhat():
    c = Canvas(36, 36)
    # Cone + crisp vector yellow diagonal stripes
    c.poly([(18, 6), (7, 32), (29, 32)], fill=LB, edge=K)
    c.poly([(15.5, 12), (20.5, 12), (22.5, 16.5), (13.5, 16.5)], fill=Y)
    c.poly([(11.5, 21), (24.5, 21), (26.5, 25.5), (9.5, 25.5)], fill=Y)
    c.poly([(18, 6), (7, 32), (29, 32)], fill=None, edge=K)
    c.ellipse(18, 32, 11, 2.2, fill=Y, edge=K)
    # Red pom-pom
    c.ellipse(18, 5, 3.2, 3.2, fill=LR, edge=K)
    c.ellipse(17, 4, 1.0, 1.0, fill=Y)
    return c


def draw_confetti():
    c = Canvas(36, 36)
    # Red wavy streamer left
    for y in range(4, 32):
        x = 11 + int(3.2 * math.sin(y * 0.35))
        c.rect(x - 1, y, x + 1, y, fill=LR, edge=K)
    # Green wavy streamer right
    for y in range(5, 33):
        x = 24 + int(3.2 * math.cos(y * 0.32))
        c.rect(x - 1, y, x + 1, y, fill=LG, edge=K)
    # Confetti dots
    for x, y, col in [(5, 8, LB), (17, 6, Y), (31, 9, LR), (6, 20, Y),
                      (18, 17, LB), (30, 22, M), (16, 28, LG), (29, 30, LB),
                      (5, 29, R), (20, 11, R)]:
        c.rect(x, y, x + 2, y + 2, fill=col, edge=K)
    return c


def draw_flower():
    c = Canvas(36, 36)
    # Stem & leaves
    c.rect(17, 18, 19, 33, fill=G, edge=K)
    c.ellipse(11, 27, 5.5, 2.8, fill=LG, edge=K)
    c.ellipse(25, 27, 5.5, 2.8, fill=LG, edge=K)
    # 5 red petals
    for i in range(5):
        a = math.radians(-90 + i * 72)
        px = 18 + math.cos(a) * 6.8
        py = 13 + math.sin(a) * 6.8
        c.ellipse(px, py, 4.6, 4.6, fill=LR, edge=K)
    # Yellow center
    c.ellipse(18, 13, 3.8, 3.8, fill=Y, edge=K)
    return c


def draw_ribbon():
    c = Canvas(36, 36)
    # Tails
    c.poly([(16, 17), (9, 32), (14, 30), (17, 22)], fill=R, edge=K)
    c.poly([(20, 17), (27, 32), (22, 30), (19, 22)], fill=R, edge=K)
    # Left & right loops
    c.ellipse(10, 14, 7.5, 5.5, fill=LR, edge=K)
    c.ellipse(26, 14, 7.5, 5.5, fill=LR, edge=K)
    c.ellipse(10, 14, 3.5, 2.0, fill=R)
    c.ellipse(26, 14, 3.5, 2.0, fill=R)
    # Knot
    c.ellipse(18, 15, 3.8, 4.0, fill=LR, edge=K)
    return c


def draw_star():
    c = Canvas(36, 36)
    c.poly(star_pts(18, 18, 12, 5.2, 5), fill=Y, edge=K)
    # Sparkle rays
    for a_deg in (0, 45, 90, 135, 180, 225, 270, 315):
        a = math.radians(a_deg)
        c.line(18 + math.cos(a) * 13.5, 18 + math.sin(a) * 13.5,
               18 + math.cos(a) * 16.5, 18 + math.sin(a) * 16.5, K)
    return c


# --- Category 1: Holidays ---
def draw_tree():
    c = Canvas(36, 36)
    c.rect(15, 28, 20, 34, fill=O, edge=K)
    c.poly([(18, 15), (6, 29), (30, 29)], fill=G, edge=K)
    c.poly([(18, 10), (9, 22), (27, 22)], fill=LG, edge=K)
    c.poly([(18, 5), (12, 15), (24, 15)], fill=LG, edge=K)
    c.poly(star_pts(18, 4, 3.5, 1.5), fill=Y, edge=K)
    for ox, oy, col in [(14, 18, LR), (22, 19, Y), (12, 25, LB), (18, 24, LR), (24, 26, Y)]:
        c.ellipse(ox, oy, 1.5, 1.5, fill=col, edge=K)
    return c


def draw_bell():
    c = Canvas(36, 36)
    c.ellipse(18, 28, 3.5, 3.5, fill=O, edge=K)
    c.poly([(18, 6), (11, 14), (7, 27), (29, 27), (25, 14)], fill=Y, edge=K)
    c.rect(6, 25, 30, 28, fill=O, edge=K)
    c.ellipse(14, 10, 3.5, 2.2, fill=LR, edge=K)
    c.ellipse(22, 10, 3.5, 2.2, fill=LR, edge=K)
    c.ellipse(18, 10, 2.2, 2.2, fill=R, edge=K)
    return c


def draw_heart():
    c = Canvas(36, 36)
    heart_canvas(c, 18, 17, 13, fill=LR, edge=K)
    c.ellipse(13, 12, 2.2, 2.2, fill=W)
    return c


def draw_pumpkin():
    c = Canvas(36, 36)
    c.rect(16, 4, 19, 10, fill=G, edge=K)
    c.ellipse(18, 21, 13, 11, fill=O, edge=K)
    c.ellipse(18, 21, 7, 11, fill=LR, edge=K)
    c.poly([(11, 16), (15, 16), (13, 19)], fill=Y, edge=K)
    c.poly([(21, 16), (25, 16), (23, 19)], fill=Y, edge=K)
    c.poly([(11, 24), (15, 27), (18, 25), (21, 27), (25, 24), (22, 29), (14, 29)], fill=Y, edge=K)
    return c


def draw_clover():
    c = Canvas(36, 36)
    c.line(18, 19, 16, 33, G); c.line(19, 19, 17, 33, K)
    for dx, dy in [(-6, -4), (6, -4), (0, -9), (0, 2)]:
        c.ellipse(18 + dx, 18 + dy, 5.5, 5.5, fill=LG, edge=K)
    c.ellipse(18, 15, 2.5, 2.5, fill=G)
    return c


def draw_firework():
    c = Canvas(36, 36)
    cols = [LR, Y, LB, LG, LC, Y, LR, LB]
    for i in range(12):
        a = math.radians(i * 30)
        col = cols[i % len(cols)]
        c.line(18, 18, 18 + math.cos(a) * 14, 18 + math.sin(a) * 14, col)
        c.ellipse(18 + math.cos(a) * 14, 18 + math.sin(a) * 14, 1.5, 1.5, fill=col, edge=K)
    c.ellipse(18, 18, 3.2, 3.2, fill=Y, edge=K)
    return c


def draw_candle():
    c = Canvas(36, 36)
    c.ellipse(18, 32, 10, 2.5, fill=Y, edge=K)
    c.rect(13, 14, 23, 31, fill=LR, edge=K)
    c.rect(13, 14, 23, 16, fill=W, edge=K)
    c.line(18, 11, 18, 14, K)
    c.ellipse(18, 7, 2.5, 4.2, fill=Y, edge=R)
    return c


def draw_wreath():
    c = Canvas(36, 36)
    c.ellipse(18, 18, 13, 13, fill=G, edge=K)
    c.ellipse(18, 18, 6.5, 6.5, fill=T, edge=K)
    for i in range(8):
        a = math.radians(i * 45)
        c.ellipse(18 + math.cos(a) * 9.5, 18 + math.sin(a) * 9.5, 1.6, 1.6, fill=LR, edge=K)
    c.ellipse(14, 28, 4, 2.5, fill=LR, edge=K)
    c.ellipse(22, 28, 4, 2.5, fill=LR, edge=K)
    c.ellipse(18, 28, 2.5, 2.5, fill=R, edge=K)
    return c


# --- Category 2: Nature ---
def draw_sun():
    c = Canvas(36, 36)
    for i in range(12):
        a = math.radians(i * 30)
        c.line(18 + math.cos(a) * 9, 18 + math.sin(a) * 9,
               18 + math.cos(a) * 16, 18 + math.sin(a) * 16, O)
    c.ellipse(18, 18, 8.5, 8.5, fill=Y, edge=K)
    c.set(15, 16, K); c.set(21, 16, K)
    c.line(15, 21, 21, 21, K)
    return c


def draw_moon():
    c = Canvas(36, 36)
    c.ellipse(16, 18, 11, 11, fill=Y, edge=K)
    c.ellipse(21, 15, 9, 9, fill=T)
    c.outline(K)
    c.poly(star_pts(27, 10, 3.8, 1.6), fill=Y, edge=K)
    c.poly(star_pts(29, 21, 2.8, 1.2), fill=LC, edge=K)
    return c


def draw_cloud():
    c = Canvas(36, 36)
    # Rainbow behind cloud
    for r, col in [(13, LR), (11, Y), (9, LG), (7, LB)]:
        c.ellipse(18, 22, r, r, fill=col)
    c.rect(0, 22, 35, 35, fill=T)
    c.ellipse(12, 23, 6, 5, fill=W, edge=K)
    c.ellipse(18, 20, 7, 6, fill=W, edge=K)
    c.ellipse(25, 23, 6, 5, fill=W, edge=K)
    c.rect(10, 22, 26, 27, fill=W)
    c.line(10, 28, 26, 28, K)
    return c


def draw_pine():
    c = Canvas(36, 36)
    c.rect(15, 27, 20, 34, fill=O, edge=K)
    for y0, w in [(5, 7), (11, 10), (18, 13)]:
        c.poly([(18, y0), (18 - w, y0 + 10), (18 + w, y0 + 10)], fill=G, edge=K)
    return c


def draw_butterfly():
    c = Canvas(36, 36)
    c.ellipse(10, 14, 7.5, 6.5, fill=LR, edge=K)
    c.ellipse(26, 14, 7.5, 6.5, fill=LR, edge=K)
    c.ellipse(11, 23, 5.5, 5.0, fill=Y, edge=K)
    c.ellipse(25, 23, 5.5, 5.0, fill=Y, edge=K)
    c.ellipse(10, 14, 2.5, 2.5, fill=Y, edge=K)
    c.ellipse(26, 14, 2.5, 2.5, fill=Y, edge=K)
    c.ellipse(18, 19, 2.2, 8.5, fill=K, edge=K)
    c.line(17, 10, 13, 5, K); c.line(19, 10, 23, 5, K)
    return c


def draw_rose():
    c = Canvas(36, 36)
    c.line(18, 18, 18, 34, G); c.line(19, 18, 19, 34, K)
    c.ellipse(12, 26, 5, 2.5, fill=LG, edge=K)
    c.ellipse(24, 23, 5, 2.5, fill=LG, edge=K)
    c.ellipse(18, 12, 7, 6.5, fill=R, edge=K)
    c.ellipse(18, 11, 4.5, 4, fill=LR, edge=K)
    c.ellipse(18, 10, 2, 2, fill=R, edge=K)
    return c


def draw_leaf():
    c = Canvas(36, 36)
    c.poly([(18, 4), (27, 13), (25, 24), (18, 29), (11, 24), (9, 13)], fill=O, edge=K)
    c.line(18, 7, 18, 34, K)
    c.line(18, 14, 12, 11, K); c.line(18, 14, 24, 11, K)
    c.line(18, 21, 12, 18, K); c.line(18, 21, 24, 18, K)
    return c


def draw_mountain():
    c = Canvas(36, 36)
    c.poly([(3, 30), (14, 9), (25, 30)], fill=D, edge=K)
    c.poly([(14, 9), (10, 16), (14, 14), (18, 16)], fill=W, edge=K)
    c.poly([(15, 30), (25, 13), (34, 30)], fill=L, edge=K)
    c.poly([(25, 13), (22, 18), (25, 17), (28, 18)], fill=W, edge=K)
    c.rect(3, 30, 34, 33, fill=LG, edge=K)
    return c


# --- Category 3: Home & School ---
def draw_house():
    c = Canvas(36, 36)
    c.rect(24, 7, 28, 15, fill=R, edge=K)
    c.rect(7, 17, 29, 33, fill=Y, edge=K)
    c.poly([(18, 5), (4, 18), (32, 18)], fill=R, edge=K)
    c.rect(15, 23, 21, 33, fill=O, edge=K)
    c.rect(9, 21, 13, 26, fill=LC, edge=K)
    c.rect(23, 21, 27, 26, fill=LC, edge=K)
    return c


def draw_book():
    c = Canvas(36, 36)
    c.poly([(4, 10), (18, 13), (18, 30), (4, 27)], fill=W, edge=K)
    c.poly([(32, 10), (18, 13), (18, 30), (32, 27)], fill=W, edge=K)
    c.rect(3, 27, 33, 31, fill=B, edge=K)
    for y in (16, 20, 24):
        c.line(7, y, 15, y + 1, LB)
        c.line(21, y + 1, 29, y, LB)
    return c


def draw_apple():
    c = Canvas(36, 36)
    c.ellipse(14, 21, 8, 9.5, fill=LR, edge=K)
    c.ellipse(22, 21, 8, 9.5, fill=LR, edge=K)
    c.ellipse(18, 22, 6, 8, fill=LR)
    c.line(18, 12, 19, 6, O); c.line(19, 12, 20, 6, K)
    c.ellipse(23, 9, 4, 2, fill=LG, edge=K)
    c.ellipse(11, 17, 1.5, 2.5, fill=W)
    return c


def draw_pencil():
    c = Canvas(36, 36)
    c.poly([(6, 29), (10, 21), (26, 5), (31, 10), (15, 26)], fill=Y, edge=K)
    c.poly([(24, 7), (26, 5), (31, 10), (29, 12)], fill=LR, edge=K)
    c.poly([(6, 29), (10, 21), (15, 26)], fill=O, edge=K)
    c.poly([(6, 29), (7, 26), (9, 28)], fill=K, edge=K)
    return c


def draw_gradcap():
    c = Canvas(36, 36)
    c.rect(10, 17, 26, 25, fill=B, edge=K)
    c.poly([(18, 7), (3, 15), (18, 22), (33, 15)], fill=B, edge=K)
    c.line(18, 15, 31, 18, Y)
    c.line(31, 18, 31, 29, Y)
    c.ellipse(31, 29, 2, 2.5, fill=Y, edge=K)
    return c


def draw_trophy():
    c = Canvas(36, 36)
    c.ellipse(8, 13, 4.5, 5, fill=T, edge=Y)
    c.ellipse(28, 13, 4.5, 5, fill=T, edge=Y)
    c.poly([(9, 6), (27, 6), (24, 20), (12, 20)], fill=Y, edge=K)
    c.rect(16, 20, 20, 27, fill=O, edge=K)
    c.rect(11, 27, 25, 32, fill=O, edge=K)
    c.poly(star_pts(18, 13, 3.5, 1.5), fill=W, edge=K)
    return c


def draw_clock():
    c = Canvas(36, 36)
    c.ellipse(9, 8, 4.5, 4, fill=LR, edge=K)
    c.ellipse(27, 8, 4.5, 4, fill=LR, edge=K)
    c.ellipse(18, 20, 11.5, 11.5, fill=LR, edge=K)
    c.ellipse(18, 20, 9, 9, fill=W, edge=K)
    c.line(18, 20, 18, 13, K)
    c.line(18, 20, 23, 20, K)
    c.line(11, 30, 9, 34, K); c.line(25, 30, 27, 34, K)
    return c


def draw_schoolbell():
    c = Canvas(36, 36)
    c.rect(16, 5, 20, 12, fill=O, edge=K)
    c.poly([(18, 11), (10, 18), (6, 29), (30, 29), (26, 18)], fill=Y, edge=K)
    c.ellipse(18, 30, 3, 2.5, fill=K, edge=K)
    return c


# --- Category 4: Business & Mail ---
def draw_envelope():
    c = Canvas(36, 36)
    c.rect(4, 10, 32, 28, fill=W, edge=K)
    c.poly([(4, 10), (18, 21), (32, 10)], fill=LC, edge=K)
    c.line(4, 28, 14, 19, K)
    c.line(32, 28, 22, 19, K)
    c.rect(25, 12, 30, 16, fill=LR, edge=K)
    return c


def draw_phone():
    c = Canvas(36, 36)
    c.poly([(7, 17), (29, 17), (32, 31), (4, 31)], fill=B, edge=K)
    c.ellipse(18, 24, 5, 5, fill=W, edge=K)
    c.rect(5, 8, 31, 14, fill=LB, edge=K)
    c.rect(12, 12, 24, 15, fill=T)
    c.rect(12, 12, 24, 12, fill=K)
    return c


def draw_computer():
    # Classic IBM PC/XT!
    c = Canvas(36, 36)
    c.rect(7, 5, 29, 22, fill=L, edge=K)
    c.rect(10, 8, 26, 19, fill=B, edge=K)
    c.line(12, 11, 22, 11, LG)
    c.line(12, 14, 20, 14, W)
    c.rect(4, 23, 32, 31, fill=L, edge=K)
    c.rect(20, 25, 29, 27, fill=D, edge=K)
    c.set(27, 26, LR)
    c.rect(7, 26, 15, 29, fill=D, edge=K)
    return c


def draw_floppy():
    c = Canvas(36, 36)
    c.rect(6, 5, 30, 31, fill=B, edge=K)
    c.rect(11, 5, 25, 14, fill=L, edge=K)
    c.rect(19, 7, 23, 12, fill=B, edge=K)
    c.rect(10, 19, 26, 30, fill=W, edge=K)
    c.line(12, 22, 24, 22, LR)
    c.line(12, 25, 24, 25, LB)
    return c


def draw_briefcase():
    c = Canvas(36, 36)
    c.rect(13, 6, 23, 12, fill=T, edge=K)
    c.rect(4, 11, 32, 30, fill=O, edge=K)
    c.line(4, 19, 32, 19, K)
    c.rect(15, 17, 21, 22, fill=Y, edge=K)
    return c


def draw_chart():
    c = Canvas(36, 36)
    c.rect(4, 5, 32, 31, fill=W, edge=K)
    c.rect(8, 20, 13, 29, fill=LR, edge=K)
    c.rect(15, 14, 20, 29, fill=Y, edge=K)
    c.rect(22, 9, 27, 29, fill=LG, edge=K)
    return c


def draw_stamp():
    c = Canvas(36, 36)
    c.rect(6, 5, 30, 31, fill=W, edge=K)
    for i in range(6, 31, 4):
        c.set(i, 5, T); c.set(i, 31, T)
        c.set(6, i, T); c.set(30, i, T)
    c.rect(9, 8, 27, 28, fill=LC, edge=B)
    c.poly(star_pts(18, 18, 6, 2.5), fill=LR, edge=K)
    return c


def draw_seal():
    # Gold certificate seal with ribbons
    c = Canvas(36, 36)
    c.poly([(12, 20), (8, 34), (14, 31), (17, 23)], fill=B, edge=K)
    c.poly([(24, 20), (28, 34), (22, 31), (19, 23)], fill=B, edge=K)
    c.poly(star_pts(18, 15, 11.5, 9.2, 12), fill=Y, edge=K)
    c.ellipse(18, 15, 7, 7, fill=O, edge=K)
    c.ellipse(18, 15, 5.5, 5.5, fill=Y)
    return c


# --- Category 5: Food & Party ---
def draw_cupcake():
    c = Canvas(36, 36)
    c.poly([(9, 19), (27, 19), (24, 33), (12, 33)], fill=O, edge=K)
    for x in (13, 18, 23):
        c.line(x, 20, x, 32, K)
    c.ellipse(18, 16, 11, 6, fill=LR, edge=K)
    c.ellipse(18, 12, 7.5, 5, fill=LR, edge=K)
    c.ellipse(18, 7, 2.5, 2.5, fill=R, edge=K)
    for sx, sy, sc in [(13, 15, Y), (21, 14, LB), (17, 17, LG), (23, 17, Y)]:
        c.set(sx, sy, sc)
    return c


def draw_pizza():
    c = Canvas(36, 36)
    c.poly([(6, 10), (30, 10), (18, 33)], fill=Y, edge=K)
    c.rect(6, 7, 30, 11, fill=O, edge=K)
    for px, py in [(14, 15), (22, 16), (18, 23), (16, 20)]:
        c.ellipse(px, py, 2.2, 2.2, fill=LR, edge=R)
    return c


def draw_coffee():
    c = Canvas(36, 36)
    c.ellipse(28, 22, 4, 5, fill=T, edge=K)
    c.rect(8, 14, 26, 32, fill=W, edge=K)
    c.rect(10, 16, 24, 21, fill=O, edge=K)
    c.line(13, 6, 15, 11, D)
    c.line(18, 5, 20, 11, D)
    c.line(23, 6, 25, 11, D)
    return c


def draw_icecream():
    c = Canvas(36, 36)
    c.poly([(11, 18), (25, 18), (18, 34)], fill=O, edge=K)
    c.ellipse(18, 15, 8, 6, fill=LR, edge=K)
    c.ellipse(18, 9, 6, 5, fill=W, edge=K)
    c.ellipse(18, 5, 2, 2, fill=R, edge=K)
    return c


def draw_pie():
    c = Canvas(36, 36)
    c.poly([(5, 21), (31, 21), (27, 31), (9, 31)], fill=L, edge=K)
    c.ellipse(18, 20, 13, 6, fill=O, edge=K)
    for x in range(9, 28, 4):
        c.line(x, 16, x + 3, 23, Y)
    return c


def draw_cherry():
    c = Canvas(36, 36)
    c.line(12, 21, 18, 6, G); c.line(24, 23, 18, 6, G)
    c.ellipse(23, 8, 4.5, 2.2, fill=LG, edge=K)
    c.ellipse(11, 25, 5.5, 5.5, fill=LR, edge=K)
    c.ellipse(24, 26, 5.5, 5.5, fill=LR, edge=K)
    c.set(9, 23, W); c.set(22, 24, W)
    return c


def draw_champagne():
    c = Canvas(36, 36)
    c.poly([(12, 6), (24, 6), (21, 20), (15, 20)], fill=Y, edge=K)
    c.line(18, 20, 18, 31, K); c.line(19, 20, 19, 31, K)
    c.rect(12, 31, 24, 33, fill=L, edge=K)
    for bx, by in [(16, 4), (20, 3), (18, 9), (16, 13)]:
        c.set(bx, by, W); c.set(bx + 1, by, LC)
    return c


def draw_candy():
    c = Canvas(36, 36)
    c.poly([(4, 11), (11, 18), (4, 25)], fill=LR, edge=K)
    c.poly([(32, 11), (25, 18), (32, 25)], fill=LR, edge=K)
    c.ellipse(18, 18, 8.5, 7, fill=W, edge=K)
    c.line(14, 12, 14, 24, LR); c.line(18, 11, 18, 25, LB); c.line(22, 12, 22, 24, LR)
    return c


# --- Category 6: Animals ---
def draw_cat():
    c = Canvas(36, 36)
    c.poly([(8, 15), (9, 5), (16, 12)], fill=O, edge=K)
    c.poly([(28, 15), (27, 5), (20, 12)], fill=O, edge=K)
    c.ellipse(18, 20, 11, 10, fill=O, edge=K)
    c.ellipse(14, 18, 1.8, 2, fill=LG, edge=K)
    c.ellipse(22, 18, 1.8, 2, fill=LG, edge=K)
    c.ellipse(18, 22, 1.5, 1.2, fill=LR, edge=K)
    c.line(6, 22, 13, 22, K); c.line(23, 22, 30, 22, K)
    c.line(6, 25, 13, 24, K); c.line(23, 24, 30, 25, K)
    return c


def draw_dog():
    c = Canvas(36, 36)
    c.ellipse(8, 19, 4.5, 8.5, fill=O, edge=K)
    c.ellipse(28, 19, 4.5, 8.5, fill=O, edge=K)
    c.ellipse(18, 18, 9.5, 9.5, fill=Y, edge=K)
    c.ellipse(14, 16, 1.6, 1.8, fill=K)
    c.ellipse(22, 16, 1.6, 1.8, fill=K)
    c.ellipse(18, 21, 2.5, 1.8, fill=K)
    c.ellipse(18, 26, 2, 2.5, fill=LR, edge=K)
    return c


def draw_bird():
    c = Canvas(36, 36)
    c.ellipse(16, 21, 9, 6.5, fill=LB, edge=K)
    c.ellipse(24, 14, 5.5, 5.5, fill=LB, edge=K)
    c.poly([(29, 13), (34, 15), (29, 17)], fill=Y, edge=K)
    c.poly([(8, 20), (3, 15), (6, 24)], fill=B, edge=K)
    c.ellipse(16, 21, 4.5, 3, fill=LC, edge=K)
    c.set(25, 13, K)
    return c


def draw_fish():
    c = Canvas(36, 36)
    c.poly([(8, 18), (2, 10), (2, 26)], fill=LR, edge=K)
    c.ellipse(20, 18, 12, 8.5, fill=Y, edge=K)
    c.line(16, 10, 16, 26, LR); c.line(21, 10, 21, 26, LR)
    c.ellipse(27, 16, 1.6, 1.6, fill=K)
    return c


def draw_rabbit():
    c = Canvas(36, 36)
    c.ellipse(13, 10, 3, 8, fill=W, edge=K)
    c.ellipse(23, 10, 3, 8, fill=W, edge=K)
    c.ellipse(13, 10, 1.2, 5, fill=LR)
    c.ellipse(23, 10, 1.2, 5, fill=LR)
    c.ellipse(18, 23, 9.5, 8.5, fill=W, edge=K)
    c.set(14, 21, K); c.set(22, 21, K)
    c.ellipse(18, 24, 1.5, 1.2, fill=LR)
    return c


def draw_bear():
    c = Canvas(36, 36)
    c.ellipse(10, 10, 4.2, 4.2, fill=O, edge=K)
    c.ellipse(26, 10, 4.2, 4.2, fill=O, edge=K)
    c.ellipse(18, 20, 10.5, 10.5, fill=O, edge=K)
    c.ellipse(18, 23, 4.5, 3.5, fill=Y, edge=K)
    c.ellipse(14, 17, 1.5, 1.5, fill=K)
    c.ellipse(22, 17, 1.5, 1.5, fill=K)
    c.ellipse(18, 22, 1.8, 1.3, fill=K)
    return c


def draw_owl():
    c = Canvas(36, 36)
    c.ellipse(18, 20, 10, 12, fill=O, edge=K)
    c.ellipse(18, 24, 6, 7, fill=L)
    c.ellipse(13, 14, 4.2, 4.2, fill=W, edge=K)
    c.ellipse(23, 14, 4.2, 4.2, fill=W, edge=K)
    c.ellipse(13, 14, 1.6, 1.6, fill=K)
    c.ellipse(23, 14, 1.6, 1.6, fill=K)
    c.poly([(16, 17), (20, 17), (18, 21)], fill=Y, edge=K)
    return c


def draw_turtle():
    c = Canvas(36, 36)
    c.ellipse(29, 21, 4.5, 4, fill=LG, edge=K)
    c.set(31, 20, K)
    c.ellipse(11, 27, 3, 3.5, fill=LG, edge=K)
    c.ellipse(23, 27, 3, 3.5, fill=LG, edge=K)
    c.ellipse(17, 20, 10.5, 8, fill=G, edge=K)
    c.rect(12, 15, 22, 22, fill=LG, edge=K)
    return c


# --- Category 7: Signs & Symbols ---
def draw_arrow():
    c = Canvas(36, 36)
    c.poly([(4, 14), (19, 14), (19, 7), (33, 18), (19, 29), (19, 22), (4, 22)], fill=LR, edge=K)
    return c


def draw_check():
    c = Canvas(36, 36)
    c.poly([(5, 19), (10, 14), (15, 21), (28, 7), (33, 11), (15, 30)], fill=LG, edge=K)
    return c


def draw_music():
    c = Canvas(36, 36)
    c.rect(14, 7, 28, 11, fill=B, edge=K)
    c.rect(13, 7, 16, 26, fill=B, edge=K)
    c.rect(26, 7, 29, 24, fill=B, edge=K)
    c.ellipse(11, 26, 4.5, 3.5, fill=LB, edge=K)
    c.ellipse(24, 24, 4.5, 3.5, fill=LB, edge=K)
    return c


def draw_crown():
    c = Canvas(36, 36)
    c.poly([(5, 28), (5, 11), (12, 19), (18, 8), (24, 19), (31, 11), (31, 28)], fill=Y, edge=K)
    c.rect(5, 25, 31, 29, fill=O, edge=K)
    for gx, col in [(11, LR), (18, LB), (25, LG)]:
        c.ellipse(gx, 22, 1.8, 1.8, fill=col, edge=K)
    return c


def draw_flag():
    c = Canvas(36, 36)
    c.rect(7, 5, 9, 33, fill=O, edge=K)
    c.poly([(10, 7), (32, 14), (10, 21)], fill=LR, edge=K)
    c.poly(star_pts(16, 14, 3.5, 1.5), fill=Y, edge=K)
    return c


def draw_tag():
    c = Canvas(36, 36)
    c.poly([(6, 12), (14, 6), (31, 22), (22, 31), (6, 16)], fill=Y, edge=K)
    c.ellipse(12, 12, 2, 2, fill=W, edge=K)
    c.line(15, 18, 24, 24, R)
    return c


def draw_megaphone():
    c = Canvas(36, 36)
    c.poly([(6, 16), (28, 7), (28, 25), (6, 20)], fill=LR, edge=K)
    c.rect(10, 21, 14, 30, fill=D, edge=K)
    c.ellipse(28, 16, 2.5, 9, fill=Y, edge=K)
    return c


def draw_globe():
    c = Canvas(36, 36)
    c.ellipse(18, 18, 12.5, 12.5, fill=LB, edge=K)
    c.ellipse(14, 15, 4, 5, fill=LG)
    c.ellipse(22, 21, 4.5, 4, fill=LG)
    c.ellipse(18, 18, 12.5, 12.5, fill=None, edge=K)
    c.line(6, 18, 30, 18, K)
    c.ellipse(18, 18, 6, 12.5, fill=None, edge=K)
    return c


CLIPART_DEFS = [
    # Cat 0: Celebrations
    ("Cake", 0, draw_cake), ("Balloons", 0, draw_balloons),
    ("Gift", 0, draw_gift), ("Party Hat", 0, draw_partyhat),
    ("Confetti", 0, draw_confetti), ("Flower", 0, draw_flower),
    ("Ribbon", 0, draw_ribbon), ("Star", 0, draw_star),
    # Cat 1: Holidays
    ("Xmas Tree", 1, draw_tree), ("Bell", 1, draw_bell),
    ("Heart", 1, draw_heart), ("Pumpkin", 1, draw_pumpkin),
    ("Clover", 1, draw_clover), ("Firework", 1, draw_firework),
    ("Candle", 1, draw_candle), ("Wreath", 1, draw_wreath),
    # Cat 2: Nature
    ("Sun", 2, draw_sun), ("Moon", 2, draw_moon),
    ("Rainbow", 2, draw_cloud), ("Pine", 2, draw_pine),
    ("Butterfly", 2, draw_butterfly), ("Rose", 2, draw_rose),
    ("Leaf", 2, draw_leaf), ("Mountain", 2, draw_mountain),
    # Cat 3: Home & School
    ("House", 3, draw_house), ("Book", 3, draw_book),
    ("Apple", 3, draw_apple), ("Pencil", 3, draw_pencil),
    ("Grad Cap", 3, draw_gradcap), ("Trophy", 3, draw_trophy),
    ("Clock", 3, draw_clock), ("School Bell", 3, draw_schoolbell),
    # Cat 4: Business
    ("Envelope", 4, draw_envelope), ("Phone", 4, draw_phone),
    ("PC / XT", 4, draw_computer), ("Floppy", 4, draw_floppy),
    ("Briefcase", 4, draw_briefcase), ("Chart", 4, draw_chart),
    ("Stamp", 4, draw_stamp), ("Award Seal", 4, draw_seal),
    # Cat 5: Food & Party
    ("Cupcake", 5, draw_cupcake), ("Pizza", 5, draw_pizza),
    ("Coffee", 5, draw_coffee), ("Ice Cream", 5, draw_icecream),
    ("Pie", 5, draw_pie), ("Cherries", 5, draw_cherry),
    ("Toast", 5, draw_champagne), ("Candy", 5, draw_candy),
    # Cat 6: Animals
    ("Cat", 6, draw_cat), ("Dog", 6, draw_dog),
    ("Bluebird", 6, draw_bird), ("Fish", 6, draw_fish),
    ("Rabbit", 6, draw_rabbit), ("Bear", 6, draw_bear),
    ("Owl", 6, draw_owl), ("Turtle", 6, draw_turtle),
    # Cat 7: Symbols
    ("Arrow", 7, draw_arrow), ("Check", 7, draw_check),
    ("Music", 7, draw_music), ("Crown", 7, draw_crown),
    ("Pennant", 7, draw_flag), ("Price Tag", 7, draw_tag),
    ("Megaphone", 7, draw_megaphone), ("Globe", 7, draw_globe),
]

assert len(CLIPART_DEFS) == 64


# =============================================================================
# 18 TOOLBAR / TOOLBOX ICONS (16x14)
# =============================================================================

def draw_tool_icons():
    icons = {}
    # 0: New document
    c = Canvas(16, 14)
    c.rect(3, 1, 12, 12, fill=W, edge=K)
    c.poly([(9, 1), (12, 4), (9, 4)], fill=L, edge=K)
    icons["NEW"] = c

    # 1: Open folder
    c = Canvas(16, 14)
    c.rect(2, 4, 13, 11, fill=Y, edge=K)
    c.rect(2, 2, 7, 4, fill=Y, edge=K)
    c.rect(3, 6, 14, 11, fill=O, edge=K)
    icons["OPEN"] = c

    # 2: Save floppy
    c = Canvas(16, 14)
    c.rect(2, 1, 13, 12, fill=B, edge=K)
    c.rect(4, 1, 11, 5, fill=L, edge=K)
    c.rect(4, 7, 11, 12, fill=W, edge=K)
    icons["SAVE"] = c

    # 3: Undo arrow
    c = Canvas(16, 14)
    c.poly([(2, 6), (7, 2), (7, 10)], fill=LB, edge=K)
    c.rect(7, 5, 12, 7, fill=LB, edge=K)
    c.rect(10, 7, 13, 11, fill=LB, edge=K)
    icons["UNDO"] = c

    # 4: Cut scissors
    c = Canvas(16, 14)
    c.line(4, 2, 11, 9, K); c.line(11, 2, 4, 9, K)
    c.ellipse(4, 10, 2.2, 2.2, fill=LB, edge=K)
    c.ellipse(11, 10, 2.2, 2.2, fill=LB, edge=K)
    icons["CUT"] = c

    # 5: Copy pages
    c = Canvas(16, 14)
    c.rect(2, 1, 9, 9, fill=W, edge=K)
    c.rect(6, 4, 13, 12, fill=W, edge=K)
    c.line(8, 7, 11, 7, D); c.line(8, 9, 11, 9, D)
    icons["COPY"] = c

    # 6: Paste clipboard
    c = Canvas(16, 14)
    c.rect(3, 2, 12, 12, fill=O, edge=K)
    c.rect(5, 1, 10, 3, fill=L, edge=K)
    c.rect(5, 4, 10, 10, fill=W, edge=K)
    icons["PASTE"] = c

    # 7: Text 'A'
    c = Canvas(16, 14)
    c.line(7, 2, 3, 11, K); c.line(8, 2, 4, 11, K)
    c.line(8, 2, 12, 11, K); c.line(7, 2, 11, 11, K)
    c.line(5, 8, 10, 8, K); c.line(2, 11, 5, 11, K); c.line(10, 11, 13, 11, K)
    icons["TEXT"] = c

    # 8: Clipart flower
    c = Canvas(16, 14)
    c.line(8, 7, 8, 12, G)
    c.line(5, 11, 8, 11, LG); c.line(8, 11, 11, 11, LG)
    for dx, dy in [(-3, 0), (3, 0), (0, -3), (0, 3)]:
        c.ellipse(8 + dx, 5 + dy, 2, 2, fill=LR, edge=K)
    c.ellipse(8, 5, 1.5, 1.5, fill=Y, edge=K)
    icons["ART"] = c

    # 9: Border frame
    c = Canvas(16, 14)
    c.rect(2, 2, 13, 11, fill=W, edge=K)
    for x in range(3, 13, 3):
        c.set(x, 3, LR); c.set(x, 10, LR)
    for y in range(4, 10, 3):
        c.set(3, y, LG); c.set(12, y, LG)
    icons["BORDER"] = c

    # 10: Print printer
    c = Canvas(16, 14)
    c.rect(4, 1, 11, 5, fill=W, edge=K)
    c.rect(2, 5, 13, 10, fill=L, edge=K)
    c.rect(4, 9, 11, 12, fill=W, edge=K)
    c.set(11, 7, LG)
    icons["PRINT"] = c

    # 11: Select arrow
    c = Canvas(16, 14)
    c.poly([(4, 2), (4, 11), (7, 9), (9, 12), (11, 11), (9, 8), (12, 8)], fill=W, edge=K)
    icons["SELECT"] = c

    # 12: Line tool
    c = Canvas(16, 14)
    c.line(3, 11, 12, 2, K); c.line(3, 10, 11, 2, K)
    icons["LINE"] = c

    # 13: Rectangle tool
    c = Canvas(16, 14)
    c.rect(2, 3, 13, 10, fill=T, edge=K)
    icons["RECT"] = c

    # 14: Ellipse tool
    c = Canvas(16, 14)
    c.ellipse(7.5, 6.5, 5.5, 4, fill=T, edge=K)
    icons["ELLIPSE"] = c

    # 15: Fill bucket
    c = Canvas(16, 14)
    c.poly([(5, 6), (9, 2), (13, 6), (9, 10)], fill=L, edge=K)
    c.poly([(3, 7), (5, 7), (4, 12), (2, 11)], fill=Y, edge=K)
    icons["FILL"] = c

    # 16: Zoom magnifier
    c = Canvas(16, 14)
    c.ellipse(6, 5.5, 4, 4, fill=LC, edge=K)
    c.line(6, 4, 6, 7, K); c.line(4, 5, 8, 5, K)
    c.line(9, 8, 13, 12, K); c.line(10, 8, 14, 12, K)
    icons["ZOOM"] = c

    # 17: PW logo badge
    c = Canvas(16, 14)
    c.rect(0, 0, 15, 13, fill=B, edge=Y)
    c.line(2, 3, 2, 10, Y); c.rect(2, 3, 5, 6, fill=T, edge=Y)
    c.line(8, 3, 8, 10, Y); c.line(10, 6, 10, 10, Y); c.line(12, 3, 12, 10, Y)
    c.line(8, 10, 12, 10, Y)
    icons["LOGO"] = c

    return icons


# =============================================================================
# 9 PROJECT CHOOSER THUMBNAILS (high-res 112x62 for VGA & 84x44 for EGA/Herc)
# =============================================================================

_MINI_FONT = {
    'A': ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    'B': ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    'C': ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    'D': ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    'E': ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    'F': ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    'G': ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    'H': ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    'I': ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    'J': ("00111", "00010", "00010", "00010", "10010", "10010", "01100"),
    'K': ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    'L': ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    'M': ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    'N': ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    'O': ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    'P': ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    'R': ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    'S': ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    'T': ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    'U': ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    'V': ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    'W': ("10001", "10001", "10001", "10101", "10101", "11011", "10001"),
    'Y': ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    '!': ("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
    'a': ("00000", "00000", "01110", "00001", "01111", "10001", "01111"),
    'c': ("00000", "00000", "01110", "10000", "10000", "10001", "01110"),
    'e': ("00000", "00000", "01110", "10001", "11111", "10000", "01110"),
    'f': ("00110", "01001", "01000", "11100", "01000", "01000", "01000"),
    'i': ("00100", "00000", "01100", "00100", "00100", "00100", "01110"),
    'r': ("00000", "00000", "10110", "11001", "10000", "10000", "10000"),
    't': ("01000", "01000", "11110", "01000", "01000", "01001", "00110"),
    ' ': ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
}


def _mini_text(c, cx, y0, text, col, bold=False, sx=1, sy=1):
    """Draw centered pixel-crisp miniature text on Canvas c."""
    adv = 5 * sx + (1 if sx == 1 else 2)
    tw = len(text) * adv - (1 if sx == 1 else 2)
    x = int(round(cx - tw / 2))
    for ch in text:
        g = _MINI_FONT.get(ch, _MINI_FONT[' '])
        for ry, row in enumerate(g):
            for rx, bit in enumerate(row):
                if bit == '1':
                    for dy in range(sy):
                        for dx in range(sx):
                            c.set(x + rx * sx + dx, y0 + ry * sy + dy, col)
                            if bold:
                                c.set(x + rx * sx + dx + 1, y0 + ry * sy + dy, col)
        x += adv


def _draw_flower(c, fx, fy, r_pet, stem_len):
    """Reusable crisp retro 6-petal flower with stem and two green leaves."""
    # Stem
    c.line(fx, fy + r_pet, fx, fy + r_pet + stem_len, G)
    c.line(fx + 1, fy + r_pet, fx + 1, fy + r_pet + stem_len, G)
    # Left & right leaves
    ly = fy + r_pet + int(stem_len * 0.55)
    c.ellipse(fx - r_pet * 1.15, ly, r_pet * 1.0, r_pet * 0.55, fill=LG, edge=G)
    c.ellipse(fx + r_pet * 1.15, ly - 1, r_pet * 1.0, r_pet * 0.55, fill=LG, edge=G)
    # Petals
    for k in range(6):
        a = k * math.pi / 3.0
        px = fx + math.cos(a) * (r_pet * 1.05)
        py = fy + math.sin(a) * (r_pet * 1.05)
        c.ellipse(px, py, r_pet * 0.72, r_pet * 0.72, fill=LR, edge=K)
    # Yellow center
    c.ellipse(fx, fy, r_pet * 0.62, r_pet * 0.62, fill=Y, edge=K)


def draw_proj_thumbs(w=112, h=62, solid_text=False):
    """Draw the 9 detailed project-chooser cards sized for (w, h)."""
    out = []
    large = (w >= 100)
    sx = w / 112.0
    sy = h / 62.0
    t_blue = K if solid_text else B
    t_red  = K if solid_text else R

    def X(v): return int(round(v * sx))
    def P(v): return int(round(v * sy))

    # 0: Greeting Cards — 3D standing folded card with vibrant red flower
    c = Canvas(w, h)
    # Drop shadow
    c.poly([(X(24), P(56)), (X(92), P(56)), (X(96), P(59)), (X(28), P(59))], fill=D)
    # Back standing flap (folded right side)
    c.poly([(X(72), P(5)), (X(91), P(13)), (X(94), P(55)), (X(74), P(57))], fill=L, edge=K)
    # Front standing panel (angled slightly like reference)
    c.poly([(X(23), P(9)), (X(72), P(5)), (X(74), P(57)), (X(20), P(56))], fill=W, edge=K)
    # Inner faint frame accent
    c.line(X(26), P(13), X(69), P(10), L)
    # Big centered flower
    _draw_flower(c, X(48), P(26), 6.2 * sy, P(21))
    out.append(c)

    # 1: Banners — wide scrolled banner with red wavy trim, gold stars & WELCOME!
    c = Canvas(w, h)
    x1, y1, x2, y2 = X(4), P(10), X(107), P(52)
    # Shadow
    c.rect(x1 + 2, y1 + 3, x2 + 2, y2 + 2, fill=D)
    # Paper strip
    c.rect(x1, y1, x2, y2, fill=W, edge=K)
    # Red top & bottom decorative scallop/wave lines
    for px in range(x1 + 3, x2 - 2):
        dy = int(round(math.sin((px - x1) * 0.45) * 1.4))
        c.set(px, y1 + P(5) + dy, LR)
        c.set(px, y1 + P(6) + dy, LR)
        c.set(px, y2 - P(5) + dy, LR)
        c.set(px, y2 - P(6) + dy, LR)
    # Left & right 5-point gold stars
    c.poly(star_pts(X(15), P(31), 7.0 * sy, 3.0 * sy), fill=Y, edge=K)
    c.poly(star_pts(X(96), P(31), 7.0 * sy, 3.0 * sy), fill=Y, edge=K)
    # Crisp blue WELCOME! lettering
    if large:
        _mini_text(c, X(56), P(24), "WELCOME!", t_blue, bold=False, sx=1, sy=2)
    else:
        _mini_text(c, X(56), P(25), "WELCOME!", t_blue, bold=False, sx=1, sy=1)
    out.append(c)

    # 2: Signs — Wooden framed YARD SALE sign on twin posts in green grass
    c = Canvas(w, h)
    # Grass mound at bottom
    c.ellipse(X(56), P(58), X(46), P(7), fill=LG, edge=G)
    for gx in range(X(14), X(98), 4):
        c.line(gx, P(57), gx + 1, P(51), G)
    # Twin wooden posts
    c.rect(X(28), P(44), X(35), P(56), fill=O, edge=K)
    c.rect(X(76), P(44), X(83), P(56), fill=O, edge=K)
    # Outer wooden frame + white sign board
    c.rect(X(16), P(4), X(95), P(46), fill=O, edge=K)
    c.rect(X(20), P(8), X(91), P(42), fill=W, edge=K)
    # Bold red YARD / SALE text
    if large:
        _mini_text(c, X(56), P(12), "YARD", t_red, bold=True, sx=2, sy=2)
        _mini_text(c, X(56), P(28), "SALE", t_red, bold=True, sx=2, sy=2)
    else:
        _mini_text(c, X(56), P(12), "YARD", t_red, bold=True, sx=1, sy=1)
        _mini_text(c, X(56), P(26), "SALE", t_red, bold=True, sx=1, sy=1)
    out.append(c)

    # 3: Calendars — Spiral-bound wall calendar with JANUARY header & red day
    c = Canvas(w, h)
    bx1, by1, bx2, by2 = X(18), P(9), X(93), P(57)
    c.rect(bx1 + 2, by1 + 2, bx2 + 2, by2 + 2, fill=D)
    c.rect(bx1, by1, bx2, by2, fill=W, edge=K)
    # Spiral wire rings along top
    for rx in range(bx1 + X(8), bx2 - X(5), max(6, X(10))):
        c.ellipse(rx, by1 - 1, max(2, X(3)), max(3, P(4)), fill=L, edge=K)
        c.ellipse(rx, by1 - 1, max(1, X(1)), max(1, P(2)), fill=T)
    # Header bar + JANUARY text
    hdr_y2 = by1 + P(14)
    c.rect(bx1, by1, bx2, hdr_y2, fill=W, edge=K)
    _mini_text(c, X(56), by1 + P(4), "JANUARY", t_blue, bold=large, sx=1, sy=1)
    # 7 columns x 4 rows grid
    gx1, gy1, gx2, gy2 = bx1 + X(5), hdr_y2 + P(3), bx2 - X(5), by2 - P(4)
    c.rect(gx1, gy1, gx2, gy2, fill=W, edge=K)
    cols, rows = 7, 4
    cw_g = (gx2 - gx1) / float(cols)
    ch_g = (gy2 - gy1) / float(rows)
    for k in range(1, cols):
        lx = int(round(gx1 + k * cw_g))
        c.line(lx, gy1, lx, gy2, K)
    for k in range(1, rows):
        ly = int(round(gy1 + k * ch_g))
        c.line(gx1, ly, gx2, ly, K)
    # Highlight one day in bright red
    hx1 = int(round(gx1 + 4 * cw_g)) + 1
    hy1 = int(round(gy1 + 2 * ch_g)) + 1
    hx2 = int(round(gx1 + 5 * cw_g)) - 1
    hy2 = int(round(gy1 + 3 * ch_g)) - 1
    c.rect(hx1, hy1, hx2, hy2, fill=W, edge=LR)
    if large:
        c.rect(hx1 + 1, hy1 + 1, hx2 - 1, hy2 - 1, fill=LR)
    out.append(c)

    # 4: Labels — Beveled-corner white label with yellow trim, flower & blue lines
    c = Canvas(w, h)
    lx1, ly1, lx2, ly2 = X(8), P(10), X(103), P(52)
    cut = max(4, X(7))
    pts = [
        (lx1 + cut, ly1), (lx2 - cut, ly1), (lx2, ly1 + cut), (lx2, ly2 - cut),
        (lx2 - cut, ly2), (lx1 + cut, ly2), (lx1, ly2 - cut), (lx1, ly1 + cut),
    ]
    c.poly([(px + 2, py + 2) for (px, py) in pts], fill=D)
    c.poly(pts, fill=W, edge=K)
    # Inner golden trim
    ic = max(3, cut - 2)
    ix1, iy1, ix2, iy2 = lx1 + 3, ly1 + 3, lx2 - 3, ly2 - 3
    ipts = [
        (ix1 + ic, iy1), (ix2 - ic, iy1), (ix2, iy1 + ic), (ix2, iy2 - ic),
        (ix2 - ic, iy2), (ix1 + ic, iy2), (ix1, iy2 - ic), (ix1, iy1 + ic),
    ]
    c.poly(ipts, fill=W, edge=Y)
    # Flower on left
    _draw_flower(c, X(28), P(26), 5.0 * sy, P(14))
    # 3 crisp blue address lines on right
    for ly_off, w_line in ((P(21), X(44)), (P(30), X(40)), (P(39), X(32))):
        c.rect(X(50), ly_off, X(50) + w_line, ly_off + (1 if large else 0), fill=B)
    out.append(c)

    # 5: Letterhead — Portrait stationery sheet with flower crest & letter lines
    c = Canvas(w, h)
    sx1, sy1, sx2, sy2 = X(24), P(4), X(87), P(58)
    c.rect(sx1 + 2, sy1 + 2, sx2 + 2, sy2 + 2, fill=D)
    c.rect(sx1, sy1, sx2, sy2, fill=W, edge=K)
    # Miniature flower crest top-left
    _draw_flower(c, X(36), P(13), 3.6 * sy, P(8))
    # Header name + rule
    c.rect(X(47), P(12), X(80), P(14), fill=B)
    c.rect(X(47), P(17), X(74), P(18), fill=LB)
    c.line(sx1 + X(5), P(25), sx2 - X(5), P(25), B)
    # Body paragraph lines
    for ry_off, rx_end in ((P(31), X(80)), (P(37), X(78)), (P(43), X(80)), (P(49), X(68))):
        c.rect(sx1 + X(7), ry_off, rx_end, ry_off + (1 if large else 0), fill=LB)
    out.append(c)

    # 6: Envelopes — Wide airmail envelope with red/blue border, stamp & address
    c = Canvas(w, h)
    ex1, ey1, ex2, ey2 = X(6), P(10), X(105), P(54)
    c.rect(ex1 + 2, ey1 + 2, ex2 + 2, ey2 + 2, fill=D)
    c.rect(ex1, ey1, ex2, ey2, fill=W, edge=K)
    # Airmail red/blue border dashes along top & bottom edges
    step = max(6, X(9))
    for idx, px in enumerate(range(ex1 + 3, ex2 - step, step)):
        col = LR if (idx & 1) == 0 else B
        c.rect(px, ey1 + 1, min(ex2 - 2, px + step // 2), ey1 + 3, fill=col)
        c.rect(px, ey2 - 3, min(ex2 - 2, px + step // 2), ey2 - 1, fill=col)
    # Postage stamp top-right
    c.rect(X(84), P(16), X(99), P(29), fill=LR, edge=K)
    c.rect(X(87), P(19), X(96), P(26), fill=W)
    c.rect(X(89), P(21), X(94), P(24), fill=B)
    # Return address top-left
    c.line(X(13), P(19), X(34), P(19), B)
    c.line(X(13), P(23), X(29), P(23), LB)
    # Recipient address center
    for ay, aw in ((P(33), X(36)), (P(39), X(40)), (P(45), X(30))):
        c.rect(X(38), ay, X(38) + aw, ay + (1 if large else 0), fill=B)
    out.append(c)

    # 7: Certificates — Ornate blue border, Certificate title & gold seal + ribbons
    c = Canvas(w, h)
    cx1, cy1, cx2, cy2 = X(6), P(6), X(105), P(56)
    c.rect(cx1 + 2, cy1 + 2, cx2 + 2, cy2 + 2, fill=D)
    c.rect(cx1, cy1, cx2, cy2, fill=W, edge=B)
    # Ornate wavy inner blue border
    ix1, iy1, ix2, iy2 = cx1 + 4, cy1 + 4, cx2 - 4, cy2 - 4
    c.rect(ix1, iy1, ix2, iy2, fill=W, edge=LB)
    for px in range(ix1 + 2, ix2 - 1, 4):
        c.set(px, iy1 - 1, B); c.set(px + 2, iy1 + 1, B)
        c.set(px, iy2 + 1, B); c.set(px + 2, iy2 - 1, B)
    for py in range(iy1 + 2, iy2 - 1, 4):
        c.set(ix1 - 1, py, B); c.set(ix1 + 1, py + 2, B)
        c.set(ix2 + 1, py, B); c.set(ix2 - 1, py + 2, B)
    # "Certificate" heading
    _mini_text(c, X(56), P(14), "Certificate", t_blue, bold=large, sx=1, sy=1)
    # Decorative body lines
    c.line(X(22), P(28), X(68), P(28), D)
    c.line(X(26), P(35), X(64), P(35), LB)
    c.line(X(22), P(44), X(52), P(44), D)
    # Gold Award Seal + twin red ribbons
    sx_c, sy_c = X(82), P(38)
    c.poly([(sx_c - X(5), sy_c + P(5)), (sx_c - X(9), sy_c + P(15)),
            (sx_c - X(3), sy_c + P(12)), (sx_c - X(1), sy_c + P(6))], fill=LR, edge=K)
    c.poly([(sx_c + X(5), sy_c + P(5)), (sx_c + X(9), sy_c + P(15)),
            (sx_c + X(3), sy_c + P(12)), (sx_c + X(1), sy_c + P(6))], fill=LR, edge=K)
    c.ellipse(sx_c, sy_c, 9.0 * sy, 9.0 * sy, fill=Y, edge=K)
    c.ellipse(sx_c, sy_c, 5.5 * sy, 5.5 * sy, fill=Y, edge=O)
    out.append(c)

    # 8: Flyers — Portrait BAKE SALE flyer with pink frosted cupcake & yellow rays
    c = Canvas(w, h)
    fx1, fy1, fx2, fy2 = X(24), P(3), X(87), P(58)
    c.rect(fx1 + 2, fy1 + 2, fx2 + 2, fy2 + 2, fill=D)
    c.rect(fx1, fy1, fx2, fy2, fill=W, edge=K)
    # Bold red BAKE / SALE headline
    if large:
        _mini_text(c, X(56), P(7), "BAKE", t_red, bold=True, sx=1, sy=1)
        _mini_text(c, X(56), P(16), "SALE", t_red, bold=True, sx=1, sy=1)
    else:
        _mini_text(c, X(56), P(6), "BAKE", t_red, bold=False, sx=1, sy=1)
        _mini_text(c, X(56), P(15), "SALE", t_red, bold=False, sx=1, sy=1)
    # Sunburst rays around cupcake
    ccx, ccy = X(56), P(40)
    for k in range(8):
        a = k * math.pi / 4.0
        c.line(ccx + math.cos(a) * X(14), ccy + math.sin(a) * P(10),
               ccx + math.cos(a) * X(21), ccy + math.sin(a) * P(14), Y)
    # Cupcake wrapper (trapezoid)
    c.poly([(X(44), P(42)), (X(68), P(42)), (X(64), P(54)), (X(48), P(54))], fill=O, edge=K)
    for wx in (X(51), X(56), X(61)):
        c.line(wx, P(43), wx, P(53), Y)
    # Pink frosting swirl + cherry
    c.ellipse(X(56), P(39), X(14), P(6), fill=LR, edge=K)
    c.ellipse(X(56), P(35), X(9), P(4.5), fill=LR, edge=K)
    c.ellipse(X(56), P(30), X(3), P(2.8), fill=R, edge=K)
    # Sprinkles
    for spx, spy, spc in ((X(50), P(39), Y), (X(55), P(38), LC), (X(61), P(39), Y), (X(58), P(35), W)):
        c.set(spx, spy, spc)
    out.append(c)

    return out


# =============================================================================
# 16 DECORATIVE BORDER STYLES (12x12 tile definitions)
# =============================================================================

BORDER_NAMES = [
    "None",
    "Floral",
    "Stars",
    "Certificate",
    "Ribbons",
    "Hearts",
    "Balloons",
    "Simple Line",
    "Double Line",
    "Thick & Thin",
    "Dashed",
    "Dotted",
    "Checkered",
    "Diamonds",
    "Scallop",
    "Art Deco",
    "Shadow Box",
]


def draw_border_tiles():
    """Return 16 12x12 decorative border motif tiles (indices 1..16)."""
    tiles = []
    # 1: Floral (red flower with yellow center + green leaves!)
    c = Canvas(12, 12)
    c.line(0, 6, 11, 6, G); c.line(6, 0, 6, 11, G)
    c.ellipse(3, 3, 1.5, 1.5, fill=LG); c.ellipse(8, 8, 1.5, 1.5, fill=LG)
    c.ellipse(6, 3, 1.8, 1.8, fill=LR); c.ellipse(6, 8, 1.8, 1.8, fill=LR)
    c.ellipse(3, 6, 1.8, 1.8, fill=LR); c.ellipse(8, 6, 1.8, 1.8, fill=LR)
    c.rect(5, 5, 6, 6, fill=Y)
    tiles.append(c)

    # 2: Stars (yellow star on dotted blue)
    c = Canvas(12, 12)
    c.poly(star_pts(5.5, 5.5, 4.5, 1.9), fill=Y, edge=K)
    c.set(0, 5, B); c.set(11, 5, B); c.set(5, 0, B); c.set(5, 11, B)
    tiles.append(c)

    # 3: Certificate (double navy rule with corner step)
    c = Canvas(12, 12)
    c.rect(1, 1, 10, 10, fill=T, edge=B)
    c.rect(3, 3, 8, 8, fill=T, edge=LB)
    c.rect(5, 5, 6, 6, fill=Y)
    tiles.append(c)

    # 4: Ribbons (red/gold diagonal weave)
    c = Canvas(12, 12)
    for y in range(12):
        for x in range(12):
            v = (x + y) % 6
            if v in (0, 1): c.set(x, y, LR)
            elif v == 2: c.set(x, y, Y)
            elif v == 3: c.set(x, y, R)
    tiles.append(c)

    # 5: Hearts
    c = Canvas(12, 12)
    heart_canvas(c, 5.5, 5.5, 4.0, fill=LR, edge=K)
    tiles.append(c)

    # 6: Balloons (festive dots)
    c = Canvas(12, 12)
    c.ellipse(3, 4, 2.2, 2.8, fill=LR, edge=K)
    c.ellipse(8, 4, 2.2, 2.8, fill=LB, edge=K)
    c.ellipse(5.5, 7, 2.2, 2.8, fill=Y, edge=K)
    tiles.append(c)

    # 7: Simple Line
    c = Canvas(12, 12)
    c.rect(4, 4, 7, 7, fill=K)
    tiles.append(c)

    # 8: Double Line
    c = Canvas(12, 12)
    c.rect(2, 2, 9, 9, fill=T, edge=K)
    c.rect(4, 4, 7, 7, fill=T, edge=K)
    tiles.append(c)

    # 9: Thick & Thin
    c = Canvas(12, 12)
    c.rect(1, 1, 10, 10, fill=T, edge=K)
    c.rect(2, 2, 9, 9, fill=T, edge=K)
    c.rect(5, 5, 6, 6, fill=K)
    tiles.append(c)

    # 10: Dashed
    c = Canvas(12, 12)
    c.rect(1, 4, 5, 7, fill=K)
    c.rect(7, 4, 10, 7, fill=D)
    tiles.append(c)

    # 11: Dotted
    c = Canvas(12, 12)
    c.ellipse(3, 5.5, 1.8, 1.8, fill=B, edge=K)
    c.ellipse(8.5, 5.5, 1.8, 1.8, fill=LR, edge=K)
    tiles.append(c)

    # 12: Checkered
    c = Canvas(12, 12)
    c.rect(0, 0, 5, 5, fill=K); c.rect(6, 6, 11, 11, fill=K)
    c.rect(6, 0, 11, 5, fill=W); c.rect(0, 6, 5, 11, fill=W)
    tiles.append(c)

    # 13: Diamonds
    c = Canvas(12, 12)
    c.poly([(5.5, 1), (10, 5.5), (5.5, 10), (1, 5.5)], fill=C, edge=K)
    c.rect(5, 5, 6, 6, fill=Y)
    tiles.append(c)

    # 14: Scallop
    c = Canvas(12, 12)
    c.ellipse(5.5, 5.5, 4.5, 4.5, fill=LC, edge=B)
    c.ellipse(5.5, 5.5, 2, 2, fill=W)
    tiles.append(c)

    # 15: Art Deco
    c = Canvas(12, 12)
    c.rect(0, 0, 11, 11, fill=T, edge=B)
    c.rect(2, 2, 9, 9, fill=T, edge=Y)
    c.rect(4, 4, 7, 7, fill=B)
    tiles.append(c)

    # 16: Shadow Box
    c = Canvas(12, 12)
    c.rect(3, 3, 10, 10, fill=D)
    c.rect(1, 1, 8, 8, fill=W, edge=K)
    tiles.append(c)

    assert len(tiles) == 16
    return tiles
