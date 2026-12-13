#!/usr/bin/env python3
"""rrlook.py - Regulus Run's frame-rate work, its HOST-SIDE LOOKS and checks
(docs/plans/REGULUS-PERF-PLAN.md). Nothing here ships and no suite row runs
it: it reads tools/rrbench.py's runs and the references (rrrender, rrsim).

  rrlook.py bench OUT.gif [AREA] [TAG]   the benchmark's own fight, drawn from
                                         its run's packets (CGA)
  rrlook.py fight OUT.gif PLAYER ENEMY SEED FRAMES [TPF] [SKIP]
                                         a bot fight out of rrsim, a frame
                                         every TPF ticks (3: about 12 a second)
  rrlook.py cmp TAGA TAGB [AREAS]        two runs' cycles, mean and heaviest
                                         tenth, stage by stage, and the real
                                         frame rate each gives
  rrlook.py exact TAG AREAS              a run made with SHOTS=n MEMSHOT=1
                                         SHOTDIR=build/rrlook/shots-TAG: every
                                         shot's view, byte for byte, against
                                         rrrender's picture of that frame's own
                                         packet (the timing-free pixel check
                                         between rrexact runs)

bench and fight write panes side by side (MODES=true,alt,adapt): TRUE, a full
draw every frame; ALT, the ship's outline kept from the frame before and put
down at the new centre on every other frame (plan 3.3); ADAPT, the same but
a full draw whenever the shape moved more than ADAPT_PX since the kept one.
Both print how fast the ship's shape changes in that sequence. SHEET=i,j,..
adds a still of those frames.
"""

import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "tools")]
import rrrender as R      # noqa: E402
import rrsim as S         # noqa: E402
import rrtables as T      # noqa: E402
from PIL import Image, ImageDraw   # noqa: E402

G = T.ADAPTERS["cga"]
ADAPT_PX = 2.0
PANE = (512, 308)           # 256x128 at 2 x 2.4: the CGA pixel is 1.2 tall


# ---------------------------------------------------------------- scenes

def scenes_bench(area=7, tag="base"):
    F = json.load(open(os.path.join(ROOT, "build/rrbench/runs/%s-c-a%d.json" % (tag, area))))
    out = []
    for f in F:
        if "sc" in f:
            out.append(R.unpack_scene(bytes.fromhex(f["sc"]))[0])
    return out


def scenes_fight(player, enemy, seed, frames, tpf=3, skip=0, area=7, skill=1):
    st = S.new_state(player, enemy, seed)
    fs = S.FrameState()
    bot = S.Bot(skill)
    g4 = (G["w"], G["h"], G["fx16"] >> 4, G["fy16"] >> 4)
    out = []
    fev = fev2 = 0
    n = 0
    while len(out) < frames and not (st.result and n > 60):
        for eid, data in (S.bot_utils(st) if skill else []):
            S.apply_event(st, eid, data)
        inp = bot(st) | (S.IN_BURN if skill and S.bot_burn(st) else 0)
        ev = S.tick(st, inp)
        if isinstance(ev, tuple):
            fev |= ev[0]
            fev2 |= ev[1]
        else:
            fev |= ev
        n += 1
        if n % tpf:
            continue
        fo = S.frame_objects(st, area, fs)
        pub = S.frame_publish(st, fev, fev2, fs, g4)
        fev = fev2 = 0
        if n < skip:
            continue
        sc = dict(light=list(R.DEFAULT_LIGHT), objects=fo["objs"], backdrop=fo["backdrop"],
                  lines=[l[:4] + [l[4] >> 3, l[4] & 7] for l in pub["lines"]],
                  marks=[], flash=pub["flash"],
                  interlace=True, facet=True, seq=len(out), _range=st.range,
                  _tick=st.tick)
        out.append(sc)
    return out


# ---------------------------------------------------------------- the reuse

class Reuse:
    """Wraps rrrender.draw_mesh: mode 'true', 'alt' or 'adapt'."""

    def __init__(self, mode):
        self.mode = mode
        self.kept = {}
        self.odd = False
        self.nfull = self.nreuse = 0
        self.orig = R.draw_mesh

    def frame(self):
        self.odd = not self.odd

    def draw(self, fr, t, flash=False):
        key = t.get("slot")
        c = t.get("_cpx")
        k = self.kept.get(key)
        ok = (self.mode != "true" and k is not None and c is not None
              and k["L"] is t["L"] and "persp" not in t
              and not k["used"])
        if ok and self.mode == "alt":
            ok = self.odd
        if ok and self.mode == "adapt":
            ok = shape_delta(k["rel"], rel_verts(t, c)) <= ADAPT_PX
        if ok:
            dx, dy = c[0] - k["c"][0], c[1] - k["c"][1]
            for row, x0, x1, ink in k["spans"]:
                fr.span(row + dy, x0 + dx, x1 + dx, R.FLASH_INK if flash else ink)
            k["used"] = True
            self.nreuse += 1
            return
        n0 = len(fr.spans)
        self.orig(fr, t, flash)
        sp = fr.spans[n0:]
        if flash:                           # (the engine keeps the TRUE inks: a
            scratch = R.Frame(G)            # flash is an ink swap at draw time)
            self.orig(scratch, t, False)
            sp = scratch.spans
        self.kept[key] = dict(spans=sp, c=c, flash=flash, L=t["L"],
                              rel=rel_verts(t, c) if c else None, used=False)
        self.nfull += 1


def rel_verts(t, c):
    """The drawn vertices relative to the centre pixel, in pixels."""
    return [((v[1] / 256.0) - c[0], v[2] - c[1]) for v in t["sv"]]


def shape_delta(a, b):
    if a is None or b is None or len(a) != len(b):
        return 1e9
    return max(max(abs(p[0] - q[0]), abs(p[1] - q[1])) for p, q in zip(a, b))


_mt = R.mesh_transform


def mesh_transform(obj, g):
    t = _mt(obj, g)
    if t is not None:
        pc = R.project_centre(obj["centre"], g)
        if pc is not None:
            t["_cpx"] = ((pc[0] + 8) >> 4) + g["w"] // 2, ((pc[1] + 8) >> 4) + g["h"] // 2
    return t


R.mesh_transform = mesh_transform


def render_seq(scenes, mode):
    ru = Reuse(mode)
    R.draw_mesh = ru.draw
    frames = []
    prev = None
    try:
        for sc in scenes:
            ru.frame()
            fr = R.render(sc, "cga", prev)
            prev = fr
            frames.append(fr)
    finally:
        R.draw_mesh = ru.orig
    return frames, ru


# ---------------------------------------------------------------- figures

def stats(scenes):
    """Per in-view frame: how far the ship's SHAPE moved since the frame
    before (max vertex move relative to its centre, px), its size, and the
    turn of its basis in degrees."""
    d, ang, size, cmove = [], [], [], []
    prev = None
    seen = 0
    for sc in scenes:
        ob = (sc.get("objects") or [None])[0]
        t = ob and _mt(dict(ob, light=sc.get("light", R.DEFAULT_LIGHT)), G)
        pc = ob and R.project_centre(ob["centre"], G)
        if not t or pc is None or "persp" in t:
            prev = None
            continue
        c = ((pc[0] + 8) >> 4) + G["w"] // 2, ((pc[1] + 8) >> 4) + G["h"] // 2
        xs = [v[1] / 256.0 for v in t["sv"]]
        ys = [v[2] for v in t["sv"]]
        if max(xs) < 0 or min(xs) >= G["w"] or max(ys) < 0 or min(ys) >= G["h"]:
            prev = None
            continue
        seen += 1
        rel = rel_verts(t, c)
        size.append((max(xs) - min(xs), max(ys) - min(ys)))
        if prev and prev[2] is t["L"]:
            d.append(shape_delta(prev[0], rel))
            cmove.append(max(abs(c[0] - prev[1][0]), abs(c[1] - prev[1][1])))
            B0, B1 = prev[3], ob["basis"]
            tr = sum(sum(B0[i][j] * B1[i][j] for j in range(3)) for i in range(3)) / (16384.0 ** 2)
            ang.append(math.degrees(math.acos(max(-1.0, min(1.0, (tr - 1) / 2)))))
        prev = (rel, c, t["L"], ob["basis"])

    def pct(v, p):
        v = sorted(v)
        return v[min(len(v) - 1, int(len(v) * p))] if v else float("nan")
    res = dict(frames=len(scenes), inview=seen, pairs=len(d))
    if d:
        res.update(shape_med=pct(d, .5), shape_p90=pct(d, .9), shape_max=max(d),
                   le1=sum(x <= 1 for x in d) / len(d), le2=sum(x <= 2 for x in d) / len(d),
                   le3=sum(x <= 3 for x in d) / len(d),
                   turn_med=pct(ang, .5), turn_p90=pct(ang, .9), turn_max=max(ang),
                   w_med=pct([s[0] for s in size], .5), h_med=pct([s[1] for s in size], .5),
                   cmove_med=pct(cmove, .5), cmove_p90=pct(cmove, .9))
    return res


# ---------------------------------------------------------------- pictures

def pane(fr, label, sub=""):
    im = Image.new("RGB", (G["w"], G["h"]))
    px = im.load()
    for y in range(G["h"]):
        for x in range(G["w"]):
            px[x, y] = tuple(fr.rgb(x, y))
    im = im.resize(PANE, Image.NEAREST)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 8 * len(label) + 8, 12], fill=(0, 0, 0))
    d.text((3, 1), label, fill=(255, 255, 85))
    if sub:
        d.rectangle([0, PANE[1] - 13, 7 * len(sub) + 8, PANE[1]], fill=(0, 0, 0))
        d.text((3, PANE[1] - 12), sub, fill=(170, 170, 170))
    return im


def gif(path, seqs, labels, subs=None, ms=80, every=1):
    n = len(seqs[0])
    ims = []
    for i in range(0, n, every):
        W = PANE[0] * len(seqs) + 6 * (len(seqs) - 1)
        im = Image.new("RGB", (W, PANE[1]), (48, 48, 48))
        for k, s in enumerate(seqs):
            sub = subs[k][i] if subs else ""
            im.paste(pane(s[i], labels[k], sub), (k * (PANE[0] + 6), 0))
        ims.append(im.convert("P", palette=Image.ADAPTIVE, colors=32))
    ims[0].save(path, save_all=True, append_images=ims[1:], duration=ms, loop=0, optimize=False)
    return len(ims)


def sheet(path, seqs, labels, idx):
    W = PANE[0] * len(seqs) + 6 * (len(seqs) - 1)
    im = Image.new("RGB", (W, (PANE[1] + 6) * len(idx)), (48, 48, 48))
    for r, i in enumerate(idx):
        for k, s in enumerate(seqs):
            im.paste(pane(s[i], "%s  frame %d" % (labels[k], i)), (k * (PANE[0] + 6), r * (PANE[1] + 6)))
    im.save(path)


# ---------------------------------------------------------------- cmp, exact

CMP_STAGES = ["work", "tick", "frame", "r3.xform", "r3.dust", "r3.erase", "r3.dplot", "r3.raster",
              "r3.mesh", "r3.lines", "r3.list", "present", "hud"]


def _run(tag, area):
    p = os.path.join(ROOT, "build/rrbench/runs/%s-c-a%s.json" % (tag, area))
    return json.load(open(p))


def cmp_runs(A, B, areas):
    """Real fps: the ticks are owed at 36.41 Hz whatever a frame costs, so
    fps = (4,772,727 - 36.41 x a tick's cycles) / a frame's cycles less its
    ticks (plan section 1). The heaviest tenth is A's heaviest frames, the
    same frames read in B."""
    for a in areas:
        fa = [f for f in _run(A, a) if "work" in f]
        fb = [f for f in _run(B, a) if "work" in f]
        n = min(len(fa), len(fb))
        idx = sorted(range(n), key=lambda i: -fa[i]["work"])[:max(1, n // 10)]
        print("area %s (%d frames)  %10s mean      w10  %10s mean      w10     delta mean      w10"
              % (a, n, A, B))
        for s in CMP_STAGES:
            ma = sum(f.get(s, 0) for f in fa[:n]) / n
            mb = sum(f.get(s, 0) for f in fb[:n]) / n
            wa = sum(fa[i].get(s, 0) for i in idx) / len(idx)
            wb = sum(fb[i].get(s, 0) for i in idx) / len(idx)
            print("  %-10s %15.0f %8.0f %15.0f %8.0f %14.0f %8.0f" % (s, ma, wa, mb, wb, mb - ma, wb - wa))
        for t, F in ((A, fa), (B, fb)):
            tk = sum(f["tick"] / max(1, f["n.tick"]) for f in F[:n]) / n
            nt = sum(f["work"] - f["tick"] for f in F[:n]) / n
            wnt = sum(F[i]["work"] - F[i]["tick"] for i in idx) / len(idx)
            print("  %-8s real fps: mean %.1f, heaviest tenth %.1f"
                  % (t, (4772727 - 36.41 * tk) / nt, (4772727 - 36.41 * tk) / wnt))


def exact(tag, areas):
    """A MEMSHOT is the card's 16KB as the frame left it; shot f shows the
    packet of the run's frame f - 1 (the bench shoots at the next PRESENT).
    The view is rows 8..135, bytes 8..71. -> the frames that differ."""
    import re
    D = os.path.join(ROOT, "build/rrlook/shots-%s" % tag)
    bad = 0
    for ar in areas:
        F = _run(tag, ar)
        ok = nb = 0
        ex = []
        for s in sorted(os.listdir(D)):
            m = re.match(r"%s-c-a%s-f(\d+)\.vram$" % (re.escape(tag), ar), s)
            if not m:
                continue
            f = int(m.group(1)) - 1
            if not (1 <= f < len(F)) or "sc" not in F[f] or "sc" not in F[f - 1]:
                continue
            sc = R.unpack_scene(bytes.fromhex(F[f]["sc"]))[0]
            sc["dust_old"] = R.unpack_scene(bytes.fromhex(F[f - 1]["sc"]))[0].get("dust")
            want = bytes(R.render(sc, "cga", None).buf[:64 * 128])
            v = open(os.path.join(D, s), "rb").read()
            got = b"".join(v[(0x2000 if r & 1 else 0) + (r >> 1) * 80 + 8:][:64] for r in range(8, 136))
            n = sum(1 for x, y in zip(want, got) if x != y)
            if n:
                nb += 1
                if len(ex) < 4:
                    ex.append((f, n))
            else:
                ok += 1
        bad += nb
        print("area %s: %d frames equal the reference byte for byte, %d differ %s" % (ar, ok, nb, ex or ""))
    return bad


def main():
    a = sys.argv[1:]
    if not a or a[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    if a[0] == "cmp":
        cmp_runs(a[1], a[2], (a[3] if len(a) > 3 else "7").split(","))
        return 0
    if a[0] == "exact":
        return 1 if exact(a[1], a[2].split(",")) else 0
    kind, out = a[0], a[1]
    if kind == "bench":
        scenes = scenes_bench(int(a[2]) if len(a) > 2 else 7, a[3] if len(a) > 3 else "base")
        ms = 80
    else:
        tpf = int(a[6]) if len(a) > 6 else 3
        skip = int(a[7]) if len(a) > 7 else 0
        scenes = scenes_fight(a[2], a[3], int(a[4]), int(a[5]), tpf, skip)
        ms = max(20, round(tpf * 1000 / 36.41 / 10) * 10)
    print(json.dumps(stats(scenes), indent=None, default=lambda x: round(x, 2)))
    modes = os.environ.get("MODES", "true,alt,adapt").split(",")
    seqs, labels = [], []
    names = {"true": "TRUE: full draw every frame", "alt": "ALT: outline reused every other frame",
             "adapt": "ADAPT: reused unless shape moved > %g px" % ADAPT_PX}
    for m in modes:
        fr, ru = render_seq(scenes, m)
        seqs.append(fr)
        labels.append(names[m])
        print(m, "full", ru.nfull, "reused", ru.nreuse)
    n = gif(out, seqs, labels, ms=ms)
    print("wrote", out, n, "frames at", ms, "ms")
    if os.environ.get("SHEET"):
        idx = [int(x) for x in os.environ["SHEET"].split(",")]
        sheet(out.replace(".gif", "-sheet.png"), seqs, labels, idx)
    return 0


if __name__ == "__main__":
    sys.exit(main())
