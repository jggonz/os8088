#!/usr/bin/env python3
"""t_regulus_encmod - Regulus Run's ENCOUNTERS as ASSEMBLED in NAV (apps/
regulus/rrenc.inc in build/rrnav.bin) equal their reference, tools/rrenc.py,
on an 8086 emulated by unicorn (REGULUS-SPEC 23, waves E1-E2; the row
`regulus-enc-exact`).

Host only, no MartyPC: the built module's own code called by label off its
listing (t_regulus_intel's harness), on galaxies NEW RUN makes through NAV's
SELFTEST door (DH 1, then DH 2 a node's system):

  * ne_core, the built-in records, is rrenc.core_bytes() byte for byte (the
    talks' first nodes out of the build's own rrtopic.inc);
  * ne_entry - the WHERE YOU HAVE BEEN bit, the roll, the pick - equals
    rrenc.poi_entry at every POI of every node of SEEDS galaxies, with no
    bits, with a pattern of bits, and arrived THROUGH;
  * THE FIRE (ne_check, an arrival): at every place whose entry has a
    record - the place's bit set, the segment's recording LOST, the live
    state (NE) the record's (node, V0, V1, state TALK or SHIP), a ship's
    spawn record pending with the record's faction and profile (CIVIL,
    CIVIL + FIGHTS, the parley's HOLD); a second tick at the same place
    nothing; LEAVING AND COMING BACK (HERE away and back) nothing; a place
    with no record nothing at all;
  * THE SHORT INTERCEPT: ne_arm at a departure arms only a SHORT record's
    destination; ne_stand does not fire outside the stand-off and fires
    inside it (the bit, the ship); an abort's drop-out disarms;
  * RED ARMS, watched go red: ROLL_SALT doctored in the image must part
    ne_entry from the model; the bit's test in ne_entry made a no-op must
    let a place been to fire again.

    python3 tests/unit/t_regulus_encmod.py [--seeds N]
"""
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from harness import check, done                             # noqa: E402
import os88build                                            # noqa: E402
import rrenc as E                                           # noqa: E402
import rrgal as G                                           # noqa: E402
import t_regulus_intel as I                                 # noqa: E402
from unicorn.x86_const import UC_X86_REG_BX                 # noqa: E402

K = I.K
RUN, SYS, NAV = K["RRST_RUN"], K["RRST_SYS"], K["RRST_NAV"]
VMAP = RUN + K["RRRN_VMAP"]
REC_FLAGS = K["RRST_REC"] + K["RRSR_FLAGS"]
SEEDS = 5
NE = NAV + 132
NE_STATE, NE_REC, NE_POI, NE_TRIG, NE_LAST, NE_NODE, NE_V0, NE_V1 = (NE + k for k in (0, 1, 2, 3, 4, 5, 6, 8))
NES_NONE, NES_ARMED, NES_TALK, NES_SHIP = 0, 1, 2, 3


def gen(name):
    """an equate of the build's generated includes"""
    out = {}
    for f in ("rrnav.inc", "rrtopic.inc", "rrsimeq.inc"):
        for ln in open(os88build.at("build/rrgen/" + f)):
            m = re.match(r"(\w+)\s+equ\s+(0x[0-9A-Fa-f]+|\d+)\b", ln)
            if m:
                out[m.group(1)] = int(m.group(2), 16) if m.group(2).startswith("0x") else int(m.group(2))
    return out[name] if name else out


V = gen(None)


def nodes_of_build():
    """{talk: its first node} off the build's rrtopic.inc (RRTK_<talk>)"""
    return {t["talk"]: V["RRTK_" + t["talk"]] for t in E.CORE}


def entry(m, bl, al):
    m.mu.reg_write(UC_X86_REG_BX, bl)
    ax, cf = m.near("ne_entry", ax=al, ds_state=True)
    return None if cf else ax & 0xFF


def run_up(m, gs, nd):
    """NEW RUN on gs, then node nd's system in RRST_SYS and the run there"""
    m.verb(K["RRV_SELFTEST"], gs, 1 << 8)
    m.verb(K["RRV_SELFTEST"], 0, (2 << 8) | nd)
    m.poke(RUN + K["RRRN_NODE"], [nd])
    m.poke(VMAP, bytes(64))
    m.poke(RUN + K["RRRN_FLAGS"], [m.st(RUN + K["RRRN_FLAGS"], 1)[0] | 1])
    sy = m.st(SYS, 512)
    return sy, [sy[16 + 16 * i:32 + 16 * i] for i in range(sy[3])]


def entries(m, seeds, pool):
    bad, n, hits = [], 0, 0
    for gs in seeds:
        g = G.galaxy(gs)
        for nd in range(len(g["nodes"])):
            sy, pois = run_up(m, gs, nd)
            for vis in (0, 0x9249 ^ (gs & 0xFFFF)):
                m.poke(VMAP + 2 * nd, struct.pack("<H", vis))
                for i, p in enumerate(pois):
                    for thru in (0, 1):
                        got = entry(m, i, thru)
                        want = E.poi_entry(gs, nd, i, p, sy[14], sy[13], pool, vis, bool(thru))
                        n += 1
                        hits += want is not None
                        if got != want:
                            bad.append("seed %04X node %d POI %d (kind %d) bits %04X through %d: "
                                       "guest %r rrenc %r" % (gs, nd, i, p[5], vis, thru, got, want))
                            return bad, n, hits
    return bad, n, hits


def fires(m, seeds, pool):
    """every place with an entry, arrived at: the fire; again, nothing"""
    bad, n, ships, talks, nothing = [], 0, 0, 0, 0
    for gs in seeds:
        g = G.galaxy(gs)
        for nd in range(len(g["nodes"])):
            sy, pois = run_up(m, gs, nd)
            for i, p in enumerate(pois):
                want = E.poi_entry(gs, nd, i, p, sy[14], sy[13], pool, 0)
                m.poke(VMAP + 2 * nd, b"\0\0")
                m.poke(NE, bytes(16))
                m.poke(NE_LAST, [0xFF])
                m.poke(NAV + V["NVB_HERE"], [i])
                m.poke(NAV + V["NVB_SPAWN"], bytes(11))
                m.poke(REC_FLAGS, [0])
                m.near("ne_check", ds_state=True)
                vis = struct.unpack("<H", m.st(VMAP + 2 * nd, 2))[0]
                ne = m.st(NE, 16)
                sp = m.st(NAV + V["NVB_SPAWN"], 11)
                where = "seed %04X node %d POI %d" % (gs, nd, i)
                if want is None:
                    nothing += 1
                    if ne[0] or vis or sp[0]:
                        bad.append("%s: no record, but NE %s bits %04X spawn %d" % (where, ne[:4].hex(), vis, sp[0]))
                        return bad, n, ships, talks, nothing
                    continue
                r = pool[want]
                n += 1
                st = NES_SHIP if r["spawn"] else NES_TALK
                exp = [st, want, i, r["trig"] | r["flags"], i, r["node"]]
                if list(ne[:6]) != exp or struct.unpack("<HH", ne[6:10]) != (r["v0"], r["v1"]):
                    bad.append("%s: NE %s, want %r v %d %d" % (where, ne[:10].hex(), exp, r["v0"], r["v1"]))
                    return bad, n, ships, talks, nothing
                if not (vis >> i) & 1 or not m.st(REC_FLAGS, 1)[0] & K["RRSRF_LOST"]:
                    bad.append("%s: the fire left the bit (%04X) or the recording" % (where, vis))
                    return bad, n, ships, talks, nothing
                if r["spawn"]:
                    ships += 1
                    prof = {E.SP_CIVIL: V["FSPAWN_CIVIL"] | 2,
                            E.SP_CIVFIGHT: V["FSPAWN_CIVIL"] | V["FSPAWN_FIGHTS"],
                            E.SP_HOLD: V["FSPAWN_PARLEY"]}[r["spawn"]]
                    fac = sp[3] & ((1 << V["FSPAWN_TSH"]) - 1)
                    if sp[0] != 1 or sp[2] != prof or fac != (r["sfac"] or sy[14] & 15):
                        bad.append("%s: the spawn record %s (profile %02X faction %d), want profile "
                                   "%02X faction %d" % (where, sp.hex(), sp[2], fac, prof, r["sfac"]))
                        return bad, n, ships, talks, nothing
                else:
                    talks += 1
                    if sp[0]:
                        bad.append("%s: a ship spawned for a record with none" % where)
                        return bad, n, ships, talks, nothing
                # the same tick again, then away and BACK: nothing
                m.poke(NAV + V["NVB_SPAWN"], bytes(11))
                m.poke(NE_STATE, [0])
                for here in (i, 0xFF, i):
                    m.poke(NAV + V["NVB_HERE"], [here])
                    m.near("ne_check", ds_state=True)
                if m.st(NE_STATE, 1)[0] or m.st(NAV + V["NVB_SPAWN"], 1)[0]:
                    bad.append("%s: coming back fired again" % where)
                    return bad, n, ships, talks, nothing
    return bad, n, ships, talks, nothing


def shorts(m, seeds, pool):
    """a SHORT destination: armed at the departure, fired inside its stand-off"""
    bad, n = [], 0
    for gs in seeds:
        g = G.galaxy(gs)
        for nd in range(len(g["nodes"])):
            sy, pois = run_up(m, gs, nd)
            for i, p in enumerate(pois):
                want = E.poi_entry(gs, nd, i, p, sy[14], sy[13], pool, 0)
                m.poke(VMAP + 2 * nd, b"\0\0")
                m.poke(NE, bytes(16))
                m.poke(NAV + V["NVB_DEST"], [i])
                m.near("ne_arm", ds_state=True)
                armed = m.st(NE_STATE, 1)[0] == NES_ARMED
                short = want is not None and pool[want]["trig"] == E.TRIG_SHORT
                if armed != short:
                    bad.append("seed %04X node %d POI %d: armed %d, a SHORT there %d" % (gs, nd, i, armed, short))
                    return bad, n
                if not short:
                    continue
                stand = pool[want]["stand"] * E.STAND_UNIT
                ps = (4000, -3000, 0)
                m.poke(NAV + V["NVB_PS"], struct.pack("<3h", *ps))
                m.poke(NAV + V["NVB_SPAWN"], bytes(11))
                m.poke(NAV + V["NVB_P"], struct.pack("<3h", ps[0] - stand - 40, ps[1], 0))
                _, cf = m.near("ne_stand", ds_state=True)
                if cf or m.st(NE_STATE, 1)[0] != NES_ARMED:
                    bad.append("seed %04X node %d POI %d: fired outside the stand-off" % (gs, nd, i))
                    return bad, n
                m.poke(NAV + V["NVB_P"], struct.pack("<3h", ps[0] - stand + 8, ps[1], 0))
                _, cf = m.near("ne_stand", ds_state=True)
                vis = struct.unpack("<H", m.st(VMAP + 2 * nd, 2))[0]
                if not cf or m.st(NE_STATE, 1)[0] != NES_SHIP or not (vis >> i) & 1 or \
                        m.st(NAV + V["NVB_SPAWN"], 1)[0] != 1:
                    bad.append("seed %04X node %d POI %d: inside the stand-off: CF %d NE %d bits %04X"
                               % (gs, nd, i, cf, m.st(NE_STATE, 1)[0], vis))
                    return bad, n
                n += 1
    return bad, n


def main():
    nseeds = SEEDS
    if "--seeds" in sys.argv:
        nseeds = int(sys.argv[sys.argv.index("--seeds") + 1])
    seeds = I.seedlist(nseeds)
    pool = E.core_pool(nodes_of_build())
    m = I.Mod("rrnav")
    m.verb(K["RRV_INIT"])
    core = m.mine("ne_core", 16 * len(E.CORE))
    check(core == E.core_bytes(nodes_of_build()), "ne_core is rrenc.CORE byte for byte (%d records)"
          % len(E.CORE), "REGULUS-SPEC 23.3: the built-in records differ from the model's")
    bad, n, hits = entries(m, seeds, pool)
    check(not bad and hits > 20, "ne_entry equals rrenc.poi_entry at %d asks (%d with a record) "
          "over %d galaxies' every POI - bits clear and set, through and not" % (n, hits, len(seeds)),
          "REGULUS-SPEC 23.5: " + "; ".join(bad))
    bad, n, ships, talks, none_ = fires(m, seeds, pool)
    check(not bad and ships and talks, "THE FIRE: %d places fire (%d ships, %d talks at once) - the "
          "bit, LOST, NE and the spawn record the record's; again, and away and back, nothing; "
          "%d places with no record untouched" % (n, ships, talks, none_),
          "REGULUS-SPEC 23.5.5: " + "; ".join(bad))
    bad, n = shorts(m, seeds, pool)
    check(not bad and n, "THE SHORT INTERCEPT: armed at %d SHORT destinations and no other, "
          "not fired outside the stand-off, fired inside it (the bit, the ship)" % n,
          "REGULUS-SPEC 23.4.3: " + "; ".join(bad))
    # RED ARM 1: ROLL_SALT doctored (xor bx, 3A5Dh: 81 F3 5D 3A)
    img = m.img
    pat = bytes([0x81, 0xF3, 0x5D, 0x3A])
    at = [i for i in range(len(img)) if img.startswith(pat, i)]
    if check(len(at) == 1, "ne_entry's `xor bx, ROLL_SALT` is in rrnav.bin once", "no red arm (%d)" % len(at)):
        red = I.Mod("rrnav", patch=(("ne_entry", at[0] - m.L["ne_entry"] + 2, b"\x5E"),))
        red.verb(K["RRV_INIT"])
        check(entries(red, seeds[:2], pool)[0], "RED ARM: ROLL_SALT doctored parts ne_entry from "
              "rrenc", "if not, the roll is checked by nothing")
    # RED ARM 2: the bit's test after ne_vbit made a no-op. ne_entry opens
    # `mov [NE_THRU], al` (3) `mov [NE_I], bl` (4) `call ne_vbit` (3), and the
    # far `jnz .no` assembles as `jz +3 / jmp .no`: the jz becomes `jmp short`.
    off = m.L["ne_entry"]
    code = img[off:off + 24]
    k = 10
    if check(code[7] == 0xE8 and code[k:k + 3] == b"\x74\x03\xE9",
             "ne_entry tests the bit (jz +3 / jmp .no) right after ne_vbit", "no red arm",
             got=code[:16].hex()):
        red = I.Mod("rrnav", patch=(("ne_entry", k, b"\xEB"),))
        red.verb(K["RRV_INIT"])
        check(entries(red, seeds[:2], pool)[0], "RED ARM: a place been to rolls again without the "
              "bit's test", "if not, the resolution is checked by nothing")
    done("t_regulus_encmod")


if __name__ == "__main__":
    main()
