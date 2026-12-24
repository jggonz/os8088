#!/usr/bin/env python3
"""The clockwork table's paint kit (a PLANNING file, no asset pipeline): retro/rckit.py plus
THE PALETTE COMPILER and a box of clock parts drawn with it.

THE COMPILER. Event Horizon and 640K number their moving pixels by hand: this one is phase 3 of the
swirl, that one is lamp 12. Here a moving thing is DRAWN, properly, once a frame, with its bevels
and highlights, and the compiler works out the numbering. Every pixel has a history (its colour in
frame 0, 1, 2 ...). Pixels with the same history can share one palette entry, so n entries are the
n histories that fit the picture best (k-means over histories). The game then plays it by writing n
colours a frame: no pixel is ever redrawn. Pixels that never change stay ordinary art.

    t = C.Clock("name", 600, RAMPS)
    ... static art on t, as in rckit/ehart ...
    a = C.Gear((80, 200), 48, 2.8, ramp="brass", spokes=5)     # (x px, y line), teeth, module
    b = a.drive(12, angle=-30, ramp="steel")                   # meshes with a: right place, phase, way round
    t.train("train", [a, b], C.turning(6, 4), n=24, ms=60)     # one group: same colours, one motion
    t.animate("bob", win, fn, frames=24, n=20, ms=50)          # anything: fn(X, Y, f) -> (rgb, alpha)
    t.flush_walls(); t.compile(); t.save(outdir)               # compile AFTER the walls and covers

Things painted with cover=True (walls, bridges, bezels) hide what moves under them.
Units: X, Y and radii are TRUE units (E.T); a place is (world x, world line).
"""
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "retro"))
import rckit as K  # noqa: E402

E = K.E
TAU = 2 * math.pi
LIGHT = (-0.55, -0.83)                                  # toward the light: the upper left


# ------------------------------------------------------------------ motions, in TEETH --
class Motion(list):
    """Teeth gone by, a frame each. per1: the frames one tooth takes."""
    per1 = 0


def turning(teeth, sub):
    """Steady: `teeth` teeth go by in teeth * sub frames, then it repeats. For the repeat to be
    seamless a spoked wheel needs teeth = a whole number of its spokes' spacing (Gear.per)."""
    m = Motion(k / sub for k in range(teeth * sub))
    m.per1 = sub
    return m


def ticking(teeth, hold=5, move=(0.45, 1.12, 0.95)):
    """An escapement's beat: stand still, one tooth on, a small recoil. One tooth a tick."""
    out = []
    for k in range(teeth):
        out += [float(k)] * hold + [k + m for m in move]
    out = Motion(out)
    out.per1 = hold + len(move)
    return out


def swinging(amp, frames):
    """There and back, slow at the ends: a balance or a pendulum. amp in whatever fn takes."""
    return [amp * math.sin(TAU * k / frames) for k in range(frames)]


# ------------------------------------------------------------------------------ parts --
def shade(d, bevel, ramp, top, lo=0.05, hi=1.0, flat=None):
    """A flat-topped piece of metal from its distance field: lit and shaded edges, top `top`."""
    gy, gx = np.gradient(d, E.DY, E.DX)
    n = np.hypot(gx, gy) + 1e-6
    lit = (gx * LIGHT[0] + gy * LIGHT[1]) / n
    k = E.smooth(0, bevel, -d)
    v = np.asarray(top) * k + (0.5 + 0.5 * lit) * (1 - k)
    return E.rc(ramp, lo + (hi - lo) * v)


def brushed(X, Y, c, base=0.55, amp=0.22, arms=2, turn=0.6):
    """The sheen on a lathe-turned disc: bright fans that stand still while the disc turns."""
    th = np.arctan2(Y - c[1], X - c[0])
    r = np.hypot(X - c[0], Y - c[1])
    return base + amp * np.cos(arms * (th + turn)) ** 3 + 0.05 * np.cos(r * 2.6)


class Gear:
    """A spur gear. c: (world x, line). N teeth of module m (pitch radius N*m/2 true units; under
    m 2.4 the teeth are too small to read). way: +1 clockwise on the glass. off: angle of tooth 0."""

    def __init__(self, c, N, m=2.8, ramp="brass", spokes=0, way=1, off=0.0, rim=None, hub=None,
                 sweep=0.0, jewel=None, inner=None, face="brushed", dark=(0.02, 0.02, 0.04), teeth="gear",
                 see=0.0, top=0.6):
        self.c, self.N, self.m, self.ramp, self.spokes, self.way, self.off = c, N, m, ramp, spokes, way, off
        self.r = N * m / 2
        self.root, self.tip = self.r - 1.15 * m, self.r + 0.95 * m
        self.rim = rim if rim is not None else max(3.0, self.r * 0.13)
        self.hub = hub if hub is not None else max(3.2, self.r * 0.2)
        self.sweep, self.jewel, self.inner, self.face, self.dark = sweep, jewel, inner, face, dark
        self.teeth, self.see, self.top = teeth, see, top

    @property
    def per(self):
        """Teeth that must pass before the wheel looks the same again."""
        return self.N // math.gcd(self.N, self.spokes) if self.spokes else 1

    def drive(self, N, angle, **kw):
        """A gear that MESHES with this one, its centre at `angle` degrees from this one's (0 is
        right, 90 is DOWN). Same module, the other way round, teeth in this one's gaps."""
        a = math.radians(angle)
        x, y = E.T(self.c)
        dist = (self.N + N) * self.m / 2 + 0.25
        g = Gear((x + dist * math.cos(a), (y + dist * math.sin(a)) / E.ASPECT), N, self.m, way=-self.way,
                 **dict(dict(ramp=self.ramp), **kw))
        g.off = a + math.pi - TAU / N * (0.5 - (a - self.off) * self.N / TAU)
        return g

    def on_shaft(self, N, m=None, **kw):
        """A pinion or wheel on the same arbor: it must turn WITH this one, so it needs a group whose
        motion suits its own teeth unless it has as many. For looks only."""
        return Gear(self.c, N, m or self.m, way=self.way, **kw)

    def win(self, pad=1.5):
        return E.bwin([self.c], self.tip + pad)

    def field(self, X, Y, teeth):
        """Signed distance (negative in the metal), with `teeth` teeth gone by."""
        x, y = X - E.T(self.c)[0], Y - E.T(self.c)[1]
        r = np.hypot(x, y) + 1e-6
        th = np.arctan2(y, x) - self.off - self.way * teeth * TAU / self.N
        u = (th * self.N / TAU + 0.5) % 1.0 - 0.5                     # -0.5..0.5 of a pitch
        pitch = TAU * r / self.N
        k = (r - self.root) / (self.tip - self.root)
        if self.teeth == "escape":                                    # raked, pointed: a club-foot wheel
            u = (u - 0.22 * self.way * np.clip(k, 0, 1) + 0.5) % 1.0 - 0.5
            hw = pitch * (0.30 - 0.24 * np.clip(k, 0, 1))
        elif self.teeth == "ratchet":
            uu = (u + 0.5) if self.way > 0 else (0.5 - u)
            hw = None
            d_t = np.maximum(r - (self.root + (self.tip - self.root) * uu), 0 * r - 9)
        else:
            hw = pitch * (0.31 - 0.13 * np.clip(k, 0, 1) ** 1.4)
        if hw is not None:
            d_t = np.maximum(np.abs(u) * pitch - hw, r - self.tip)
        d = np.minimum(d_t, r - self.root)
        if self.inner:                                                # a ring gear: nothing inside
            return np.maximum(d, self.inner - r)
        if self.spokes:
            i1 = self.root - self.rim
            th2 = np.arctan2(y, x) - self.off - self.way * teeth * TAU / self.N + self.sweep * (r / i1)
            v = np.abs((th2 * self.spokes / TAU + 0.5) % 1.0 - 0.5) * TAU / self.spokes * r
            hs = max(1.7, self.r * 0.075) * (1.3 - 0.45 * r / i1)
            w = np.maximum(np.maximum(self.hub - r, r - i1), hs - v)  # < 0 in a window
            w = np.maximum(w, -1e3)
            d = np.maximum(d, -w)
        return d

    def draw(self, X, Y, teeth):
        d = self.field(X, Y, teeth)
        c = E.T(self.c)
        r = np.hypot(X - c[0], Y - c[1])
        top = brushed(X, Y, c, self.top - 0.02) if self.face == "brushed" else np.full(X.shape, self.top, np.float32)
        if self.spokes:                                               # the arms turn: no standing sheen on them
            top = np.where((r > self.hub) & (r < self.root - self.rim), self.top, top)
        top = np.where(r < self.hub * 0.72, top * 0.72, top)
        if not self.inner:
            top = np.where(np.abs(r - (self.root - 0.9)) < 0.55, top * 0.62, top)        # a turned line at the root
            top = np.where(np.abs(r - (self.root - self.rim + 0.2)) < 0.5, top * 1.12, top)
        rgb = shade(d, 1.0, self.ramp, top)
        a = E.aa(d)
        edge = E.aa(d - 0.8)                                          # a dark line round every part
        out = np.where(edge[..., None] > 0, rgb * a[..., None] + np.array(self.dark) * (1 - a)[..., None], rgb)
        al = edge * 0.9
        if self.spokes and self.see < 1:                              # what is seen through the wheel is in shadow
            sh = (r < self.root) * (1 - self.see)
            back = np.maximum(al, sh * 0.55)
            out = np.where((al < back)[..., None], np.array(self.dark), out)
            al = back
        if self.jewel:
            jr = self.jewel if self.jewel is not True else 2.6
            out, al = jewel_over(X, Y, c, jr, out, al)
        else:
            q = np.clip(1 - (r / 1.7) ** 6, 0, 1)
            out = out * (1 - q[..., None]) + E.rc("wall", 0.75 if "wall" in E.R else 0) * q[..., None]
        return out, al


def jewel_over(X, Y, c, r, rgb, al):
    """A ruby bearing in a gold setting with a steel pivot, laid over (rgb, alpha)."""
    q = np.hypot(X - c[0], Y - c[1])
    for rad, col in ((r + 1.3, E.rc("gold" if "gold" in E.R else "brass", 0.85)), (r, None), (r * 0.34, E.rc("wall", 0.95))):
        k = np.clip(0.5 + rad - q, 0, 1)[..., None]
        if col is None:
            f = np.clip(0.55 + 0.5 * ((X - c[0]) * 0.5 + (Y - c[1]) * 0.6) / r + 0.0, 0, 1)
            col = E.rc("ruby" if "ruby" in E.R else "red", f)
        rgb = rgb * (1 - k) + col * k
        al = np.maximum(al, k[..., 0])
    return rgb, al


class Clock(K.Table):
    def __init__(self, name, height, ramps, led=None):
        super().__init__(name, height, ramps, led)
        self.jobs = {}                                                # group -> dict(frames, n, ms, items)

    # -- moving things ----------------------------------------------------
    def animate(self, group, win, fn, frames, n=16, ms=60, kind="cycle", free=None, over=False):
        """Queue fn(X, Y, k) -> (rgb 0..1, alpha), k = 0..frames-1, drawn over the finished art in the
        master window `win` (E.bwin / E.mwin). Everything queued under one `group` shares its n
        colours and its clock. free: a world-resolution mask (H, W) of where it may show.
        over=True: draw it on top of covers too (a hand over a bezel). kind="state": the frames are
        POSES the game picks, not a cycle; the viewer steps through them at `ms` as a demonstration."""
        j = self.jobs.setdefault(group, dict(frames=frames, n=n, ms=ms, kind=kind, items=[]))
        assert j["frames"] == frames, "%s: %d frames, the group has %d" % (group, frames, j["frames"])
        j["items"].append((win, fn, free, over))

    def train(self, group, gears, motion, n=16, ms=60, teeth=8, shadow=True, free=None):
        """Gears that share one motion (turning(), ticking()). TWO kinds of run come out of it: the
        teeth, which repeat every tooth, `teeth` colours for each metal in the train; and the arms of
        the spoked wheels, `n` colours, which repeat every `per` teeth. So wheels in one train want the
        SAME number of teeth to an arm (48/6, 40/5, 32/4 ...), and 14 to 20 colours do for all of them;
        a train with no spoked wheel costs its teeth alone."""
        per = max(g.per for g in gears)                               # arms step in n-ths of their own spacing, so that
        arms = [round(k * n / per) * per / n for k in motion]         # n colours show every place they stop at, sharp
        for g in gears:
            if shadow:
                self.shadow(g.c, g.tip)
            c = E.T(g.c)
            cut = g.root - 1.6

            def part(X, Y, k, g, outer, c=c, cut=cut):
                rgb, a = g.draw(X, Y, motion[k] if outer else arms[k])
                r = np.hypot(X - c[0], Y - c[1])
                return rgb, np.where((r > cut) == outer, a, 0)
            self.animate(group + "-arms", g.win(), lambda X, Y, k, g=g, p=part: p(X, Y, k, g, False), len(motion), n, ms, free=free)
            self.animate(group + "-" + g.ramp, g.win(), lambda X, Y, k, g=g, p=part: p(X, Y, k, g, True), motion.per1, teeth, ms, free=free)

    def compile(self, verbose=True):
        """Turn every queued animation into labels and runs. Call it last, after flush_walls()."""
        cov = self.cover_w()
        base = self.rgb.copy()
        for g, j in self.jobs.items():
            F, hist, where = j["frames"], [], []
            for win, fn, free, over in j["items"]:
                X, Y = E.XM[win], E.YM[win]
                w = (slice(win[0].start // 2, win[0].stop // 2), slice(win[1].start // 2, win[1].stop // 2))
                h, wd = w[0].stop - w[0].start, w[1].stop - w[1].start
                fr = np.empty((F, h, wd, 3), np.float32)
                b = base[win]
                for k in range(F):
                    rgb, a = fn(X, Y, k)
                    a = np.clip(a, 0, 1)[..., None]
                    fr[k] = (b * (1 - a) + np.asarray(rgb, np.float32) * a).reshape(h, 2, wd, 2, 3).mean((1, 3))
                ok = np.ones((h, wd), bool) if over else cov[w] < 0.5
                if free is not None:
                    ok &= free[w]
                ok &= (self.lab[w] == 0) | over
                sp = (fr.max(0) - fr.min(0)).max(-1)
                still = ok & (sp < 0.05)
                m2 = E.scale_mask(still, 2, 2)                        # what never changes is ordinary art
                mean = np.repeat(np.repeat(fr.mean(0), 2, 0), 2, 1)
                self.rgb[win][m2] = mean[m2]
                base[win][m2] = mean[m2]
                mv = ok & ~still
                hist.append(fr[:, mv].transpose(1, 0, 2))
                where.append((w, mv))
            P = np.concatenate(hist)                                  # pixels, frames, rgb
            if not len(P):
                print("  %s: nothing moves there" % g)
                continue
            lab, cen = kmeans(P, j["n"])
            i = self.run(g, len(cen), [[tuple(255 * c) for c in cen[:, k]] for k in range(F)], j["ms"], j["kind"])
            at = 0
            for w, mv in where:
                c = int(mv.sum())
                self.lab[w][mv] = i + lab[at:at + c]
                at += c
            if verbose:
                err = np.sqrt(((P - cen[lab]) ** 2).mean())
                print("  %-10s %5d px, %3d frames of %3d ms, %2d colours, rms error %.3f" % (g, len(P), F, j["ms"], len(cen), err))
        self.jobs = {}

    # -- flippers, and what the viewer needs ------------------------------
    flippers, flips, extra = (), (), None

    def flipper_frames(self, q, n=5):
        """A flipper's poses, rest to up, as (x, line, index array); 0 is clear. q: see ARTISTS.md.
        A dict may carry draw=fn(X, Y, piv, tip) -> (distance, rgb) to be something else: a hand, a claw."""
        c, out = E.T(q["piv"]), []
        L, r0, r1 = q["len"], q.get("r0", 6.6), q.get("r1", 3.6)
        for k in range(n):
            a = math.radians(q["rest"] + (q["up"] - q["rest"]) * k / (n - 1))
            tip = (c[0] + L * math.cos(a), c[1] + L * math.sin(a))
            sl = E.bwin([q["piv"], (tip[0], tip[1] / E.ASPECT)], max(r0, r1) + 6)
            X, Y = E.XM[sl], E.YM[sl]
            if "draw" in q:
                d, rgb = q["draw"](X, Y, c, tip)
            else:
                vx, vy = tip[0] - c[0], tip[1] - c[1]
                f = np.clip(((X - c[0]) * vx + (Y - c[1]) * vy) / (vx * vx + vy * vy), 0, 1)
                d = np.hypot(X - c[0] - f * vx, Y - c[1] - f * vy) - (r0 + (r1 - r0) * f)
                rub = 1.5 if q.get("rubber") else 0.0
                rgb = shade(d + rub, 1.4, q.get("ramp", "wall"), 0.72)
                if rub:
                    rgb = np.where((d > -rub)[..., None], E.R[q["rubber"]][-1], rgb)
                h = np.hypot(X - c[0], Y - c[1])
                rgb = np.where((h < 2.4)[..., None], E.rc(q.get("ramp", "wall"), 0.2), rgb)
            rgb = np.where((d > 0)[..., None], 0.02, rgb).astype(np.float32)
            sh = d.shape
            small = rgb.reshape(sh[0] // 2, 2, sh[1] // 2, 2, 3).mean((1, 3))
            i = E.quantise(small, 0.4).astype(np.int32)
            i[i == 0] = int(np.argmin([sum(p) + (n_ == 0) * 999 for n_, p in enumerate(E.TABLE)]))      # 0 is "clear"
            i[d.reshape(sh[0] // 2, 2, sh[1] // 2, 2).mean((1, 3)) > 0.9] = 0
            out.append((sl[1].start // 2, sl[0].start // 2, i.astype(np.uint8)))
        return out

    def with_flippers(self, idx, up=()):
        """The index picture with every flipper drawn, at rest or (its key named in `up`) raised: for LOOKING."""
        idx = idx.copy()
        for q in self.flippers:
            x, y, i = self.flipper_frames(q)[-1 if q["key"] in up else 0]
            v = idx[y:y + i.shape[0], x:x + i.shape[1]]
            v[i > 0] = i[i > 0]
        return idx

    def save(self, outdir):
        import base64
        import json
        idx = super().save(outdir)
        p = os.path.join(outdir, self.name + ".json")
        doc = json.load(open(p))
        doc["flippers"] = [dict(key=q["key"], poses=[dict(x=x, y=y, w=i.shape[1], h=i.shape[0], px=base64.b64encode(i.tobytes()).decode())
                                                     for x, y, i in self.flipper_frames(q)]) for q in self.flippers]
        doc["flips"] = [[round(float(s), 2), k] for s, k in self.flips]
        doc["kinds"] = {r["name"]: r["kind"] for r in self.runs.values()}
        doc["extra"] = self.extra or {}
        json.dump(doc, open(p, "w"), separators=(",", ":"))
        return idx

    # -- still things -----------------------------------------------------
    def shadow(self, c, r, a=0.6, by=(2.4, 3.2), soft=3.0):
        sl = E.bwin([c], r + 8)
        d = E.sd_circle(E.XM[sl], E.YM[sl], (E.T(c)[0] + by[0], E.T(c)[1] + by[1]), r)
        self.paint(sl, a * np.clip(0.5 - d / (2 * soft), 0, 1), (0, 0, 0.02))

    def disc(self, c, r, ramp="brass", top=0.6, bevel=1.2, cover=False, face="brushed", shadow=True):
        """A turned metal disc lying on the floor (cover=True: raised, hides what moves)."""
        if shadow:
            self.shadow(c, r)
        sl = E.bwin([c], r + 2)
        X, Y = E.XM[sl], E.YM[sl]
        d = E.sd_circle(X, Y, E.T(c), r)
        t = brushed(X, Y, E.T(c), top) if face == "brushed" else top
        self.paint(sl, E.aa(d - 0.7) * 0.9, (0, 0, 0.02), cover=cover)
        self.paint(sl, E.aa(d), shade(d, bevel, ramp, t), cover=cover)

    def jewel(self, c, r=2.8, cover=False):
        sl = E.bwin([c], r + 4)
        X, Y = E.XM[sl], E.YM[sl]
        rgb, a = jewel_over(X, Y, E.T(c), r, np.zeros(X.shape + (3,), np.float32), np.zeros(X.shape, np.float32))
        self.paint(sl, np.clip(0.5 + r + 2 - np.hypot(X - E.T(c)[0], Y - E.T(c)[1]), 0, 1) * 0.8, (0, 0, 0.02), cover=cover)
        self.paint(sl, a, rgb, cover=cover)

    def screw(self, c, r=2.8, ramp="blue", angle=0.5, cover=False):
        """A slotted screw head, polished: ramp "blue" for blued steel."""
        sl = E.bwin([c], r + 3)
        X, Y = E.XM[sl], E.YM[sl]
        x, y = X - E.T(c)[0], Y - E.T(c)[1]
        d = np.hypot(x, y) - r
        self.paint(sl, E.aa(d - 1.0) * 0.85, (0, 0, 0.02), cover=cover)
        t = np.clip(0.55 - 0.45 * (x * 0.55 + y * 0.83) / r, 0, 1)
        self.paint(sl, E.aa(d), E.rc(ramp, t), cover=cover)
        s = np.abs(-x * math.sin(angle) + y * math.cos(angle)) - max(0.45, r * 0.16)
        self.paint(sl, E.aa(np.maximum(s, d + 0.4)), E.rc(ramp, 0.0) * 0.4)

    def plate(self, sl, d, ramp="gold", top=0.62, bevel=1.7, finish=None, cover=True, wall=False, shadow=True, lift=1.0):
        """A raised plate or BRIDGE from its distance field d on window sl, with a polished bevel (the
        watchmaker's anglage) and a finish: "geneva" stripes, "perlage" circles, "grain", None."""
        X, Y = E.XM[sl], E.YM[sl]
        if shadow:
            self.paint(sl, 0.55 * np.clip(1 - np.maximum(d, 0) / (4.5 * lift), 0, 1) * (d > -1), (0, 0, 0.02))
        t = np.full(X.shape, top, np.float32)
        if finish == "geneva":
            t = t + geneva(X, Y)
        elif finish == "perlage":
            t = t + perlage(X, Y)
        elif finish == "grain":
            t = t + 0.06 * np.sin(Y * 3.1 + np.sin(X * 0.21) * 2)
        self.paint(sl, E.aa(d - 0.8), (0, 0, 0.03), cover=cover, wall=wall)
        self.paint(sl, E.aa(d), shade(d, bevel, ramp, np.clip(t, 0, 1)), cover=cover, wall=wall)

    def rope(self, group, pts, pitch=5.0, r=1.7, ramp="brass", frames=6, n=6, ms=70, way=1, link=True):
        """A chain (link=True) or a twisted cord moving along a polyline of (x, line) points."""
        P = [E.T(p) for p in pts]
        sl = E.bwin(pts, r + 3)

        def fn(X, Y, k):
            d, s, side = E.pline_stn(X, Y, P)
            u = (s / pitch - way * k / frames) % 1.0
            if link:                                                  # flat links and links on edge, by turns
                fat = np.abs(u - 0.5) < 0.3
                q = np.where(fat, d - r * np.sqrt(np.clip(1 - ((u - 0.5) / 0.3) ** 2, 0, 1)) - 0.25, d - 0.55)
                hole = np.where(fat, 0.8 - np.hypot(d, (u - 0.5) * pitch), -1)
                v = np.where(hole > 0, 0.05, 0.62 - 0.25 * side * d / r)
            else:
                q = d - r
                v = 0.5 + 0.4 * np.cos(TAU * (u + side * d / (2.6 * r)))
            return E.rc(ramp, v), np.maximum(E.aa(q), 0.7 * E.aa(q - 0.8)) * 1.0
        self.animate(group, sl, fn, frames, n, ms)

    def coil(self, a, b, r=5.0, turns=9, ramp="wall"):
        """A still helical spring from a to b, seen from the side."""
        A, B = E.T(a), E.T(b)
        ln = math.hypot(B[0] - A[0], B[1] - A[1])
        u = ((B[0] - A[0]) / ln, (B[1] - A[1]) / ln)
        sl = E.bwin([a, b], r + 3)
        X, Y = E.XM[sl], E.YM[sl]
        s = (X - A[0]) * u[0] + (Y - A[1]) * u[1]
        q = -(X - A[0]) * u[1] + (Y - A[1]) * u[0]
        in_ = (s > 0) & (s < ln) & (np.abs(q) < r)
        ph = (s / ln * turns + q / r * 0.25) % 1.0
        v = np.clip(0.75 - 1.3 * np.abs(ph - 0.4), 0, 1) * (1 - 0.5 * (q / r) ** 2)
        self.paint(sl, E.aa(np.abs(q) - r - 1) * in_ * 0.7, (0, 0, 0.02))
        self.paint(sl, in_ * (np.abs(ph - 0.45) < 0.34) * 1.0, E.rc(ramp, v))

    def roman(self, c, s, h=14.0, ramp="black", v=0.0, angle=0.0, mirror=False, a=1.0, bold=1.25):
        """A Roman numeral centred at c, h true units tall, turned by `angle` degrees; mirror=True is
        the numeral seen from BEHIND the dial. Serifs and thick and thin strokes, in master pixels."""
        wid = {"I": 0.34, "V": 0.74, "X": 0.74}
        tot = sum(wid[ch] for ch in s) * h
        sl = E.bwin([c], max(h, tot) * 0.75 + 3)
        X, Y = E.XM[sl] - E.T(c)[0], E.YM[sl] - E.T(c)[1]
        an = math.radians(angle)
        x, y = X * math.cos(an) + Y * math.sin(an), -X * math.sin(an) + Y * math.cos(an)
        if mirror:
            x = -x
        d = np.full(X.shape, 1e3, np.float32)
        at = -tot / 2
        for ch in s:
            w = wid[ch] * h
            m, t, b = at + w / 2, -h / 2, h / 2
            thick, thin = h * 0.075 * bold, h * 0.030 * bold
            seg = lambda p, q, r: E.sd_seg(x, y, p, q) - r                                       # noqa: E731
            e = w * 0.36
            parts = {"I": [seg((m, t), (m, b), thick)],
                     "V": [seg((m - e, t), (m, b), thick), seg((m + e, t), (m, b), thin)],
                     "X": [seg((m - e, t), (m + e, b), thick), seg((m + e, t), (m - e, b), thin)]}[ch]
            sf = h * 0.13
            for yy, xs in ((t, {"I": [m], "V": [m - e, m + e], "X": [m - e, m + e]}[ch]),
                           (b, {"I": [m], "V": [], "X": [m - e, m + e]}[ch])):
                parts += [seg((q - sf, yy), (q + sf, yy), thin) for q in xs]
            for p in parts:
                d = np.minimum(d, p)
            at += w
        self.paint(sl, E.aa(d) * a, E.rc(ramp, v))


# ---------------------------------------------------------------- finishes, as shading --
def geneva(X, Y, pitch=13.0, angle=-0.45, amp=0.13):
    """Geneva stripes: broad bands, each brushed from light to dark."""
    u = ((X * math.cos(angle) + Y * math.sin(angle)) / pitch) % 1.0
    return amp * (1 - 2 * u) + 0.03 * np.sin((X * math.sin(angle) - Y * math.cos(angle)) * 2.4 + u * 5)


def perlage(X, Y, pitch=8.5, amp=0.13):
    """Overlapping polished circles in rows."""
    best = np.zeros(X.shape, np.float32)
    val = np.zeros(X.shape, np.float32)
    row = np.floor(Y / (pitch * 0.82))
    for dj in (-1, 0, 1):
        j = row + dj
        x0 = pitch * 0.5 * (j % 2)
        for di in (0, 1):
            i = np.floor((X - x0) / pitch) + di
            cx, cy = i * pitch + x0, j * pitch * 0.82
            q = np.hypot(X - cx, Y - cy) / (pitch * 0.64)
            order = j * 1000 + i
            m = (q < 1) & (order >= best)
            th = np.arctan2(Y - cy, X - cx)
            val = np.where(m, amp * np.cos(2 * (th + 0.9)) * (0.35 + 0.65 * q) - 0.10 * (q > 0.86), val)
            best = np.where(m, order, best)
    return val


def guilloche(X, Y, c, rays=36, amp=0.12, pitch=4.2):
    """Engine turning round a centre: waves that cross."""
    r, th = np.hypot(X - c[0], Y - c[1]), np.arctan2(Y - c[1], X - c[0])
    return amp * np.cos(TAU * r / pitch + 1.6 * np.sin(rays * th)) * np.cos(rays / 2 * th) ** 2


def hairspring(c, r0, r1, turns=5, wid=0.75, ramp="blue"):
    """fn for animate(): a spiral spring that breathes; give it a `swing` list of -1..1 a frame."""
    C_ = E.T(c)

    def fn(X, Y, swing):
        r, th = np.hypot(X - C_[0], Y - C_[1]), np.arctan2(Y - C_[1], X - C_[0])
        gap = (r1 - r0) / turns
        k = 1 + 0.10 * swing
        q = ((r - r0) / k / gap - th / TAU + 0.12 * swing) % 1.0
        d = np.abs(q - 0.5) * gap - wid
        on = (r > r0) & (r < r1 * k + 0.5)
        return E.rc(ramp, 0.85 - 0.3 * np.abs(q - 0.4)), E.aa(d) * on
    return fn


def balance(c, r, ramp="gold", arms=3, swing=None, spring=True):
    """fn(X, Y, k): a balance wheel with timing screws and its hairspring. swing: turns a frame."""
    C_ = E.T(c)
    hs = hairspring(c, 2.5, r * 0.52)
    big = max(abs(s) for s in swing) or 1

    def fn(X, Y, k):
        x, y = X - C_[0], Y - C_[1]
        q, th = np.hypot(x, y), np.arctan2(y, x) - swing[k] * TAU
        ring = np.abs(q - (r - 2.2)) - 2.0
        v = np.abs((th * arms / TAU + 0.5) % 1.0 - 0.5) * TAU / arms * q - 1.5
        arm = np.maximum(v, q - (r - 2.2))
        n = arms * 6
        s = np.abs((th * n / TAU) % 1.0 - 0.5) * TAU / n * q
        scr = np.hypot(s, q - (r + 1.0)) - 1.9
        d = np.minimum(np.minimum(ring, arm), np.minimum(scr, q - 3.4))
        rgb = shade(d, 1.0, ramp, brushed(X, Y, C_, 0.62))
        a = np.maximum(E.aa(d), 0.75 * E.aa(d - 0.8))
        rgb = rgb * E.aa(d)[..., None]
        if spring:
            c2, a2 = hs(X, Y, swing[k] / big)
            m = (a2 > 0.3) & (q < r * 0.6)
            rgb, a = np.where(m[..., None], c2, rgb), np.where(m, np.maximum(a, a2), a)
        return jewel_over(X, Y, C_, 2.4, rgb, a)
    return fn


# --------------------------------------------------------------- the palette compiler --
def kmeans(P, n, seed=8088, iters=24):
    """P: (pixels, frames, rgb 0..1). The n histories that fit best, compared in a perceptual space;
    deterministic. Returns (label of each pixel, histories as rgb)."""
    L = E.oklab(P.reshape(-1, 3)).reshape(len(P), -1).astype(np.float32) * np.float32(1 / math.sqrt(P.shape[1]))
    n = min(n, len(P))
    rng = np.random.default_rng(seed)
    sub = L if len(L) <= 9000 else L[rng.choice(len(L), 9000, False)]
    cen = [sub[rng.integers(len(sub))]]
    d = ((sub - cen[0]) ** 2).sum(1)
    for _ in range(1, n):                                             # k-means++, greedy: the worst fitted come first
        cand = rng.choice(len(sub), 6, p=d / d.sum()) if d.sum() > 0 else [0] * 6
        opts = [np.minimum(d, ((sub - sub[c]) ** 2).sum(1)) for c in cand]
        b = int(np.argmin([o.sum() for o in opts]))
        cen.append(sub[cand[b]])
        d = opts[b]
    cen = np.array(cen)

    def assign(A):
        return ((A ** 2).sum(1)[:, None] - 2 * A @ cen.T + (cen ** 2).sum(1)[None]).argmin(1)
    for _ in range(iters):
        a = assign(sub)
        new = np.array([sub[a == k].mean(0) if (a == k).any() else cen[k] for k in range(n)])
        if np.abs(new - cen).max() < 1e-4:
            break
        cen = new
    a = assign(L)
    keep = [k for k in range(n) if (a == k).any()]
    a = np.searchsorted(keep, a)
    return a, np.array([P[a == k].mean(0) for k in range(len(keep))])


# ------------------------------------------------------------------- the kit's own sheet --
RAMPS = [("black", [(0, 0, 0)]),
         ("night", [(8, 9, 20), (14, 17, 34), (24, 30, 54), (38, 48, 80)]),
         ("brass", [(30, 16, 8), (66, 40, 14), (112, 74, 22), (160, 114, 36), (206, 160, 62), (240, 206, 112), (255, 240, 186)]),
         ("gold", [(52, 26, 12), (110, 64, 22), (170, 112, 40), (222, 168, 74), (250, 216, 136), (255, 246, 214)]),
         ("wall", [(26, 30, 42), (56, 64, 84), (94, 106, 130), (140, 154, 178), (190, 202, 220), (232, 240, 248), (255, 255, 255)]),
         ("blue", [(6, 10, 40), (14, 28, 92), (30, 62, 160), (70, 124, 226), (160, 206, 255)]),
         ("ruby", [(50, 0, 16), (118, 4, 34), (196, 22, 60), (255, 96, 120)])]


def sheet(out):
    """A look at the parts: 320x200."""
    t = Clock("clockkit", 200, RAMPS, )
    X, Y = E.XM, E.YM
    t.rgb[:] = E.rc("night", 0.35 + perlage(X, Y) * 1.2)
    a = Gear((66, 62), 48, 2.8, spokes=6, way=1)
    b = a.drive(12, 20, ramp="wall")
    c = b.drive(36, 58, spokes=6, ramp="gold", jewel=True)
    e = a.drive(18, 110, ramp="gold", jewel=True)
    t.train("train", [a, b, c, e], turning(8, 4), n=20, ms=60)
    esc = Gear((262, 60), 15, 5.0, ramp="wall", spokes=5, teeth="escape", hub=6)
    t.train("escape", [esc], ticking(3), n=12, ms=50)
    sw = swinging(0.4, 24)
    t.shadow((262, 146), 34)
    t.animate("balance", E.bwin([(262, 146)], 40), balance((262, 146), 32, swing=sw), 24, 24, 50)
    t.rope("chain", [(20, 130), (20, 196)], ramp="gold")
    t.coil((36, 180), (100, 180))
    sl = E.mwin(100, 140, 220, 196)
    d = E.sd_box(E.XM[sl], E.YM[sl], 112, 184, 208, 226)
    t.plate(sl, d, "gold", finish="geneva")
    for x in (120, 200):
        t.screw((x, 160), 3)
    t.jewel((160, 172), 3.4, cover=True)
    for k, s in enumerate(("XII", "IIII", "VIII")):
        t.roman((130 + 24 * k, 180), s, 12, angle=0)
    t.flippers = [dict(key="left", piv=(206, 186), len=40, rest=28, up=-28, rubber="ruby")]
    t.flush_walls()
    t.compile()
    idx = t.with_flippers(t.save(out))
    t.strip(idx, (0, 0.13, 0.26, 0.39), sx=2).save(os.path.join(out, "clockkit-look.png"))


if __name__ == "__main__":
    sheet(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "out"))
