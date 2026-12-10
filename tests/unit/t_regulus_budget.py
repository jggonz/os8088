#!/usr/bin/env python3
"""t_regulus_budget - Regulus Run's module budget and module ABI, read off a
private-tree `make regulus` (docs/REGULUS-SPEC.md 2, 4, 7, 9).

Host only. `make regulus` already runs tools/rrbudget.py as its gate; this row
is the SECOND READER of the same bytes, so a gate that stops biting (a
threshold edited, a check deleted, a module the Makefile forgot to hand it) is
caught by something that is not the gate:

  * tools/rrbudget.py passes on the tree's spine and modules, and FAILS on a
    doctored module that no longer fits a 64KB segment, on one built with
    another ABI and on a module whose need disagrees with the slot table the
    spine was assembled with; it only WARNS (a WATCH line, rc 0) on one past
    40KB (the owner, 2026-12-07: the one FAIL is the real limit);
  * every module's header is a module's ('RRM1', the ABI, a slot that exists,
    an image length equal to the part, ds_cell and the context block zero as
    shipped, the context block straight after the verbs), its verb table has
    INIT/EXIT/INFO/SELFTEST plus every verb its SLOT CLASS defines
    (REGULUS-SPEC 4.2), and every verb lands inside its image past the
    context block;
  * every module fits a 64KB segment (image + bss, and image + the loader's
    room), the spine's image + bss fits its segment, and the spine carries
    its debug block at RR_DBG_OFF with the ABI;
  * the spine's module directory (rr_mdir, read out of the ASSEMBLED spine
    through its listing, and again through the debug block's RRDB_MDIR, which
    is how the gate finds it) names each module's id, slot, part row and
    class, and the
    STITCHED package's part there, unpacked, is that module's binary byte for
    byte, with that id and slot in its header - so what was gated is what
    ships;
  * the carve's rows are OP_ZERO scratch of exactly the KB this row DERIVES
    for each slot from the stitched modules' own headers (REGULUS-SPEC 2:
    the largest occupant's image + bss or image + RR_LOAD_ROOM, rounded up to
    a KB; 1 for a slot no module is built for), and the shared segments
    rrabi.inc says, and the total is the launch claim - and NO module cache
    row (RR_ABI 70): the row after MODELS is the first lazy module;
  * THE RESIDENT MODULES (REGULUS-SPEC 7.4): every module with alternates
    is marked so and no other is; FLT, NAV, SCR, SHL, SND, STN, TLK and STC
    are THE IMAGE's (7.6, RR_ABI 135: RRMC_GRP) and no alternate is; every
    module is resident in a slot of its own and its alternates' (RR_ABI 34;
    the R3D builds since 36; NAV and SCR since 49; STN since 70), DBG in no
    row (a debug package's alone); and the gate REFUSES a module put in
    another's slot, a launch claim past the ceiling (a doctored rrabi.inc)
    and a spine whose slot table STN grown 16KB has outgrown;
  * THE EVERYTHING PART AND THE KITS (7.6, RR_ABI 135): the everything
    part is tools/rrgroup.py's - read here by this row's own reader of its
    table, its bases and THE IMAGE (each module at its slot's offset in THE
    MODULE BLOCK, its filter undone), THE KITS through rrkits.inc's table -
    and each module so read is the built binary byte for byte (a delta's
    applied to its base); the carve lays THE MODULE BLOCK's slots together
    (the spine's rr_srow, read out of the assembled image); rrgroup.py
    rebuilds the tree's part byte for byte; the gate passes the tree's
    parts and REFUSES a module moved off its slot's offset, an IMAGE that
    would overtake its own stream (the last slot a KB short), bases that
    are not the directory's and a section A that leaves no scratch for a
    base - and passes a section A padded past 64KB, its reads counted,
    WATCHing a door past DOOR_WATCH READ_ATs;
  * THE DELTAS (REGULUS-SPEC 7.5, RR_ABI 49): a DELTA row's part is not a
    module but tools/rrdelta.py's delta against its slot's base; this row
    rebuilds it (its own applier) and holds the result to the module
    binary, and derives the slot it is expanded into from the delta's
    length (t_regulus_delta is the door's own row).

  * THE RAM RATCHETS (docs/reports/REGULUS-RAM-AUDIT-2026-12-08.md, Part
    B): each saving taken is held - RAM_KB is the most KB each row may carve
    now, and a saving undone (bytes come back) fails here, naming the item.
    B1 (REGULUS-SPEC 15.4.1): SHL's NEW RUN block is laid over the black
    box's buffer - read off a symbol map of rrshl.asm assembled again, and
    refused on a copy with the overlay taken out.

  * THE HELD-TWICE RATCHET (REGULUS-SPEC 3.1, plans/REGULUS-SHARED-RAM-
    PLAN.md D6): tools/rrdups.py's bytes per include held twice by the
    co-resident modules, off the build's listings, each at HELD2 exactly -
    more fails, fewer fails until HELD2 is lowered. Red arms: SND with
    rrgeom.inc assembled in; SCR with NAV's arithmetic as source again.

Every independent check also has a red arm: the audit is run again over
doctored copies, and each must be refused naming what was done to it.
"""
import os
import shutil
import re
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from harness import check, eq, done                         # noqa: E402
import os88build                                            # noqa: E402
import os88parts                                            # noqa: E402

ABI_INC = os.path.join(ROOT, "apps", "regulus", "rrabi.inc")
SLOTS = ("V", "W1", "W2", "M1", "S", "X1", "M2", "M3", "M4", "M5", "M6")
SEGS = ("STATE", "SCENE", "COMPOSE", "TABLES", "MODELS")
# REGULUS-SPEC 4.2: the slot-class verbs, so a module in a slot has at least
# 4 + this many. (W2 has DRAW; M1 TICK, FRAME; V PRESENT, HUD, PICK, SETUP,
# OPTS.)
CLASS_VERBS = {"V": 5, "W1": 2, "W2": 1, "M1": 2, "S": 1, "X1": 1,
               "M2": 2, "M3": 2, "M4": 2, "M5": 2, "M6": 2}   # (M6, the station
# core: no row calls a verb of it - verb 4 is its far entry, 5 a pad, 19.13.3)


def equs():
    """rrabi.inc's `NAME equ <expr>`, simple sums included - read here rather
    than through rrbudget's reader, so the two do not share a parser."""
    out = {}
    for line in open(ABI_INC, encoding="utf-8"):
        m = re.match(r"^(\w+)\s+equ\s+([^;]+?)\s*(;.*)?$", line)
        if not m:
            continue
        try:
            out[m.group(1)] = int(eval(m.group(2), {"__builtins__": {}}, out))
        except Exception:                                   # noqa: BLE001
            pass
    return out


K = equs()


def u16(b, o):
    return struct.unpack_from("<H", b, o)[0]


def mdir(lst_path, spine):
    """[(id, slot, row, class)] out of the ASSEMBLED spine: rr_mdir's offset
    from the listing, its bytes from the image."""
    lines = open(lst_path, encoding="utf-8", errors="replace").read().split("\n")
    for i, ln in enumerate(lines):
        if re.search(r"^\s*\d+\s+rr_mdir:", ln):
            for nxt in lines[i + 1:i + 8]:
                m = re.match(r"^\s*\d+\s+([0-9A-F]{8})\s+[0-9A-F]", nxt)
                if m:
                    at = int(m.group(1), 16)
                    out = []
                    while spine[at]:
                        out.append(tuple(spine[at:at + 4]))
                        at += 4
                    return out
    raise SystemExit("t_regulus_budget: no rr_mdir in %s" % lst_path)


def audit_module(name, b):
    """Problems with one module image, as sentences; [] when well-formed."""
    bad = []
    if len(b) < 16 or b[:4] != b"RRM1":
        return ["%s: no 'RRM1' at offset 0" % name]
    mid, abi, slot, nv = b[4], b[5], b[6], b[7]
    image, bss, dscell, ctx = struct.unpack_from("<HHHH", b, 8)
    if abi != K["RR_ABI"]:
        bad.append("%s: abi %d, RR_ABI is %d" % (name, abi, K["RR_ABI"]))
    if image != len(b):
        bad.append("%s: header image %d, the part is %d bytes"
                   % (name, image, len(b)))
    if slot >= len(SLOTS):
        return bad + ["%s: slot %d does not exist" % (name, slot)]
    sname = SLOTS[slot]
    want = K["RRV_FIRST"] + CLASS_VERBS[sname]
    if nv < want:
        bad.append("%s: %d verbs; slot %s's class needs %d (REGULUS-SPEC 4.2)"
                   % (name, nv, sname, want))
    if dscell:
        bad.append("%s: ds_cell is %04X as shipped; the SPINE writes it"
                   % (name, dscell))
    if ctx != K["RRH_VERBS"] + 2 * nv:
        bad.append("%s: the context block is at %d, not straight after %d "
                   "verbs (%d)" % (name, ctx, nv, K["RRH_VERBS"] + 2 * nv))
    elif any(b[ctx:ctx + K["RRC_SIZE"]]):
        bad.append("%s: the context block is not zero as shipped" % name)
    code0 = ctx + K["RRC_SIZE"]
    for i in range(nv):
        v = u16(b, K["RRH_VERBS"] + 2 * i)
        if not code0 <= v < image:
            bad.append("%s: verb %d is at %d, outside its code (%d..%d)"
                       % (name, i, v, code0, image))
    if max(image + bss, image + K["RR_LOAD_ROOM"]) > 65536:
        bad.append("%s: image %d + bss %d (or the loader's %d) is over a 64KB "
                   "segment" % (name, image, bss, K["RR_LOAD_ROOM"]))
    return bad


def slot_kb(heads):
    """This row's own derivation of the slot table (REGULUS-SPEC 2) from
    [(slot, image, bss, bytes read)]: by slot, KB. What is read into a slot
    is the image or a delta's part (7.5); the module block's last slot (S)
    keeps THE IMAGE's 512-byte in-place margin past its image (7.6)."""
    out = [1] * len(SLOTS)
    for slot, image, bss, read, grp in heads:
        n = max(image + bss, max(image, read) + (0 if grp else K["RR_LOAD_ROOM"]))
        if grp and slot == SLOTS.index("S"):
            n = max(n, image + 512)
        out[slot] = max(out[slot], -(-n // 1024))
    if not [h for h in heads if h[0] == SLOTS.index("X1")]:
        out[SLOTS.index("X1")] = 0      # (no DBG: X1 has no row - 2.1.2, B5)
    return out


BLOCKED = ("V", "W2")      # slots that are pieces of THE ADAPTER'S BLOCK
                            # (REGULUS-SPEC 2.4, RR_ABI 125): no row


def x1_bad(sr, kb):
    """B5 (REGULUS-SPEC 2.1.2) and THE ADAPTER'S BLOCK (2.4): a release
    spine's rr_srow gives every slot but V, W2 and X1 a row of its own, 1..8
    (row 0 the block's), and V, W2 and X1 0FFh - rr_bcut's, X1 on V's words;
    its X1 is 0 KB"""
    x1 = SLOTS.index("X1")
    off = [SLOTS.index(n) for n in BLOCKED] + [x1]
    rest = [r for i, r in enumerate(sr[:len(SLOTS)]) if i not in off]
    bad = []
    if sorted(rest) != list(range(1, len(rest) + 1)):
        bad.append("the slots but V, W2 and X1 are not rows 1..%d each: %r"
                   % (len(rest), sr))
    if [sr[i] for i in off] != [0xFF] * len(off):
        bad.append("V, W2 and X1 are not the block's (0FFh): %r" % sr)
    if kb[x1]:
        bad.append("X1 carved %d KB" % kb[x1])
    return bad


def btab(lst_path, spine, n):
    """rr_btab (REGULUS-SPEC 2.4: a row a machine, RRB_SIZE 16) out of the
    ASSEMBLED spine: [(r3d id, V, W2, COMPOSE, home paragraphs, V W2 home
    bytes)]."""
    lines = open(lst_path, encoding="utf-8", errors="replace").read().split("\n")
    for i, ln in enumerate(lines):
        if re.search(r"^\s*\d+\s+rr_btab:", ln):
            for nxt in lines[i + 1:i + 8]:
                m = re.match(r"^\s*\d+\s+([0-9A-F]{8})\s+[0-9A-F]", nxt)
                if m:
                    at = int(m.group(1), 16)
                    return [(spine[at + 16 * j],)
                            + struct.unpack_from("<7H", spine, at + 16 * j + 2)
                            for j in range(n)]
    raise SystemExit("t_regulus_budget: no rr_btab in %s" % lst_path)


def para(n):
    return -(-n // 16)


def block_bad(bt, blk_kb, need_of, store, ck):
    """THE ADAPTER'S BLOCK (REGULUS-SPEC 2.4), this row's own reading: every
    R3D build has a row; on its machine (VID by the door's rule: R3DC's
    VIDC, R3DP's VP, else VID) TABLES (RRF_OFF + that adapter's pilot store),
    V, W2, COMPOSE (the header; the frame where R3D composes, R3DC and R3D;
    the 'L' composer's canvas on CGA and mode 0Dh) and the composer's home
    follow one another, each at least its need, the home to the block's end;
    and the block is no bigger than the largest machine needs."""
    bad, top = [], 0
    r3 = {K["RRM_R3DC"]: (K["RRM_VIDC"], True, "L", 1),
          K["RRM_R3DP"]: (K["RRM_VP"], False, "L", 2),
          K["RRM_R3DH"]: (K["RRM_VID"], False, "H", 0),
          K["RRM_R3D"]: (K["RRM_VID"], True, "H", 0)}
    if sorted(r[0] for r in bt) != sorted(r3):
        bad.append("rr_btab's machines %s are not the four R3D builds"
                   % [r[0] for r in bt])
    for rid, v, w, c, h, vcap, wcap, hcap in bt:
        if rid not in r3:
            continue
        vid, comp, letter, st = r3[rid]
        cmp_ = max(256, K["RRD_LRECT"] + K["RRD_MAXLRECT"] * 4 if comp else 0,
                   K["RR_COMP_PIX"] + 16000 if letter == "L" else 0)
        want = [("TABLES", 0, K["RRF_OFF"] + store[st]), ("V", v, need_of[vid]),
                ("W2", w, need_of[rid]), ("COMPOSE", c, cmp_), ("home", h, ck[letter])]
        for (n1, a1, b1), (n2, a2, _b2) in zip(want, want[1:]):
            if a2 < a1 + para(b1):
                bad.append("machine %d: %s at paragraph %d overlaps %s's %d "
                           "bytes at %d" % (rid, n2, a2, n1, b1, a1))
        if h + para(ck[letter]) > blk_kb * 64:
            bad.append("machine %d: the home past the block" % rid)
        if vcap < need_of[vid] or wcap < need_of[rid] or hcap < ck[letter]:
            bad.append("machine %d: a capacity under its need" % rid)
        if hcap != min(0xFFFF, (blk_kb * 64 - h) * 16):
            bad.append("machine %d: the home's bytes are not to the block's "
                       "end" % rid)
        top = max(top, h + para(ck[letter]))
    # THE RUN'S HEADROOM (REGULUS-SPEC 23.14.1): past the largest machine's
    # pieces, the KB that keep the largest home one segment (0FFFFh bytes)
    base = -(-top // 64)
    homes = [r[4] for r in bt if r[0] in r3]
    runx = max(0, (0xFFFF - max([(base * 64 - h) * 16 for h in homes] or [0])) // 1024)
    if blk_kb != base + runx:
        bad.append("the block is %d KB and the largest machine needs %d "
                   "paragraphs, the run's headroom %d KB" % (blk_kb, top, runx))
    if homes and max((blk_kb * 64 - h) * 16 for h in homes) > 0xFFFF:
        bad.append("a home past one segment (23.14.1)")
    return bad


# THE RAM RATCHETS: the most KB a slot (by name) may need now. A saving that
# comes undone fails here (the audit's Part B, its item named)
BLK_KB = (140, "B2: THE ADAPTER'S BLOCK - V, W2, COMPOSE, TABLES and the "
              "composer's home one row cut per machine (REGULUS-SPEC 2.4); +32 "
              "KB at RR_ABI 134, THE RUN'S HEADROOM (23.14.1): the encounter "
              "sets in THE RUN'S RAM, the largest home one segment - spent "
              "deliberately out of the ceiling's headroom, not a saving undone")
RAM_KB = {"M1": (45, "B1: the black box's buffer over NEW RUN's bss "
                     "(REGULUS-SPEC 15.4.1); B7: the attract demo kept packed "
                     "(19.11.6); 44 -> 45 KB ACCEPTED by the owner "
                     "(2026-12-09) for the RESULT scenes (SHL's image)"),
          "M3": (28, "N1 (REGULUS-SPEC 17.21.1, RR_ABI 145): NAV's "
                     "arithmetic and its tables, and jump fuel's stock, "
                     "far-called in NAV through rrnavx.inc - SCR 30,334 -> "
                     "28,042 bytes"),
          "M4": (39, "the station core ONE copy, far-called: STN's "
                     "share out of its image, its 41 far pointers in its bss "
                     "(REGULUS-SPEC 19.13.3); 38 -> 39 KB at the merge of "
                     "RR_ABI 140 (missions M2: STN's share of rrmsnc.inc, "
                     "MS_NOSAY) and 141 (the goods, 19.18.16): 39,134 bytes - "
                     "missions, owner-approved build, 2026-12-09"),
          "M5": (18, "the station core ONE copy, far-called: TLK's "
                     "share out of its image (REGULUS-SPEC 19.13.3); 14 -> 15 "
                     "KB at the merge of RR_ABI 138 (missions M1, +86) and "
                     "139 (23.16, +77): 14,417 bytes, 81 past 14 KB - the "
                     "owner's to ACCEPT or to send back for a saving; 15 -> 17 "
                     "KB at RR_ABI 140 (missions M2, REGULUS-SPEC 24.4, 24.11: "
                     "a talk's `mission` takes an offer, so TLK carries the "
                     "placement - owner-approved build, 2026-12-09); 17 -> "
                     "18 KB at RR_ABI 142 (missions M4, REGULUS-SPEC 24.9: "
                     "the station's BOARD is a TLK talk, so TLK draws it - "
                     "17,661 bytes; missions, owner-approved build, "
                     "2026-12-09)"),
          "M6": (8, "the station core itself (REGULUS-SPEC 19.13.3); 7 -> 8 KB "
                 "at RR_ABI 143 (missions M4R, REGULUS-SPEC 24.10; owner-approved "
                 "build, 2026-12-09): +46, st_srec's price level by the station "
                 "faction's standing x (16 - s/4) / 16 - 7,213 bytes")}
# THE HELD-TWICE RATCHET (plans/REGULUS-SHARED-RAM-PLAN.md D6, REGULUS-SPEC
# 3.1): per include, the bytes its labels cost in the second and later of
# the co-resident modules that assemble them (tools/rrdups.py, off the
# build's listings). It turns ONE way: more fails (an include newly
# assembled into a second resident module - the silent way 15KB accrued),
# fewer fails too until the figure here is lowered to it. An include not
# named here may be held twice by 0 bytes. Measured at RR_ABI 143
HELD2 = {
    "rrstcf.inc": 2255,     # part A's zeros in STN and TLK (19.13.3): S1's
    "rrstn.inc": 1895,      # the front's station tables in STN and TLK: S1's
    "rrsim.inc": 1440,      # the presets in FLT and SHL (H1 took 404): H2
    "rrnav.inc": 271,       # NAV's strings in SCR (N1 took 1,338: 17.21.1)
    "rrarms.inc": 1393,     # rrw_rec in FLT, STN, TLK; the fits: S1's, H2
    "rrmsnc.inc": 1275,     # the missions' shared routines (24)
    "rrderive.inc": 1141,   # FLT's derived ship, SHL's rd_reprieve: F1
    "rrnavm.inc": 167,      # NVM_SCR's six small routines (N1 took 919)
    "rrstncd.inc": 967,     # the core's own tables in STN and TLK: S1's
    "rrdtab.inc": 494,      # the derivation's tables, four times: S1, F1
    "rrnamet.inc": 382,     # rg_name's tables in NAV and SHL
    "rrstcx.inc": 251,      # the core's thunks, STN's and TLK's: S1's
    "rrname.inc": 229,      # rg_name in NAV and SHL
    "rrstnrec.inc": 212,    # sr_find, sr_make: NAV, SCR, STC
    "rrhops.inc": 146,      # in_hops: NAV, SCR, STN, TLK
    "rrgeom.inc": 108,      # NAV, SCR, R3D (left twice, plan 3)
    "rrintel.inc": 108,     # in_sent: SCR, TLK (left twice)
    "rrsitet.inc": 94,      # si_iwords: SCR, TLK (left twice)
}


def nasm_lst(src, name, rrgen, tmp):
    """a doctored module's text assembled with the Makefile's flags into
    TMP: (its listing, its image), or None if it does not assemble"""
    a = os.path.join(tmp, name + ".asm")
    open(a, "w").write(src)
    lst, out = os.path.join(tmp, name + ".lst"), os.path.join(tmp, name + ".bin")
    inc = ["-I", os.path.join(ROOT, "apps") + "/",
           "-I", os.path.join(ROOT, "apps", "regulus") + "/",
           "-I", rrgen + "/"]
    r = subprocess.run(["nasm", "-f", "bin", "-w+error"] + inc +
                       ["-l", lst, "-o", out, a], capture_output=True, text=True)
    return None if r.returncode else (lst, out)


def held2_bad(table):
    """what is wrong with rrdups' table against HELD2"""
    bad = []
    for f in sorted(set(table) | set(HELD2)):
        got, most = table.get(f, (0, {}))[0], HELD2.get(f, 0)
        if got > most:
            bad.append("%s is held twice by %d bytes, at most %d (%s)" % (
                f, got, most, ", ".join("%s %d" % kv for kv in
                                        sorted(table[f][1].items()))))
        elif got < most:
            bad.append("%s is held twice by %d bytes, under its allowance %d: "
                       "lower HELD2 to it (the ratchet turns one way)" % (f, got, most))
    return bad


def held2_red(d, rrgen, name, src):
    """rrdups' table with module NAME assembled from SRC instead (None if it
    does not assemble)"""
    import rrdups
    with tempfile.TemporaryDirectory() as tmp:
        r = nasm_lst(src, name, rrgen, tmp)
        if r is None:
            return None
        per = {}
        for m in rrdups.RESIDENT:
            lst = r[0] if m == name else os.path.join(d, m + ".lst")
            per[m] = rrdups.attribute(lst, "rrmodule.asm")[0]
        return rrdups.fold(per)


SPINE_BSS = (2048, "C1: ONE FILE A SLOT - the spine holds ONE 1,024-byte "
             "slot record, not REGULUS.SAV's nine (REGULUS-SPEC 19.7.4, RR_ABI "
             "129: 10,043 -> 1,855 bytes of bss)")
MODELS_KB = (41, "B4: MODELS sized to what it holds (REGULUS-SPEC 11.6.4)")
STORE_KB = (15,"B3: the topic store kept PACKED (REGULUS-SPEC 19.11.5); "
            "the ENCOUNTERS' talks (E1-E2's +2 KB) in REGULUS.ENC's chunks "
            "since E3 (23.14), not the store; 14 -> 15 KB at RR_ABI 143 "
            "(missions M4R, REGULUS-SPEC 24.10; owner-approved build, "
            "2026-12-09): +112, HAILS' BARRED talk - 14,432 bytes")
TLK_BYTES = (18124, "the station core's own small tables (the hull's "
             "patterns, the grade squares, the lamps, F2's TANKER name) in STC "
             "read cs:, out of THE FRONT - TLK's image + bss (REGULUS-SPEC "
             "19.13.3, RR_ABI 126); +49 at RR_ABI 127 for PANNIER's two hold "
             "cells (19.4.1): STNC_PMASK, 32 in THE FRONT's class table, "
             "st_pnmask's far pointer and st_tmask calling it; +1 at RR_ABI "
             "128: F2's st_tnk, the station core's tanker flag, part A's bss; "
             "+9 at RR_ABI 132 (F2's FILLSUB op), paid back at 133 with 12 "
             "more: st_tbg's zeroes from AX, three conditional jumps straight "
             "to their targets, and E3's encounter topic (RRTS_ENC) in place of "
             "the speaker clamp, at no cost; +90 at RR_ABI 137 (REGULUS-SPEC "
             "23.16): $0 / $1 a good's amount (st_tdx, at st_tconds and "
             "st_tact), the SUBSPACE fuel ops IFFUEL, TAKEFUEL and GIVEFUEL "
             "(st_tsub), less 13 paid back (st_tjfuel reads the amount "
             "st_tdx resolved; st_tsub ends in st_tjfuel's tail) - +77, the "
             "slot still 14 KB; +86 at RR_ABI 138 (missions M1, REGULUS-SPEC "
             "24.12: st_tisg, a crate's and the keepsake's flag test at "
             "st_tcargo and the hand-over) - 14,417 at the merge, slot M5 "
             "15 KB (RAM_KB); +35 at RR_ABI 141 (REGULUS-SPEC 19.18.16, "
             "the five goods more): +100 their item rows in THE FRONT, +5 "
             "st_stk (ten goods), st_tisg folded into st_tcargo reading "
             "ITF_GOODS through st_item (its two loops one), -48 the "
             "record's tables (STN_CTABLES) moved into the core, read cs:, "
             "+5 bss; +1,999 at RR_ABI 140 (missions M2, REGULUS-SPEC "
             "24.4, 24.11; owner-approved build, 2026-12-09): the shared "
             "placement rrmsnc.inc (ms_place 256, ms_end 129, ms_offer 127, "
             "ms_adv 111, ms_put 76, ms_cand 70, ms_accept 70, ms_ram + "
             "ms_load 111, ms_lanes 42, ms_rep 48, ms_inlog 33, ms_scale 27, "
             "its scratch ~140), rrhops.inc (in_hops 110, in_hash 26) and the "
             "ops (st_tmoff 118, st_tmopen 107, st_tmend 64, st_tmsn 51, "
             "st_tmstep 46, st_tcanm 38, st_tmld 29, st_tbranch 22, st_tmc "
             "20, JFUEL's take) - 16,451, slot M5 17 KB; +8 (the owner's "
             "report, 2026-12-09: C on an encounter opened the TUTORIAL): "
             "st_tmopen keeps AX (push/pop, 2) and st_pend sends a way back "
             "that is none of the three to the flight (6) - 16,459; +1,202 "
             "at RR_ABI 142 (missions M4, REGULUS-SPEC 24.9, 24.6; "
             "owner-approved build, 2026-12-09): THE BOARD in TLK - st_bget "
             "532 (the eligible list, the two groups, the weighted draw, "
             "ms_offer, the labels), its data 138, ms_chunk 105 + ms_eback 27 "
             "(NAV's chunk descriptor lent to the offer's talk and put "
             "back), st_tmpend 70, ms_name 69, st_tbrd 67, and ~194 in the "
             "tokens {B1}-{B3}, IFBOARD, BOARD and st_tmopen's DOCK step - "
             "17,661, slot M5 18 KB; +31 at RR_ABI 143 (missions M4R, "
             "REGULUS-SPEC 24.10; owner-approved build, 2026-12-09): UNBAR "
             "(the faction's standing at REP_BAR + 1, the way back the "
             "station's) - 17,692; +426 at RR_ABI 144 (talk rolls R1, "
             "REGULUS-SPEC 20.14): st_troll 302 and its data 23, FITTED / "
             "IFCLASS / IFTIER / IFKILLS in st_tcond, st_tcone 18, st_topnd's "
             "L operand, less st_tbranch - 18,118, slot M5 still 18 KB; +6 at "
             "RR_ABI 145 (REGULUS-SPEC 17.21.1): the context block's RRC_LNAV, "
             "every module's - 18,124")


def shl_map(src, rrgen):
    """{symbol: value} of rrshl.asm's text (or a doctored copy's) assembled
    with a symbol map and the Makefile's flags; None if it does not"""
    with tempfile.TemporaryDirectory() as tmp:
        a = os.path.join(tmp, "rrshl.asm")
        open(a, "w").write(src)
        mp, out = os.path.join(tmp, "m.map"), os.path.join(tmp, "o.bin")
        inc = ["-I", os.path.join(ROOT, "apps") + "/",
               "-I", os.path.join(ROOT, "apps", "regulus") + "/",
               "-I", rrgen + "/"]
        r = subprocess.run(["nasm", "-f", "bin", "-w+error"] + inc +
                           ["--before", "[map symbols %s]" % mp, "-o", out, a],
                           capture_output=True, text=True)
        if r.returncode:
            return None
        syms = {}
        for ln in open(mp):
            m = re.match(r"^\s*([0-9A-F]+)\s+[0-9A-F]+\s+(\w+)\s*$", ln)
            if m:
                syms[m.group(2)] = int(m.group(1), 16)
        return syms


def tlk_kb(src, rrgen):
    """KB of slot M5 that rrtlk.asm's text (or a doctored copy's) needs:
    image + bss (a group member: no loader's room), None if it does not
    assemble"""
    n = tlk_bytes(src, rrgen)
    return None if n is None else -(-n // 1024)


def tlk_bytes(src, rrgen):
    """tlk_kb's image + bss in BYTES, None if it does not assemble"""
    with tempfile.TemporaryDirectory() as tmp:
        a = os.path.join(tmp, "rrtlk.asm")
        open(a, "w").write(src)
        out = os.path.join(tmp, "o.bin")
        inc = ["-I", os.path.join(ROOT, "apps") + "/",
               "-I", os.path.join(ROOT, "apps", "regulus") + "/",
               "-I", rrgen + "/"]
        r = subprocess.run(["nasm", "-f", "bin", "-w+error"] + inc + ["-o", out, a],
                           capture_output=True, text=True)
        if r.returncode:
            return None
        b = open(out, "rb").read()
        return len(b) + u16(b, K["RRH_BSS"])


def b1_bad(syms):
    """B1's overlay as built, or what is wrong with it"""
    if syms is None:
        return ["rrshl.asm does not assemble"]
    bad = []
    if syms.get("sh_nst") != syms.get("sh_sbuf"):
        bad.append("sh_nst 0x%X is not sh_sbuf 0x%X: NEW RUN's block is off "
                   "the black box's buffer" % (syms.get("sh_nst", 0),
                                               syms.get("sh_sbuf", 0)))
    if "sh_dfp" not in syms:
        bad.append("no sh_dfp: NEW RUN has no guard against a kept write")
    return bad


def undelta(part, base):
    """A DELTA part (REGULUS-SPEC 7.5) applied to its base, by this row's
    own reading: [0, L) the module less the base under each run, then dw
    target, dw base, dw length a run, then dw the base's id, dw L."""
    L = u16(part, len(part) - 2)
    y = bytearray(part[:L])
    for i in range((len(part) - 4 - L) // 6):
        t, b, n = struct.unpack_from("<HHH", part, L + 6 * i)
        for j in range(n):
            y[t + j] = (y[t + j] + base[b + j]) & 255
    return bytes(y)


DELTA_ARGS = []
EVERY_ARGS = []                 # (--every, --kits, --fmt: the gate's)


def is_every(pb):
    return pb[:3] == b"RG\x03"              # (version 3: RR_ABI 135, 7.6)


def kit_table(rrgen):
    """THE KITS' table out of rrkits.inc: ([(kind, id, len, packed, para)],
    the streams' format id)."""
    src = open(os.path.join(rrgen, "rrkits.inc"), encoding="utf-8").read()
    ents = [(a, int(b), int(c), int(e), int(f)) for a, b, c, e, f in
            re.findall(r"db '(\w)', (\d+)\n\s+dw (\d+), (\d+), (\d+)", src)]
    return ents, int(re.search(r"^RRKIT_FMT equ (\d+)", src, re.M).group(1))


def every_members(pb, fmt):
    """[(kind, dest, X, len, id, bytes)] of THE EVERYTHING PART (REGULUS-SPEC
    7.6) by this row's own reading of rrgroup.py's format: a module's bytes
    out of THE IMAGE at its offset, its near-call filter undone."""
    import os88lz
    out, img = [], None
    for i in range(pb[3]):
        kind, dest, x, ln, pk, slo, mid, shi = struct.unpack_from(
            "<BBHHHHBB", pb, 8 + 12 * i)
        so = slo | shi << 16
        if kind == ord("I"):
            ln |= (x & 0xFF) << 16
            pk |= (x >> 8) << 16
            img = os88lz.decompress(pb[so:so + pk], fmt, ln)
            out.append((kind, dest, x, ln, mid, img))
        elif kind == 0:
            m = img[so:so + ln]
            out.append((kind, dest, x, ln, mid,
                        os88lz.bcj_decode(m) if x & 1 else m))
        else:
            out.append((kind, dest, x, ln, mid,
                        os88lz.decompress(pb[so:so + pk], fmt, ln)))
    return out


def mod_bytes(raw, rows, row, mid, rrgen=None, kits=None):
    """a module's bytes as stitched: its row's part - THE EVERYTHING PART's
    base or module, or THE KITS' member (a delta's part as the kit holds it)"""
    import os88lz
    pb = part_bytes(raw, rows[row])
    if rrgen and os.path.exists(os.path.join(rrgen, "rrkits.inc")):
        tab, fmt = kit_table(rrgen)
    else:
        tab, fmt = [], os88parts.part_fmt(raw)
    if is_every(pb):
        for m in every_members(pb, fmt):
            if m[0] in (0, ord("B")) and m[4] == mid:
                return m[5]
        return None
    if kits is not None and pb == kits:
        for kind, kid, ln, pk, para_ in tab:
            if kind == "D":
                b = os88lz.decompress(pb[para_ * 16:para_ * 16 + pk], fmt, ln)
                if b[4] == mid:
                    return b
        return None
    return pb


def srow(lst_path, spine):
    """rr_srow (by rr_segd's word - the slots, then the shared segments: its
    CARVE ROW, 7.6; 0FFh THE ADAPTER'S BLOCK's, 2.4) out of the ASSEMBLED
    spine."""
    lines = open(lst_path, encoding="utf-8", errors="replace").read().split("\n")
    for i, ln in enumerate(lines):
        if re.search(r"^\s*\d+\s+rr_srow:", ln):
            for nxt in lines[i + 1:i + 8]:
                m = re.match(r"^\s*\d+\s+([0-9A-F]{8})\s+[0-9A-F]", nxt)
                if m:
                    at = int(m.group(1), 16)
                    return list(spine[at:at + len(SLOTS) + len(SEGS)])
    raise SystemExit("t_regulus_budget: no rr_srow in %s" % lst_path)


def audit_spine(b):
    bad = []
    if b[:2] != b"O8":
        return ["spine: not a package image"]
    image, bss = struct.unpack_from("<HH", b, 8)
    if image + bss > 65536:
        bad.append("spine: image + bss %d, over its 64KB segment"
                   % (image + bss))
    o = K["RR_DBG_OFF"]
    if b[o:o + 4] != b"RRDB":
        bad.append("spine: no 'RRDB' at RR_DBG_OFF %d" % o)
    elif b[o + K["RRDB_ABI"]] != K["RR_ABI"]:
        bad.append("spine: debug block says abi %d" % b[o + K["RRDB_ABI"]])
    return bad


def part_bytes(raw, row):
    """A lazy OP_COMP part, unpacked, in the format the part TABLE names
    (OP_T_FMT) - the header's flag describes the image only."""
    import os88lz
    at = row["off"] * row["gran"]
    if not row["flags"] & os88parts.EQU["OP_COMP"]:
        return raw[at:at + row["len"]]
    return os88lz.decompress(raw[at:at + row["zkb"]], os88parts.part_fmt(raw),
                             row["len"])


def run_gate(spine, mods, abi=None):
    """tools/rrbudget.py over a spine and modules; `abi`: a doctored copy of
    rrabi.inc to read the budgets from (its ABI_INC, patched in a child)."""
    gate = os.path.join(ROOT, "tools", "rrbudget.py")
    sp = ["--spine", spine] if spine else []
    if spine:
        sp += [a for p in DELTA_ARGS for a in ("--delta", p)]
        sp += EVERY_ARGS
        sp += [a for f in ("rrckl.bin", "rrckh.bin") for a in (
            "--cockpit", os.path.join(os.path.dirname(spine), f))]  # (2.4)
    if abi is None:
        cmd = [sys.executable, gate] + sp + mods
    else:
        cmd = [sys.executable, "-c",
               "import sys, runpy; sys.argv = sys.argv[1:]; "
               "g = runpy.run_path(%r); g['equs'].__defaults__ = (%r, None); "
               "sys.exit(g['main']())" % (gate, abi),
               gate] + sp + mods
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def machines(dirs):
    """Every pick of one alternate a slot (a superset of rrbudget's
    MACHINES: this row's own, deliberately wider)."""
    import itertools
    per = {}
    for mid, slot, _row, cls in dirs:
        if cls & K["RRMC_ALT"]:
            per.setdefault(slot, []).append(mid)
    return [set(p) for p in itertools.product(*per.values())]


def main():
    t = os88build.tree(targets=("regulus.o88",))
    d = t.dir
    spine_p = os.path.join(d, "regulus.bin")
    spine = open(spine_p, "rb").read()
    raw = open(os.path.join(d, "regulus.o88"), "rb").read()
    rows = os88parts.image_rows(raw)
    dirs = mdir(os.path.join(d, "regulus.lst"), spine)
    check(len(dirs) >= 5, "rr_mdir lists %d modules" % len(dirs),
          "an empty directory makes every per-module check below vacuous")

    # --- the spine ---------------------------------------------------------
    for p in audit_spine(spine):
        check(False, p, "REGULUS-SPEC 2 / 9")

    # --- the carve: the slots and the shared segments (no module cache
    # since RR_ABI 70, REGULUS-SPEC 7.4) ---------------------------------------
    heads, isize, image_of, read_of = [], {}, {}, {}
    row_of = {mid: row for mid, _slot, row, _cls in dirs}
    G = K["RRMC_GRP"] | K["RRMC_ALT"]   # (expanded into the slot: no
    rrgen = os.path.join(d, "rrgen")    # loader's room, 7.6)
    kits = open(os.path.join(d, "rrkit.rrg"), "rb").read()
    for mid, slot, row, cls in dirs:
        if row < len(rows):
            pb = mod_bytes(raw, rows, row, mid, rrgen, kits)
            if not check(pb is not None, "module 0x%02X is in its part %d "
                         "(THE EVERYTHING PART's or its KIT's)" % (mid, row)):
                continue
            read = len(pb)
            read_of[mid] = read
            if cls & K["RRMC_DELTA"]:
                bid = u16(pb, len(pb) - 4)
                base = mod_bytes(raw, rows, row_of[bid], bid, rrgen, kits)
                pb = undelta(pb, base)
                DELTA_ARGS.append(os.path.join(d, "%s.rrd" % [
                    n for n in os.listdir(d) if n.endswith(".bin")
                    and open(os.path.join(d, n), "rb").read() == pb][0][:-4]))
            image_of[mid] = pb
            if pb[:4] == b"RRM1":
                heads.append((pb[6], u16(pb, 8), u16(pb, 10), read,
                              bool(cls & G)))
                isize[mid] = u16(pb, 8)
    zf = "lzb" if kit_table(rrgen)[1] == 1 else "lz4"
    EVERY_ARGS.extend(["--every", os.path.join(d, "rrev.rrg"), "--kits",
                       os.path.join(d, "rrkit.rrg"), "--fmt", zf])
    import rrbudget as RB              # (RR_ABI 53: STATE's KB is derived)
    skb, why = RB.state_kb(K, os.path.join(d, "rrgen"))
    check(skb is not None, "rrbudget derives STATE's KB", why)
    pkb = RB.pstore_kb(os.path.join(d, "rrgen"))[0]    # (RR_ABI 99, 21.8: TABLES
    check(pkb > 0, "rrbudget reads THE PILOT STORE's KB "
          "(rrpstore.inc)", "TABLES' row is RR_TABLES_KB + RR_PSTORE_KB")
    cseg = [x for x in SEGS if x not in ("COMPOSE", "TABLES")]  # (2.4)
    want_kb = [0 if SLOTS[i] in BLOCKED else n
               for i, n in enumerate(slot_kb(heads))] + \
              [skb if x == "STATE" else K["RR_%s_KB" % x] for x in cseg]
    sr = srow(os.path.join(d, "regulus.lst"), spine)
    nsr = 1 + len(SLOTS) - 3            # (the block, and no V W2 X1 row: B5, 2.4)
    eq(x1_bad(sr, want_kb), [], "B5: rr_srow puts every slot but V, W2 and X1 in a "
       "row of its own, those the block's, X1 0 KB (REGULUS-SPEC 2.1.2, 2.4)",
       "THE CARVE's order (7.6)")
    check(x1_bad([0xFF, 2, 0xFF, 5, 9, 1, 3, 4, 6, 7, 8], want_kb) != [], "B5's red "
          "arm: a debug package's rr_srow (X1 a row of its own) is refused in a release")
    eq(list(sr[len(SLOTS):]), [nsr, nsr + 1, 0xFF, 0xFF, nsr + 2], "rr_srow's "
       "shared words: STATE, SCENE and MODELS rows, COMPOSE and TABLES the block's")
    got_kb = [0 if SLOTS[i] in BLOCKED + ("X1",) else rows[sr[i]]["zkb"]
              for i in range(len(SLOTS))] + \
             [r["zkb"] for r in rows[nsr:nsr + len(cseg)]]
    # --- THE ADAPTER'S BLOCK (REGULUS-SPEC 2.4, RR_ABI 125): row 0 ----------
    need_of = {}
    for mid, pb in image_of.items():
        if pb[:4] == b"RRM1":
            cls = [c for m_, _s, _r, c in dirs if m_ == mid][0]
            rd = read_of[mid]
            need_of[mid] = max(u16(pb, 8) + u16(pb, 10),
                               max(u16(pb, 8), rd) + (0 if cls & G else
                                                      K["RR_LOAD_ROOM"]))
    store = [os.path.getsize(os.path.join(d, "rrgen", "rrfst%d.bin" % i))
             for i in range(3)]
    ck = {chr(open(os.path.join(d, f), "rb").read()[2]):
          os.path.getsize(os.path.join(d, f)) + max(2304, K["RR_LOAD_ROOM"])
          for f in ("rrckl.bin", "rrckh.bin")}
    bt = btab(os.path.join(d, "regulus.lst"), spine, 4)
    blk = rows[0]["zkb"]
    eq(block_bad(bt, blk, need_of, store, ck), [], "THE ADAPTER'S BLOCK: every "
       "machine's pieces in order, each its need, the block its largest "
       "(REGULUS-SPEC 2.4)")
    red = [bt[0][:2] + (bt[0][2] - 1,) + bt[0][3:]] + bt[1:]
    check(block_bad(red, blk, need_of, store, ck) != [], "THE ADAPTER'S BLOCK's "
          "red arm: W2 a paragraph into V on one machine is refused")
    check(block_bad(bt, blk + 1, need_of, store, ck) != [], "...and a block a KB "
          "bigger than its largest machine")
    check(blk <= BLK_KB[0], "THE ADAPTER'S BLOCK %d KB, at most %d" % (blk, BLK_KB[0]),
          "a RAM saving came undone - " + BLK_KB[1])
    check(not blk + 1 <= BLK_KB[0], "...the ratchet's red arm: a block a KB "
          "over it is refused", "the ratchet is slack: tighten BLK_KB")
    for blk in (("W1", "M2", "M3", "M1", "M4", "M5", "M6", "S"),):
        rr = [sr[SLOTS.index(x)] for x in blk]
        eq(rr, list(range(rr[0], rr[0] + len(rr))), "the slots %s lie "
           "together in the carve (rows %s)" % ("+".join(blk), rr),
           "THE IMAGE is expanded in place down THE MODULE BLOCK (7.6)")
    eq(got_kb, want_kb, "the carve's scratch KB, rows 0..%d"
       % (len(want_kb) - 1),
       "REGULUS-SPEC 2: a slot's size is its occupant's budget, and the "
       "carve is what the kernel actually grants")
    check(all(not r["off"] for r in rows[:nsr + len(cseg)]),
          "the carve's rows carry no file bytes",
          "launch reads no part: a refusal costs no disk (REGULUS-SPEC 2)")
    nxt = rows[nsr + len(cseg)] if len(rows) > nsr + len(cseg) else None
    check(nxt is not None and nxt["flags"] & os88parts.EQU["OP_LAZY"]
          and min(r for _m, _s, r, _c in dirs) == nsr + len(cseg),
          "the row after MODELS is the first module's lazy part: no module "
          "cache row", "RR_ABI 70: the cache's 24KB held a second STN")
    print("t_regulus_budget: launch claim %d KB, spine %d + %d bytes"
          % (sum(got_kb), u16(spine, 8), u16(spine, 10)))

    # --- each module: directory, part, binary, header ----------------------
    by_name = {}
    ids = set()
    o = K["RR_DBG_OFF"]
    at = u16(spine, o + K["RRDB_MDIR"])
    eq([tuple(spine[at + 4 * i:at + 4 * i + 4])
        for i in range(spine[o + K["RRDB_NMOD"]])], dirs,
       "the directory the debug block names (RRDB_MDIR, RRDB_NMOD) is "
       "rr_mdir", "tools/rrbudget.py reads the classes there")
    for mid, slot, row, cls in dirs:
        ok = check(row < len(rows), "rr_mdir row %d is in the part table"
                   % row)
        if not ok:
            continue
        part = image_of.get(mid)
        if part is None:
            continue
        check(rows[row]["flags"] & os88parts.EQU["OP_LAZY"],
              "part %d (module 0x%02X) is LAZY" % (row, mid),
              "a module is read by the spine into its slot, not at launch")
        names = [n for n in os.listdir(d) if re.match(r"rr\w+\.bin$", n)
                 and open(os.path.join(d, n), "rb").read() == part]
        if not check(len(names) == 1, "part %d (module 0x%02X) equals exactly "
                     "one built module binary (found %s)" % (row, mid, names),
                     "what rrbudget gated must be what was stitched"):
            continue
        name = names[0][:-4]
        by_name[name] = os.path.join(d, names[0])
        eq((part[4], part[6]), (mid, slot),
           "%s: header (id, slot) against rr_mdir's row" % name,
           "the spine loads a module into the slot its directory names; a "
           "header that disagrees is refused at load")
        check(mid not in ids, "module id 0x%02X is listed once" % mid)
        ids.add(mid)
        for p in audit_module(name, part):
            check(False, p, "REGULUS-SPEC 2 / 4.1 / 4.2")
    check(len(by_name) == len(dirs), "every directory row resolved to a "
          "module (%d of %d)" % (len(by_name), len(dirs)))

    # --- the resident modules: classes, alternates, a slot each ------------
    ALT, KEEP = K["RRMC_ALT"], K["RRMC_GRP"]
    per_slot = {}
    for mid, slot, row, cls in dirs:
        per_slot.setdefault(slot, []).append((mid, cls))
    for slot, ms in per_slot.items():
        alt = [m for m, c in ms if c & ALT]
        check(len(alt) in (0, len(ms)) and len(alt) != 1,
              "slot %s: its %d modules are all alternates or none is (%d)"
              % (SLOTS[slot], len(ms), len(alt)),
              "an alternate is one of SEVERAL a machine picks one of; a "
              "slot whose modules take turns (M1) has none")
    cls_of = {mid: cls for mid, slot, row, cls in dirs}
    for n in ("RRM_FLT", "RRM_NAV", "RRM_SCR", "RRM_SHL", "RRM_SND",
              "RRM_STN", "RRM_TLK", "RRM_STC"):
        check(cls_of.get(K[n], 0) & KEEP and not cls_of.get(K[n], 0) & ALT,
              "%s is THE IMAGE's module (RRMC_GRP)" % n,
              "every machine loads it: it is laid with the block (7.6)")
    for n in ("RRM_VID", "RRM_VP", "RRM_VIDC", "RRM_R3D", "RRM_R3DC",
              "RRM_R3DP", "RRM_R3DH"):
        check(cls_of.get(K[n], 0) & ALT and not cls_of.get(K[n], KEEP) & KEEP,
              "%s is an alternate, a base or a kit's delta" % n,
              "this machine's own build (7.1, 7.6)")
    check(K["RRM_DBG"] not in cls_of, "the release package has no DBG row",
          "DBG is not a release feature (the owner, 2026-12-07): only a "
          "make RRDEBUG=1 package carries it (REGULUS-SPEC 16)")
    for mid, slot, row, cls in dirs:            # every module's slot is its
        for m2, s2, _r2, c2 in dirs:            # own and its alternates'
            check(s2 != slot or m2 == mid or cls & c2 & ALT,
                  "module 0x%02X shares slot %s only with its "
                  "alternates (0x%02X there)" % (mid, SLOTS[slot], m2),
                  "a module is resident: another occupant overwrites it")
    size = {part_id: len(open(pth, "rb").read()) for part_id, pth in
            ((open(pth, "rb").read()[4], pth) for pth in by_name.values())}

    # --- the gate itself, and its red arm ----------------------------------
    mods = list(by_name.values())
    rc, out = run_gate(spine_p, mods)
    eq(rc, 0, "tools/rrbudget.py over the tree's spine and modules",
       "make regulus would have refused this package:\n" + out)
    check("no module cache" in out,
          "the gate printed its residency line",
          "no line means it never found the directory: the slot rule is "
          "not being checked:\n" + out)
    import rrbudget
    kk = rrbudget.equs()
    rrbudget.equs(rrbudget.SPINE_ASM, kk)
    imgs = {mid: size[mid] for mid in size}
    nms = {mid: "0x%02X" % mid for mid in size}
    shared = [(mid, K["RRS_V"] if mid == K["RRM_STN"] else slot, row, cls)
              for mid, slot, row, cls in dirs]
    _l, bad = rrbudget.slot_check(kk, shared, imgs, nms)
    check(any("shares slot" in b for b in bad), "rrbudget refuses STN "
          "put in VID's slot (%s)" % bad,
          "the PIN module would be overwritten at a mode change")
    with tempfile.TemporaryDirectory() as tmp:
        src = open(ABI_INC, encoding="utf-8").read()
        txt, n = re.subn(r"^(RR_MODELS_KB\s+equ\s+)\d+",
                         lambda m: m.group(1) + "400", src, flags=re.M)
        check(n == 1, "doctoring rrabi.inc: RR_MODELS_KB found once")
        pth = os.path.join(tmp, "rrabi.inc")
        open(pth, "w", encoding="utf-8").write(txt)
        rc, out = run_gate(spine_p, mods, abi=pth)
        check(rc != 0 and "launch claim" in out, "rrbudget refuses a launch "
              "claim over the ceiling (rc %d)" % rc,
              "a gate that passes this would let it ship:\n" + out)
        # STN grown 16KB: the spine's slot table is stale
        nav = [pth for pth in mods if open(pth, "rb").read()[4]
               == K["RRM_STN"]][0]
        nb = bytearray(open(nav, "rb").read()) + bytes(16384)
        struct.pack_into("<H", nb, 8, len(nb))
        p2 = os.path.join(tmp, os.path.basename(nav))
        open(p2, "wb").write(nb)
        rc, out = run_gate(spine_p, [p2 if m == nav else m for m in mods])
        check(rc != 0 and "a stale rrlayout.inc" in out, "rrbudget refuses a "
              "spine whose slot M4 STN has outgrown (rc %d)" % rc,
              "the load would refuse the module (RRE_SIZE):\n" + out)
    # THE EVERYTHING PART AND THE KITS (7.6): the tree's pass, and every
    # red arm the gate owes
    lay = rrbudget.layout(mods, kk, [], {n[:-4]: open(p, "rb").read()
                                         for p in DELTA_ARGS
                                         for n in [os.path.basename(p)]})
    evp, kitp = EVERY_ARGS[1], EVERY_ARGS[3]
    ok_l, ok_b = rrbudget.every_check(kk, dirs, lay, evp, kitp, zf, rrgen)
    eq(ok_b, [], "rrbudget.every_check passes the tree's everything part "
       "and kits")
    check(sum(x.startswith("rrbudget: door ") for x in ok_l) == 4,
          "...with a door line for each of the four machines (%s)" % ok_l[-1:])
    check(not any(x.startswith("WATCH ") for x in ok_l),
          "no door WATCH at the tree's reads")
    sv = rrbudget.DOOR_WATCH
    rrbudget.DOOR_WATCH = 1
    try:
        wl, _b = rrbudget.every_check(kk, dirs, lay, evp, kitp, zf, rrgen)
    finally:
        rrbudget.DOOR_WATCH = sv
    check(sum(x.startswith("WATCH the first door") for x in wl) == 4,
          "rrbudget WATCHes every machine's door past DOOR_WATCH (%s)"
          % wl[-1:])
    ev = bytearray(open(evp, "rb").read())
    ents = [struct.unpack_from("<BBHHHHBB", ev, 8 + 12 * i)
            for i in range(ev[3])]
    mi = [i for i, e in enumerate(ents) if e[0] == 0][1]    # (NAV, M2)
    with tempfile.TemporaryDirectory() as tmp:
        bad_ev = bytearray(ev)
        struct.pack_into("<H", bad_ev, 8 + 12 * mi + 8, ents[mi][5] + 16)
        gp = os.path.join(tmp, "rrev.rrg")
        open(gp, "wb").write(bad_ev)
        _l, bad = rrbudget.every_check(kk, dirs, lay, gp, kitp, zf, rrgen)
        check(any("of THE IMAGE, its slot" in b for b in bad), "rrbudget "
              "refuses a module off its slot's offset in THE IMAGE (%s)"
              % bad[:1])
        bad_ev = bytearray(ev)
        bi = [i for i, e in enumerate(ents) if e[0] == ord("B")][0]
        bad_ev[8 + 12 * bi + 10] = K["RRM_VP"]
        open(gp, "wb").write(bad_ev)
        _l, bad = rrbudget.every_check(kk, dirs, lay, gp, kitp, zf, rrgen)
        check(any("bases" in b for b in bad), "rrbudget refuses bases that "
              "are not the directory's (%s)" % bad[:1])
    short = dict(lay)
    short["S"] = (lay["S"][0] - 1, lay["S"][1])
    _l, bad = rrbudget.every_check(kk, dirs, short, evp, kitp, zf, rrgen)
    check(any("overtake" in b for b in bad), "rrbudget refuses THE IMAGE "
          "overtaking its own stream - the block's last slot a KB short (%s)"
          % bad[:1])
    # SECTION A IS ANY SIZE (7.6.9): padded past 64KB it passes, its reads
    # counted; padded past the block's room for a base's scratch, refused
    import rrgroup
    gk = rrgroup.equs()
    bases = [os.path.join(d, n) for n in ("rrvid.bin", "rr3dh.bin")]
    datas = [os.path.join(rrgen, n) for n in ("rrtext.bin", "rrart.bin",
                                              "rrprops.bin")] + \
        [os.path.join(rrgen, "rrtops%d.bin" % i) for i in range(1, 7)]
    emods = [os.path.join(d, n + ".bin") for n in (
        "rrflt", "rrnav", "rrscr", "rrshl", "rrstn", "rrtlk", "rrstc",
        "rrsnd")]
    lyp = os.path.join(rrgen, "rrlayout.inc")
    nat, ioff = rrgroup.build_every(bases, datas, emods, gk, zf, rrgen, lyp)
    eq(bytes(nat), bytes(ev), "rrgroup.py rebuilds the tree's everything "
       "part byte for byte")
    blk = sum(lay[x][0] * 1024 for x in rrbudget.MBLOCK)
    for to, fits in ((ioff + 70000, True), (blk - 20000, False)):
        with tempfile.TemporaryDirectory() as tmp:
            gp = os.path.join(tmp, "rrev.rrg")
            open(gp, "wb").write(rrgroup.build_every(
                bases, datas, emods, gk, zf, rrgen, lyp, to - ioff)[0])
            wl, bad = rrbudget.every_check(kk, dirs, lay, gp, kitp, zf, rrgen)
        if fits:
            eq(bad, [], "a section A of %d bytes passes the gate (any size)"
               % to)
            nr = [x for x in wl if x.startswith("rrbudget: door ")]

            def counted(x):
                m = re.search(r"kit +(\d+) \+ section A +(\d+) \+ THE IMAGE "
                              r"+(\d+) = +\d+ bytes in (\d+) READ_ATs", x)
                if not m:
                    return False
                k, a, im, n = (int(v) for v in m.groups())
                return (a > 65536 and rrbudget.group_reads(a) >= 2
                        and n == sum(rrbudget.group_reads(v)
                                     for v in (k, a, im)))
            check(nr and all(counted(x) for x in nr),
                  "...its reads counted: section A's two or more, each run's "
                  "own (%s)" % nr[-1:])
        else:
            check(any("scratch" in b for b in bad),
                  "a section A that leaves no scratch for a base is refused "
                  "(%s)" % bad[:1])
    with tempfile.TemporaryDirectory() as tmp:
        victim = max(mods, key=lambda p: os.path.getsize(p))
        b = bytearray(open(victim, "rb").read())
        over = bytearray(b)             # image + bss one byte past 64KB
        struct.pack_into("<H", over, 10, 65537 - len(b))
        wrong = bytearray(b)
        wrong[5] = (K["RR_ABI"] + 1) & 0xFF
        verbs = bytearray(b)
        struct.pack_into("<H", verbs, K["RRH_VERBS"], len(b) + 2)
        for tag, img, gate_sees, mine in (
                ("over a 64KB segment", over, "64KB segment",
                 "64KB segment"),
                ("wrong abi", wrong, "abi", "abi"),
                ("verb outside its image", verbs, None, "verb 0")):
            p = os.path.join(tmp, "doctored.bin")
            open(p, "wb").write(img)
            if gate_sees:
                rc, out = run_gate(spine_p, [p])
                check(rc != 0 and gate_sees in out,
                      "rrbudget refuses a module %s (rc %d)" % (tag, rc),
                      "a gate that passes this would let it ship:\n" + out)
            probs = audit_module("doctored", bytes(img))
            check(any(mine in q for q in probs),
                  "this row's own audit refuses a module %s (%s)"
                  % (tag, probs), "the row's red arm")
        # THE WATCH (REGULUS-SPEC 2): past 40KB a WARNING in the table and
        # NOT a failure - the owner's "fail at 52KB just means a 52KB limit"
        watch = bytearray(b)
        struct.pack_into("<H", watch, 10, 41 * 1024 - len(b))
        p = os.path.join(tmp, "watched.bin")
        open(p, "wb").write(watch)
        rc, out = run_gate(None, [p])
        check("WATCH module" in out and rc == 0, "rrbudget WATCHES a 41KB module and fails "
            "nothing for it", "the watch is a warning, never a limit:\n" + out)
        # A SLOT TABLE THAT DISAGREES WITH THE BUILD: the spine assembled
        # for these modules, one module grown a KB past its slot
        grown = bytearray(b)
        struct.pack_into("<H", grown, 10, u16(b, 10) + 2048)
        p = os.path.join(tmp, os.path.basename(victim))
        open(p, "wb").write(grown)
        rc, out = run_gate(spine_p, [m if m != victim else p for m in mods])
        check(rc != 0 and "stale rrlayout.inc" in out, "rrbudget refuses a "
              "spine whose slot table these modules disagree with (rc %d)"
              % rc, "a slot smaller than its module would be overrun:\n"
              + out)
        big = bytearray(spine)
        struct.pack_into("<H", big, 10, 65536 - u16(spine, 8) + 1)
        check(any("64KB" in q for q in audit_spine(bytes(big))),
              "this row's own audit refuses a spine one byte over 64KB")
    # --- THE RAM RATCHETS (the audit's Part B) -----------------------------
    kb = slot_kb(heads)
    for name, (most, item) in sorted(RAM_KB.items()):
        i = SLOTS.index(name)
        check(kb[i] <= most, "slot %s needs %d KB, at most %d" % (
            name, kb[i], most), "a RAM saving came undone - " + item)
    sb = u16(spine, 10)
    check(sb <= SPINE_BSS[0], "the spine's bss is %d bytes, at most %d" % (
        sb, SPINE_BSS[0]), "a RAM saving came undone - " + SPINE_BSS[1])
    nine = sb + 8 * K["RRRS_SIZE"]          # (the red arm: nine records again)
    check(nine > SPINE_BSS[0], "C1's red arm: a spine holding nine slot "
          "records (%d bytes of bss) is past the ratchet" % nine)
    rrgen = os.path.join(d, "rrgen")
    src = open(os.path.join(ROOT, "apps", "regulus", "rrshl.asm")).read()
    eq(b1_bad(shl_map(src, rrgen)), [], "B1: NEW RUN's block lies over the "
       "black box's buffer (REGULUS-SPEC 15.4.1)")
    red = src.replace("%assign SB SH_SBUF_SB ", "%assign SB SB ", 1)
    check(red != src and b1_bad(shl_map(red, rrgen)) != [], "B1's red arm: "
          "the overlay taken out is refused")
    # THE STATION CORE (19.13.3): TLK as built is the slot the build carved;
    # the red arm is TLK with the core assembled back in as SOURCE (the
    # thunks' file swapped for the core's code), past the ratchet
    src = open(os.path.join(ROOT, "apps", "regulus", "rrtlk.asm")).read()
    eq(tlk_kb(src, rrgen), kb[SLOTS.index("M5")], "this row assembles TLK to the "
       "slot the build carved")
    stc = open(os.path.join(ROOT, "apps", "regulus", "rrstc.asm")).read()
    own = stc[stc.index("st_hpat:"):stc.index("RR_MODULE_END")]   # (the core's
    red = src.replace('%include "rrstcx.inc"', '%include "rrstnc.inc"\n%include "rrderive.inc"'
                      '\nSTC_N equ 0\nstc_bind:\n    ret\n' + own, 1)   # own tables, cs:)
    tb = tlk_bytes(src, rrgen)
    check(tb is not None and tb <= TLK_BYTES[0], "TLK needs %s bytes, at most %d"
          % (tb, TLK_BYTES[0]), "a RAM saving came undone - " + TLK_BYTES[1])
    redt = src.replace('%include "rrstcx.inc"', '%include "rrstcx.inc"\n'
                       '    times 26 db 0', 1)          # (the three tables back)
    rt = tlk_bytes(redt, rrgen)
    check(redt != src and rt is not None and rt > TLK_BYTES[0], "TLK's byte "
          "ratchet's red arm: 26 bytes back in TLK (%s) is past it" % rt)
    rk = tlk_kb(red, rrgen)
    check(red != src and rk is not None and rk > RAM_KB["M5"][0], "the station core's "
          "red arm: TLK with the core as source again (%s KB) is past the ratchet" % rk)
    # ...and THE FRONT at one offset in the three (tools/rrstcchk.py, which
    # the build runs): as built it passes; a doctored tree whose STN lays one
    # byte more before its tables - a name the core reads elsewhere in STN -
    # is refused
    ck = [sys.executable, os.path.join(ROOT, "tools", "rrstcchk.py"), "--build", d]
    r = subprocess.run(ck, capture_output=True, text=True)
    check(r.returncode == 0, "rrstcchk holds the core's FRONT to STN's and TLK's",
          r.stdout + r.stderr)
    with tempfile.TemporaryDirectory() as tmp:
        rd = os.path.join(tmp, "regulus")
        shutil.copytree(os.path.join(ROOT, "apps", "regulus"), rd)
        f = os.path.join(rd, "rrstncd.inc")
        txt = open(f).read()
        open(f, "w").write("%ifdef ST_PARTB\n    db 0\n%endif\n" + txt)
        r = subprocess.run(ck + ["--src", rd], capture_output=True, text=True)
        check(r.returncode != 0 and "THE FRONT's" in r.stdout, "rrstcchk's red arm: "
              "STN's FRONT a byte longer than the core's is refused", r.stdout + r.stderr)
    # THE HELD-TWICE RATCHET (REGULUS-SPEC 3.1): the build's listings, each
    # module's charged total its image; the red arm is a module assembled
    # with a shared include it does not need (SND with R3D's geometry)
    import rrdups
    h2 = rrdups.held_twice(d)
    eq(held2_bad(h2), [], "the held-twice ratchet: %d bytes held twice by "
       "co-resident modules (tools/rrdups.py), each include at its allowance"
       % sum(v[0] for v in h2.values()), "REGULUS-SPEC 3.1")
    src = open(os.path.join(ROOT, "apps", "regulus", "rrsnd.asm")).read()
    i = src.rindex("    RR_MODULE_END")
    red = held2_red(d, rrgen, "rrsnd", src[:i] + '%include "rrgeom.inc"\n' + src[i:])
    check(red is not None and any(x.startswith("rrgeom.inc is held twice by")
                                  and "at most" in x for x in held2_bad(red)),
          "the held-twice ratchet's red arm: SND with rrgeom.inc assembled in "
          "is refused", red and "; ".join(held2_bad(red)))
    # H1 (the plan's): SHL assembles rrsim.inc's presets alone - its other
    # tables fenced (FSIM_PRESETS); the red arm is the fence taken out
    src = open(os.path.join(ROOT, "apps", "regulus", "rrshl.asm")).read()
    doc = src.replace("%define FSIM_PRESETS", "%define FSIM_PRESETS_OFF", 1)
    red = held2_red(d, rrgen, "rrshl", doc)
    check(doc != src and red is not None and any(
        x.startswith("rrsim.inc is held twice by") and "at most" in x
        for x in held2_bad(red)), "H1's red arm: SHL with all of rrsim.inc "
        "again is refused", red and "; ".join(held2_bad(red)))
    # N1 (17.21.1): SCR far-calls NAV's arithmetic; the red arm is SCR with
    # it as SOURCE again - rrnavm.inc whole, NAV's tables, rrfuel.inc
    src = open(os.path.join(ROOT, "apps", "regulus", "rrscr.asm")).read()
    doc = (src.replace('%include "rrnavx.inc"\n%define NVM_SCR\n', 'NVX_N equ 0\n', 1)
              .replace("%define NV_NOMATH", "%define NV_NOMATH_OFF", 1)
              .replace("    call nvx_bind ", "    ; nvx_bind ")
              .replace('%include "rrstnrec.inc"', '%include "rrfuel.inc"\n%include "rrstnrec.inc"', 1))
    red = held2_red(d, rrgen, "rrscr", doc)
    check(red is not None and sum(1 for x in held2_bad(red) if "at most" in x and
                                  x.split()[0] in ("rrnavm.inc", "rrnav.inc", "rrfuel.inc")) == 3,
          "N1's red arm: SCR with NAV's arithmetic, its tables and jump fuel's "
          "stock as source again is refused, all three", red and "; ".join(held2_bad(red)))
    # B3: THE PACKED STORE (19.11.5) - the store the build laid, and the
    # same layout with every topic kept whole (the red arm) above the line
    import rrtext as X
    m = re.search(r"^RRK_STORE equ (\d+)", open(os.path.join(rrgen, "rrtopic.inc")).read(), re.M)
    sb = int(m.group(1))
    check(-(-sb // 1024) <= STORE_KB[0], "the topic store is %d bytes (%d KB), at most %d KB"
          % (sb, -(-sb // 1024), STORE_KB[0]), "a RAM saving came undone - " + STORE_KB[1])
    eq(sb, X.store_offsets()["_end"], "B3: the build's store is rrtext's packed layout")
    keep = X.UNPACKED
    X.UNPACKED = tuple(X.TOPICS)
    try:
        whole = X.store_offsets()["_end"]
    finally:
        X.UNPACKED = keep
    check(-(-whole // 1024) > STORE_KB[0], "B3's red arm: every topic kept whole is %d bytes, "
          "over the ratchet's %d KB" % (whole, STORE_KB[0]))
    # B4: MODELS sized to what it holds (11.6.4) - the KB, the regions laid
    # end to end, and the fence: a region grown alone fails rrabi.inc's sum
    check(K["RR_MODELS_KB"] <= MODELS_KB[0], "MODELS is %d KB, at most %d"
          % (K["RR_MODELS_KB"], MODELS_KB[0]), "a RAM saving came undone - " + MODELS_KB[1])
    eq((K["RRP_OFF"], K["RR_ARTB_OFF"], K["RR_ARTB_OFF"] + K["RR_ARTB_SIZE"]),
       (X.TOPIC_WIN + X.TOPIC_ROOM, K["RRP_OFF"] + K["RRP_ROOM"], K["RR_MODELS_KB"] * 1024),
       "B4: the window to RRP_OFF, the PROPS' room, the art buffer to MODELS' end")
    abi = open(ABI_INC).read()

    def abi_ok(text):
        with tempfile.TemporaryDirectory() as tmp:
            open(os.path.join(tmp, "rrabi.inc"), "w").write(text)
            open(os.path.join(tmp, "t.asm"), "w").write('%include "rrabi.inc"\n')
            return subprocess.run(["nasm", "-f", "bin", "-I" + tmp + "/", "-o",
                                   os.path.join(tmp, "t.bin"), os.path.join(tmp, "t.asm")],
                                  capture_output=True).returncode == 0
    red = re.sub(r"^RRP_ROOM(\s+)equ \d+", lambda mm: "RRP_ROOM%sequ %d" % (
        mm.group(1), K["RRP_ROOM"] + 1024), abi, count=1, flags=re.M)
    check(abi_ok(abi) and red != abi and not abi_ok(red), "B4's red arm: RRP_ROOM grown "
          "by 1KB alone fails rrabi.inc's sum (MODELS must grow with it)")
    done("t_regulus_budget")


if __name__ == "__main__":
    main()
