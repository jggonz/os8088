#!/usr/bin/env python3
"""ESCAPEMENT's props, lamps and colours (FLIPPER-SPEC 114): in a game replayed an image at a time, what each thing
SHOWS against what the MODEL's state says it should - worked out here from esim.py's own fields and events, by the
played page's rules (clockwork/tower/play.src.html, web/tables/escapement/table.js) - and the glass against that.

    python3 tests/flipper/ffsp.py [vga|cga|herc ...] [--images N] [--seed N] [--night N]
    ... --glass K        # every Kth image's glass judged too: on the VGA EVERY COLOUR of it (0: none)
    ... --cover          # no machine: every read a ball's box can make of the cover's zones
    ... --break NAME     # one word of the guest's state changed on the way, and it must be caught

A time is a step's: a thing that an event lights may go out up to an image's steps from when the model's clock says.
FF_NOBUILD=1: the test tree (build/fftest) is there already.
"""
import argparse
import json
import os
import struct
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ffs2                # noqa: E402  (names the test tree)
import ffs1                # noqa: E402
import ffe1                # noqa: E402
import ffe2                # noqa: E402
import ffesc               # noqa: E402

A = ffesc.A
ffesc.describe()
STEPS = 4
FIELDS = ["state", "fz_st", "drops", "gate", "points", "dest", "song", "pick", "hour", "ask", "did", "mid", "levs", "back", "well", "save_t",
          "bird_t", "phase", "charge", "tilted", "row", "seg", "v", "x", "y", "path"]
RECORD = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
import echecks, esim
rate, images, per, seed, night, miss = int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]), int(sys.argv[6]), float(sys.argv[7])
S = echecks.new_sim(rate)
A = echecks.Clumsy(S, seed, miss)
inputs, out = [], []
for i in range(images):
    k = A.keys()
    ev = []
    for j in range(per):
        S.step(k)
        ev += [[j, esim.EV_NAMES[e >> 8], e & 255] for e in S.ev]
    inputs.append(k)
    out.append([[list(getattr(S, f)) if isinstance(getattr(S, f), (list, tuple)) else int(getattr(S, f)) for f in sys.argv[8].split(",")], ev])
json.dump([inputs, out, S.K["NIGHTS"], S.K["PULL_MAX"], sorted(set(e[1] for _, v in out for e in v))], sys.stdout)
"""


class Rules:
    """What everything shows, from the model's state and the times its events had."""

    def __init__(self, rate, nights, pull):
        self.rate, self.nights, self.pull = rate, nights, pull
        self.t, self.at, self.lever = 0, {}, 0
        self.s = None

    def image(self, fields, events):
        for j, n, a in events:
            when = self.t + j + 1
            self.at[n] = self.at[n + str(a)] = when
            if n == "LEVER":
                self.lever, self.at["SIGNAL"] = a, when
            if n == "SLIP":
                self.lever, self.at["SIGNAL"] = 0, when
        self.t += STEPS
        self.s = dict(zip(FIELDS, fields))

    def since(self, k, d):
        return (self.t + d - self.at[k]) / self.rate if k in self.at else 99.

    def some(self, fn):
        """Every answer that is right within the steps an event's time may be out by."""
        return {fn(d) for d in range(-1, STEPS + 2)}

    def doing(self):
        import esim_names as N
        return self.s["fz_st"] if self.s["state"] == N.FREEZE else self.s["state"]

    def armed(self):
        import esim_names as N
        s = self.s
        return not s["tilted"] and s["state"] != N.OVER and bool(s["save_t"] or s["back"])

    def look(self):
        import esim_names as N
        s = self.s
        return ("back" if s["state"] == N.BACK else "work" if s["state"] == N.OVER else "midnight" if s["hour"] == 12 else
                "king" if s["song"] == 2 else "green" if s["song"] == 3 else "work")


class _Names:
    PLAY, WAIT, CARRY, DRAINED, OVER, RAIL, BOX, FREEZE, CATCH, BACK = range(10)


sys.modules["esim_names"] = _Names
N = _Names
WANTS = (2, 2, 1, 1, 0)                           # where she looks for each job: down, down, across, across, up


def states(r, bl):
    """{run: the frames it may show}. bl: the rounds' phases {name: a set of phases, 0 to 1}."""
    s, some = r.s, r.some
    ask = 5 if s["mid"] or s["state"] == N.OVER else s["ask"]

    def owl(d, q, y):
        if s["state"] == N.OVER:
            return 0
        t, h = r.since("JOB", d), r.since("HOOT", d)
        if t < 1.6:
            return 1 if t % .5 < .1 else 2
        if h < .75:
            return 1 if h < .12 else 0 if h < .3 else 1 if h < .42 else 2
        return 1 if q < .08 / 4.7 else 0 if q < .15 / 4.7 else 1 if q < .22 / 4.7 else 2 if y < 1 / 11 else 3 + (WANTS[ask] if ask < 5 else 0)

    def well(d, w):
        if s["state"] == N.BACK:
            return 2 + int(w * 4) % 4
        if r.doing() == N.CATCH:
            return 2 + int(w * 4) % 4 if s["well"] == 2 else 1
        return 6 if r.since("SPRING", d) < .4 else int(r.armed())
    out = dict(
        hand={s["hour"] % 12}, points={s["points"]}, trapbox={int(s["dest"] == 0 and not s["song"])}, trapclaw={int(s["dest"] == 1)},
        arms={s["dest"]}, latch={int(not s["gate"])}, pendulum={round((s["phase"] + k) * 24 / 65536) % 24 for k in (-40, 0, 40)},
        owl={owl(d, q, y) for d in range(-1, 6) for q in bl["eyes"] for y in bl["you"]},
        rods=some(lambda d: 1 + min(5, int(r.since("SIGNAL", d) / .7 * 6)) if 0 <= r.since("SIGNAL", d) < .7 else 0),
        well={well(d, w) for d in range(-1, 6) for w in bl["watch"]})
    for i in range(3):
        up = s["drops"] >> i & 1
        out["mouse%d" % i] = ({3 if h < .5 else 1 for h in bl["half"]} if up and s["mid"] else {2 if (n + i * .37) % 1 < .25 else 1 for n in bl["nose"]} if up else
                              some(lambda d, i=i: 3 if r.since("MOUSE%d" % i, d) < .45 else 0))
    return out


def lamps(r, bl):
    """{run: the masks it may be}, and the two that may have a white one."""
    s = r.s
    over = s["state"] == N.OVER
    ask = 5 if s["mid"] or over else s["ask"]
    want = -1 if over else WANTS[ask] if ask < 5 else 0
    need = r.nights[s["row"]]
    bit = lambda f, n: sum(1 << i for i in range(n) if f(i))       # noqa: E731
    out = {k: set() for k in ffesc.LAMPRUNS}                       # (and `bulbs`, below)
    for b in {p < .5 for p in bl["half"]}:
        out["levers"].add(bit(lambda i: b if s["mid"] or ask == 1 and not s["levs"] >> i & 1 else i == s["dest"], 3))
        out["wish"].add(bit(lambda i: b if s["mid"] else i == want and b and (i < 2 or ask == 1), 3))
        out["songs"].add(bit(lambda i: s["pick"] == i and b if r.doing() == N.BOX else s["song"] == i + 1, 3))
        out["jobs"].add(bit(lambda i: not s["mid"] and (s["did"][i] > 0 or i == ask and b), 5))          # a bulb's lower half: begun
        out["jobsup"].add(bit(lambda i: not s["mid"] and (s["did"][i] >= need[i] or i == ask and b), 5))   # ...its upper: done
        out.setdefault("bulbs", set()).add(tuple(0 if s["mid"] or not (s["did"][i] or i == ask and b) else 1 if s["did"][i] >= need[i] or i == ask and b else 2
                                                 for i in range(5)))                                      # (a small card's: 0 off, 1 on, 2 the lower half)
    out["dest"] = {1 << s["dest"]}
    out["back"] = {(1 << s["back"]) - 1}
    out["cups"] = r.some(lambda d: bit(lambda i: not s["mid"] and r.since("CUP%d" % i, d) < .2, 3))
    for d in range(-1, 6):
        for c in bl["one"]:
            out["keys"].add(bit(lambda i: r.since("KEY%d" % i, d) < .4 or (s["mid"] or ask == 0) and (int(c * 3) + i) % 3 == 0, 6))
    white = r.some(lambda d: (1 << r.lever) if 0 <= r.since("SIGNAL", d) < .6 and r.since("SIGNAL", d) % .2 < .1 else 0)
    return out, white


ROUNDS = dict(half=(0, .5), six=(2, .6), one=(4, 1.), nose=(6, 1 / 1.3), eyes=(8, 4.7), you=(10, 11.), watch=(12, None))


class Clock:
    """The rounds, begun where the guest's are and gone on with here: a phase each, with what a round's whole steps are out by."""

    def __init__(self, g):
        owed = g.word(g.eat("ffz_dt"))            # (steps the walk has not taken yet)
        self.p = {n: (g.word(g.eat("ffz_h") + o) + owed) / g.word(g.ebase + g.word(g.eat("ffz_hd") + o)) for n, (o, _) in ROUNDS.items()}
        self.n = -1

    def go(self, rate, watch):
        self.n += 1
        out = {}
        for n, (_, sec) in ROUNDS.items():
            sec = watch if n == "watch" else sec
            self.p[n] = (self.p[n] + (self.n > 0) * STEPS / rate / sec) % 1
            slip = min(.45, .012 / sec + self.n * STEPS / rate / sec * .012)      # (a round is whole steps there: 0.4 hundredths of a second)
            c = int(slip / .004) + 1               # (finer than the shortest thing in a round, a blink's 0.07 s of 4.7)
            out[n] = {(self.p[n] + k * slip / c) % 1 for k in range(-c, c + 1)}
        return out


def plunger(r):
    """(the poses it may be in, whether the view stands for it): esc/ROUND7.md, 9."""
    s = r.s
    if s["state"] == N.WAIT:
        return {-(-6 * s["charge"] // r.pull)}, False
    if s["state"] != N.CARRY or s["path"]:
        return {0}, False
    long = s["charge"] * 3 > r.pull
    at = [r.since("LAUNCH", d) * (1 if long else 2) for d in (-1, 0, 1)]
    return {7 if t < .07 else 1 if t < .1 and long else 0 for t in at}, max(at) < .1


def poses(r, bl, fr, lm):
    """{sprite: the poses it may be in} on a CGA and a Hercules (esc/CARDS.md)."""
    s = r.s
    out = {A["FFZP_POINTS"]: fr["points"], A["FFZP_TRAPBOX"]: {1 - v for v in fr["trapbox"]}, A["FFZP_TRAPCLAW"]: fr["trapclaw"],
           A["FFZP_LATCH"]: fr["latch"], A["FFZP_OWL"]: {(1, 2, 0, 3, 4, 5)[v] for v in fr["owl"]}, A["FFZP_HOUR"]: {s["hour"] - 7},
           A["FFZP_BOWL"]: {1 if v == 0 else 2 if v == 6 else 0 for v in fr["well"]},
           A["FFZP_WATCH"]: {4 if v == 0 else (v - 1) % 4 if 2 <= v <= 5 else 0 for v in fr["well"]}}
    import math
    ang = [math.sin(2 * math.pi * (s["phase"] + k) / 65536) for k in (-150, 0, 150)]
    at = (-.86, -.6, -.31, 0, .31, .6, .86)
    out[A["FFZP_PEND"]] = {(1, 2, 3, 0, 4, 5, 6)[min(range(7), key=lambda i: abs(at[i] - a))] for a in ang}
    for i in range(3):
        out[A["FFZP_MOUSE"] + i] = {(1, 0, 2, 3)[v] for v in fr["mouse%d" % i]}
        out[A["FFZP_ARM"] + i] = {int((s["dest"] == i) != (i == 0))}
        out[A["FFZP_CUP"] + i] = {m >> i & 1 for m in lm["cups"]}
    k = A["FFZP_LAMP"]
    for n in ffesc.LAMPRUNS[:-2]:
        c = ffesc.runs_by_name()[n]["n"]
        for i in range(c):
            out[k + i] = {m >> i & 1 for m in lm[n]} if n != "jobs" else {b[i] for b in lm["bulbs"]}
        k += c
    return out


def run(card, images, seed, night, glass, spoil=None, miss=.1):
    rate = ffs2.RATE[card]
    got = subprocess.run([sys.executable, "-c", RECORD, str(ffs2.EDIR), str(rate), str(images), str(STEPS), str(seed), str(night), str(miss),
                          ",".join(FIELDS)], check=True, capture_output=True, text=True).stdout
    inputs, snaps, nights, pull, met = json.loads(got)
    r = Rules(rate, nights, pull)
    behind, worst, oldest = {}, {}, 0
    edge = 0
    wrong, seen, looks, judged, bad_glass, first = {}, {}, set(), 0, 0, []
    with ffs2.boot(card) as ui:
        g = ffs2.Game(ui, card)
        g.start()
        m = g.m
        pic = ffs1.Picture(card) if glass else None
        ffs2.replay(g, [])
        end, clock, older, st = g.eat("..@ffe_t_end"), None, None, None
        cam0, late_p, f_p = None, 0, ffesc.sprites(card)[A["FFZP_PLUNGER"]]
        ch = ffesc.F.flip_chunk(card, 0)
        dy = ch[struct.unpack_from("<H", ch, A["FFJ_PLDY"])[0]:][:8]
        i = 0
        for i0 in range(0, len(inputs), ffe2.RUN):
            chunk = inputs[i0:i0 + ffe2.RUN]
            m.pause()
            m.write(g.eat("ffe_tin"), bytes(chunk))
            m.write(g.eat("ffe_tn"), struct.pack("<H", len(chunk)))
            m.write(g.eat("ffe_ti"), b"\0\0")
            m.write(g.eat("ffe_tgo"), b"\3")
            m.bp_exec()                           # (off the stop it stands on, first)
            m.advance(cycles=60)
            m.bp_exec(end)
            for j in range(len(chunk)):
                m.run()
                assert m.wait_stop(60) == "breakpoint"
                if spoil and i == images // 2:
                    a = g.eat("ffs_" + spoil)
                    m.write(a, struct.pack("<H", g.word(a) ^ 1))
                    print("     (BROKEN ON PURPOSE at image %d: %s)" % (i, spoil))
                r.image(*snaps[i])
                if clock is None:
                    clock = Clock(g)
                bl = clock.go(rate, 1 / 3 if r.s["state"] == N.BACK else 4 / 9)
                age = m.read(g.eat("ffz_age"), 1)[0]
                oldest = max(oldest, age)
                fr, (lm, white) = states(r, bl), lamps(r, bl)
                looks.add(r.look())
                shown = {}
                # THE PLUNGER, in every image and on every card: its pose, the ball on it, the view that stands for its jump
                P_, (ok_, stands) = A["FFZP_PLUNGER"], plunger(r)
                pose_ = m.read(g.eat("ffe_ptru") + P_, 1)[0]
                shown["plunger"] = pose_, ok_
                shown["the ball on it"] = struct.unpack("<h", struct.pack("<H", (g.word(g.eat("ffe_bcy")) - g.word(g.eat("ffe_bmy"))) & 0xFFFF))[0], {
                    dy[pose_] if r.s["state"] == N.WAIT else 0}
                cam_ = g.word(g.eat("ffe_cam"))
                if stands and cam0 is not None:
                    shown["the view for it"] = cam_ - cam0, {0}
                cam0 = cam_
                if card != "vga" and m.read(g.vat("ffv_gp") + P_, 1)[0] != pose_ and f_p["y"] < cam_ + ffesc.card_desc(card)["view"]:
                    late_p += 1
                if age:                            # (the walk is not made in every image: what it left stands)
                    pass
                elif card == "vga":
                    b = m.read(g.eat("ffz_fr"), A["FFPL_ZSIZE"] - A["FFPL_FR"])
                    for k, n in enumerate(ffesc.STATERUNS):
                        if n in fr:
                            shown[n] = b[k], fr[n]
                    for k, n in enumerate(ffesc.LAMPRUNS):
                        shown[n] = b[A["FFZ_NST"] + k], lm[n]
                    w = b[A["FFZ_NST"] + A["FFZ_NLG"]]
                    shown["white"] = w, white
                    shown["the look"] = ffesc.LOOKS[m.read(g.eat("ffz_pl"), 1)[0]], {r.look()}
                else:
                    b, cam = m.read(g.eat("ffe_ptru"), A["FFZP_N"]), g.word(g.eat("ffe_cam"))
                    names = [f["name"] for f in ffesc.sprites(card)]
                    for k, v in poses(r, bl, fr, lm).items():
                        f = ffesc.sprites(card)[k]    # (one far from the view is left as it is)
                        if f["y"] < cam + ffesc.card_desc(card)["view"] + 40 and f["y"] + f["h"] > cam - 40:
                            shown[names[k]] = b[k], v
                    d = pic.d if pic else None
                    if glass:                      # how long the glass has been behind, of a box that is in the view
                        gp = m.read(g.vat("ffv_gp"), A["FFZP_N"])
                        for k, f in enumerate(ffesc.sprites(card)):
                            if k >= A["FFZP_PLUNGER"]:
                                due = gp[k] != b[k] and f["y"] < cam + d["view"] and f["y"] + f["h"] > cam
                                behind[k] = behind.get(k, 0) + 1 if due else 0
                                worst[names[k]] = max(worst.get(names[k], 0), behind[k])
                for n, (v, ok) in shown.items():
                    seen.setdefault(n, set()).add(v)
                    if v not in ok:
                        wrong[n] = wrong.get(n, 0) + 1
                        if len(first) < 12:
                            first.append("image %d: %s shows %s, not %s (state %d, %s)" % (
                                i, n, v, sorted(ok), r.s["state"], {k: r.s[k] for k in ("hour", "ask", "dest", "song", "drops", "mid")}))
                oldest_, older, st = older, st, g.state() if glass else None
                if pic:
                    pic.note(st)                   # (every image's: its colours may be in already)
                if glass and i % glass == 0 and i % ffe2.RUN > 1:
                    obs = pic.observed(m)
                    # (the finished frame of the emulator's is this image's or the last one's)
                    w_, q = pic.either(obs, st, older)
                    judged += 1
                    if w_ and card != "vga" and w_ <= 100:
                        # (a box the view's edge cuts, some lines of it in the other pose for one refresh, as the rows made ahead of
                        # a view that moves come in: FLIPPER-SPEC 114.6)
                        edge += 1
                    elif w_:
                        bad_glass += 1
                        if bad_glass <= 4:
                            ffe1.M.write_png_rgb(str(ffe1.OUT / ("sp-%s-wrong%d.png" % (card, bad_glass))), *m.fbuf())
                            print("     image %d: %d pixels of the glass wrong (%d the other end's), %s; view %d ball %d,%d" % (
                                i, w_, q, pic.where, st["cam"], st["bx"], st["by"]))
                            if os.environ.get("FF_LOOK"):
                                for v in (oldest_, older, st):
                                    print("         %s: %d wrong" % ({k: v[k] for k in ("frames", "miss", "cam", "bx", "by", "bfr", "floor", "long", "hide", "pose")
                                                                    if k != "pose"} | {"pose": v["pose"][:4]}, pic.judge(obs, v)[0]))
                i += 1
            m.bp_exec()
            m.run()
            while m.read(g.eat("ffe_tgo"), 1)[0] != 4:
                m.advance(frames=2)
        g.shot("sp-%s.png" % card)
        m.pause(); m.write(g.eat("ffe_tgo"), b"\0"); m.run()
    print("==== %s: %d images of a game (seed %d), %d things each; looks %s; %d kinds of event" % (card, len(inputs), seed, len(seen), sorted(looks), len(met)))
    print("     shown: %s" % ", ".join("%s %s" % (n, len(v)) for n, v in seen.items()))
    print("     the walk's age, images at most: %d; the plunger on the glass after the ball on it: %d images" % (oldest, late_p))
    if worst:
        w = sorted(worst.items(), key=lambda v: -v[1])
        print("     the glass behind the walk, walks at most, a box in view: %s" % ", ".join("%s %d" % v for v in w[:8]))
    for f in first:
        print("     " + f)
    print("     %s; %d glasses judged, %d wrong" % ("ALL AS THE MODEL SAYS" if not wrong else "WRONG: %s" % wrong, judged, bad_glass))
    if edge:
        print("     %d more with lines of a box at the view's edge in its other pose for a refresh" % edge)
    return not wrong and not bad_glass and edge <= max(1, judged // 100)


def unpacked(card):
    """The file's cover block unpacked as the modules do (ffcov.inc). -> (the map, its zones, where each begins, the info)."""
    blk, info = ffesc.F.cover_block(card)
    _, _, p, nz = struct.unpack_from("<4H", blk, 0)
    zones = [struct.unpack_from("<7H", blk, A["FFCV_ZONE"] + A["FFCZ_SIZE"] * k) for k in range(nz)]
    m, at, base = bytearray(A["FFCV_FINE" + card[0].upper()]), A["FFCV_PAD"], []
    for z in zones:
        base.append(at)
        for _ in range(z[1]):
            p += 1
            if blk[p - 1] == A["FFCV_AGAIN"]:      # (the line above again)
                m[at:at + z[2]] = m[at - z[2]:at]
            else:
                for _ in range(blk[p - 1]):
                    x, n = blk[p], blk[p + 1]
                    m[at + x:at + x + n] = blk[p + 2:p + 2 + n]
                    p += 2 + n
            at += z[2]
    return m, zones, base, info


def cover(card):
    """THE COVER, no machine: the file's block unpacked as the modules do (ffcov.inc), and every read a box can make of it -
    six bytes from every address on every line, by the zones' rule - against the layer's own bytes there."""
    import numpy as np
    m, zones, base, info = unpacked(card)
    m += bytes(6)
    cov, pad = ffesc.cover_bits(card), A["FFCV_PAD"]
    per = cov.shape[1] // 80
    wt = {"vga": [1, 2, 4, 8], "cga": [0xC0, 0x30, 0x0C, 3], "herc": [0x80 >> p for p in range(8)]}[card]
    fine = np.zeros((cov.shape[0], 80 + 6), int)
    fine[:, :80] = (cov.reshape(-1, 80, per) * np.array(wt)).sum(2)
    bad = 0
    for y in range(cov.shape[0]):
        z = next((k for k, v in enumerate(zones) if v[0] <= y < v[0] + v[1]), None)
        for a in range(80):
            got = [0] * 6
            if z is not None:
                y0, _, stride, xl, mid, split, xr = zones[z]
                i = a - xl if a < mid else a - xr if a >= split else -99
                if 0 <= i + pad < stride:
                    o = base[z] + (y - y0) * stride + i
                    got = list(m[o:o + 6])
            bad += got != fine[y, a:a + 6].tolist()
    print("==== %s: the cover in %d zones, %d bytes unpacked: %d reads, %d wrong" % (card, len(zones), info["unpacked"], cov.shape[0] * 80, bad))
    return not bad


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("cards", nargs="*", default=["vga", "cga", "herc"])
    ap.add_argument("--images", type=int, default=1200)
    ap.add_argument("--seed", type=int, default=12)
    ap.add_argument("--night", type=int, default=1)
    ap.add_argument("--glass", type=int, default=0)
    ap.add_argument("--miss", type=float, default=.1)
    ap.add_argument("--break", dest="spoil")
    ap.add_argument("--cover", action="store_true")
    a = ap.parse_args()
    if a.cover:
        sys.exit(0 if all([cover(c) for c in a.cards]) else 1)
    ffs2.build() if hasattr(ffs2, "build") else ffs1.build()
    ok = all([run(c, a.images, a.seed, a.night, a.glass, a.spoil, a.miss) for c in a.cards])
    sys.exit(0 if ok else 1)
