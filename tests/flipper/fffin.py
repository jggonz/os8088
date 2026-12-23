#!/usr/bin/env python3
"""Floppy Flipper: THE SINGULARITY on the glass (FLIPPER-SPEC 94), Event Horizon's
finale from the third lock to the serve, played through the real frame.

    python3 tests/flipper/fffin.py [vga|cga|herc ...] [--broken lamps|disk]

Suite rows flipper-finale-<card> (soak). ffstg_fin.py (with ffstage.py) holds the
rule to the model step for step; this is what is seen and heard of it. The model
plays a finale with its autoplayer, a key byte an image; the guest is put in the
same state (ffstage.Stage) and given the same keys by the test engine's replay.
The replay is stopped in the middle of each stage of the finale, and there:

    the model's 18 values are the guest's;
    the glass is the picture (ffe1.Picture): the locked probes that are left, the
      disk in its pose, the ring, the ball;
    the lamps, the mood, the disk's pose, and what the VGA's cycle was told are
      FLIPPER-SPEC 94.2's, worked out here from the model's words; on the VGA the
      DAC's sixteen entries are the run asked for, at the place the cycle is at;
    the display's words are one of those that state may show; the song is msingul;
    a picture is kept, build/flipper/fin-<card>-<n>-<stage>.png.

It counts the finale's late frames, with a ball in play and with none.
"""
import argparse
import json
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import os88marty as M      # noqa: E402
import ffe1                # noqa: E402
import ffe2                # noqa: E402
import ffmusic             # noqa: E402
import ffstage             # noqa: E402

T = ffe1.T
A = T.A
FPS = {"vga": 35, "cga": 30, "herc": 25}
PER = 4                                        # steps an image, at half refresh
SEED = {"vga": 1, "cga": 28, "herc": 2}       # (games with a jackpot, a drain and the hole: record() says so)
RECORD = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
import checks, ffsim
rate, seed, per = int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
S = checks.new_sim(K=ffsim.build_constants(rate))
A = checks.Auto(S, seed=seed)
names = [k for k, v in S.__dict__.items() if k not in ("K", "T", "R", "CSH", "RSH", "COLS", "ROWS", "ev")
         and (isinstance(v, int) or isinstance(v, list) and v and all(isinstance(x, int) for x in v) and len(v) < 5)]
for i in range(5 * rate):
    S.step(A.keys())
checks.stage_finale(S, mode=2, mode_t=900, save_t=300, hole_lit=1, drops=0x41, score=23450)
state = {k: list(v) if isinstance(v, list) else v for k, v in ((k, getattr(S, k)) for k in names)}   # (as it is NOW)
rows, over = [], 0
while over < 2 * rate // per and len(rows) < 200 * rate // per:
    k, ev = A.keys(), []
    for j in range(per):
        S.step(k)
        ev += S.ev
    rows.append(dict(key=k, snap=list(S.snapshot()), timer=S.timer, t=S.t, lit=S.hole_lit, tilted=S.tilted, ev=ev))
    over += len(rows) > 9 and not S.fin
json.dump(dict(state=state, rows=rows, K={k: v for k, v in S.K.items() if isinstance(v, int)}), sys.stdout)
"""
FIN, FINV, STATE, LOCKS = 16, 17, 5, 14


def record(card, seed):
    out = subprocess.run([sys.executable, "-c", RECORD, str(ffe2.SIM), str(ffe2.RATE[card]), str(seed), str(PER)],
                         check=True, capture_output=True, text=True).stdout
    return json.loads(out)


def stages(rows, fps, card):
    """-> [(image, what is to be seen there)], in order"""
    fin = lambda i: rows[i]["snap"][FIN]                                                # noqa: E731
    st = lambda i: rows[i]["snap"][STATE]                                               # noqa: E731
    HOLE, LOST, PLAY = A["FFST_HOLE"], A["FFST_DRAINED"], A["FFST_PLAY"]
    first = lambda f, s, a=0: next((i for i in range(a, len(rows)) if fin(i) == f and st(i) == s), None)   # noqa: E731
    out = [(first(1, HOLE) + fps, "third-lock"), (first(1, LOST) - 4, "fading"), (first(1, LOST) + int(0.3 * fps), "new-colours"),
           (first(1, PLAY) - 3, "the-beat-ends"), (first(1, PLAY) + 2, "probe-1-let-go"), (first(1, PLAY) + int(0.6 * fps), "probe-1")]
    jack = next((i for i, r in enumerate(rows) if any(e >> 8 == A["FFEV_FINALE"] and 4 <= (e & 255) < 8 for e in r["ev"])), None)
    assert jack, "%s: the finale of this seed makes no jackpot" % card
    out.append((jack + fps // 2, "jackpot"))
    hole = next((i for i, r in enumerate(rows) if any(e == A["FFEV_FINALE"] << 8 | 8 for e in r["ev"])), None)
    assert hole, "%s: no probe of this seed falls in" % card
    out += [(hole + fps, "the-hole"), (hole + int(3.5 * fps), "the-holes-pay")]
    drain = next((i for i, r in enumerate(rows) if fin(i) in (2, 3, 4) and any(e >> 8 == A["FFEV_DRAIN"] for e in r["ev"])), None)
    assert drain, "%s: no probe of this seed drains" % card
    out.append((drain + int(1.0 * fps), "between"))
    out += [(first(2, PLAY) + int(0.6 * fps), "probe-2"), (first(3, PLAY) + int(0.6 * fps), "probe-3")]
    tot = first(4, LOST)
    out += [(tot + fps // 3, "own-colours"), (tot + 2 * fps, "total")]
    out.append((next(i for i in range(tot, len(rows)) if fin(i) == 0) + int(1.5 * fps), "served"))
    seen, keep = set(), []
    for i, n in sorted(out):
        if i not in seen and i < len(rows):
            seen.add(i)
            keep.append((i, n))
    return keep


def rule(r, K, card):
    """FLIPPER-SPEC 94.2 for the model's words after an image: what is asked"""
    fin, st, timer = r["snap"][FIN], r["snap"][STATE], r["timer"]
    HOLE, LOST, PLAY = A["FFST_HOLE"], A["FFST_DRAINED"], A["FFST_PLAY"]
    up = lambda x, n: 3 + 13 * min(max(x, 0), n) // n                                    # noqa: E731
    lvl, back, cold = 16, bool(fin), bool(fin)
    if fin == 1 and st == HOLE:
        n = K["HOLE_HOLD"] // 2
        lvl, cold = up(timer, n), False
    elif fin == 1 and st == LOST:
        lvl = up(K["FIN_T"] - timer, K["FIN_T"])
    elif fin == 4 and st == LOST:
        n = K["FIN_TOT"] // 4
        lvl, back, cold = up(K["FIN_TOT"] - timer, n), False, False
    dark = fin == 1 and st != PLAY
    turning = bool(fin) and (st == HOLE or st == LOST and fin < 4)
    per = round(T.RATES[card] / T.DISK_HZ)
    return dict(level=lvl, back=back, cold=cold, dark=dark, pose=r["t"] // per % 3 if turning and card != "vga" else 0)


class Look:
    def __init__(self, g, card, K):
        self.g, self.m, self.card, self.K = g, g.m, card, K
        self.pic = ffe1.Picture(card)
        self.spr = [f.get("drv", ("",)) for f in T.sprites(card)]
        self.ok = True
        m = self.m
        segs = struct.unpack("<%dH" % A["FFU_MAXSONG"], m.read(g.at("ff_songs"), 2 * A["FFU_MAXSONG"]))
        self.nsong = len([s for s in segs if s])

    def say(self, what, ok, got=""):
        self.ok &= bool(ok)
        if not ok:
            print("       NO   %s   <- %s" % (what, got))
        return ok

    def judge(self, r, before, name, n):
        g, m, w = self.g, self.m, rule(r, self.K, self.card)
        fin, st = r["snap"][FIN], r["snap"][STATE]
        ok0, self.ok = self.ok, True
        got = list(ffe2.SNAP.unpack(ffe2.now(g)))[:len(ffe2.FIELDS)]
        want = [v & 0xFFFF if k == "H" else v for v, k in zip(r["snap"], "iihhHHHHHIHHHHHHHI")]
        self.say("the model's state", got == want, [(f, a, b) for f, a, b in zip(ffe2.FIELDS, want, got) if a != b])
        s = g.state()
        # --- the lamps, the mood, the disk, the probes
        lit = m.read(g.eat("ffe_lit"), A["FFJ_NLAMP"])
        if w["dark"]:
            on = [i for i, v in enumerate(lit) if v and not 6 <= i <= 12]
            self.say("dark: no lamp but HORIZON's", not on, on)
        if fin in (1, 2, 3) and st == A["FFST_PLAY"] and not r["tilted"]:
            wl = m.read(g.eat("ffe_wl"), m.read(g.eat("ffe_wln"), 1)[0])
            self.say("the ramp, the orbits and the jackpot blink", sorted(wl) == [17, 18, 19, 43], list(wl))
        self.say("the lock lamps are the probes left", w["dark"] or [lit[22 + i] for i in range(3)] == [int(i < r["snap"][LOCKS]) for i in range(3)],
                 list(lit[22:25]))
        for i, d in enumerate(self.spr):
            asked = g.word(g.eat("ffe_pose") + 2 * i)
            if d[0] == "LOCK":
                self.say("probe %d is drawn while it is locked" % d[1], asked == int(d[1] < r["snap"][LOCKS]), asked)
            elif d[0] == "DISK":
                was = rule(before, self.K, self.card)["pose"]     # (FAST: an image late at most)
                self.say("the disk's pose is %d" % w["pose"], asked in (w["pose"], was), asked)
            elif d[0] == "MOOD":
                self.say("the mood is %s" % ("on" if w["dark"] else "off"), asked == int(w["dark"]), asked)
        # --- the VGA's cycle: told, and in the DAC
        no, turn, per, lvl, col = struct.unpack("<BBBBH", m.read(g.eat("ffe_cy"), 6))
        if fin:
            self.say("the disk's cycle is told 94.2's", (turn, per, lvl, bool(col)) ==
                     ((0xFF, 2) if w["back"] else (1, 6)) + (w["level"], w["cold"]), (turn, per, lvl, col, w))
        if self.card == "vga":
            def run_of(w):
                base = m.read(g.eat("ffe_cold"), 48) if w["cold"] else m.read(g.vat("ffv_pal") + 3 * 184, 48)
                return [bytes(v * w["level"] >> 4 for v in base[3 * i:3 * i + 3]) for i in range(16)]
            # (told after an image, a run goes to the DAC in the next one's window)
            runs = [run_of(w), run_of(rule(before, self.K, self.card))]
            pos = m.read(g.vat("ffv_cyc") + 5, 1)[0]
            dac = []
            for i in range(184, 200):
                m.outb(0x3C7, i)
                dac.append(bytes(m.inb(0x3C9) & 63 for _ in range(3)))
            self.say("the DAC has that run, turned to its place", any(dac == [run[(i + pos) % 16] for i in range(16)] for run in runs),
                     (pos, [tuple(v) for v in dac[:4]], [[tuple(run[(i + pos) % 16]) for i in range(4)] for run in runs]))
        # --- between two probes a display is whole in the view
        if fin in (1, 2, 3) and st == A["FFST_DRAINED"]:
            d = self.pic.d
            ln = 72 if self.card == "herc" else 48
            self.say("a display is whole in the view, with its frame", any(
                s["cam"] <= y - d["art"] and s["cam"] + d["view"] >= y + ln + d["art"] for _, y in d["disp"]), s["cam"])
        # --- the words, the song
        kind, idx = m.read(g.eat("ffe_dsig") + 1, 1)[0], m.read(g.eat("ffe_dsig"), 1)[0]
        clip = m.read(g.eat("ffe_clip"), 1)[0]
        text = None
        if clip == 0xFF and kind < 2:
            tx = g.ebase + g.word(g.eat("ffe_l") + A["FFL_TEXT"])
            at = tx + g.word(tx + A["FFW_OBJ" if kind == 0 else "FFW_MSG"]) + 32 * idx
            text = "".join(chr(v) if v < 0x80 else "#" for v in m.read(at, 32))
            text = (text[:16].strip(), text[16:].strip())
        if fin and text and kind == 0 and idx != A["FFOB_STAT"]:
            want = A["FFOB_TILT"] if r["tilted"] else A["FFOB_FINT"] if fin == 4 else A["FFOB_FIN"] if st == A["FFST_PLAY"] else A["FFOB_FINW"]
            self.say("the objective is the finale's", idx == want, (idx, want))
        song = [f.rsplit(".", 1)[0] for f in ffmusic.SONGS][m.read(g.at("ff_muscur"), 1)[0]]
        self.say("the song is %s" % ("msingul" if fin else "the table's"), song == ("msingul" if fin else "eh3"), song)
        # --- the glass
        s["canvas"] = None
        obs, e = self.pic.observed(m), self.pic.expect(s)
        if self.card == "herc" and self.pic.yoff is None:
            self.pic.wrong(obs, e, False)
        top = s["cam"] // self.pic.d["rowl"] * self.pic.d["rowl"]
        o, e = self.pic.undisplay(obs.copy(), e, top)
        bad = self.pic.wrong(o, e, False) if not (self.card == "vga" and w["level"] < 8) else 0
        #   (faded, some of the VGA's sixteen are one colour and tell no index from another)
        self.say("the glass is the picture", bad == 0, (bad, self.pic.bbox(o, e)))
        g.shot("fin-%s-%02d-%s.png" % (self.card, n, name))
        print("     %-16s fin %d, state %d, score %7d, view %3d; %s%s" % (
            name, fin, st, got[9], s["cam"], "clip %s" % T.CLIPS[clip] if clip != 0xFF else "words %r" % (text,), "" if self.ok else "   WRONG"))
        self.ok &= ok0


def run(card, broken=None):
    rec = record(card, SEED[card])
    rows, fps = rec["rows"], FPS[card]
    cuts = stages(rows, fps, card)
    with ffe2.boot(card) as ui:
        g = ffe1.Game(ui, card)
        g.start()
        m = g.m
        ffe2.normals(g)
        st = ffstage.Stage(g, "eh")
        st.hold()
        st.put(rec["state"])
        m.write(g.eat("ffe_tlist"), st.list0)
        L = Look(g, card, rec["K"])
        flip = g.eat("..@ffe_t_flip")
        print("==== %s: the Singularity, %d images, stopped at %d of them" % (card, len(rows), len(cuts)))
        times, i, n = [], 0, 0
        m.bp_exec()
        for stop, name in cuts:
            while i <= stop:
                chunk = rows[i:min(stop + 1, i + 64)]
                m.pause()
                m.write(g.eat("ffe_tin"), bytes(r["key"] for r in chunk))
                m.write(g.eat("ffe_tn"), struct.pack("<H", len(chunk)))
                m.write(g.eat("ffe_ti"), struct.pack("<H", 0))
                m.write(g.eat("ffe_tgo"), b"\3")
                with M.bp_trace(m, flip, log=True, cap=100000) as tr:
                    m.run()
                    while m.read(g.eat("ffe_tgo"), 1)[0] != 4:
                        m.advance(frames=5)
                m.pause()
                c = [h["cycles"] for h in tr.hits][:len(chunk)]
                times += [(i + k, c[k] - c[k - 1]) for k in range(1, len(c))]
                i += len(chunk)
            if broken == "lamps":
                m.write(g.eat("ffe_lit"), b"\1")
            if broken == "disk":
                m.write(g.eat("ffe_cy") + 3, b"\7")
            L.judge(rows[i - 1], rows[i - 2], name, n)
            n += 1
        mid = sorted(v for _, v in times)[len(times) // 2]
        late = [k for k, v in times if v > 1.25 * mid]
        play = [k for k, v in times if rows[k]["snap"][STATE] == A["FFST_PLAY"] and rows[k]["snap"][FIN]]
        held = [k for k, v in times if rows[k]["snap"][STATE] != A["FFST_PLAY"]]
        print("     late frames: %d of %d with a probe in play, %d of %d with none%s" % (
            len(set(late) & set(play)), len(play), len(set(late) & set(held)), len(held),
            "  (a floor)" if card == "vga" else ""))
        print("       at images %s" % [(k, rows[k]["snap"][FIN], rows[k]["snap"][STATE]) for k in late[:16]])
        m.write(g.eat("ffe_tgo"), b"\0")
        m.run()
        m.key("Escape"); m.advance(frames=30)
        print("==== %s: %s" % (card, "holds" if L.ok else "DOES NOT HOLD"))
        return L.ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cards", nargs="*", default=["vga", "cga", "herc"])
    ap.add_argument("--broken", choices=("lamps", "disk"))
    a = ap.parse_args()
    ffe2.build()
    ok = True
    for c in a.cards:
        ok = run(c, a.broken) and ok
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
