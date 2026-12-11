#!/usr/bin/env python3
"""t_regulus_genmod - Regulus Run's SYSTEM GENERATOR as ASSEMBLED in NAV
(apps/regulus/rrgen.inc in a private tree's rrnav.bin) equals the reference,
`rrgal.generate`, BYTE FOR BYTE, on an 8086 emulated by unicorn
(docs/REGULUS-SPEC.md 18.3, 18.4, 18.8.1's last row, 18.15
`regulus-gen-exact`).

Host only, no MartyPC. NAV is a flat real-mode module (t_regulus_navmod's
harness): this row lays it at a paragraph with a STATE of its own and calls
its SELFTEST verb, which is the generator's host door (AX = the seed, DL = the
tier -> RRST_SYS), for

  * every tier, SEEDS seeds a tier (`s * 331 + 7` and a hashed spread), and
    1234h at tier 1 (KATAKOS, the spec's example head, GENVER 9) - each 512-byte RRST_SYS
    against `rrgal.system_bytes(generate(context(seed, tier)))`, the bytes
    past the record zero;
  * the seeds that need a second attempt and more (the refusal path), and
    the FALLBACK (tier 7's worst; any seed whose eight attempts are refused -
    found by the reference, `rrgal.generate`'s `tries`);
  * the INSTRUCTIONS each generation runs (unicorn's count), the worst and
    the mean, printed beside rrgal's predicted cycles for the same seed;
  * INIT with RRSNF_GEN | RRSNF_SYS | RRSNF_NEW and RRSN_SYSSEED 1234h, then
    one TICK: RRST_SYS is KATAKOS's (the door's path, 18.3), and with
    RRSNF_GEN clear THE REGULUS SYSTEM standalone (rrgal.regulus_context,
    REGULUS-SPEC 18.26.5), byte for byte;
  * THE REGULUS BODY's panels (18.26.3): its star's scan and LASTPORT's hail
    are the AUTHORED rows, its gate is expanded as rrgal.expand makes it;
  * RED ARM: the same module with one byte of a rule table changed (TIERS'
    tier-1 planet count, as `rrgal.py --emit` wrote it) must DIFFER from the
    reference - the row can fail.

    python3 tests/unit/t_regulus_genmod.py [--seeds N]
"""
import os
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from harness import check, done                             # noqa: E402
import rrgal as G                                           # noqa: E402
import rrnav as N                                           # noqa: E402
import rrnavx                                               # noqa: E402
import rrprobe                                              # noqa: E402
import rrtext as rrtextk                                    # noqa: E402
from rrnav import priced                                    # noqa: E402
from unicorn import Uc, UC_ARCH_X86, UC_MODE_16, UC_HOOK_INTR, UC_HOOK_CODE  # noqa: E402
from unicorn.x86_const import (UC_X86_REG_AX, UC_X86_REG_CS, UC_X86_REG_EFLAGS,  # noqa: E402
                               UC_X86_REG_DS, UC_X86_REG_DX, UC_X86_REG_ES,
                               UC_X86_REG_IP, UC_X86_REG_SP, UC_X86_REG_SS)

K = rrprobe.K
MOD, STATE, SCENE, SPINE, STK = 0x1000, 0x3000, 0x5000, 0x6000, 0x7000
SYS = K["RRST_SYS"]
SEEDS = 256                     # a tier: 2,048 seeds and the extra ones
XSEEDS = 200                    # SETUP's seeds the expander is run on


class Nav(object):
    def __init__(self, img):
        self.mu = mu = Uc(UC_ARCH_X86, UC_MODE_16)
        mu.mem_map(0, 1 << 20)
        bss = struct.unpack_from("<H", img, K["RRH_BSS"])[0]
        mu.mem_write(MOD << 4, img + bytes(bss + 64))
        ctx = struct.unpack_from("<H", img, K["RRH_CTX"])[0]
        self.verbs = [struct.unpack_from("<H", img, K["RRH_VERBS"] + 2 * v)[0]
                      for v in range(img[K["RRH_NVERBS"]])]
        c = (MOD << 4) + ctx
        mu.mem_write(c, struct.pack("<HHHHHHHH", STATE, SCENE, 0, 0, 0, 0, SPINE, SPINE))
        g = bytearray(K["RRG_SIZE"])
        g[K["RRG_MODE"]] = 4
        g[K["RRG_FMT"]] = 2
        for name, v in (("RRG_VW", 256), ("RRG_VH", 128), ("RRG_FX", 256), ("RRG_FY", 213)):
            struct.pack_into("<H", g, K[name], v)
        mu.mem_write(c + K["RRC_GEOM"], bytes(g))
        mu.mem_write(SPINE << 4, bytes([0xCD, 0x80, 0xCA, 0x02, 0x00]))
        mu.mem_write((SPINE << 4) + 0x10, bytes([0x90]))
        mu.hook_add(UC_HOOK_INTR, self._svc)
        self.n = 0
        self.counting = False
        mu.hook_add(UC_HOOK_CODE, self._count)

    @staticmethod
    def _svc(uc, n, ud):
        """every service answers AX 0; RRSV_RUNRAM CF=1 - no RUN'S RAM here
        (23.14.1), so NAV's encounters and the missions' log stand down
        instead of writing through whatever ES the call left"""
        if uc.reg_read(UC_X86_REG_AX) >> 8 == K["RRSV_RUNRAM"]:
            uc.reg_write(UC_X86_REG_EFLAGS, uc.reg_read(UC_X86_REG_EFLAGS) | 1)
        uc.reg_write(UC_X86_REG_AX, 0)

    def _count(self, uc, addr, size, ud):
        self.n += 1

    def call(self, verb, ax=0, dx=0):
        mu = self.mu
        mu.reg_write(UC_X86_REG_SS, STK)
        mu.reg_write(UC_X86_REG_SP, 0xFFF0 - 4)
        mu.mem_write((STK << 4) + 0xFFF0 - 4, struct.pack("<HH", 0x10, SPINE))
        for r, v in ((UC_X86_REG_CS, MOD), (UC_X86_REG_DS, MOD), (UC_X86_REG_ES, 0),
                     (UC_X86_REG_AX, ax), (UC_X86_REG_DX, dx),
                     (UC_X86_REG_IP, self.verbs[verb])):
            mu.reg_write(r, v)
        self.n = 0
        mu.emu_start((MOD << 4) + self.verbs[verb], (SPINE << 4) + 0x10, count=50000000)
        return self.n

    def gen(self, seed, tier):
        """-> (RRST_SYS's 512 bytes, instructions)"""
        n = self.call(K["RRV_SELFTEST"], seed, tier)
        return bytes(self.mu.mem_read((STATE << 4) + SYS, 512)), n

    def poke(self, off, b):
        self.mu.mem_write((STATE << 4) + off, bytes(b))


MODELS = 0x8000
NAVSEG = 0x9000


class Scr(Nav):
    """SCR (NAV's screens, slot M3) on the same harness, with a MODELS of its
    own holding the TEXT part: its SELFTEST verb is the EXPANDER's door
    (BL = TK_POI or TK_HAIL, BH = a POI of the record in STATE)."""
    def __init__(self, img, text, build=None):
        Nav.__init__(self, img)
        # NAV beside it: SCR far-calls NAV's exports (REGULUS-SPEC 17.21.1)
        build = build or os.path.join(ROOT, "build")
        rrnavx.link(self.mu.mem_write, img, MOD, NAVSEG, build,
                    os.path.join(build, "rrscr.lst"))
        ctx = struct.unpack_from("<H", img, K["RRH_CTX"])[0]
        self.mu.mem_write((MOD << 4) + ctx + K["RRC_MODELS"], struct.pack("<H", MODELS))
        self.mu.mem_write(MODELS << 4, text)

    def entry(self, rec, kind, poi):
        """-> the entry's bytes (192 at most), or None (CF=1)"""
        self.mu.mem_write((STATE << 4) + SYS, rec + bytes(512 - len(rec)))
        mu = self.mu
        from unicorn.x86_const import UC_X86_REG_BX, UC_X86_REG_FLAGS
        mu.reg_write(UC_X86_REG_BX, kind | (poi << 8))
        mu.reg_write(UC_X86_REG_SS, STK)
        mu.reg_write(UC_X86_REG_SP, 0xFFF0 - 4)
        mu.mem_write((STK << 4) + 0xFFF0 - 4, struct.pack("<HH", 0x10, SPINE))
        for r, v in ((UC_X86_REG_CS, MOD), (UC_X86_REG_DS, MOD), (UC_X86_REG_ES, 0),
                     (UC_X86_REG_IP, self.verbs[K["RRV_SELFTEST"]])):
            mu.reg_write(r, v)
        mu.emu_start((MOD << 4) + self.verbs[K["RRV_SELFTEST"]], (SPINE << 4) + 0x10, count=5000000)
        if mu.reg_read(UC_X86_REG_FLAGS) & 1:
            return None
        at = mu.reg_read(UC_X86_REG_AX)
        return bytes(mu.mem_read((MODELS << 4) + at, 192))


def expander(img, text, seeds, build=None):
    """The guest's expander against rrgal.expand: every POI's scan and every
    station's hail of each seed's system, and a hail asked of a POI that is
    no station refused -> (what differs, entries compared)"""
    scr = Scr(img, text, build)
    scr.call(K["RRV_INIT"])
    bad, n = [], 0
    for seed in seeds:
        sy = G.generate(G.context(seed))
        rec = G.system_bytes(sy)
        for i, q in enumerate(sy["pois"]):
            for kind, hail in ((rrtextk.TK_POI, False), (rrtextk.TK_HAIL, True)):
                got = scr.entry(rec, kind, i)
                if hail and q["kind"] != N.K_STATION:
                    if got is not None:
                        bad.append("seed %04X POI %d: a hail for a %d" % (seed, i, q["kind"]))
                    continue
                w = G.expand(sy, i, hail=hail)
                n += 1
                if got is None or got[:len(w)] != w:
                    k = next((j for j in range(len(w)) if got is None or got[j] != w[j]), 0)
                    bad.append("seed %04X POI %d %s: byte %d guest %s rrgal %s" % (
                        seed, i, "hail" if hail else "scan", k,
                        got[k:k + 12].hex() if got else None, w[k:k + 12].hex()))
            if len(bad) >= 5:
                return bad, n
    return bad, n


def want(seed, tier):
    sy, cyc = priced(G.generate, G.context(seed, tier=tier))
    return G.system_bytes(sy), sy["tries"], cyc


def compare(nav, seed, tier):
    """-> (None or what differs, instructions, rrgal's cycles, tries)"""
    got, n = nav.gen(seed, tier)
    w, tries, cyc = want(seed, tier)
    if got[:len(w)] != w or any(got[len(w):]):
        k = next((i for i in range(len(w)) if got[i] != w[i]), len(w))
        return ("seed %04X tier %d: byte %d (of %d) guest %s rrgal %s"
                % (seed, tier, k, len(w), got[k:k + 8].hex(), w[k:k + 8].hex())), n, cyc, tries
    return None, n, cyc, tries


def seedlist(nseeds):
    out = []
    for tier in range(len(G.TIERS)):
        for s in range(nseeds):
            sd = (s * 331 + 7) & 0xFFFF if s % 2 == 0 else (s * 2654435761 >> 7) & 0xFFFF
            out.append((sd, tier))
    out.append((0x1234, 1))
    out.append((0, 1))
    out.append((0xFFFF, 1))
    return out


def run(img, nseeds, quiet=False):
    nav = Nav(img)
    nav.call(K["RRV_INIT"])
    bad, stats = [], dict(n=0, tries={}, ins=[], worst=None)
    for seed, tier in seedlist(nseeds):
        why, n, cyc, tries = compare(nav, seed, tier)
        stats["n"] += 1
        stats["tries"][tries] = stats["tries"].get(tries, 0) + 1
        stats["ins"].append((n, cyc, seed, tier))
        if why:
            bad.append(why)
            if len(bad) >= 5:
                break
    return bad, stats


# The refusal path's deepest seeds. Every seed of every tier was generated by
# rrgal.py (8 x 65,536): none falls back (attempt 9), the most attempts any
# takes is 5, and these are all seeds of 5 plus two of 4 per tier (GENVER 9,
# 2026-12-09, where the standalone star's name left the stream: 4 seeds of
# 5 - tiers 0, 1, 3 and 5 - and 74 of 4).
RG_TRY_OFF = 260                        # rrgen.inc: RG_TRY equ NP + 260
HARD = [(28055, 0), (8077, 1), (17243, 3), (7369, 5),
        (4129, 0), (10754, 0), (47, 1), (3365, 1), (3176, 2), (8796, 2), (24337, 3),
        (31919, 3), (5854, 4), (15325, 4), (20660, 5), (28759, 5), (19722, 6),
        (20585, 6), (8602, 7), (13653, 7)]


def main():
    nseeds = SEEDS
    if "--seeds" in sys.argv:
        nseeds = int(sys.argv[sys.argv.index("--seeds") + 1])
    import os88build
    t = os88build.tree(targets=("regulus.o88",))
    img = open(os.path.join(t.dir, "rrnav.bin"), "rb").read()
    check(img[:4] == b"RRM1" and img[K["RRH_ID"]] == K["RRM_NAV"],
          "rrnav.bin is a module image, id RRM_NAV", "REGULUS-SPEC 7.1")
    t0 = time.time()
    bad, st = run(img, nseeds)
    check(not bad, "%d generations (%d seeds a tier, every tier, and 1234h, 0, FFFFh): "
          "NAV's RRST_SYS equals rrgal.py emit byte for byte" % (st["n"], nseeds),
          "REGULUS-SPEC 18.3: " + "; ".join(bad))
    # the refusal path and the fallback, wherever the reference finds them
    nav = Nav(img)
    nav.call(K["RRV_INIT"])
    hard = [(sd, tier, want(sd, tier)[1]) for sd, tier in HARD]
    worst_tries = max(tr for _, _, tr in hard)
    hb = [compare(nav, sd, tier)[0] for sd, tier, _ in hard]
    hb = [b for b in hb if b]
    check(not hb and worst_tries == 5, "the refusal path: %d seeds of 4 to %d attempts (the most any "
          "seed takes) equal the reference" % (len(hard), worst_tries), "; ".join(hb))
    st["tries"]["hard"] = worst_tries
    # THE FALLBACK (attempt MAX_TRIES + 1) is in no seed's path at 8: lower the
    # limit to 1 in the image (the one `cmp byte [RG_TRY], RG_MAX_TRIES`) and
    # in the reference alike, and every HARD seed (4+ attempts) falls back
    pat = bytes([0x80, 0x3E]) + b"??" + bytes([G.MAX_TRIES])
    lim = [i for i in range(len(img) - 5) if img[i:i + 2] == pat[:2] and img[i + 4] == G.MAX_TRIES
           and img[i + 2:i + 4] == struct.pack("<H", K["RRST_NPRIV"] + RG_TRY_OFF)]
    check(len(lim) == 1, "the attempt limit's compare is in rrnav.bin once", "the fallback arm patches nothing")
    if len(lim) == 1:
        fb = bytearray(img)
        fb[lim[0] + 4] = 1
        nav = Nav(bytes(fb))
        nav.call(K["RRV_INIT"])
        keep, G.MAX_TRIES = G.MAX_TRIES, 1
        try:
            fbad = [compare(nav, sd, tier)[0] for sd, tier in HARD]
        finally:
            G.MAX_TRIES = keep
        fbad = [b for b in fbad if b]
        check(not fbad, "the FALLBACK layout (limit lowered to 1 in both): %d seeds equal the "
              "reference" % len(HARD), "; ".join(fbad))
    # cost: unicorn's instruction count, against rrgal's predicted cycles
    ins = sorted(st["ins"])
    wn = ins[-1]
    mean = sum(i[0] for i in ins) // len(ins)
    cw = max(st["ins"], key=lambda i: i[1])
    print("t_regulus_genmod: instructions a generation: mean %d, worst %d (seed %04X tier %d, "
          "rrgal predicts %d cycles); rrgal's worst here %d cycles (seed %04X tier %d) runs %d "
          "instructions; attempts %r"
          % (mean, wn[0], wn[2], wn[3], wn[1], cw[1], cw[2], cw[3], cw[0], st["tries"]))
    # the door's path: INIT and the first TICK with RRSNF_GEN
    nav = Nav(img)
    sc = K["RRST_SCEN"]
    fl = K["RRSNF_SET"] | K["RRSNF_NEW"] | K["RRSNF_SYS"]
    nav.poke(sc + K["RRSN_FLAGS"], [fl | K["RRSNF_GEN"]])
    nav.poke(sc + K["RRSN_SYSSEED"], struct.pack("<H", 0x1234))
    nav.call(K["RRV_INIT"])
    a = bytes(nav.mu.mem_read((STATE << 4) + SYS, 512))
    nav.poke(SYS, bytes(512))
    nav.call(K["RRV_M_TICK"], 0)
    b = bytes(nav.mu.mem_read((STATE << 4) + SYS, 512))
    w = G.system_bytes(G.generate(G.context(0x1234)))
    check(a[:len(w)] == w and b[:len(w)] == w and w[:16].hex(" ") ==
          "52 53 01 0b 05 01 00 12 00 %02x 34 12 00 01 00 00" % G.GENVER,
          "INIT and the first TICK with RRSNF_GEN generate seed 1234h (KATAKOS) into RRST_SYS",
          "REGULUS-SPEC 18.3's 'where it runs'")
    nav = Nav(img)
    nav.poke(sc + K["RRSN_FLAGS"], [fl])
    nav.call(K["RRV_INIT"])
    reg = G.generate(G.regulus_context())
    kb = G.system_bytes(reg)
    got = bytes(nav.mu.mem_read((STATE << 4) + SYS, 512))
    check(got[:len(kb)] == kb and not any(got[len(kb):]) and G.setup_name(0x1234) == "KATAKOS"
          and reg["pois"][0]["form"] == N.FORM_DYSON,
          "with RRSNF_GEN clear INIT makes THE REGULUS SYSTEM (seed %04X, tier 7, THE ORG: "
          "the body round its gates) byte for byte" % N.REG_SEED,
          "REGULUS-SPEC 18.26.5: SETUP's REGULUS")
    # SETUP's SKIRMISH (RR_ABI 162, REGULUS-SPEC 18.26.5): RRSNF_SKIRM - INIT
    # places the player in OPEN SPACE at rrnav.skirm_place(record, the
    # scenario's seed), in REGULUS and in the generated system, the NAV block
    # rrnav.nav_skirm's byte for byte
    nvo, nvn = K["RRST_NAV"], N.nav_block_layout()[1]
    sk_bad, sk_ps = [], set()
    for gen in (0, 1):
        sy = G.generate(G.context(0x1234) if gen else G.regulus_context())
        for seed in (1, 2, 0x55AA, 0x8000, 0xBEEF, 0xFFFF, 0x1234, 0x0F0F):
            nav = Nav(img)
            nav.poke(sc + K["RRSN_FLAGS"], [fl | K["RRSNF_SKIRM"] | (K["RRSNF_GEN"] if gen else 0)])
            nav.poke(sc + K["RRSN_SYSSEED"], struct.pack("<H", 0x1234))
            nav.poke(sc + K["RRSN_SEED"], struct.pack("<H", seed))
            nav.call(K["RRV_INIT"])
            got = bytes(nav.mu.mem_read((STATE << 4) + nvo, nvn))
            wsk = bytes(N.nav_skirm(sy, seed))
            P = N.skirm_place(sy, seed)
            sk_ps.add((gen, P))
            inbody = any(N.is_body(b) and abs(P[0] - b['x']) <= 2 * b['r'] + N.SKIRM_MARGIN
                         and abs(P[1] - b['y']) <= 2 * b['r'] + N.SKIRM_MARGIN for b in sy['pois'])
            if got != wsk or inbody or P in [N.ppos(q) for q in sy['pois']]:
                sk_bad.append("%s seed %04X: P %r%s%s" % ("GEN" if gen else "REGULUS", seed, P,
                              "" if got == wsk else " (the block differs at %d)"
                              % next(i for i in range(nvn) if got[i] != wsk[i]),
                              " IN A BODY" if inbody else ""))
    check(not sk_bad and len(sk_ps) == 16,
          "RRSNF_SKIRM: INIT places the player in open space at rrnav.skirm_place - "
          "16 seeds over REGULUS and the generated system, 16 places, none at a POI or in a "
          "body's box, the NAV block rrnav.nav_skirm's byte for byte",
          "REGULUS-SPEC 18.26.5: " + "; ".join(sk_bad))
    # RED ARM: tier 1's planet count (TIERS row 1, 'pl' lo) doctored in the image
    row = bytes([3, 5, 2, 3, 192, 128, 160, 64, 18, 90, 48, 0, 6, 1])
    at = img.find(row)
    check(at > 0 and img.count(row) == 1, "TIERS' tier-1 row is in rrnav.bin once",
          "the red arm below would patch nothing")
    if at > 0:
        red = bytearray(img)
        red[at + 1] = 4                         # planets 3..4, not 3..5
        rb, _ = run(bytes(red), 8)
        check(rb, "RED ARM: a doctored rule table DIFFERS from the reference",
              "if not, this row compares nothing")
        if rb:
            print("t_regulus_genmod: red arm: %s" % rb[0])
    # RED ARM (GENVER 2, 18.7): the station-by-word table doctored - every
    # station's model is its word's, so a swapped row must show
    srow = bytes(G.STATION_MODEL) + bytes(G.FACTION_STATION)
    at = img.find(srow)
    check(at > 0 and img.count(srow) == 1, "STATION_MODEL and FACTION_STATION are in "
          "rrnav.bin once", "the station-model red arm would patch nothing")
    if at > 0:
        red = bytearray(img)
        for k in range(len(G.STATION_MODEL)):   # every word's model the next role's
            red[at + k] = G.STATION_MODEL[(k + 1) % len(G.STATION_MODEL)]
        rb, _ = run(bytes(red), 8)
        check(rb, "RED ARM: a doctored station-model table DIFFERS from the reference",
              "if not, no compared system's station models are checked")
        if rb:
            print("t_regulus_genmod: red arm (station models): %s" % rb[0])
    # THE EXPANDER (18.9): SCR's, against rrgal.expand, scans and hails
    simg = open(os.path.join(t.dir, "rrscr.bin"), "rb").read()
    text = open(os.path.join(t.dir, "rrgen", "rrtext.bin"), "rb").read()
    xs = [(s * 331 + 7) & 0xFFFF for s in range(XSEEDS)] + [0x1234, 0xF2F4, 0, 0xFFFF]
    xb, xn = expander(simg, text, xs, t.dir)
    check(not xb, "the EXPANDER: %d entries of %d systems (every POI's scan, every "
          "station's hail) equal rrgal.expand byte for byte" % (xn, len(xs)),
          "REGULUS-SPEC 18.9: " + "; ".join(xb))
    scr = Scr(simg, text, t.dir)
    scr.call(K["RRV_INIT"])
    import rrtext
    ents = list(rrtext.load())
    ke = scr.entry(kb, rrtextk.TK_POI, 0)
    kw = rrtext.entry(next(e for e in ents if e["type"] == "scan" and e["name"] == "REGULUS"))
    lp = next(i for i, q in enumerate(reg["pois"]) if q["name"] == "LASTPORT")
    he = scr.entry(kb, rrtextk.TK_HAIL, lp)
    hw = rrtext.entry(next(e for e in ents if e["type"] == "comm" and e["name"] == "LASTPORT_HAIL"))
    gi = N.REG_N                                # the first gate: after the body
    ge = scr.entry(kb, rrtextk.TK_POI, gi)
    gw = G.expand(reg, gi)
    kw, hw = kw[:192], hw[:192]                 # (scr.entry reads 192 bytes of an entry)
    check(ke is not None and ke[:len(kw)] == kw and he is not None and he[:len(hw)] == hw
          and reg["pois"][gi]["kind"] == N.K_GATE and ge is not None and ge[:len(gw)] == gw,
          "THE REGULUS BODY: its star's scan and LASTPORT's hail are their AUTHORED rows, "
          "its gate (%s) the template's as rrgal.expand makes it" % reg["pois"][gi]["name"],
          "REGULUS-SPEC 18.26.3")
    rb = bytearray(kb)                          # RED ARM: the star's form not the DYSON,
    rb[16 + 15] = 0                             # and its scan is a template's
    re_ = scr.entry(bytes(rb), rrtextk.TK_POI, 0)
    check(re_ is not None and re_[:len(kw)] != kw, "RED ARM: a record whose star is no "
          "DYSON gets no authored row", "nv_tfind's Regulus test compares nothing")
    tpl = next(b for k, i, b in G.template_rows() if i == 4)      # SUN's first
    at = text.find(tpl)
    if check(at > 0, "the SUN's first template is in the TEXT part", "red arm"):
        red = bytearray(text)
        red[at + len(tpl) - 6] ^= 0x01          # a letter of its paragraph
        rb, _ = expander(simg, bytes(red), xs[:40])
        check(rb, "RED ARM: a doctored template DIFFERS from rrgal.expand",
              "if not, the expander row compares nothing")
    print("t_regulus_genmod: %d generations compared, %d entries expanded, in %.0f s"
          % (st["n"], xn, time.time() - t0))
    done("t_regulus_genmod")


if __name__ == "__main__":
    main()
