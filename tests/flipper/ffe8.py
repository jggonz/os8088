#!/usr/bin/env python3
"""Floppy Flipper, E12: WHAT RUNS ON A CLOCK NEVER STOPS (FLIPPER-SPEC 54).

    python3 tests/flipper/ffe8.py [vga|cga|herc ...] [--images N] [--only replay|cradle]

The owner, playing the VGA: "The palette swap animation is pausing sometimes
for 1/3rd to 1/2 a second - usually when I'm at the top of the screen and
hitting the bumpers up there." This is the check that would have said so.

A game is played through the real frame (the TEST engine's replay, the
model's own autoplayer: it is launched round the top arch, and a ball there
is at the view's top for twenty images) and then a ball is CRADLED on a
raised flipper (a strike every step: every image is a long one). The guest
is stopped at the end of every image and what is on the glass read:

  VGA   each palette cycle's place - the module's, and the DAC's own entry
        at the cycle's base, which must be the colour that place puts there
        - and the lamps whose colours are still owed to the DAC;
  CGA,  each sprite's pose on the glass ([ffv_gp]) against the pose the
  Herc  engine has worked out for it ([ffe_ptru]);
  all   the blink's phase ([ffe_bk]) against the model's step clock, and
        every call of the sound's frame (fs_frame), by its clock.

WHAT MUST HOLD (each line of the report says yes or NO):

  a cycle's step is on the glass in the image its period falls in or the
  next - never later - and its steps over the run are what the TIME played
  asks for, late frames and all (a cycle counted in frames loses a step in
  three with every image that takes three refreshes);
  a lamp's colours are never owed for two images running (VGA); a sprite in
  the view is never behind its pose for longer than its class lets it wait,
  and an image (CGA, Hercules);
  the blink turns in the image its steps are up or the next;
  the sound's frame is called once for every frame presented.

It boots MartyPC. Suite rows flipper-clocks-<card> (soak).
"""
import argparse
import json
import struct
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests" / "flipper"))
import os88marty as M      # noqa: E402
import os88ui              # noqa: E402
import ffe1                # noqa: E402
import ffe2                # noqa: E402

T = ffe1.T
A = T.A
HZ = M.GUEST_HZ
NSPR = A["FFJ_MAXSPR"]
ENS = A["FFJ_MAXSPR2"]        # (what the engine has room for, whatever the card and the table)
STEPS = 4                                           # the model's steps an image, half refresh
# images a change may wait for the wheel, by class (ffeng.asm ffe_queue: FAST
# 1, SLOW FFW_PRO, AMBIENT twice that), and the image it is then written in
WAIT = {"MUST": 0, "FAST": 1, "SLOW": 2, "AMB": 4}

# A game played an image at a time (ffe2.py's RECORD2), with what each image's
# steps raised.
RECORD = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
import checks, ffsim
rate, images, per, seed = int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
S = checks.new_sim(K=ffsim.build_constants(rate))
A = checks.Auto(S, seed=seed)
inputs, kinds = [], []
for i in range(images):
    k = A.keys()
    ks = set()
    for j in range(per):
        S.step(k)
        ks.update(e >> 8 for e in S.ev)
    inputs.append(k)
    kinds.append(sorted(ks))
json.dump([inputs, kinds], sys.stdout)
"""


class Watch:
    """The guest stopped at the end of every image, and what is read there."""

    def __init__(self, g, card):
        self.g, self.m, self.card = g, g.m, card
        m = self.m
        self.end = g.eat("..@ffe_t_end")
        self.logs = {g.eat("..@ffe_t_flip"): "flip", g.at("..@ff_t_snd0"): "snd",
                     g.at("..@ff_t_frame"): "frame"}
        self.recs, self.marks = [], []
        self.part = 0
        # (one read takes ffe_pose, ffe_pt, ffe_page and ffe_ptru: they stand so)
        assert (g.e["ffe_page"] - g.e["ffe_pose"], g.e["ffe_ptru"] - g.e["ffe_pose"]) == (3 * ENS, 4 * ENS), \
            "ffeng.asm's ffe_pose, ffe_pt, ffe_page, ffe_ptru are no longer one after another"
        if card == "vga":
            m.pause()
            self.pal = m.read(g.vat("ffv_pal"), 768)
            n = g.word(g.vat("ffv_ncyc"))
            raw = m.read(g.vat("ffv_cyc"), 6 * n)
            self.cyc = [tuple(raw[6 * i:6 * i + 5]) for i in range(n)]   # base, length, turn, period, phase
            m.run()

    def read(self, m_, rec):
        g, m = self.g, self.m
        d = m.read(g.eat("ffe_frames"), 18)
        x = dict(zip(("frames", "miss", "tos", "per", "cam", "bx", "by", "bfr"), struct.unpack("<HHHIHHHH", d)))
        x["long"] = m.read(g.eat("ffe_long"), 1)[0]
        x["r"] = m.read(g.eat("ffe_r"), 1)[0]
        x["t"] = struct.unpack("<I", m.read(g.eat("ffs_t"), 4))[0]
        x["bk"] = m.read(g.eat("ffe_bk"), 1)[0]
        blk = m.read(g.eat("ffe_pose"), 4 * ENS + NSPR)              # ffe_pose, _pt, _page, _ptru
        x["pose"], x["page"], x["ptru"] = blk[0:2 * NSPR:2], blk[3 * ENS:3 * ENS + NSPR], blk[4 * ENS:4 * ENS + NSPR]
        if self.card == "vga":
            raw = m.read(g.vat("ffv_cyc"), 6 * len(self.cyc))
            x["pos"] = [raw[6 * i + 5] for i in range(len(self.cyc))]
            x["lq"] = m.read(g.vat("ffv_lq"), NSPR)
            dac = []
            for base, n, turn, period, phase in self.cyc:            # the DAC's own entry at each base
                m.outb(0x3C7, base)
                dac.append(bytes(m.inb(0x3C9) & 63 for _ in range(3)))
            x["dac"] = dac
        else:
            x["gp"] = m.read(g.vat("ffv_gp"), NSPR)
            x["poset"] = m.read(g.vat("ffv_poset"), NSPR)
        x["cycles"], x["part"] = rec["cycles"], self.part
        self.recs.append(x)

    def run(self, until, what, limit=600):
        """One stretch of the game, to `until`. A stretch is a `part`: nothing
        is judged across two (the test engine holds between scripts)."""
        m = self.m
        with M.bp_trace(m, self.end, *self.logs, log=list(self.logs), cap=2000000, on_hit=self.read) as tr:
            tr.until(until, what, limit)
        m.pause()
        self.marks += [(self.logs[h["addr"]], h["cycles"], self.part) for h in tr.hits if h["addr"] in self.logs]
        self.part += 1


def replay(g, card, images, seed):
    """The model's autoplayed game through the real frame. -> the Watch, and
    what each image's steps raised."""
    m = g.m
    out = subprocess.run([sys.executable, "-c", RECORD, str(ffe2.SIM), str(ffe2.RATE[card]), str(images),
                          str(STEPS), str(seed)], check=True, capture_output=True, text=True).stdout
    inputs, kinds = json.loads(out)
    g.setting("Digit1", A["FFS_RATE2"], False)
    m.pause()
    m.write(g.eat("ffe_tn"), struct.pack("<H", 0))       # a new game
    m.write(g.eat("ffe_tgo"), b"\2")
    m.bp_exec(g.eat("..@ffe_t_tbatch")); m.run()
    assert m.wait_stop(60) == "breakpoint"
    m.bp_exec()
    w = Watch(g, card)
    for i in range(0, len(inputs), ffe2.BATCH):
        chunk = inputs[i:i + ffe2.BATCH]
        m.pause()
        m.write(g.eat("ffe_tin"), bytes(chunk))
        m.write(g.eat("ffe_tn"), struct.pack("<H", len(chunk)))
        m.write(g.eat("ffe_ti"), struct.pack("<H", 0))
        m.write(g.eat("ffe_tgo"), b"\3")
        w.run(lambda: m.read(g.eat("ffe_tgo"), 1)[0] == 4, "the script's end")
    m.write(g.eat("ffe_tgo"), b"\0")
    m.run()
    return w, kinds


def cradle(g, card, images):
    """A ball held on the raised left flipper: a strike every step, so every
    image is a long one (ffe7.py's `words` puts it there the same way)."""
    import ffe7
    m = g.m
    R = ffe7.Run(g, card, long_hold=False)
    sim, tab = T.simmods()
    K = sim.build_constants(R.rate)
    S = sim.Sim(tab, K)
    S.step(0)
    F = S.FL[0]
    S.x, S.y, S.vx, S.vy, S.state, S.gate = F["px"] + 14 * 256, F["py"] - 30 * 256, 0, 0, sim.ST_PLAY, 0
    for _ in range(1200):
        S.step(sim.K_LEFT)
    m.run()
    m.key("ShiftLeft", down=True, up=False)
    R.frame(); R.ball_to(struct.pack("<ii", S.x, S.y)); R.poke(gate=0)
    m.run(); m.advance(frames=3 * T.FPS[card]); m.run()
    w = Watch(g, card)
    f0 = g.word(g.eat("ffe_frames"))
    w.run(lambda: (g.word(g.eat("ffe_frames")) - f0) & 0xFFFF >= images, "%d images of the cradle" % images)
    m.run()
    m.key("ShiftLeft", down=False, up=True)
    return w


class Judge:
    def __init__(self, card, title):
        self.card, self.ok = card, True
        print("  -- %s" % title)

    def say(self, what, v, got=None):
        self.ok = self.ok and bool(v)
        print("     %-74s %s%s" % (what, "yes" if v else "NO", "" if got is None else "   <- %s" % (got,)))

    def note(self, what):
        print("     " + what)


def judge(w, card, title, kinds=None):
    """Everything the docstring promises, over one Watch."""
    j = Judge(card, title)
    recs = w.recs
    parts = sorted(set(x["part"] for x in recs))
    flips = [c for n, c, _ in w.marks if n == "flip"]
    per = sorted(b - a for a, b in zip(flips, flips[1:]))
    frame = per[len(per) // 2]                       # a frame's clocks: two refreshes
    ref = frame / 2.0
    ms = lambda clocks: 1000.0 * clocks / HZ         # noqa: E731
    j.note("%d images in %d stretch(es); a frame is %d clocks (%.1f ms); %d long images, %d with the ball's "
           "box at the view's top" % (len(recs), len(parts), frame, ms(frame), sum(x["long"] for x in recs),
                                      sum(x["r"] & 1 for x in recs)))
    where = lambda x: "ball line %d, view %d%s%s" % (               # noqa: E731
        x["by"], x["cam"], ", at the view's top" if x["r"] & 1 else "", ", a long image" if x["long"] else "")

    # ---- the palette's cycles (VGA) -------------------------------------------
    if card == "vga":
        bad_dac = 0
        for x in recs:
            for i, (base, n, turn, period, phase) in enumerate(w.cyc):
                p = x["pos"][i]
                bad_dac += x["dac"][i] != w.pal[3 * (base + p):3 * (base + p) + 3]
        j.say("the DAC's entry at each cycle's base is the colour the cycle's place puts there, every image",
              bad_dac == 0, bad_dac or None)
        worst_all = 0
        for i, (base, n, turn, period, phase) in enumerate(w.cyc):
            worst, lost, total = (0, None, 0), 0, 0
            for p in parts:
                rs = [x for x in recs if x["part"] == p]
                last, first, adv = None, None, 0
                for k in range(1, len(rs)):
                    d = (rs[k]["pos"][i] - rs[k - 1]["pos"][i]) % n
                    if not d:
                        continue
                    d = min(d, n - d)                 # (a turn either way; a catch-up is 2 or more)
                    if last is not None:
                        gap = k - last
                        adv += d
                        if gap > worst[0]:
                            worst = (gap, rs[k], rs[k]["cycles"] - rs[last]["cycles"])
                    else:
                        first = k
                    last = k
                if first is not None and last > first:
                    # the steps the TIME between the first and the last asks for
                    refs = round((rs[last]["cycles"] - rs[first]["cycles"]) / ref)
                    want = refs // (2 * period)
                    lost += max(0, want - adv)
                    total += want
            g_, x_, c_ = worst
            worst_all = max(worst_all, g_)
            j.say("cycle %d (DAC %d-%d, a step every %d images): the longest wait %d images, %.0f ms"
                  % (i, base, base + n - 1, period, g_, ms(c_)), g_ <= period + 1,
                  None if g_ <= period + 1 else "ending " + where(x_))
            j.say("        ...and its steps are the time's: %d asked for, %d not made" % (total, lost),
                  lost <= len(parts), None)
        # the lamps' colours
        run, worst = [0] * NSPR, (0, None)
        for x in recs:
            for i in range(NSPR):
                if x["lq"][i]:
                    run[i] += 1
                    if run[i] > worst[0]:
                        worst = (run[i], x)
                else:
                    run[i] = 0
        j.say("a lamp's colours are never owed to the DAC for two images running (the longest: %d)" % worst[0],
              worst[0] <= 1, None if worst[0] <= 1 else where(worst[1]))
    else:
        # ---- a sprite's pose on the glass (CGA, Hercules) ------------------------
        sp = T.sprites(card)
        view = T.card_desc(card)["view"]
        run, worst, hist = [0] * NSPR, {}, Counter()
        for x in recs:
            for i, f in enumerate(sp):
                if i < A["FFJ_NFLIP"] or "data" not in f:
                    continue
                h = len(f["data"][0])
                behind = (x["gp"][i] != x["poset"][i] or (x["page"][i] and x["gp"][i] != x["ptru"][i]))
                if behind and f["y"] + h > x["cam"] and f["y"] < x["cam"] + view:
                    run[i] += 1
                    if run[i] > worst.get(f["cls"], (0,))[0]:
                        worst[f["cls"]] = (run[i], x, i)
                else:
                    if run[i]:
                        hist[(f["cls"], run[i])] += 1
                    run[i] = 0
        for cls in ("FAST", "SLOW", "AMB"):
            n_, x_, i_ = worst.get(cls, (0, None, None))
            j.say("a %s sprite in the view is behind its pose %d images at most (it may wait %d, and one)"
                  % (cls, n_, WAIT[cls]), n_ <= WAIT[cls] + 1,
                  None if n_ <= WAIT[cls] + 1 else "sprite %d %s, %s" % (i_, sp[i_]["drv"], where(x_)))
        j.note("  (runs of images behind, class and length: %s)"
               % ", ".join("%s %d: %d" % (c, n_, v) for (c, n_), v in sorted(hist.items())))

    # ---- the blink, off the model's step clock ----------------------------------
    blinkn = max(1, round(T.RATES[card] / 6))          # (FFJ_BLINK: tools/fftable.py, three times a second)
    tog = []
    for a, b in zip(recs, recs[1:]):
        if a["part"] == b["part"] and a["bk"] != b["bk"]:
            tog.append(b)
    gaps = [(b["t"] - a["t"], b) for a, b in zip(tog, tog[1:]) if a["part"] == b["part"]]
    if gaps:
        steps = Counter(g_ for g_, _ in gaps)
        lim = blinkn + 2 * STEPS - 1                 # (its image, STEPS - 1 at most past; and the next)
        g_, x_ = max(gaps, key=lambda v: v[0])
        j.say("the blink turns in the image its steps are up, or the next: %d turns, the longest %d steps "
              "(%d is on time)" % (len(tog), g_, blinkn), g_ <= lim,
              None if g_ <= lim else "%s; spacings %s" % (where(x_), sorted(steps.items())))
    else:
        j.say("the blink turns (none seen in %d images)" % len(recs), False)

    # ---- the sound ------------------------------------------------------------------
    worst, n, wrong = 0, 0, 0
    for p in parts:
        mk = [(nm, c) for nm, c, pp in w.marks if pp == p]
        snd = [c for nm, c in mk if nm == "snd"]
        worst = max([worst] + [b - a for a, b in zip(snd, snd[1:])])
        fr = [c for nm, c in mk if nm == "flip"]
        for a, b in zip(fr, fr[1:]):
            n += 1
            wrong += sum(1 for c in snd if a < c <= b) != 1
    j.say("the sound's frame is called once for every frame presented (%d frames); the longest gap %d clocks, "
          "%.1f ms" % (n, worst, ms(worst)), wrong == 0, wrong or None)
    late = [x for a, x in zip(recs, recs[1:]) if a["part"] == x["part"] and x["miss"] != a["miss"]]
    j.note("frames that took a third refresh: %d of %d" % (len(late), len(recs)))
    return j.ok


def run(card, images, seed, only):
    ok = True
    with os88ui.boot("build/os8088-360.img", apps=str(ffe2.TEST / "flipper360.img"),
                     machine=ffe1.MACHINE[card], quick=True) as ui:
        g = ffe1.Game(ui, card)
        g.start()
        ffe2.normals(g)
        print("==== %s: what runs on a clock, image by image (FLIPPER-SPEC 54)%s"
              % (card, "  (VGA: MartyPC charges no ISA wait states)" if card == "vga" else ""))
        if only in (None, "replay"):
            w, kinds = replay(g, card, images, seed)
            ok = judge(w, card, "a played game replayed, %d images" % images, kinds) and ok
        if only in (None, "cradle"):
            w = cradle(g, card, 96)
            ok = judge(w, card, "a ball cradled on a raised flipper, 96 images") and ok
        g.m.run(); g.m.key("Escape"); g.m.advance(frames=30)
    return ok


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cards", nargs="*", default=["vga", "cga", "herc"])
    ap.add_argument("--images", type=int, default=768)
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--only", choices=("replay", "cradle"))
    a = ap.parse_args()
    ffe2.build()
    good = True
    for c in a.cards:
        good = run(c, a.images, a.seed, a.only) and good
    print("ffe8: %s" % ("ALL HELD" if good else "SOMETHING STOPPED"))
    sys.exit(0 if good else 1)
