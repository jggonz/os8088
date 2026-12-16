#!/usr/bin/env python3
"""t_regulus_pip - Regulus Run's LEAD PIP and the PERSON who aims at it
(docs/REGULUS-SPEC.md 13.7, 26.17.3; RR_ABI 193).

Host only, off tools/rrsim.py and tools/rrrender.py (FLT's fl_pip is held
equal to rrsim.lead_pip frame by frame in a fight by tests/regulusframe.py,
and R3D's ring to rrrender.mark_shape by tests/regulusexact.py's FX pip
scenes - this row is the reference's own sense):

  * THE POINT IS WHERE THE BOLT MEETS THE SHIP: over GEOMS deterministic
    geometries (the enemy ahead at 300-3,000 hu, crossing, closing and
    opening at an enemy's speeds, the player at its own, a bolt at 32 or 40
    hu a tick) the pip's direction is within the enemy's hit radius plus
    the bolt's fuse of the exact intercept's - |P + v t| = s t solved in
    floats, v the enemy's motion less the player's - at the target's
    range, in at least PASS of them (a first-order lead: t is the range
    over the closing on z alone, and the range the game's rlen);
  * THE GUARDS: no pip without a BOLT mount (a beam, a missile alone), with
    the fight over, with no enemy, when the bolt cannot close (the divisor
    under PIP_DMIN) or would die first (t past the mount's life); the first
    bolt mount of the two is the one used;
  * THE PACKET: frame_publish's pip is its LAST mark, RRMK_PIP in the bolt's
    tracers' ink, head and tail the same pixel, and it is left out when four
    marks came before it; its shape (rrrender.mark_shape) is two 3-pixel
    bars above and below the point, the point's row empty, and no tail;
    on 1bpp (Hercules) its bars are the INVERSE of the ground under its
    point (13.7, 2026-12-16): lit over black and a thin dither, black over
    a lit hull and every dither from the 50% checker up, nothing else
    touched (RED: the plain DOT ink over a lit hull changes nothing);
  * THE PERSON (26.17.3): on FIGHTS fights (a CORSAIR with RR_SIMVER 80's
    SAKER against a RAIDER and a GUNSHIP) the PERSON that aims at the pip
    lands a larger share of its bolts than the one aiming by eye, and that
    one more than the PERSON before 26.17.3 (the ship's middle); with 81's
    fast SAKER (12.7.5.4) the pip still beats no lead;
  * RED ARMS: the lead taken out (PIP_LEAD: the pip on the ship) misses the
    intercept in most geometries; the PERSON blind to the pip (PERSON_PIP)
    lands less, and the one with no eye (PERSON_EYE 0) less again.
"""
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import rrrender as R                                        # noqa: E402
import rrsim as S                                           # noqa: E402

GEOMS = 400
PASS = 0.9                      # (first order: the closing on z alone; 92% measured)
FIGHTS = [("raider", 1, s) for s in (1, 2, 3)] + [("gunship", 4, s) for s in (1, 2, 3)]
# (RR_SIMVER 81, REGULUS-SPEC 12.7.5.4) the bolt these fights fly is the
# SAKER of RR_SIMVER 80 - speed 32, fuse 16, 18 damage, 20 energy - so the
# rule's order is read on a bolt that needs the lead. 81's SAKER is a fast
# bolt with a fuse of 24: a half lead by eye lands MORE of it than the full
# lead at the pip (86% to 64% here; 46% with none) - a guess short of the
# intercept hedges a turning target and the wide fuse covers both - so on it
# the pip is held only to beat no lead at all
SAKER80 = dict(dmg=18, energy=20, speed=32, area=16)
FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("t_regulus_pip: FAIL %s" % msg)
    return cond


def state(P, E, pspeed, speed=32, life=150, kinds=(S.WK_BOLT, S.WK_MSL)):
    st = S.new_state("MASTIFF", "raider", 1)
    st.P = [v << 8 for v in P]
    st.E = list(E)
    st.pspeed = pspeed
    st.range = S.rlen(*P)
    for n, k in enumerate(kinds):
        st.pstat.w[n].kind = k
    w = S.pip_mount(st.pstat)
    if w is not None:
        w.speed, w.life = speed, life
    return st


def exact(P, E, pspeed, s):
    """The exact intercept point (floats, hu) or None."""
    v = (E[0] / 256.0, E[1] / 256.0, (E[2] - pspeed) / 256.0)
    a = sum(c * c for c in v) - s * s
    b = 2 * sum(p * c for p, c in zip(P, v))
    c = sum(p * p for p in P)
    if abs(a) < 1e-9:
        return None
    d = b * b - 4 * a * c
    if d < 0:
        return None
    ts = sorted(t for t in ((-b - math.sqrt(d)) / (2 * a), (-b + math.sqrt(d)) / (2 * a)) if t > 0)
    if not ts:
        return None
    t = ts[0]
    return tuple(p + c * t for p, c in zip(P, v))


def miss(a, x, r):
    """hu off the exact point's direction at range r of the pip's."""
    la = math.sqrt(sum(c * c for c in a))
    lx = math.sqrt(sum(c * c for c in x))
    cosang = max(-1.0, min(1.0, sum(p * q for p, q in zip(a, x)) / (la * lx)))
    return math.acos(cosang) * r


def geometry(lead=True):
    rnd = random.Random(0x91B)
    ok = n = 0
    hr = S.ENEMY_SHIPS["raider"]["hit_radius"] + S.BOLT_FUSE
    S.PIP_LEAD = lead
    try:
        for _ in range(GEOMS):
            r = rnd.randrange(300, 3000)
            P = (rnd.randrange(-r // 3, r // 3), rnd.randrange(-r // 5, r // 5), r)
            sp = rnd.randrange(512, 3000)       # 2-12 hu a tick
            ang = rnd.random() * 2 * math.pi
            el = (rnd.random() - 0.5) * 1.2
            E = (int(sp * math.cos(ang) * math.cos(el)), int(sp * math.sin(el)),
                 int(sp * math.sin(ang) * math.cos(el)))
            psp = rnd.randrange(0, 2600)
            s = rnd.choice((32, 40))
            st = state(P, E, psp, s, 255)
            a = S.lead_point(st)
            x = exact(P, E, psp, s)
            if a is None or x is None:
                continue
            n += 1
            ok += miss(a, x, st.range) <= hr
    finally:
        S.PIP_LEAD = True
    return ok, n


def guards():
    P, E = (100, -40, 1200), (600, 0, -300)
    check(S.lead_point(state(P, E, 1024)) is not None, "a SAKER's pip, the enemy ahead")
    check(S.lead_point(state(P, E, 1024, kinds=(S.WK_BEAM, S.WK_MSL))) is None,
          "a pip with a beam and a missile mounted")
    st = state(P, E, 1024, kinds=(S.WK_BEAM, S.WK_BOLT))
    check(S.lead_point(st) is not None, "no pip off the ALT mount's bolt")
    st = state(P, E, 1024)
    st.pstat.w[1].kind, st.pstat.w[1].speed, st.pstat.w[1].life = S.WK_BOLT, 64, 255
    check(S.lead_point(st) == S.lead_point(state(P, E, 1024)), "the pip not the FIRST bolt mount's")
    st = state(P, E, 1024)
    st.result = S.RES_WON
    check(S.lead_point(st) is None, "a pip with the fight over")
    st = state(P, E, 1024)
    st.flags &= ~S.SF_ENEMY
    check(S.lead_point(st) is None, "a pip with no enemy")
    # the bolt cannot close: the enemy running at the bolt's own speed
    check(S.lead_point(state(P, (0, 0, 32 * 256), 0)) is None, "a pip the bolt cannot close on")
    # t = range x 256 / den against the mount's life: the range the game's
    # (rlen: 2,813 for 3,000 hu ahead), 32 hu a tick -> t 87
    far = (0, 0, 3000)
    t = (state(far, (0, 0, 0), 0).range << 8) // (32 << 8)
    check(S.lead_point(state(far, (0, 0, 0), 0, life=t - 1)) is None, "a pip past the bolt's life")
    check(S.lead_point(state(far, (0, 0, 0), 0, life=t)) is not None, "no pip at the bolt's life")


def packet():
    g = (320, 120, 300, 180)
    st = state((60, -20, 900), (700, 200, 0), 1024)
    st.tick = 0
    fs = S.FrameState()
    out = S.frame_publish(st, 0, 0, fs, g)
    m = out["marks"]
    check(m and m[-1][4] == S.RRMK_PIP and m[-1][5] == S.INK_DOT and m[-1][:2] == m[-1][2:4]
          and tuple(m[-1][:2]) == S.lead_pip(st, g), "frame_publish's last mark not the pip: %r" % m)
    for k in range(4):                  # four flares first: no room for the pip
        b = st.bolt[k]
        b.life, b.flags, b.pos = 20, S.FK_FLARE, [10 << 8, 0, 600 << 8]
    out = S.frame_publish(st, 0, 0, S.FrameState(), g)
    check(len(out["marks"]) == 4 and all(x[4] != S.RRMK_PIP for x in out["marks"]),
          "the pip took a fifth mark's place: %r" % out["marks"])
    spans, tail = R.mark_shape([50, 40, 10, 10, R.MK_PIP, 80], 0, 0)
    px = {(x, r) for r, a, b in spans for x in range(a, b)}
    bars = {(50 + dx, 40 + dy) for dx in (-1, 0, 1) for dy in (-1, 1)}
    check(px == bars and not tail, "the pip's shape %r tail %r" % (sorted(px), tail))
    hercules(px)


def hercules(px):
    """(13.7, 2026-12-16) on 1bpp the pip's bars are the INVERSE of the
    ground under its point: over black lit, over a lit hull black, over a
    dither's every density from the 50% checker up black (a solid run of 3
    the checker never has) and over a thin one lit - every bar pixel the
    pip's ink, nothing else touched; off the view lit. RED ARM: drawn in
    its DOT colour as the other marks it is lost on a lit hull (none of
    its pixels differ from the hull's)."""
    g = {"w": 96, "h": 64, "fmt": "1bpp", "stride": 12}
    mk = [50, 40, 50, 40, R.MK_PIP, S.INK_DOT]
    for ground, lit in ((0x00, True), (0xFF, False), (0xAA, False), (0x55, False),
                        (0xEE, False), (0x88, True), (0x92, True)):
        fr = R.Frame(g)
        fr.buf[:] = bytes([ground]) * len(fr.buf)
        before = bytes(fr.buf)
        R.draw_mark(fr, mk, 0, 0)
        bit = lambda b, x, y: b[y * 12 + (x >> 3)] >> (7 - (x & 7)) & 1
        wrong = [(x, y) for y in range(g["h"]) for x in range(g["w"])
                 if bit(fr.buf, x, y) != ((x, y) in px and lit or (x, y) not in px
                                          and bit(before, x, y))]
        run = all(bit(fr.buf, x, y) == lit for x, y in px)
        check(not wrong and run, "1bpp pip over %02X: want its bars %s, %d pixels wrong %r"
              % (ground, "lit" if lit else "black", len(wrong), wrong[:6]))
    check(R.pip_ink_lit(R.Frame(g), 96, 5) and R.pip_ink_lit(R.Frame(g), 7, -1),
          "1bpp pip off the view: not lit")
    fr = R.Frame(g)                     # RED: the plain dot ink over a lit hull
    fr.buf[:] = b"\xff" * len(fr.buf)
    for x, y in px:
        fr.dot(x, y, S.INK_DOT, record=False)
    check(fr.buf == b"\xff" * len(fr.buf) or not R.T.DOT_HERC[S.INK_DOT],
          "RED ARM unseen: a DOT-colour pip shows on a lit 1bpp hull")


def hits(rec=None, **knobs):
    """-> (bolt shots, bolt hits) the PERSON lands over FIGHTS, the SAKER's
    record with `rec` over it (SAKER80 by default)."""
    import rrship
    wr = rrship.WEAPONS[rrship.W_SAKER]["rec"]
    keep = dict(wr)
    wr.update(SAKER80 if rec is None else rec)
    try:
        return _hits(**knobs)
    finally:
        wr.clear()
        wr.update(keep)


def _hits(**knobs):
    import rrship
    old = dict((k, getattr(S, k)) for k in knobs)
    got = {"h": 0}
    bh = S.bolt_hit

    def wrap(st, b, *a):
        r = bh(st, b, *a)
        if r and not b.flags & (S.FK_ENEMY | S.FK_MSL | S.FK_DECOY | S.FK_FLARE):
            got["h"] += 1
        return r
    S.bolt_hit = wrap
    for k, v in knobs.items():
        setattr(S, k, v)
    shots = 0
    try:
        for en, tier, seed in FIGHTS:
            st = S._new_player(S._ttk_rec("CORSAIR", rrship.W_SAKER, 0), seed)
            d = S.draw(st)
            S.spawn_end(st, S.SHIP_NAMES.index(en), S.ENEMY_SHIPS[en]["profile"],
                        ((d - 128) * 12, ((d & 15) - 8) * 40, 4000), tier)
            S.take_spawn(st)
            pilot = S.Person()
            for _ in range(S.TTK_CAP):
                if st.result:
                    break
                S.tick(st, pilot(st))
                shots += bool(st.events & S.EV_P_BOLT)
    finally:
        S.bolt_hit = bh
        for k, v in old.items():
            setattr(S, k, v)
    return shots, got["h"]


def main():
    ok, n = geometry()
    check(n >= GEOMS * 3 // 4 and ok >= PASS * n,
          "the pip within the hit radius of the intercept in %d of %d" % (ok, n))
    print("t_regulus_pip: the pip on the intercept in %d of %d geometries" % (ok, n))
    rok, rn = geometry(lead=False)      # RED: the pip on the ship
    check(rok < 0.5 * rn, "RED ARM unseen: the pip with no lead still on the intercept "
          "in %d of %d" % (rok, rn))
    guards()
    packet()
    rates = {}
    for name, kn in (("pip", {}), ("eye", {"PERSON_PIP": False}),
                     ("before", {"PERSON_PIP": False, "PERSON_EYE": 0})):
        sh, h = hits(**kn)
        rates[name] = h / max(1, sh)
        print("t_regulus_pip: the PERSON (%s) lands %d of %d bolts, %.1f%%"
              % (name, h, sh, 100.0 * rates[name]))
    check(rates["pip"] > rates["eye"] > rates["before"],
          "the PERSON's bolts: pip %.3f, by eye %.3f, before %.3f - not in that order"
          % (rates["pip"], rates["eye"], rates["before"]))
    r81 = {}
    for name, kn in (("pip", {}), ("before", {"PERSON_PIP": False, "PERSON_EYE": 0})):
        sh, h = hits(rec={}, **kn)
        r81[name] = h / max(1, sh)
    print("t_regulus_pip: RR_SIMVER 81's SAKER: the pip %.1f%%, no lead %.1f%%"
          % (100.0 * r81["pip"], 100.0 * r81["before"]))
    check(r81["pip"] > r81["before"], "the fast SAKER: the pip %.3f not over no lead %.3f"
          % (r81["pip"], r81["before"]))
    if FAILS:
        print("t_regulus_pip: %d FAILED" % len(FAILS))
        return 1
    print("t_regulus_pip: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
