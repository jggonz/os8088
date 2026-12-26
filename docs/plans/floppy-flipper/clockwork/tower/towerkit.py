#!/usr/bin/env python3
"""The tower tables' paint kit: ../clockkit.py plus three things.

THE PALETTE SPLIT. A view is 200 lines of a 640-line table, so what lies in lines 0-199 (the clock
end, "top") and in lines 424-639 (the gear floor, "low") is never on the glass at once. They are given
THE SAME palette entries, rewritten as the camera crosses the 24 lines between:
    64 moving entries, 192-255      t.zone = "top" / "low" / None before animate, train, run, lamprun
    16 art colours, 48-63           Tower(name, common, top, low): ramps of up to 48, 16 and 16 colours
So a table has 224 moving colours and 80 of art. Lines 200-423 may use only what is common: 96 moving
(96-191) and 48 of art. save() refuses a zoned colour out of its zone.

THE GEAR FLOOR. gearbed(): packs meshing wheels, two deep, until the floor is full, and turns them all.

CRISP HISTORIES. compile() here gives each entry a real pixel's history (a medoid), not an average,
and Gear's arms are wedges, an equal share of their spacing, so that they turn without ghosts.

LOOKING. t.framings(idx, path): the table as the player sees it, view by view. Judge by that.
"""
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import clockkit as C  # noqa: E402

K, E, TAU = C.K, C.E, C.TAU
TOP1, LOW0, VIEW = 200, 424, 200                        # top is lines < TOP1, low is lines >= LOW0
BANK, ART = 192, 48


def layout(name):
    with open(os.path.join(HERE, "layouts.json")) as f:
        return json.load(f)[name]


class Gear(C.Gear):
    """clockkit's Gear with wedge arms: `arm` is the share of the arms' spacing that is metal."""
    arm = 0.34

    def drive(self, N, angle, **kw):
        g = super().drive(N, angle, **kw)
        g.__class__ = self.__class__
        return g

    def field(self, X, Y, teeth):
        sp, self.spokes = self.spokes, 0
        d = super().field(X, Y, teeth)
        self.spokes = sp
        if not sp or self.inner:
            return d
        x, y = X - E.T(self.c)[0], Y - E.T(self.c)[1]
        r = np.hypot(x, y) + 1e-6
        th = np.arctan2(y, x) - self.off - self.way * teeth * TAU / self.N
        v = (np.abs((th * sp / TAU + 0.5) % 1.0 - 0.5) - self.arm / 2) * TAU / sp * r
        w = np.maximum(np.maximum(self.hub - r, r - (self.root - self.rim)), -v)
        return np.maximum(d, -w)


class Tower(C.Clock):
    overhead = None                                                   # (H, W) bool: the rail's pixels above the floor

    def __init__(self, name, common, top=(), low=(), led=None, height=640):
        n = [sum(len(c) for _, c in q) for q in (common, top, low)]
        assert n[0] <= ART and n[1] <= 16 and n[2] <= 16, n
        pad = [("pad", [(0, 0, 0)] * (ART - n[0]))] if n[0] < ART else []
        super().__init__(name, height, list(common) + pad + list(top), led)
        self.low_art = [E.dac(c) for _, q in low for c in q]
        at = ART
        for nm, cols in low:                                        # E.rc("name", t) works for low ramps too
            E.R[nm] = np.array([E.dac(c) for c in cols], np.float32) / 255.0
            E.RAMP0[nm] = at
            at += len(cols)
        self.zone, self.znext = None, {"top": BANK, "low": BANK}
        self.zpal = {"top": {}, "low": {}}
        self.pad_ = (n[0], n[1], n[2])

    # -- the split ----------------------------------------------------------
    def run(self, name, n, frames, ms=100, kind="cycle"):
        if self.zone:
            i = self.znext[self.zone]
            assert i + n <= 256, "zone %s is out of colours at %s: %d over" % (self.zone, name, i + n - 256)
            self.znext[self.zone] += n
            for k in range(n):
                self.zpal[self.zone][i + k] = np.array(frames[0][k], np.float32)
        else:
            i = self.next
            assert i + n <= BANK, "out of common colours at %s: %d over" % (name, i + n - BANK)
            self.next += n
            for k in range(n):
                self.pal[i + k] = np.array(frames[0][k], np.float32)
        self.runs[name] = dict(name=name, start=i, n=n, ms=ms, frames=frames, kind=kind, zone=self.zone)
        return i

    def animate(self, group, win, fn, frames, n=16, ms=60, kind="cycle", free=None, over=False):
        if self.zone:                                                 # it may show in its own lines only
            free = np.ones((self.h, 320), bool) if free is None else free.copy()
            free[TOP1 if self.zone == "top" else 0:self.h if self.zone == "top" else LOW0] = False
        super().animate(group, win, fn, frames, n, ms, kind, free, over)
        self.jobs[group]["zone"] = self.zone

    def scene(self, sid, label, note="", runs=None, art=None, remap=None, art_low=None):
        """art: 64 colours, common then top; art_low: the low zone's 16."""
        super().scene(sid, label, note, runs, art, remap)
        self.scenes[-1]["art_low"] = art_low

    def compile(self, verbose=True):
        jobs, z = self.jobs, self.zone
        for q in (None, "top", "low"):
            self.zone = q
            self.jobs = {g: j for g, j in jobs.items() if j["zone"] == q}
            keep = C.kmeans
            C.kmeans = crisp
            try:
                super().compile(verbose)
            finally:
                C.kmeans = keep
        self.jobs, self.zone = {}, z

    # -- output, a zone at a time -------------------------------------------
    def index(self, gain=1.0):
        rgb = E.reduce2(self.rgb)
        base = list(E.TABLE[:64])
        out = np.zeros(rgb.shape[:2], np.uint8)
        a, b, c = self.pad_
        for y0, y1, extra, n in ((0, TOP1, base[ART:], b), (TOP1, LOW0, [], 0), (LOW0, self.h, self.low_art, c)):
            tab = base[:a] + list(extra[:n])
            ix = np.array(list(range(a)) + list(range(ART, ART + n)), np.uint8)
            keep = E.PAL_LAB
            E.PAL_LAB = E.oklab(np.array(tab, np.float32) / 255.0)
            out[y0:y1] = ix[E.quantise(rgb[y0 - y0 % 4:y1], gain)][y0 % 4:]
            E.PAL_LAB = keep
        out[self.lab > 0] = self.lab[self.lab > 0]
        rows = np.arange(self.h)
        zl = self.lab >= BANK
        bad = zl[TOP1:LOW0].any(1)
        assert not bad.any(), "zoned colours in the common lines, near line %d" % (TOP1 + int(rows[TOP1:LOW0][bad][0] - TOP1))
        return out

    def palettes(self, sec, scene=None, event=None):
        """The 256 colours with the camera at the top, and at the foot."""
        out = []
        runs = self.runs
        for z in ("top", "low"):
            self.runs = {k: r for k, r in runs.items() if r["zone"] in (None, z)}
            p = K.Table.palette_at(self, sec, scene, event).copy()
            if z == "low":
                sc = next((s for s in self.scenes if s["id"] == scene), None)
                la = (sc and sc.get("art_low")) or self.low_art
                for k, c in enumerate(la):
                    p[ART + k] = E.dac(c)
            out.append(p)
        self.runs = runs
        return out

    def picture(self, idx, sec=0.0, scene=None, event=None, top=None, sx=3, crop=None):
        from PIL import Image
        x0, y0, x1, y1 = crop or ((0, top, 320, top + VIEW) if top is not None else (0, 0, 320, self.h))
        a, b = self.palettes(sec, scene, event)
        full = np.concatenate([a[idx[:312]], b[idx[312:]]])[y0:y1, x0:x1]
        return Image.fromarray(full).resize(((x1 - x0) * sx, int(round((y1 - y0) * sx * 1.2))), Image.NEAREST)

    def framings(self, idx, path, tops=(0, 88, 176, 264, 352, 440), sec=0.0, scene=None, sx=2, event=None, cols=3):
        """What the player sees, a screen at a time, flippers in: THE picture to judge by."""
        from PIL import Image
        ims = [self.picture(self.with_flippers(idx), sec, scene, event and (event, sec), y, sx) for y in tops]
        w, h = ims[0].size
        rows = -(-len(ims) // cols)
        o = Image.new("RGB", (cols * (w + 8) - 8, rows * (h + 8) - 8), (90, 90, 90))
        for k, im in enumerate(ims):
            o.paste(im, ((k % cols) * (w + 8), (k // cols) * (h + 8)))
        o.save(path)

    def flipper_frames(self, q, n=5):
        """Common colours only, so that a flipper never changes with the camera."""
        keep, tab = E.PAL_LAB, list(E.TABLE)
        E.PAL_LAB = E.oklab(np.array(E.TABLE[:self.pad_[0]], np.float32) / 255.0)
        E.TABLE[:] = tab[:self.pad_[0]]
        try:
            return super().flipper_frames(q, n)
        finally:
            E.PAL_LAB = keep
            E.TABLE[:] = tab

    def save(self, outdir):
        import base64
        from PIL import Image
        n0, runs = self.next, self.runs
        self.next = K.RUN0 + sum(r["n"] for r in runs.values())       # so that the budget line counts them all
        self.pal.update(self.zpal["top"])
        idx = super().save(outdir)
        self.next = n0
        a, b = self.palettes(0)
        Image.fromarray(np.concatenate([a[idx[:312]], b[idx[312:]]])).save(os.path.join(outdir, self.name + ".png"))
        p = os.path.join(outdir, self.name + ".json")
        doc = json.load(open(p))
        raw = lambda q: base64.b64encode(np.array([E.dac(c) for c in q], np.uint8).tobytes()).decode()  # noqa: E731
        for r in doc["runs"]:
            r["zone"] = runs[r["name"]]["zone"]
        doc["low_art"] = raw(self.low_art) if self.low_art else None
        for s, q in zip(doc["scenes"], self.scenes):
            s["art_low"] = raw(q["art_low"]) if q.get("art_low") else None
        if self.overhead is not None:                                 # what a ball on the FLOOR passes under
            doc["over"] = base64.b64encode(np.packbits(self.overhead.astype(bool)).tobytes()).decode()
        json.dump(doc, open(p, "w"), separators=(",", ":"))
        print("  common %d of 96, top %d of 64, low %d of 64" % (n0 - K.RUN0, self.znext["top"] - BANK, self.znext["low"] - BANK))
        for z in ("top", "low"):
            rate = sum(r["n"] * 1000 / r["ms"] for r in runs.values() if r["zone"] in (None, z) and len(r["frames"]) > 1 and r["kind"] != "state")
            print("  colour writes a 35 Hz frame with the camera at the %s: %.0f" % (z, rate / 35))
        return idx


_means = C.kmeans


def crisp(P, n, seed=8088, iters=24):
    """clockkit's grouping, but each entry is the history of a real pixel, the one nearest its group's middle."""
    a, cen = _means(P, n, seed, iters)
    out = []
    for k in range(len(cen)):
        q = P[a == k]
        out.append(q[((q - cen[k]) ** 2).sum((1, 2)).argmin()])
    return a, np.array(out)


# --------------------------------------------------------------------- the gear floor --
def pack(region, seed, m, sizes, want=400, tries=160, gap=0.6, start=None):
    """Meshing wheels filling region(x, line) -> bool. Each new wheel meshes with ONE that is there and
    clears the rest, so every train can really turn. Returns Gears with .kin, what each meshes with."""
    rng = np.random.default_rng(seed)
    out, dead = [], 0
    pts = [(x, y) for y in range(0, 640, 5) for x in range(0, 320, 5) if region(x, y)]

    def fits(g, kin):
        c = E.T(g.c)
        for o in out:
            if o is kin:
                continue
            q = E.T(o.c)
            if math.hypot(c[0] - q[0], c[1] - q[1]) < g.tip + o.tip + gap:
                return False
        return region(*g.c)
    while len(out) < want and dead < 3:
        done = False
        if out:
            for _ in range(tries):
                p = out[rng.integers(max(0, len(out) - 10), len(out))] if rng.random() < 0.5 else out[rng.integers(len(out))]
                g = p.drive(int(rng.choice(sizes if _ < tries // 2 else sizes[:2])), float(rng.uniform(0, 360)), rim=None, hub=None)
                if fits(g, p):
                    g.kin = [p]
                    p.kin.append(g)
                    out.append(g)
                    done = True
                    break
        if not done:                                                  # a new train, in what is still empty
            for _ in range(500):
                x, y = pts[rng.integers(len(pts))] if (out or not start) else start
                g = Gear((x + rng.uniform(-2, 2), y + rng.uniform(-2, 2)), int(rng.choice(sizes if _ < 60 else sizes[:2])), m, way=int(rng.choice([-1, 1])), off=float(rng.uniform(0, 6)))
                g.kin = []
                if fits(g, None):
                    out.append(g)
                    done = True
                    break
        dead = 0 if done else dead + 1
    return out


def gearbed(t, name, region, seed=1, layers=None, frames=16, ms=110, n=44, free=None, ground=(0.02, 0.015, 0.02)):
    """Fill region(x, line) with turning gears, back layer first, as ONE animation of n colours.
    layers: a list of dict(m=module, sizes=[teeth], ramps=[names], light=0..1, seed=, arms=True). Teeth
    counts that are multiples of 4 get an arm every 4 teeth, so frames=16 is one whole repeat (4 steps a
    tooth). Everything is drawn into the frames, shadows of the front layer on the back one too."""
    layers = layers or [dict(m=2.2, sizes=[8, 9, 10, 12, 16, 20], ramps=["wall"], light=0.20),
                        dict(m=2.3, sizes=[8, 9, 10, 12, 16, 20, 24], ramps=["brass", "wall"], light=0.33),
                        dict(m=2.5, sizes=[8, 9, 12, 16, 20, 24, 32, 40], ramps=["brass", "brass", "gold", "wall"], light=0.52)]
    ys = [y for y in range(0, t.h) if any(region(x, y) for x in range(0, 320, 4))]
    win = E.mwin(0, max(0, ys[0] - 14), 320, min(t.h, ys[-1] + 14))
    X, Y = E.XM[win], E.YM[win]
    fr = np.empty((frames,) + X.shape + (3,), np.float32)
    fr[:] = np.array(ground, np.float32)
    ink = np.zeros(X.shape, np.float32)
    count = 0
    for li, q in enumerate(layers):
        gears = pack(region, seed * 100 + li, q["m"], q["sizes"], q.get("want", 400), start=q.get("start"))
        rng = np.random.default_rng(seed * 7 + li)
        if li:                                                        # the layer above throws a shadow on what is below
            sh = np.ones(X.shape, np.float32)
            for g in gears:
                c = E.T(g.c)
                d = np.hypot(X - c[0] - 2.2, Y - c[1] - 3.0) - g.root
                sh *= 1 - 0.62 * np.clip(0.5 - d / 6, 0, 1)
            fr *= sh[None, ..., None]
        for g in gears:
            g.ramp = q["ramps"][int(rng.integers(len(q["ramps"])))]
            g.rim, g.hub = max(2.2, g.r * 0.16), max(2.6, g.r * 0.24)
            if q.get("arms", True) and g.N % 4 == 0 and g.N >= 16:
                g.spokes = g.N // 4
            g.see = 1.0
            w = E.bwin([g.c], g.tip + 2)
            j0, i0 = win[0].start, win[1].start
            a0, a1 = max(w[0].start, win[0].start), min(w[0].stop, win[0].stop)
            if a1 - a0 < 4 or w[1].stop - w[1].start < 4:
                continue
            sub = (slice(a0 - j0, a1 - j0), slice(w[1].start - i0, w[1].stop - i0))
            GX, GY = X[sub], Y[sub]
            for k in range(frames):
                rgb, a = g.draw(GX, GY, k / 4.0)
                v = fr[k][sub]
                v += (rgb * q["light"] - v) * np.clip(a, 0, 1)[..., None]
            ink[sub] = 1
            count += 1
    print("  %s: %d gears" % (name, count))
    t.animate(name, win, lambda X_, Y_, k: (fr[k], np.ones(X_.shape, np.float32)), frames, n, ms, free=free)
    return count


if __name__ == "__main__":
    out = sys.argv[1]
    t = Tower("bed", C.RAMPS)
    E.rng = None
    t.zone = "low"
    gearbed(t, "bed", lambda x, y: y >= 424, 3)
    t.zone = None
    t.flush_walls()
    t.compile()
    idx = t.save(out)
    t.framings(idx, os.path.join(out, "bed-look.png"), tops=(440,), cols=1, sx=4)
