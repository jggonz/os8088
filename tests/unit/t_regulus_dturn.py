#!/usr/bin/env python3
"""t_regulus_dturn - Regulus Run's PLAYER TURN (RR_SIMVER 54, REGULUS-SPEC
12.5.1) and its DUST TURN (12.5.1.1): every held axis turns on the same
ticks, and the turn FLT adds to the dust's accumulators is what the ship is
OWED, the same every tick while two axes are held, kept within a band of
what is PAID so the dust never drifts from the objects (the row
`regulus-dturn`).

Host only, no MartyPC:

  * the RULE (rrsim.turn_rule): Up+Left held, every class, a tick that
    turns turns BOTH axes (a diagonal, never one axis a tick);
  * the REFERENCE (rrsim.DustTurn) over every class: one, two and three
    axes held a long time vary by at most 1/16 of themselves a tick; an
    axis never publishes more than the rule can pay it (a half step a tick);
    over random holds and releases published - paid is exactly the lag and
    the lag stays bounded (no drift);
  * the GUEST: FLT's fl_sim (the ASSEMBLED rrflt.bin, entered by label under
    unicorn's 8086) against rrsim.tick and DustTurn, tick by tick: the
    block equal (FLT IS rrsim's tick) and SC_dpitch, SC_dyaw, SC_droll equal DustTurn's, for
    Up, Up+Left, Roll+Left, all three and random holds; with Up+Left held
    the published turn is THE SAME EVERY TICK after the first few;
  * RED ARMS: the sign fix (`xor dh, 3`) doctored to a no-op, and the turn
    loop cut to pitch alone (`cmp cl, 6` made 2: the round robin's one axis
    a tick, near enough), must each part the guest from the reference.
    (DTURN_BIN and DTURN_ASM name another
    rrflt.bin and its source, to hold the same-every-tick check to it: the
    tree before 12.5.1.1 fails it - pitch, yaw, pitch, yaw.)

    python3 tests/unit/t_regulus_dturn.py
"""
import os
import random
import struct
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from harness import check, done                             # noqa: E402
import os88sym                                              # noqa: E402
import rrprobe                                              # noqa: E402
import rrship as R                                          # noqa: E402
import rrsim as S                                           # noqa: E402
from unicorn import Uc, UC_ARCH_X86, UC_MODE_16             # noqa: E402
from unicorn.x86_const import (UC_X86_REG_AX, UC_X86_REG_CS,  # noqa: E402
                               UC_X86_REG_DS, UC_X86_REG_ES, UC_X86_REG_SP,
                               UC_X86_REG_SS)

K = rrprobe.K
MOD, STATE, SCENE, STK = 0x1000, 0x3000, 0x5000, 0x7000
RET = 0xFFF0
UP, DN, LEFT, RIGHT = S.IN_PITCH_UP, S.IN_PITCH_DN, S.IN_YAW_L, S.IN_YAW_R
ROLL_L, ROLL_R = S.IN_ROLL_L, S.IN_ROLL_R
CONDS = (("Up", UP), ("Up+Left", UP | LEFT), ("Roll+Left", ROLL_L | LEFT),
         ("all three", DN | RIGHT | ROLL_R))


class P(object):
    def __init__(self, rate, k):
        self.turn_rate, self.turn_k = rate, k


def classes():
    return [(c["name"], R.derive_fields(i)) for i, c in enumerate(R.CLASSES)]


def host_turn(rate, k, sched, ticks):
    """the rule and the reference alone -> (outs, published, paid, dt)"""
    st = S.new_state("fighter", "gunship", 5)
    st.pstat.turn_rate, st.pstat.turn_k = rate, k
    dt = S.DustTurn()
    outs, pub, paid = [], [0, 0, 0], [0, 0, 0]
    for t in range(ticks):
        inp = sched(t)
        log = []
        st.cyc = (t // 3) & 0xFF        # (RR_SIMVER 75: the cycle count a
        S.TURN_LOG = log                # tick's, three ticks a cycle - the
        S.turn_rule(st, inp)            # faster pitch (26.16) reads it; held
        S.TURN_LOG = None               # at 0 since 74 it paid pitch a whole
        for a, d, k in log:             # step EVERY tick and the lag ran
            paid[a] += d * (10430 >> k)  # to 43.8 half steps)
        o = dt.tick(st.pstat, inp, log)
        for a in range(3):
            pub[a] += o[a]
        outs.append(o)
    return outs, pub, paid, dt


def jitter(outs):
    """the largest change from one tick to the next, over the mean"""
    w = 0.0
    for a in range(3):
        vs = [o[a] for o in outs if o[a]]
        if len(vs) > 1:
            w = max(w, max(abs(x - y) for x, y in zip(vs, vs[1:])) / abs(sum(vs) / len(vs)))
    return w


def host():
    worst = (0.0, "")
    for nm, d in classes():
        for cn, inp in CONDS:
            outs = host_turn(d["turn_rate"], d["turn_k"], lambda t: inp, 20000)[0]
            sp = jitter(outs[4:])
            if sp > worst[0]:
                worst = (sp, "%s %s" % (nm, cn))
    check(worst[0] <= 1.0 / 16, "rrsim.DustTurn: every class, one to three axes held 20,000 "
          "ticks, changes by at most 1/16 from tick to tick (worst %.1f%%, %s)"
          % (100 * worst[0], worst[1]), "REGULUS-SPEC 12.5.1.1: the dust's straight line")
    bad = []
    for k in range(1, 9):
        for rate in range(1, 256):
            for n in (1, 2, 3):
                s, w = S.DustTurn.rate(P(rate, k), n)
                if s > 10430 >> (k + 1):
                    bad.append((rate, k, n, s, w))
    check(not bad, "a held axis's s never exceeds a half step's angle (what the rule pays an "
          "axis at most a tick), every rate and k 1..8", "REGULUS-SPEC 12.5.1.1: %r" % bad[:3])
    lone = []
    for nm, d in classes():
        st = S.new_state("fighter", "gunship", 5)
        st.pstat.turn_rate, st.pstat.turn_k = d["turn_rate"], d["turn_k"]
        turned = 0
        for t in range(3000):
            log = []
            S.TURN_LOG = log
            S.turn_rule(st, UP | LEFT)
            S.TURN_LOG = None
            if log:
                turned += 1
                if sorted(a for a, _d, _k in log) != [0, 1]:
                    lone.append((nm, t, log))
        if not turned:
            lone.append((nm, "never turned"))
    check(not lone, "rrsim.turn_rule, Up+Left held 3,000 ticks, every class: a tick that turns "
          "turns BOTH axes, a half step each", "REGULUS-SPEC 12.5.1: %r" % lone[:3])
    random.seed(12)
    worst = 0
    for nm, d in classes():
        sched = []
        while len(sched) < 40000:
            sched += [random.choice([0, UP, LEFT, UP | LEFT, UP | LEFT | ROLL_L, DN | ROLL_R,
                                     RIGHT, ROLL_L | LEFT])] * random.randint(1, 50)
        outs, pub, paid, dt = host_turn(d["turn_rate"], d["turn_k"], lambda t: sched[t], 40000)
        ok = [p - q for p, q in zip(pub, paid)] == dt.lag
        check(ok, "%s: 40,000 ticks of random holds: published - paid IS the lag, by axis"
              % nm, "%r %r %r" % (pub, paid, dt.lag))
        worst = max(worst, max(abs(v) for v in dt.lag) * 2 * 256
                    // (10430 >> d["turn_k"]) / 256.0)
    check(worst < 24, "the lag stays bounded over random holds (worst %.1f half steps): the "
          "dust cannot drift from the objects" % worst, "REGULUS-SPEC 12.5.1.1")


class Flt(object):
    """rrflt.bin at MOD, its context block naming STATE and SCENE."""

    def __init__(self, img):
        self.mu = mu = Uc(UC_ARCH_X86, UC_MODE_16)
        mu.mem_map(0, 1 << 20)
        bss = struct.unpack_from("<H", img, K["RRH_BSS"])[0]
        mu.mem_write(MOD << 4, img + bytes(bss + 64))
        mu.mem_write((MOD << 4) + RET, b"\x90")
        ctx = struct.unpack_from("<H", img, K["RRH_CTX"])[0]
        mu.mem_write((MOD << 4) + ctx, struct.pack("<HH", STATE, SCENE))

    def near(self, at, ax=0):
        mu = self.mu
        mu.reg_write(UC_X86_REG_SS, STK)
        mu.reg_write(UC_X86_REG_SP, 0xFF00 - 2)
        mu.mem_write((STK << 4) + 0xFF00 - 2, struct.pack("<H", RET))
        for r, v in ((UC_X86_REG_CS, MOD), (UC_X86_REG_DS, STATE),
                     (UC_X86_REG_ES, MOD), (UC_X86_REG_AX, ax)):
            mu.reg_write(r, v)
        mu.emu_start((MOD << 4) + at, (MOD << 4) + RET, count=2000000)

    def put(self, st):
        self.mu.mem_write(STATE << 4, S.pack(st))

    def block(self):
        return bytes(self.mu.mem_read(STATE << 4, S.STATE_SIZE))

    def take(self, off):
        """the three accumulators at off, then cleared (FRAME's xchg)"""
        v = struct.unpack("<hhh", bytes(self.mu.mem_read((STATE << 4) + off, 6)))
        self.mu.mem_write((STATE << 4) + off, bytes(6))
        return list(v)


def labels(img, src=None):
    """rrflt.asm assembled again with a map -> ({label: offset}, {equ: value})"""
    with tempfile.TemporaryDirectory() as d:
        w, mp, out = (os.path.join(d, n) for n in ("w.asm", "w.map", "w.bin"))
        with open(w, "w") as f:
            f.write("[map all %s]\n%%include \"%s\"\n"
                    % (mp, src or os.path.join(ROOT, "apps/regulus/rrflt.asm")))
        inc = ["apps", "apps/regulus", os.path.join(TREE, "rrgen")]
        subprocess.run(["nasm", "-f", "bin", "-w+error"] + ["-I" + i + "/" for i in inc]
                       + ["-o", out, w], check=True, cwd=ROOT)
        if open(out, "rb").read() != img:
            raise SystemExit("t_regulus_dturn: rrflt.asm assembled here differs from the tree's")
        off, _sect, equ = os88sym._parse_map(mp)
    return off, equ


def same(got, what=""):
    """Up+Left held: the published turn the same every tick from the fifth -
    to 1/32 of itself (12.5.1.1: a lag past the band comes back 1/64 of its
    excess a tick)"""
    vals = sorted(set(tuple(g) for g in got[4:]))
    ok = all(g[0] and g[1] for g in got[4:]) and jitter(got[4:]) <= 1.0 / 32
    check(ok, "Up+Left held 600 ticks%s: the published turn is the same every tick from the "
          "fifth, to 1/32 of itself (%d distinct: %s)" % (what, len(vals), vals[:4]),
          "REGULUS-SPEC 12.5.1.1: the dust's straight line")


def fly(img, L, sched, ticks, rate=None, k=None):
    """-> (what differs or None, [the published triples])"""
    f = Flt(img)
    st = S.new_state("fighter", "gunship", 5)
    if rate:
        st.pstat.turn_rate, st.pstat.turn_k = rate, k
    f.put(st)
    dt = S.DustTurn()
    acc = L["SC_dpitch"]
    got = []
    for i in range(ticks):
        inp = sched(i)
        live = not st.result
        log = []
        S.TURN_LOG = log
        S.tick(st, inp)
        S.TURN_LOG = None
        want = dt.tick(st.pstat, inp & S.IN_MASK, log) if live else [0, 0, 0]
        f.near(L["fl_sim"], inp)
        g = f.take(acc)
        got.append(g)
        if f.block() != S.pack(st):
            return "tick %d: the BLOCK differs from rrsim's" % i, got
        if g != want:
            return "tick %d: published %r, DustTurn %r" % (i, g, want), got
    return None, got


TREE = None


def main():
    global TREE
    import os88build
    t0 = time.time()
    host()
    TREE = os88build.tree(targets=("regulus.o88",)).dir
    img = open(os.path.join(TREE, "rrflt.bin"), "rb").read()
    off, equ = labels(img)
    L = dict(off)
    L["SC_dpitch"] = equ["SC_dpitch"]
    for cn, inp in CONDS:
        bad, got = fly(img, L, lambda i, inp=inp: inp, 600)
        check(bad is None, "FLT, CORSAIR's turn, %s held 600 ticks: the block equals rrsim and "
              "the dust's turn equals DustTurn every tick" % cn, "REGULUS-SPEC 12.5.1.1: %s" % bad)
        if cn == "Up+Left" and bad is None:
            same(got)
    if os.environ.get("DTURN_BIN"):         # the red demonstration: another
        bimg = open(os.environ["DTURN_BIN"], "rb").read()   # rrflt.bin, its map
        boff, bequ = labels(bimg, os.environ["DTURN_ASM"])
        bl = dict(boff)
        bl["SC_dpitch"] = bequ["SC_dpitch"]
        f = Flt(bimg)
        f.put(S.new_state("fighter", "gunship", 5))
        got = []
        for i in range(600):
            f.near(bl["fl_sim"], UP | LEFT)
            got.append(f.take(bl["SC_dpitch"]))
        same(got, " (%s)" % os.environ["DTURN_BIN"])
    for nm, d in classes():
        random.seed(nm)
        sched = []
        while len(sched) < 1500:
            sched += [random.choice([0, UP, UP | LEFT, ROLL_L | LEFT, DN | RIGHT | ROLL_R,
                                     UP | DN | LEFT])] * random.randint(1, 40)
        bad, _ = fly(img, L, lambda i: sched[i], 1500, d["turn_rate"], d["turn_k"])
        check(bad is None, "FLT with %s's turn (%d/%d), 1,500 ticks of random holds: block and "
              "dust equal the reference" % (nm, d["turn_rate"], d["turn_k"]), bad or "")
    # RED ARM: the sign fix made a no-op
    at = [i for i in range(len(img) - 2) if img[i:i + 3] == b"\x80\xF6\x03"]
    if check(len(at) == 1, "the dust's `xor dh, 3` is in rrflt.bin once", "no red arm (%d)" % len(at)):
        red = bytearray(img)
        red[at[0] + 2] = 0
        rb = fly(bytes(red), L, lambda i: UP | LEFT, 60)[0]
        check(rb is not None, "RED ARM: the pitch sign left alone parts the guest from DustTurn",
              "if not, the published turn is checked by nothing")
        if rb:
            print("t_regulus_dturn: red arm: %s" % rb)
    # RED ARM: the turn loop cut to pitch alone
    at = [i for i in range(len(img) - 2) if img[i:i + 3] == b"\x80\xF9\x06"]
    if check(len(at) == 1, "the turn loop's `cmp cl, 6` is in rrflt.bin once", "no red arm (%d)" % len(at)):
        red = bytearray(img)
        red[at[0] + 2] = 2
        rb = fly(bytes(red), L, lambda i: UP | LEFT, 60)[0]
        check(rb is not None, "RED ARM: the turn loop cut to pitch parts the guest's block "
              "from rrsim's", "if not, the every-axis rule is checked by nothing")
        if rb:
            print("t_regulus_dturn: red arm: %s" % rb)
    print("t_regulus_dturn: %.0f s" % (time.time() - t0))
    done("t_regulus_dturn")


if __name__ == "__main__":
    main()
