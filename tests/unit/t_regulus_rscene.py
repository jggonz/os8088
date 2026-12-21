#!/usr/bin/env python3
"""t_regulus_rscene - Regulus Run's RESULT VIEW (REGULUS-SPEC 18.22.2, the row
`regulus-result-scene`): the SCENE packet SHL writes on the RESULT screen, as
ASSEMBLED, equals `tools/rrtitle.py`'s `result_scene`, byte for byte, on an
8086 emulated by unicorn; and every one of those scenes DRAWS.

Host only, no MartyPC. SHL (build/rrshl.bin) is assembled again here with a
`[map]` (the image must equal the build's, byte for byte) and `sh_rscene` is
entered NEAR with a SCENE segment full of a flight's leftovers (every byte
0A5h: a sub-window, marks, fields, streaks that are not RESULT's):

  * every ENDING - a run's KILLED, REGULUS, STRANDED, ADRIFT and a fight's
    FIGHT OVER, YOU WON, DESTROYED, ENEMY ESCAPED, CONTACT LOST - for every
    one of the eight classes, on the low layout and Hercules', at four
    ticks: the packet's flags, its object (the hull or the wreck, its
    centre, basis and range), the light, the backdrop's record, the dust's
    count and motion and the debris fields equal result_scene's
    (rrrender.pack_scene), the hull the PLAYER's class and nothing of the
    run read but the ending;
  * the FIRST frame (sh_nnavx 1) ends the flight's sub-window: RRSF_NAVX
    with no window and no mark, and sh_nnavx cleared;
  * every scene DRAWS: rrrender renders each one on CGA, Hercules and the
    planar card and lights pixels inside the view - the box is never empty;
    and RESULT's mode row (regulus.asm rr_mresult) runs W2.DRAW and
    V.PRESENT after M1.FRAME, as the title's does;
  * RED ARMS: sh_rsk's KILLED entry made SHIP's, and the tilt's sine made
    its cosine, must each be seen.

    python3 tests/unit/t_regulus_rscene.py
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
import rrrender as R                                        # noqa: E402
import rrship as SHIP                                       # noqa: E402
import rrtables as T                                        # noqa: E402
import rrtitle as TT                                        # noqa: E402
from t_regulus_save import Near, mapped, MOD, STATE         # noqa: E402

K = R.abi_equs()
SCENE = 0x5000
TICKS = (0, 301, 1023, 0xFFFF)
LAYOUTS = (("cga", 200), ("herc", 348))
JUNK = max(K["RRSC_XEND"], K["RRSNX"] + K["RRSNX_SIZE"])


def cmp_ranges(sc):
    """(offset, length) of what SHL owns in the packet for this scene."""
    rr = [(K["RRSC_FLAGS"], 2), (K["RRSC_LIGHT"], 6), (K["RRSC_OBJ"], K["RRSO_SIZE"]),
          (K["RRSC_NLINE"], 1), (K["RRSC_MOVE"], 8)]
    rr.append((K["RRSC_BD"], R.KEEP_REC if sc.get("backdrop") else 2))
    if sc.get("fields"):
        rr += [(K["RRSC_NFIELD"], 1), (K["RRSC_FIELD"], 2 * K["RRSFD_SIZE"])]
    return rr


def run(img, S, nnavx=0):
    """-> [mismatch], the number of packets compared"""
    sh = Near(img)
    ctx = struct.unpack_from("<H", img, K["RRH_CTX"])[0]
    sh.wr(MOD, ctx + K["RRC_STATE"], struct.pack("<H", STATE))
    sh.wr(MOD, ctx + K["RRC_SCENE"], struct.pack("<H", SCENE))
    bad, n = [], 0
    for ad, sh_h in LAYOUTS:
        sh.wr(MOD, ctx + K["RRC_GEOM"] + K["RRG_SH"], struct.pack("<H", sh_h))
        for e in range(len(TT.ENDINGS)):
            rend, rres = (e + 1, 0) if e < 4 else (0, e - 4)
            for cls in range(SHIP.CLASS_N):
                for tick in TICKS:
                    sh.wr(SCENE, 0, b"\xA5" * JUNK)
                    sh.wr(STATE, K["RRST_SCEN"] + K["RRSN_PLAYER"], bytes([cls]))
                    sh.wr(MOD, S["sh_rend"], bytes([rend]))
                    sh.wr(MOD, S["sh_rres"], bytes([rres]))
                    sh.wr(MOD, S["sh_now"], struct.pack("<H", tick))
                    sh.wr(MOD, S["sh_nnavx"], bytes([nnavx]))
                    sh.call(S["sh_rscene"])
                    got = sh.rd(SCENE, 0, K["RRSC_XEND"])
                    sc = TT.result_scene(rend, rres, cls, tick, ad)
                    want = bytearray(R.pack_scene(sc))
                    if nnavx:
                        want[K["RRSC_FLAGS"]] |= K["RRSF_NAVX"]
                    n += 1
                    for off, ln in cmp_ranges(sc):
                        if got[off:off + ln] != want[off:off + ln]:
                            bad.append("%s %s class %d tick %d: +%d %s, want %s" % (
                                ad, TT.ENDINGS[e], cls, tick, off, got[off:off + ln].hex(),
                                bytes(want[off:off + ln]).hex()))
                            break
                    if got[K["RRSC_NDUST"]] != TT.SH_NDUST:
                        bad.append("%s %s: %d dust" % (ad, TT.ENDINGS[e], got[K["RRSC_NDUST"]]))
                    if nnavx:
                        nx = sh.rd(SCENE, K["RRSNX"], K["RRSNX_SIZE"])
                        if (nx[K["RRSNX_NMARK"]] or nx[K["RRSNX_SUBX"]:K["RRSNX_SUBX"] + 4] != b"\0" * 4
                                or sh.rd(MOD, S["sh_nnavx"], 1) != b"\0"):
                            bad.append("%s %s: the first frame's NAVX not ended" % (ad, TT.ENDINGS[e]))
    return bad, n


def draws():
    """-> [scene with nothing lit in the view]"""
    bad = []
    for ad in ("cga", "herc", "vga"):
        g = T.ADAPTERS[TT.GEO[ad]]
        for e in range(len(TT.ENDINGS)):
            rend, rres = (e + 1, 0) if e < 4 else (0, e - 4)
            fr = R.render(TT.result_scene(rend, rres, 5, 300, ad), g)
            lit = sum(1 for b in fr.slots if b)
            if not lit or not any(fr.slots[1:2]):
                bad.append("%s %s: slots %r" % (ad, TT.ENDINGS[e], fr.slots[:3]))
    return bad


def mode_row():
    src = open(os.path.join(ROOT, "apps", "regulus", "regulus.asm")).read()
    m = re.search(r"^rr_mresult:.*?\n((?:\s+(?:db|RR_ALL).*\n)+)", src, re.M)
    rows = re.findall(r"db (RRS_\w+), (RRV_\w+)", m.group(1)) if m else []
    return rows


def main():
    img = open(os88build.at(os.path.join("build", "rrshl.bin")), "rb").read()
    gen = os88build.at(os.path.join("build", "rrgen"))
    S = mapped("apps/regulus/rrshl.asm", ["apps", "apps/regulus", gen], img)
    bad, n = run(img, S)
    check(not bad, "sh_rscene as assembled equals rrtitle.result_scene on %d packets: nine "
          "endings x eight classes x two layouts x four ticks, over a flight's leftovers" % n,
          "REGULUS-SPEC 18.22.2: " + "; ".join(bad[:3]))
    bad, n = run(img, S, nnavx=1)
    check(not bad, "RESULT's first packet (sh_nnavx 1) ends the flight's sub-window, %d packets" % n,
          "REGULUS-SPEC 18.22.2, 17.9: " + "; ".join(bad[:3]))
    bad = draws()
    check(not bad, "every ending's scene draws in the view (rrrender, CGA, Hercules, VGA: "
          "its object and its backdrop lit)", "REGULUS-SPEC 18.22.2: " + "; ".join(bad[:3]))
    rows = mode_row()
    check(rows == [("RRS_M1", "RRV_M_FRAME"), ("RRS_W2", "RRV_W2_DRAW"), ("RRS_V", "RRV_V_PRESENT")],
          "RESULT's mode row is the title's: M1.FRAME, W2.DRAW, V.PRESENT",
          "REGULUS-SPEC 15.1, 18.22.2: %r" % rows)
    # RED ARMS
    red = bytearray(img)
    red[S["sh_rsk"]] = TT.RS_SHIP                      # KILLED shows the hull
    rb, _ = run(bytes(red), S)
    check(any("KILLED" in q for q in rb), "RED ARM: sh_rsk's KILLED made SHIP's is seen",
          "if not, the scene table is checked by nothing")
    red = bytearray(img)
    j = img.index(b"\xBB" + struct.pack("<H", TT.ROLL_S), S["sh_rscene"])
    red[j + 1:j + 3] = struct.pack("<H", TT.ROLL_C)    # the tilt's sine its cosine
    rb, _ = run(bytes(red), S)
    check(any("ADRIFT" in q for q in rb), "RED ARM: ADRIFT's tilt with its sine made its "
          "cosine is seen", "if not, the tilt is checked by nothing")
    done("t_regulus_rscene")


if __name__ == "__main__":
    main()
