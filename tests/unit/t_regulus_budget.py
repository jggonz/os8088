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
  * THE CARVE (REGULUS-SPEC 2.5, the size pass, 2026-12-12) is ONE OP_ZERO row cut at
    paragraphs, its pieces exactly what this row DERIVES for each slot from
    the stitched modules' own headers (REGULUS-SPEC 2: the largest
    occupant's image + bss or image + RR_LOAD_ROOM, in whole paragraphs;
    THE MODULE BLOCK whole sectors), THE ADAPTER'S BLOCK, the shared
    segments' contents and THE TOPIC STORE, read off the assembled spine's
    rr_spara and rr_slotn, and its KB the launch claim - and NO module cache
    row (RR_ABI 70): the row after THE CARVE is the first lazy module;
  * THE RESIDENT MODULES (REGULUS-SPEC 7.4): every module with alternates
    is marked so and no other is; FLT, NAV, SCR, SHL, SND and STN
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
    (the spine's rr_spara, read out of the assembled image); rrgroup.py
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

  * THE HELD-TWICE RATCHET (REGULUS-SPEC 3.1, plans/completed/REGULUS-SHARED-RAM-
    PLAN.md D6): tools/rrdups.py's bytes per include held twice by the
    co-resident modules, off the build's listings, each at HELD2 exactly -
    more fails, fewer fails until HELD2 is lowered. Red arms: SND with
    rrgeom.inc assembled in; SHL with all of rrsim.inc (H1), with its
    own presets (H2); SCR with
    NAV's arithmetic as source again (N1); SCR with its own ms_end
    again (nvx_mend, RR_ABI 152); FLT with the derived ship,
    its tables and the engine records as source again (F1).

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
SLOTS = ("V", "W1", "W2", "M1", "S", "X1", "M2", "M3", "M4")
SEGS = ("STATE", "SCENE", "COMPOSE", "TABLES", "MODELS")
# REGULUS-SPEC 4.2: the slot-class verbs, so a module in a slot has at least
# 4 + this many. (W2 has DRAW; M1 TICK, FRAME; V PRESENT, HUD, PICK, SETUP,
# OPTS.)
CLASS_VERBS = {"V": 5, "W1": 2, "W2": 1, "M1": 2, "S": 1, "X1": 1,
               "M2": 2, "M3": 2, "M4": 2}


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


def slot_bytes(heads):
    """This row's own derivation of the slot table (REGULUS-SPEC 2, 2.5) from
    [(slot, image, bss, bytes read)]: by slot, BYTES in whole paragraphs.
    What is read into a slot is the image or a delta's part (7.5); the
    module block's last slot (S) keeps THE IMAGE's 512-byte in-place margin
    past its image (7.6). A slot no module is built for: 0."""
    out = [0] * len(SLOTS)
    for slot, image, bss, read, grp in heads:
        n = max(image + bss, max(image, read) + (0 if grp else K["RR_LOAD_ROOM"]))
        if grp and slot == SLOTS.index("S"):
            n = max(n, image + 512)
        out[slot] = max(out[slot], para(n) * 16)
    return out


def slot_kb(heads):
    """slot_bytes in KB, rounded up (THE RAM RATCHETS are written in KB)"""
    return [-(-n // 1024) for n in slot_bytes(heads)]


BLOCKED = ("V", "W2")      # slots that are pieces of THE ADAPTER'S BLOCK
                            # (REGULUS-SPEC 2.4, RR_ABI 125): no row


MBLOCK = ("W1", "M2", "M4", "M3", "M1", "S")   # THE MODULE BLOCK (7.6)


def carve_bad(sp, sn, want, blkp, segs, tsp, total, zkb):
    """THE CARVE (REGULUS-SPEC 2.5, the size pass, 2026-12-12), this row's own reading of
    the ASSEMBLED spine: rr_spara (a paragraph per rr_segd word, 0FFFFh
    rr_bcut's) and rr_slotn (a slot's bytes, 0 the block's) against this
    row's own derivation - THE MODULE BLOCK's slots from paragraph 0 in
    MBLOCK order, each its need (`want`), the block a whole number of
    SECTORS; THE ADAPTER'S BLOCK (`blkp` paragraphs) at its end; STATE,
    SCENE and MODELS (`segs`: their paragraphs) and THE TOPIC STORE (`tsp`
    at `total`'s ...) after it, one after another; V, W2 and a release
    package's X1 (B5, 2.1.2) the block's; the one row `zkb` KB, the whole
    rounded up to a KB. -> (problems, the block's paragraph)"""
    bad = []
    off = [SLOTS.index(n) for n in BLOCKED + ("X1",)]
    if [sp[i] for i in off] != [0xFFFF] * len(off):
        bad.append("V, W2 and X1 are not the block's (0FFFFh): %r" % (sp,))
    if list(sn) != [0 if i in off else want[i] for i in range(len(SLOTS))]:
        bad.append("rr_slotn %r is not the slots' needs %r" % (sn, want))
    at = 0
    for x in MBLOCK:
        i = SLOTS.index(x)
        if sp[i] != at:
            bad.append("slot %s at paragraph %d, not %d" % (x, sp[i], at))
        at += want[i] // 16
    at = (at + 31) & ~31                # (THE MODULE BLOCK: whole sectors)
    blk = at
    at += blkp
    n = len(SLOTS)
    for x, np_ in segs:
        if sp[n + SEGS.index(x)] != at:
            bad.append("%s at paragraph %d, not %d" % (x, sp[n + SEGS.index(x)], at))
        at += np_
    for x in ("COMPOSE", "TABLES"):
        if sp[n + SEGS.index(x)] != 0xFFFF:
            bad.append("%s is not the block's (0FFFFh)" % x)
    if tsp != at:
        bad.append("THE TOPIC STORE at paragraph %d, not %d" % (tsp, at))
    at += para(total)
    if zkb != -(-at // 64):
        bad.append("the carve is %d KB, its pieces %d paragraphs" % (zkb, at))
    return bad, blk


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


def block_bad(bt, at0, blkp, need_of, store, ck):
    """THE ADAPTER'S BLOCK (REGULUS-SPEC 2.4), this row's own reading: every
    R3D build has a row; on its machine (VID by the door's rule: R3DC's
    VIDC, R3DP's VP, else VID) TABLES (RRF_OFF + that adapter's pilot store),
    V, W2, COMPOSE (the header; the frame where R3D composes, R3DC and R3D;
    the 'L' composer's canvas on CGA and mode 0Dh) and the composer's home
    follow one another, each at least its need, the home to the block's end;
    and the block is no bigger than the largest machine needs. `at0`: the
    block's paragraph in THE CARVE (rr_btab's are the carve's, 2.5); `blkp`
    its paragraphs."""
    import rrbudget
    bad, top = [], 0
    r3 = {K["RRM_R3DC"]: (K["RRM_VIDC"], True, "L", 1),
          K["RRM_R3DP"]: (K["RRM_VP"], False, "L", 2),
          K["RRM_R3DH"]: (K["RRM_VID"], False, "H", 0),
          K["RRM_R3D"]: (K["RRM_VID"], True, "H", 0)}
    if sorted(r[0] for r in bt) != sorted(r3):
        bad.append("rr_btab's machines %s are not the four R3D builds"
                   % [r[0] for r in bt])
    bt = [(r[0],) + tuple(x - at0 for x in r[1:5]) + r[5:] for r in bt]
    for rid, v, w, c, h, vcap, wcap, hcap in bt:
        if rid not in r3:
            continue
        vid, comp, letter, st = r3[rid]
        cmp_ = max(256, K["RR_COMP_PIX"] + K["RRD_FRAME1" if letter == "H"
                                             else "RRD_FRAME2"] if comp else 0)
        want = [("TABLES", 0, K["RRF_OFF"] + store[st]), ("V", v, need_of[vid]),
                ("W2", w, need_of[rid]), ("COMPOSE", c, cmp_), ("home", h, ck[letter])]
        for (n1, a1, b1), (n2, a2, _b2) in zip(want, want[1:]):
            if a2 < a1 + para(b1):
                bad.append("machine %d: %s at paragraph %d overlaps %s's %d "
                           "bytes at %d" % (rid, n2, a2, n1, b1, a1))
        if h + para(ck[letter]) > blkp:
            bad.append("machine %d: the home past the block" % rid)
        if vcap < need_of[vid] or wcap < need_of[rid] or hcap < ck[letter]:
            bad.append("machine %d: a capacity under its need" % rid)
        if hcap != min(0xFFFF, (blkp - h) * 16):   # (the home's bytes, to the block's end)
            bad.append("machine %d: the home's bytes are not to the block's "
                       "end" % rid)
        top = max(top, h + para(ck[letter]))
    # THE RUN'S HEADROOM (REGULUS-SPEC 23.14.1, 2026-12-11): past the
    # largest machine's pieces, the paragraphs until EVERY machine's home -
    # the least's too - holds RUNRAM_TARGET, and no paragraph more (2.5)
    homes = [r[4] for r in bt if r[0] in r3]
    runx = max([h + para(rrbudget.RUNRAM_TARGET) + para(rrbudget.RUNRAM_M)  # (23.20: the
                for h in homes] or [0])                         # mission segment behind it)
    if blkp != max(top, runx):
        bad.append("the block is %d paragraphs and the largest machine needs "
                   "%d, the run's headroom %d" % (blkp, top, runx))
    if homes and min((blkp - h) * 16 for h in homes) < rrbudget.RUNRAM_TARGET + rrbudget.RUNRAM_M:
        bad.append("a home short of THE RUN'S RAM's target (23.14.1)")
    return bad


# THE RAM RATCHETS: the most KB a slot (by name) may need now. A saving that
# comes undone fails here (the audit's Part B, its item named)
BLK_KB = (177, "151 -> 177 KB (REGULUS-SPEC 23.20, the owner's 2026-12-14, RR_ABI 189: "
              "THE RUN'S RAM two segments - the home RRE_ESEG 36 KB and THE MISSION "
              "SEGMENT RRE_MSEG 54 KB behind it, every machine; spent out of the "
              "ceiling's headroom on purpose, REGULUS NEEDS 416 -> 443 of 454 KB). "
              "B2: THE ADAPTER'S BLOCK - V, W2, COMPOSE, TABLES and the "
              "composer's home one row cut per machine (REGULUS-SPEC 2.4); +32 "
              "KB at RR_ABI 134, THE RUN'S HEADROOM (23.14.1): the encounter "
              "sets in THE RUN'S RAM, the largest home one segment - spent "
              "deliberately out of the ceiling's headroom, not a saving undone; "
              "140 -> 156 KB (2026-12-11, owner-approved, no RR_ABI change): "
              "THE RUN'S RAM a whole segment on EVERY machine (rrbudget."
              "RUNRAM_TARGET), RR_RUNRAM_LEAST 49,872 -> 65,519 on VGA/EGA, "
              "the least; the launch claim 428 -> 444 of 454 KB, 10 KB headroom; "
              "156 -> 151 KB (2026-12-12, the coordinator by the owner's "
              "standing rule: THE RUN'S RAM gets what is left, 64 KB its cap): "
              "wave C1's contraband and surface markets with wave B's "
              "skimming, RR_RUNRAM_LEAST 65,519 -> 60,399 - the size pass "
              "gives it back; 151 -> 147 KB (the size pass, REGULUS-SPEC "
              "8.2.1): the 'L' canvas in its home, the lines' pieces before "
              "COMPOSE's pixels; 147 -> 144 KB: R3D's by-x tables bytes alone (11.4.2); "
              "144 -> 149 KB (2026-12-12, the owner): THE RUN'S RAM a whole "
              "segment again, RR_RUNRAM_LEAST 60,399 -> 65,519 - given back "
              "by the size pass; 149 -> 147 KB (the size pass's cross-module "
              "pass, 17.21.3): R3D's guest slot RRP_GUEST 1024 -> 720 - the "
              "block 150,704 -> 150,400 bytes (148 KB measured at 641a9532); "
              "147 -> 153 KB (2026-12-13, the owner: the performance work, "
              "docs/plans/REGULUS-PERF-PLAN.md 7) - R3D keeps eight discs' "
              "rows and two ships' records and carries the code that replays "
              "them (REGULUS-SPEC 11.3, 11.3.6): +6.7 KB a build, less the "
              "1.8 KB its trim gave back (the tables' rows signed bytes, "
              "R3_KBUF 640 -> 512); 153 -> 151 KB (RR_ABI 188, 2026-12-13, "
              "the owner: ONE MESH A MODEL, REGULUS-SPEC 11.6.6) - R3D's "
              "own models' mid and far meshes and their conversion out, "
              "r3_hfp a row a model, RRP_GUEST 720 -> 352: the block "
              "156,096 -> 153,952 bytes")
RAM_KB = {"M1": (40, "(39 -> 40 KB, 2026-12-14, ACCEPTED by the owner: the SECOND attract demo, REGULUS-SPEC 15.3 - kite-raider-s4-person.rrc kept packed, 616 bytes, the first re-made 433 -> 469, and the 13-byte toggle: SHL's image +665.) (48 -> 39 KB at the SHL size pass of 2026-12-13, REGULUS-SPEC 15.10.8: NEW RUN's descriptions and pilots' words kept PACKED, unpacked into NEW RUN's block - SHL's need 40,467 -> 39,717.) B1: the black box's buffer over NEW RUN's bss "
                     "(REGULUS-SPEC 15.4.1); B7: the attract demo kept packed "
                     "(19.11.6); 44 -> 45 KB ACCEPTED by the owner "
                     "(2026-12-09) for the RESULT scenes (SHL's image); "
                     "45 -> 48 KB at RR_ABI 155 (THE PILOTS FINISHED, "
                     "REGULUS-SPEC 25.3): +4,259 bytes, 44,353 -> 48,612 - "
                     "five more NEW RUN faces, 12 tiles each on every "
                     "adapter (CGA 960, VGA 1,920, Hercules 2,184 of tiles), "
                     "the kit and jump-tank rows and the end mission's give; "
                     "the launch claim 427 of 454 KB, 27 KB headroom - "
                     "RAISED for the owner's request, AWAITING the owner's "
                     "approval"),
          "M3": (34, "N1 (REGULUS-SPEC 17.21.1, RR_ABI 145): NAV's "
                     "arithmetic and its tables, and jump fuel's stock, "
                     "far-called in NAV through rrnavx.inc - SCR 30,334 -> "
                     "28,042 bytes; 28 -> 29 KB for the mission log's "
                     "Concept A and STANDING strip (REGULUS-SPEC 24.13.1-2, "
                     "no ABI change): +631 bytes, SCR 28,332 (340 idle) -> "
                     "28,963; the launch claim 427 of 454 KB - "
                     "owner-approved, 2026-12-11; 29 -> 30 KB for JUMP FUEL "
                     "IN UNITS (REGULUS-SPEC 27.4, 27.13; B1 +335 image +193 "
                     "bss - the lanes' costs and the fuel-cheapest keys, the "
                     "way line; B2 +518 +257 - the lanes' digits and their "
                     "cells): SCR 28,963 -> 30,266, the launch claim 429 of "
                     "454 KB - allowed by the coordinator's brief (M2 33 -> "
                     "34 KB beside it), REPORTED for the owner's approval; "
                     "30 -> 32 KB for THE PRICE ENGINE (REGULUS-SPEC 28.14, "
                     "wave C1, RR_ABI 167: rrtrade.inc and its tables, "
                     "+2,105 image +164 bss): SCR 30,287 -> 32,556, the "
                     "launch claim 432 of 454 KB - allowed by the C1 brief "
                     "(grow a slot by a KB where needed), REPORTED; 32 -> 34 "
                     "KB at RR_ABI 168-169 (gas-giant skimming, REGULUS-SPEC "
                     "27.12; C1's find, docking scan, surface market and "
                     "landing, 28.11-28.12): SCR 32,556 -> 33,976"),
          "M4": (59, "(58 -> 59 KB at THE SYSTEM'S CAP and FIVE UPGRADE GRADES, RR_ABI 192, REGULUS-SPEC 24.9.4 and 12.7.5.3, the owner's 2026-12-14 \"STN/SHL may grow modestly\": +289 image, 59,196 -> 59,485, 93 past 58 KB; REPORTED.) (57 -> 58 KB at `mstep open`, REGULUS-SPEC 24.11.1, the owner's 2026-12-13 \"Station can grow\": +12 image, 58,363 -> 58,375, 7 past 57 KB; the carve unchanged, 407,488 bytes - the module block's sector padding takes the slot's +16.) (58 -> 57 KB at the STN size pass 3 of 2026-12-13, REGULUS-SPEC 19.13.4.2: 59,392 -> 58,363 bytes.) (59 -> 58 KB at the disk pass of 2026-12-13.) THE STATION ONE MODULE (REGULUS-SPEC 19.13.4, RR_ABI "
                     "146): STN, TLK (slot M5, 18 KB) and the station core "
                     "(STC, slot M6, 8 KB) one module again - one copy of "
                     "the core and of the bss, no far pointers, no FRONT: "
                     "39 + 18 + 8 = 65 KB of slots -> 56 KB, 56,731 bytes "
                     "(was 64,914 in the three). Before 146: 38 -> 39 KB at "
                     "the merge of RR_ABI 140 (missions M2) and 141 (the "
                     "goods, 19.18.16), owner-approved build, 2026-12-09. "
                     "56 -> 57 KB at RR_ABI 149 (the talk rolls' R4, "
                     "REGULUS-SPEC 20.16: +856 bytes, STN_BYTES; the "
                     "launch claim 421 of 454 KB, 33 KB headroom) - "
                     "owner-approved build, 2026-12-10. 57 -> 58 KB at "
                     "the twenty-five more missions (REGULUS-SPEC 24.14, "
                     "no ABI change): ST_BELN 16 -> 32, +32 image, STN "
                     "58,391 bytes had 9 idle in 57 KB; the launch claim "
                     "410 KB, 26 KB headroom. 58 -> 59 KB at TRADE ON THE "
                     "GUEST (REGULUS-SPEC 28.14, wave C1, RR_ABI 167: the "
                     "market on SCR's engine, +626 - accepted by the owner, "
                     "28.11.1 answer 4: 58 -> 59, and 59 -> 60 KB 28.12.10); "
                     "59 -> 61 KB at RR_ABI 169 (C1's contraband and surface "
                     "markets: rrstnk.inc's six ops, the skips, the surface "
                     "record - 59,440 -> 61,780; REPORTED, past the owner's "
                     "60); 61 -> 58 KB at the size pass (2026-12, REGULUS-SPEC "
                     "19.13.4.1: THE UNION, data once, code once - 61,874 -> "
                     "58,662); 58 -> 57 KB at the size pass's cross-module "
                     "rows (REGULUS-SPEC 17.21.3: NAV's and SCR's copies "
                     "far-called - 58,662 -> 58,205); 57 -> 58 KB at RR_ABI 173 "
                     "(C1 finished, C2 begun, REGULUS-SPEC 28.16: the hidden "
                     "cell's frame and words, B's hint, SELL's phrases, the "
                     "contraband panel line - 58,205 -> 58,915); 58 -> 59 KB at "
                     "RR_ABI 180 (A BOARD ROLLED ONCE, REGULUS-SPEC 24.9.1, the "
                     "owner's correction: each station's taken rows - +84, "
                     "59,376 -> 59,460, 68 past 58 KB; growing the slot allowed "
                     "by the brief, REPORTED)")}
# THE HELD-TWICE RATCHET (plans/completed/REGULUS-SHARED-RAM-PLAN.md D6, REGULUS-SPEC
# 3.1): per include, the bytes its labels cost in the second and later of
# the co-resident modules that assemble them (tools/rrdups.py, off the
# build's listings). It turns ONE way: more fails (an include newly
# assembled into a second resident module - the silent way 15KB accrued),
# fewer fails too until the figure here is lowered to it. An include not
# named here may be held twice by 0 bytes. Measured at RR_ABI 143
HELD2 = {
    # (S1/S1b, REGULUS-SPEC 19.13.4, RR_ABI 146: TLK and the station core in
    # STN took rrstcf.inc 2,255, rrstn.inc 1,895, rrstncd.inc 967 and
    # rrstcx.inc 251 to 0, rrarms.inc 1,393 -> 228, rrmsnc.inc 1,275 ->
    # 1,000, rrdtab.inc 494 -> 342 and rrhops.inc 146 -> 136: 6,970 bytes)
    # (F1, REGULUS-SPEC 12.7.13.1, RR_ABI 147: FLT far-calls STN's
    # rd_derive - rrderive.inc 1,141 -> 72, rrdtab.inc 342 -> 152 and
    # rrarms.inc 228 -> 0, FLT's rrw_rec read by nothing else: 1,487 bytes)
    # (H2, REGULUS-SPEC 3.2, RR_ABI 147: SHL reads FLT's presets out of
    # FLT's image - rrsim.inc 1,440 -> 0)
    "rrnav.inc": 36,        # nv_ia, NAV's and SCR's (N1 took 1,338: 17.21.1; the size
                            # pass took SCR's texts out of NAV, nv_iatext nv_kname nv_fname nv_sit: 235)
    # (MISSION SITES, REGULUS-SPEC 24.4.5, RR_ABI 150: ms_sfree in NAV, SCR
    # and STN, ms_snew and ms_sfind in NAV and STN - 1,000 -> 1,277; RR_ABI
    # 152, 17.21.1: SCR ends through NAV's ms_end, nvx_mend - its ms_end and
    # ms_sfree gone, -184 -> 1,093. NAV's and STN's copies stay: the
    # advance and placement write their own module's scratch - ms_stp,
    # ms_slot, ms_gfac - and STN is not loaded while NAV runs before the
    # first hold, so rule 2 (3) refuses that call. RR_ABI 156, REGULUS-SPEC
    # 25.8: ms_put's FIXED arm is NAV's too - NAV places an END MISSION's
    # next body after a won fight and the same body after a lost one, for
    # the same reason - 1,093 -> 1,129; 2026-12-11, 24.4.4: ms_put's ANY arms gone - 1,114;
    # RR_ABI 169, 24.4.5: ms_sfree HOLDS a site HERE still has (+8) - 1,122;
    # size pass, cross-module: STN far-calls NAV's ms_end through rrnavx.inc's
    # peer row - NAV LOADED in the hold, the one row STN runs in - MS_ENDNAV,
    # ms_end 132 and its two words 30 -> 960)
    "rrmsnc.inc": 946,      # the missions' shared routines (24; ms_sfree and ms_sfind NAV's too: 960 -> 851; ms_put's full-HERE test, 24.4.5: 866;
                            # 23.20, RR_ABI 189: ms_seg and the two segments in ms_load / ms_name / ms_chunk / ms_accept, a step its header + 16 x k: 946)
    "rrderive.inc": 72,     # SHL's rd_reprieve (F1 took FLT's 1,069)
    "rrnavm.inc": 84,       # (188 until the release size pass: nv_isqrt and nv_sq3, 104, are NAV's
                            # state rows nv_isqrt and nv_rng3 now, rrnavx.inc)
                            # NVM_SCR's five small routines (N1 took 919); RR_SIMVER 83,
                            # 17.8.5: nv_jmin, the map's RISK's first decision tick
                            # (21 bytes, an export row and a far call would cost more)
    "rrdtab.inc": 16,       # rd_cutil, SHL's rd_reprieve's (F1 took FLT's 190; +3 C1's items
                            # 53-55; the size pass fenced the rest off SHL, RD_REPONLY: 155 -> 16)
    # (size pass, cross-module: SHL's SETUP far-calls NAV's rg_name through
    # the peer row nvx_sname, rrnavx.inc - rrnamet.inc 382 and rrname.inc
    # 229 -> 0)
    # (size pass: SCR far-calls NAV's sf_settled, sr_find and sr_make through
    # its STATE ROWS, rrnavx.inc - rrsurf.inc 200 -> 0, rrstnrec.inc 250 -> 125;
    # then STN does too, and in_hash through a peer row - rrstnrec.inc 125 ->
    # 0, rrhops.inc 136 -> 110)
    "rrhops.inc": 110,      # in_hops: NAV, STN (it fills its caller's in_dist)
    "rrgeom.inc": 108,      # NAV, SCR, R3D (left twice, plan 3)
    # (size pass, cross-module: STN far-calls SCR's in_sent through its row 4,
    # rrtrade.inc, IN_NOSENT - rrintel.inc 108 -> 0)
    "rrsitet.inc": 94,      # si_iwords: SCR, STN (left twice)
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
MODELS_BYTES = (27424, "B4: MODELS sized to what it holds (REGULUS-SPEC 11.6.4); "
                "32,256 -> 27,424 at RR_ABI 188 (2026-12-13, ONE MESH A MODEL, "
                "11.6.6): the PROPS' room 14,464 -> 9,632, no mid or far meshes; "
                "41 KB until the size pass (2.5): MODELS in paragraphs, the TEXT's "
                "region its 3,840 bytes (5,632), the PROPS' room 14,464 (22,400: "
                "every blob kept PACKED, 11.6.5)")
STORE_KB = (15, "(17 -> 15 KB at the disk pass of 2026-12-13, REGULUS-SPEC 19.11.7: six topics stored without their line lists, 16,464 -> 14,736 bytes.) B3: the topic store kept PACKED (REGULUS-SPEC 19.11.5); "
            "16 -> 17 KB on 2026-12-13 (the owner accepts the growth, the "
            "launch claim well under its 454 KB ceiling): THE TUTORIAL "
            "REWRITE (the owner's edits of 2026-12-13) - TUTOR's packed span "
            "1,312 -> 1,408 bytes - 16,368 -> 16,464 bytes; "
            "18 -> 16 KB at the size pass (19.11.5.2: SHIPS packed, its SCANs "
            "in an entry table, 18,176 -> 16,192 bytes); "
            "19 -> 18 KB at the size pass (19.11.5.1: THE TEXT the records' "
            "dictionary, 19,408 -> 18,176 bytes); "
            "the ENCOUNTERS' talks (E1-E2's +2 KB) in REGULUS.ENC's chunks "
            "since E3 (23.14), not the store; 14 -> 15 KB at RR_ABI 143 "
            "(missions M4R, REGULUS-SPEC 24.10; owner-approved build, "
            "2026-12-09): +112, HAILS' BARRED talk - 14,432 bytes; 15 -> 16 "
            "KB at RR_ABI 155 (THE PILOTS FINISHED, REGULUS-SPEC 25.2): "
            "+1,392 (packed), STORY1-STORY5 - the five backgrounds the "
            "STORY topic was missing - 15,824 bytes; AWAITING the owner's "
            "approval; 16 -> 19 KB at RR_ABI 169 (REGULUS-SPEC 28.11.12, "
            "28.12.6): the SIDE topic - CUSTOMS, five back rooms, the "
            "settlements' greetings, first drafts - 19,408 bytes")
STN_BYTES = (59971, "(THE MEETING IN THE LEDGER, REGULUS-SPEC 20.17 and 23.18.8, the owner's 2026-12-20 \"We have a screen that says things like +1 Crate ... can it go into that screen?\": +68 image - st_tlcp copies RRRN_PMEET as each side's 13th byte (ST_TLR 13), st_tlbld a +1 TLK_PIL entry a bit the choice set, st_tlent's PILOT: and the card's name off rrtk_pnames - 59,903 -> 59,971; slot M4 59,904 -> 59,984.) (THE MEETING SAID AND HELD, REGULUS-SPEC 23.18.8, the owner's 2026-12-20 \"There is no 'Pilot met', even in the dialog\": +18 image - st_tact's .a10 marks the word a meeting's (st_tleft 8), st_ttake's .go puts it in AT_SEL through st_tfoota and leaves st_twhy 0, so no key takes it off while the node is up - 59,885 -> 59,903; slot M4 59,888 -> 59,904.) (NOT WHERE YOU STAND, REGULUS-SPEC 24.4.4.2, the owner's 2026-12-20 \"it will pick the same spot I'm already at\": +13 image - ms_tkn ORs NAV's HERE (FNV_HERE) into the taken mask - 59,872 -> 59,885.) (THE RARES AS LOOT, RR_SIMVER 85, REGULUS-SPEC 12.7.11.2 and 19.10.3.3, the owner's 2026-12-18 \"CORONA and LODESTONE become RARE LOOT\": +38 image - LODESTONE's +1 A JUMP in place of the reserve on the PARTS pane and the fitted detail panel, the word st_s_ajmp shared - 59,834 -> 59,872 merged beside the release size pass.) (THE RELEASE SIZE PASS, 2026-12-18: -205 image - fourteen small routines for sequences the screens repeated (st_bx8, st_ax8, st_al8, st_bxal2, st_crnew, st_wrowsi, st_d16cp, st_fcbx, st_bmrem, st_plsw, st_lyrx8, st_upgw, st_pmasw, in_visq), three shared tails (st_tsayz, st_gcrest) and the panel's HULL row st_g8 again - 60,039 -> 59,834 merged beside the arms audit.) (NEVER A ROW THAT CAN NEVER BE PICKED, REGULUS-SPEC 12.7.5.6, the owner's 2026-12-18 \"We shouldn't show options they can never pick\": +44 image - st_slups' .f, a mount's byte whose stat its weapon never takes (stn_upfit) read as none - 60,039; slot M4 60,000 -> 60,048, RAISED, 9 idle.) (THE ARMS AUDIT'S DECISIONS, RR_SIMVER 84, REGULUS-SPEC 12.7.5.5, the owner's 2026-12-18: +52 image - st_fit's and st_ppart's DRIVE spool the quicker of the part's and the class's (RD_STOCK), rd_derive's quicker drive (cmp / jae), rd_wup's RANGE on a bolt its life too - 59,995; slot M4 59,952 -> 60,000, RAISED, 5 idle.) (THE ARMS AUDIT, REGULUS-SPEC 19.18.13.2 and 12.7.12, the owner's 2026-12-18 \"double check that each weapon, utility ... do what they say\": +141 image - st_weff (a missile's MSL_COOL, a bolt's reach, a DRAW's full draw, a NOVA's least hit on the panel) and its two calls, the PAIR's double in the DPS line, st_ppart's DRIVE spool through st_dseca (DRIVE +80 -> DRIVE 2.2S), FETCH's words one byte shorter - 59,943; slot M4 59,808 -> 59,952, RAISED, 9 idle.) (THE GUARANTEED MEETING AMENDED, RR_ABI 196, REGULUS-SPEC 23.18.7, the owner's 2026-12-18 \"FEEL like they discovered it\": +7 image - st_bget's arm off RRRN_PGSEL (the station and the card) in place of the rotation start, st_bgt's card compare, st_bquota's st_bgk gone - 59,802; slot M4's 59,808 unchanged.) (THE GUARANTEED MEETING'S BOARD ARM, RR_ABI 195, REGULUS-SPEC 23.18.7, the owner's 2026-12-18 \"Can we guarantee one pilot spawning in a system that the player enters?\": +155 image - st_bgt (a meeting header of a pilot not met, off its set's card, into st_bgu), st_bgr (the rotation start's last row the meeting's), st_bget's arm test (RRRN_PGUAR C0h | HERE's node) and its walk loading every header, st_bquota's st_bgk - 59,795; slot M4 59,648 -> 59,808, RAISED.) (NO ROOM, LEAVE IT THE DEFAULT, REGULUS-SPEC 20.8.4's note, the owner's 2026-12-16 \"That is a good default\": +4 - st_tdraw's .foot starts a HIDDEN default (past the shown choices: NO ROOM, LEAVE IT with room) from the first - 59,640; slot M4's 59 KB unchanged.) (THE CURSOR NEVER STARTS ON A GREYED CHOICE, REGULUS-SPEC 20.8.4, the owner's 2026-12-16 \"When 'Any news' doesn't have any news, can we move the default selection off it?\": +36 image - st_tdraw's .foot walks from the default to the next choice not greyed (st_tgrey), round, the default kept when all are - 59,636; slot M4's 59 KB unchanged.) (THE WEAPONS UP TO THE FLINT'S CURVE, RR_SIMVER 81, REGULUS-SPEC 12.7.5.4, the owner's 2026-12-16 weapon balance: +47 image - rd_pstep (a weapon's POWER STEP, 18 bytes) and rd_wup's POWER minimum step g x it (mul: +11), its RATE a field routine run on the cool and, on a DRAW, the full draw `lead` (B5: +18) - 59,553 after BUY AND SELL NEVER CROSS -> 59,600 merged; slot M4's 59 KB unchanged.) (BUY AND SELL NEVER CROSS, REGULUS-SPEC 19.18.16.2, the owner's 2026-12-16 \"they should never cross\": +57 image - st_srec's [st_spct] (the standing band's sell %, in st_ci's spare byte, no bss: +17), st_sunit's equipment and tanker arm (a % of the value: +13), st_iprice's buy floor (value x STN_NBUYFL / 100 for ids STN_NIEQ0..: +31), st_thprice off [st_spct] (-4) - 59,553; slot M4's 59 KB unchanged.) (THE REFUSAL THE DEFAULT, REGULUS-SPEC 20.8.2, the owner's 2026-12-16 \"make Refuse the default (selected) option\": +9 image - st_tdraw's cursor off the count byte's bits 3-4 (mov al, [st_tnch]; mov cl, RRTK_DSHIFT; shr al, cl; and al, 3; mov [st_tsel], al: 12) less its old `mov [st_tsel], al` (3) - 59,496; slot M4's 59 KB unchanged.) (THE SOUND THROUGH A TALK'S OPENING, REGULUS-SPEC 14.2, the owner's 2026-12-15 \"when going into a mission dialog the sound pauses\": +9 image - st_snd in st_topen, after each header of st_bget's eligible walk and after each board row drawn (the spine's rr_kpoll, +62, is the unpack's and the line lists'); 59,478 after the intro talk's T went -> 59,487; slot M4's 59,488 unchanged, 1 idle.) (THE SYSTEM'S CAP and FIVE UPGRADE GRADES, RR_ABI 192, REGULUS-SPEC 24.9.4 and 12.7.5.3, the owner's 2026-12-14: +289 image - st_bquota (a station's share of the system's four rows, seeded), st_uclean and st_uwords reading each stat's cap off stn_upcap, st_uprice's ladder (stn_uppr) and st_upval's worth (stn_upw) for the old formula and squares, st_tcanup's cap, rd_wup's five-grade RATE and POWER (rd_m40), rd_derive's and rd_dnib's caps, rd_mden's den + 3g - 59,485; slot M4 58 -> 59 KB, REPORTED.) (NO ROOM, LEAVE IT HIDDEN WITH ROOM, RR_ABI 190, REGULUS-SPEC 24.11.1's 2026-12-14 note, the owner's \"can those only appear when you have no room?\": +25 image - st_tcond's IFNOROOM (ROOM's arm called, cmc: 11), st_tdraw's hide (a failing IFNOROOM, the node's last choice: st_tnch one fewer, 13), rrtk_why's byte for 1Bh - 59,196 after THE LEDGER; slot M4's 58 KB unchanged.) (THE LEDGER, REGULUS-SPEC 20.17, the owner's 2026-12-14 - \"Simple, and clear\", STN's growth accepted: +737 image - rrtlog.inc (st_tlcp, st_tlbld, st_tlpage, st_tlent, st_tlgo and its words: LEDGER, CONTINUE, ENTER:ON, the six faction words) and st_ttake's, st_ktalk's and st_tdraw's hooks, less the foot words the ledger replaced (rep SPK's STANDING -n, a lose's NAME -n); its 188 bytes over st_cpg, no bss - 59,171; slot M4 58 KB, 13 idle.) (THE TURN RETUNED, RR_SIMVER 75, REGULUS-SPEC 26.16's 2026-12-14 note: -12 image - the DRIVE pane's 255 clamp on TURN gone, +30% of every class's turn under 256 and rrship's emit_dtab refusing otherwise - 58,434.) (THE SPLIT, REGULUS-SPEC 23.20, RR_ABI 189, the owner's 2026-12-14: +71 image - ms_seg (the row's bit 0 THE MISSION SEGMENT) and its callers in ms_load (a step its header's record + 16 x k: AH), ms_name (the read list the home's, the set the row's segment), ms_chunk (RRNV_ECHK's packed bit 15), ms_accept, st_tmoff's walk; the step loads AH = k - 58,446; slot M4's 58 KB, 2 idle.) (`mstep open`, REGULUS-SPEC 24.11.1, the owner's 2026-12-13 - NO ROOM, LEAVE IT keeps the step: +12 image - st_tmstep's 0FEh arm, ms_ent and the FIRED bit cleared, its FAIL test folded into `ja` - 58,375; slot M4 57 -> 58 KB, the owner's \"Station can grow\".) (59,392 -> 58,363 at the STN size pass 3 of 2026-12-13, REGULUS-SPEC 19.13.4.2: -847 image - shared calls for loads and tests said many times, 32 strings the tails of others, st_srec's units a loop - and -182 bss, the pages' own fields over st_cpg; slot M4 58 -> 57 KB.) (RR_ABI 187, THE WAY BACK, REGULUS-SPEC 24.4.1.4, the owner's 2026-12-13: +40 image - st_tmstep's refund of MS_BACKJF units when a DONE ends deeper than its giver's node (in_hops, xlat, st_tjfuel.g: +38), ms_offer's x MS_BACKM 3 (+2); slot M4's 58 KB unchanged, 0 idle - 59,392.) (the disk pass of 2026-12-13, docs/plans/completed/REGULUS-DISK-PASS-2.md: STN's code pass, 60,204 -> 59,352, slot M4 59 -> 58 KB.) THE STATION ONE MODULE (REGULUS-SPEC 19.13.4, RR_ABI "
             "146): STN's image + bss, TLK and the station core folded in - "
             "46,470 + 10,261; the three as built at RR_ABI 145 were STN "
             "39,571 + TLK 18,124 + STC 7,219 = 64,914 (TLK's own ratchet, "
             "its history to 145, is in git: tests/unit/t_regulus_budget.py "
             "before RR_ABI 146). The talk rolls' R2-R4 (REGULUS-SPEC 20.14) "
             "are expected to raise this by ~830 - a raise names its bytes "
             "here, as TLK's did. RR_ABI 147 (F1, 12.7.13.1): +18, STN's "
             "export row to FLT 10, verb 6's word 2, RRC_LSTN 6 - 56,749. "
             "RR_ABI 148 (the talk rolls' R2-R3, 20.15): +464, the "
             "negatives - st_thurt (hurt, drain: the link in flight, the "
             "record docked), st_tlose (the floors, the mission goods' "
             "fence), st_tsayn and rep SPK's speaker, their five words and "
             "rrtk_pfac's 19 (SCR's table, held here too) - 57,213. "
             "RR_ABI 149 (the talk rolls' R4, 20.16): +856 (+855 image, "
             "+1 bss) - the lasting costs and the rare ones: st_ttrack, "
             "st_tjam (the jammable shape, the putil nibble), st_tdebt, "
             "st_tpinch (the most valuable thing), st_tunrack, the fresh "
             "dock's st_tdock (the jam cleared, the debt collected, the "
             "note), st_tuid / st_tjmd shared with `fitted`, the words' "
             "builders (st_tsnm, st_tsnw, st_tsayc), the HOLD panel's TRK "
             "and JAM lines (st_f16, st_f17), rd_uid's jam test and nine "
             "words - 58,069. RR_ABI 150 (MISSION SITES, 24.4.5): +208 "
             "image - ms_snew, ms_sfind and ms_sfree (the site record made "
             "at placement, released at the next step and every ending), "
             "ms_offer's refusal with the table full - 58,277. RR_ABI 154 "
             "(THE MEETINGS, REGULUS-SPEC 23.18): +35 image - `unlock`'s "
             "dispatch in st_tact (the card's bit in RRRN_PMEET, said) and "
             "its word NEW PILOT MET; RAISED, not saved: the owner's "
             "request (a run that unlocks the five player pilots), slot "
             "M4's 57 KB unchanged - 58,312. FORWARD ONLY (24.4.1.1, no "
             "ABI change): +6 image - ms_cand's giver test (cmp bl, "
             "[ms_giv]; je), a draw never the giver's node - 58,318. RR_ABI "
             "155 (THE PILOTS FINISHED, REGULUS-SPEC 25.4): +41 image - "
             "ms_put's MF_FIXED arm (ML_TPOI the pack's REGULUS POI, RES "
             "set, that POI's VMAP bit cleared); slot M4's 57 KB "
             "unchanged - 58,359. THE TWENTY-FIVE MORE MISSIONS "
             "(REGULUS-SPEC 24.14, no ABI change): +32 image - st_bel, the "
             "board's eligible-header table, ST_BELN 16 -> 32 words (the "
             "pack's ENC_BOARDB is 32 once six more mission groups load); "
             "slot M4 57 -> 58 KB - 58,391. ROOM FOR THE NEXT ~30 "
             "MISSIONS (REGULUS-SPEC 23.19.9, the owner's, no ABI "
             "change): +56 image - st_bel ST_BELN 32 -> 64 words (+64), "
             "less 8 of st_bget's code (the pool index a whole byte, CROSS "
             "beside the weight: .in keeps AX, .wp and the weight reads "
             "shorter); slot M4's 58 KB unchanged - 58,447. A PART FITTED "
             "AT OUTFIT (REGULUS-SPEC 19.18.5.1, the owner's, 2026-12-11, "
             "no ABI change): +78 image - the docked slot list's DRIVE and "
             "ARMOUR, st_frows' part candidates (st_ppok), st_thing, "
             "st_slclr and st_fit1's part-slot arms (st_pslot), st_flegal's "
             "and st_plast's part tests; slot M4's 58 KB unchanged - 58,525. "
             "RR_ABI 162 (THE SWEEP MARK, REGULUS-SPEC 20.13.1, the owner's "
             "report): +23 over the ratchet (+34 image over the tree's "
             "58,514) - st_tcond's room reads the mark on the word as written "
             "and asks st_tmc for the talk's crate, st_troom counts that "
             "crate's cells empty (BH in, SI's high byte in its loop); slot "
             "M4's 58 KB unchanged - 58,548. {PLACE} IN-SYSTEM (REGULUS-SPEC "
             "24.4.4, 24.9, the owner's, 2026-12-11, no ABI change): +288 "
             "image - ms_res (24.4.4's tiers over HERE's record, NAV's "
             "ne_mres's rule, in the shared rrmsnc.inc under MS_PLACE: STN "
             "alone) and ms_put's call (a step on HERE's node RESOLVED at "
             "placement), st_tpl / st_tmpl (a POI's name out of HERE's "
             "record), st_tbrd's step-1 place; slot M4's 58 KB unchanged - "
             "58,836. RR_ABI 165 (JUMP FUEL IN UNITS, REGULUS-SPEC 27.5): "
             "-22 - st_srec's stock 1-2 units off a fuel node's byte 15 "
             "(stn_jstock and stn_jamt gone, the first station's flag in "
             "st_shome), st_hud's JLOW under STN_JLOW, RR_JTANK +1 a level, "
             "sr_make's drop of a record with nothing sold (+19); slot M4's "
             "58 KB unchanged - 58,814. RR_ABI 167 (TRADE ON THE GUEST, "
             "28.14, wave C1): +626 (+519 image, +107 bss) - st_trstk (the "
             "trade goods from SCR's engine through RRC_LSCR), st_trcall, "
             "st_trgi, st_trdeal, the ask and bid in st_iprice / st_sunit, "
             "BUY's stock and SELL's cap and sale, the panel's role words "
             "and NOT BUYING, st_tr's 104 bytes; less st_g2s and the "
             "g2bias - 59,440: slot M4 58 -> 59 KB. RR_ABI 169 (CONTRABAND "
             "AND THE SURFACE MARKETS, 28.11-28.12): +2,340 - rrstnk.inc "
             "(the find through SCR's row 3, ifcontra, iflaw, ifback, "
             "iflot, scan, backroom), the hidden cell's skips, B's back "
             "room, H's swap, HID and *, the surface record and words, the "
             "dock's notes - 61,780: slot M4 59 -> 61 KB. RR_ABI 170 (A MISSION SITE'S "
             "{PLACE} ITS ANCHOR, a released one HELD, 24.4.5): +94 - 61,874. "
             "THE SIZE PASS (2026-12, REGULUS-SPEC 19.13.4.1): THE UNION (the "
             "outline's scratch and st_psv, bss -1,272), the arms rows' and "
             "parts' words their items', st_e4, the word lists, one cell loop, "
             "the talk's actions by table and the merge's repeated sequences "
             "as near calls (image -1,940) - 58,662. The size pass's "
             "cross-module rows (17.21.3): NAV's and SCR's copies far-called, "
             "-457 - 58,205. RR_ABI 173 (C1 FINISHED, C2 BEGUN, "
             "28.16): +710 - st_kdash (the hidden cell's dashed frame), st_khd and st_drt "
             "(HIDDEN, H:HIDE right-aligned), the popup's hidden line, st_kbh (the back "
             "room's state at the open; st_mback on it), B's hint on the foot, SELL's "
             "three back-room phrases (st_kbsay), the surface market's title, the detail "
             "panel's CONTRABAND / LEGAL HERE / BANNED HERE, their words - 58,915. A TALK'S FUEL SHOWN DOCKED (27.13): "
             "+29 - st_htank and st_tjfuel's call - 58,944. The owner's 2026-12-12 items "
             "(no ABI change but RR_ABI 177's board taken): THE BOARD'S MISSION SITE ANCHOR "
             "(24.11) +23 - st_tbrd's SITE arm; ONE LANE BACK (24.4.1.3) +4 - ms_cand; THE "
             "BOARD TAKEN (24.9.1, NO FARMING) +31 - st_tmsn writes RRRN_BTAKE, st_bget "
             "offers nothing while it is RRRN_JUMPS + 1; WHERE EACH OFFER GOES (24.9.2) "
             "+127 - st_ttok's {D1}..{D3}; THE AUDIT TRAIL (24.4.5) +23 - no MISSION SITE "
             "on a full HERE; NO MISSIONS AT A SURFACE MARKET (24.9.3) +7; TWO MISSIONS, "
             "TWO TARGETS (24.4.4.1) +89 - ms_tkn and ms_res's avoiding tiers - 59,248. TO REGULUS: +20% CROWNS (stn_gdesc) +4 - 59,252. A FITTED WEAPON AS FLOWN (19.18.13): +48 - st_wbon, the hull's damage "
             "bonus on the panel and the FIT comparison - 59,300. RR_ABI 179 (THE ROLES BY "
             "DISTANCE, 28.17): +7 - the sixth role's word NEEDED in stn_gdesc - 59,307. THE HOME'S FUEL A FLIGHT AWAY "
             "(REGULUS-SPEC 27.6.1, the owner's, 2026-12-12, no ABI change): +13 image - st_srec's "
             "st_shome bit 1 the home node for any station (not a gate's talk), the start station "
             "everything but jump fuel, the home's others always STN_JHOME - 59,320. "
             "RR_SIMVER 68 (THE MINIMUM STEP, 12.7.5.1, the owner's 2026-12-12: no grade "
             "rounds to nothing): +56 image - rd_mup/rd_mdn and the grades' calls, "
             "OUTPUT's + g (rd_derive's and st_fit's, -3 there), the breakers' 4 + g "
             "cap, STORE's step - 59,376. "
             "RR_ABI 180 (A BOARD ROLLED ONCE, 24.9.1, the owner's correction of "
             "2026-12-12): +84 - RRRN_BTAKE's test and write gone (-31) and the draw's "
             "jumps term and eligibility's log test (-17); st_bget reads the station run "
             "record's TAKEN ROWS (sr_find, st_bmref), keeps the headers drawn in st_bpk "
             "and each shown offer's draw row in st_bor, hides a taken or held row; "
             "st_tmsn sets the row's bit (sr_make) - 59,460: slot M4 58 -> 59 KB. "
             "EACH DESTINATION OVER ITS OFFER (24.9.2 amended, the owner's "
             "2026-12-13): +120 image - st_tchr (a choice's row past the heads "
             "and their blanks), st_tchh (a head put with the choices), st_tch1's "
             "`->` and cell 3 under a head, st_texpn's stop at RRTK_HEAD - "
             "59,580; with 23.19.13's +7 (the frame they open in arms nothing, "
             "merged) 59,587: slot M4 59,600, 13 idle. THE SELECTIONS KEPT (19.18.3.1, merged): "
             "+76 - 59,663. "
             "THE MOUNT'S SIZE AND THE MARKET'S WARNING (REGULUS-SPEC 19.18.5.2, the "
             "owner's, 2026-12-13, no ABI change): +135 image - st_slrow's size letter "
             "before a mount's label, st_mwarn (st_flegal over every slot of the "
             "item's kind) and its words WILL NOT FIT THIS SHIP - 59,798. THE DRIVE'S GRADES (12.7.5.2, merged): "
             "+309 - rd_derive's step 4a, the nibbles, the pane - 60,107 RR_ABI 183 (THE REAL PERKS, REGULUS-SPEC 15.10.3): +67, st_cusl (HARDPOINT's utility slot, 21 bytes, three call sites shorter by 4 each), st_kroom's SMUGGLER halving 8, the CONTRACTOR pay x 5/4 in the offer 21, rd_derive's JINK bit 13 - 60,174. RR_ABI 184 (THE STATION'S NEWS, REGULUS-SPEC 21.15.7, the owner's 2026-12-13): +30 image - st_tcond's IFNEWS (TF_NEWS through st_tflag, 8), st_tdraw's hide (a failing IFNEWS: st_tch0 past the first choice, one fewer, 21), rrtk_why's byte for 1Ah - 60,204")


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


def stn_kb(src, rrgen):
    """KB of slot M4 that rrstn.asm's text (or a doctored copy's) needs:
    image + bss (a group member: no loader's room), None if it does not
    assemble"""
    n = stn_bytes(src, rrgen)
    return None if n is None else -(-n // 1024)


def stn_bytes(src, rrgen):
    """stn_kb's image + bss in BYTES, None if it does not assemble"""
    with tempfile.TemporaryDirectory() as tmp:
        a = os.path.join(tmp, "rrstn.asm")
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


def words(lst_path, spine, label, n):
    """`n` words at `label` (rr_spara: by rr_segd's word, its paragraph in
    THE CARVE, 0FFFFh THE ADAPTER'S BLOCK's; rr_slotn: a slot's bytes, 2.5)
    out of the ASSEMBLED spine."""
    lines = open(lst_path, encoding="utf-8", errors="replace").read().split("\n")
    for i, ln in enumerate(lines):
        if re.search(r"^\s*\d+\s+%s:" % label, ln):
            for nxt in lines[i + 1:i + 8]:
                m = re.match(r"^\s*\d+\s+([0-9A-F]{8})\s+[0-9A-F]", nxt)
                if m:
                    at = int(m.group(1), 16)
                    return list(struct.unpack_from("<%dH" % n, spine, at))
    raise SystemExit("t_regulus_budget: no %s in %s" % (label, lst_path))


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
    import rrbudget as RB              # (RR_ABI 53: STATE's size is derived)
    sused, why = RB.state_used(K, os.path.join(d, "rrgen"))
    check(sused is not None, "rrbudget derives STATE's size", why)
    pkb = RB.pstore_kb(os.path.join(d, "rrgen"))[0]    # (RR_ABI 99, 21.8: TABLES
    check(pkb > 0, "rrbudget reads THE PILOT STORE's KB "
          "(rrpstore.inc)", "TABLES' piece is RR_TABLES_KB + RR_PSTORE_KB")
    want = [0 if SLOTS[i] in BLOCKED else n
            for i, n in enumerate(slot_bytes(heads))]
    lst = os.path.join(d, "regulus.lst")
    sp = words(lst, spine, "rr_spara", len(SLOTS) + len(SEGS))
    sn = words(lst, spine, "rr_slotn", len(SLOTS))
    # the topic store's paragraph: rr_segs' immediate, read off the listing
    tsp = None
    for ln in open(lst, encoding="utf-8", errors="replace"):
        m = re.match(r"^\s*\d+\s+[0-9A-F]{8}\s+B8([0-9A-F]{4})\s+mov ax, RR_TOPICS_AT", ln)
        if m:
            tsp = struct.unpack("<H", bytes.fromhex(m.group(1)))[0]
    check(tsp is not None, "rr_segs' THE TOPIC STORE's paragraph read off the listing")
    tbytes = RB.topics_kb(os.path.join(d, "rrgen"))[1]
    segs = [("STATE", para(sused or 0)), ("SCENE", para(K["RR_SCENE_USED"])),
            ("MODELS", para(K["RR_MODELS_SIZE"]))]
    # --- THE ADAPTER'S BLOCK (REGULUS-SPEC 2.4, RR_ABI 125): in THE CARVE --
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
    ck = {chr(open(os.path.join(d, f), "rb").read()[2]):    # ('L': its canvas
          os.path.getsize(os.path.join(d, f)) + max(2304 + c, K["RR_LOAD_ROOM"])
          for f, c in (("rrckl.bin", 16000), ("rrckh.bin", 0))}  # past its bss)
    bt = btab(lst, spine, 4)
    # the block's paragraphs: from its paragraph (the module block's end) to
    # STATE's, the next piece (2.5)
    blk_at = (sum(want[SLOTS.index(x)] for x in MBLOCK) // 16 + 31) & ~31
    blkp = sp[len(SLOTS) + SEGS.index("STATE")] - blk_at
    zkb = rows[0]["zkb"]
    cb, _at = carve_bad(sp, sn, want, blkp, segs, tsp, tbytes, zkb)
    eq(cb, [], "THE CARVE: one row, THE MODULE BLOCK's slots from its first "
       "paragraph each its need, the block whole sectors, THE ADAPTER'S BLOCK, "
       "STATE, SCENE, MODELS and THE TOPIC STORE after it each its bytes in "
       "paragraphs, V W2 and X1 the block's (REGULUS-SPEC 2.5, 2.1.2)")
    red = list(sp)
    red[SLOTS.index("M3")] += 1
    check(carve_bad(red, sn, want, blkp, segs, tsp, tbytes, zkb)[0] != [],
          "THE CARVE's red arm: slot M3 a paragraph off is refused")
    red = list(sp)
    red[SLOTS.index("X1")] = 0
    check(carve_bad(red, sn, want, blkp, segs, tsp, tbytes, zkb)[0] != [],
          "B5's red arm: a release package's X1 with a paragraph of its own is refused")
    check(carve_bad(sp, sn, want, blkp, segs, tsp, tbytes, zkb + 1)[0] != [],
          "...and a carve a KB over its pieces")
    eq(block_bad(bt, blk_at, blkp, need_of, store, ck), [], "THE ADAPTER'S BLOCK: "
       "every machine's pieces in order, each its need, the block its largest "
       "(REGULUS-SPEC 2.4)")
    red = [bt[0][:2] + (bt[0][2] - 1,) + bt[0][3:]] + bt[1:]
    check(block_bad(red, blk_at, blkp, need_of, store, ck) != [], "THE ADAPTER'S "
          "BLOCK's red arm: W2 a paragraph into V on one machine is refused")
    check(block_bad(bt, blk_at, blkp + 1, need_of, store, ck) != [], "...and a "
          "block a paragraph bigger than its largest machine")
    blk = -(-blkp // 64)
    check(blk <= BLK_KB[0], "THE ADAPTER'S BLOCK %d KB, at most %d" % (blk, BLK_KB[0]),
          "a RAM saving came undone - " + BLK_KB[1])
    check(not blk + 1 <= BLK_KB[0], "...the ratchet's red arm: a block a KB "
          "over it is refused", "the ratchet is slack: tighten BLK_KB")
    check(all(not r["off"] and not r["flags"] & os88parts.EQU["OP_LAZY"]
              for r in rows[:1]) and len([r for r in rows if not r["off"]
                                          and not r["flags"] & os88parts.EQU["OP_LAZY"]]) == 1,
          "THE CARVE is ONE row, carrying no file bytes",
          "launch reads no part: a refusal costs no disk (REGULUS-SPEC 2, 2.5)")
    nxt = rows[1] if len(rows) > 1 else None
    check(nxt is not None and nxt["flags"] & os88parts.EQU["OP_LAZY"]
          and min(r for _m, _s, r, _c in dirs) == 1,
          "the row after THE CARVE is the first module's lazy part: no module "
          "cache row", "RR_ABI 70: the cache's 24KB held a second STN")
    spk = (u16(spine, 8) + u16(spine, 10) + 1023) // 1024
    print("t_regulus_budget: REGULUS NEEDS %d KB of 454 (the carve %d KB + "
          "the spine %d KB = %d + %d bytes)"
          % (zkb + spk, zkb, spk, u16(spine, 8), u16(spine, 10)))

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
              "RRM_STN"):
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
        txt, n = re.subn(r"^(RRP_ROOM\s+equ\s+)\d+",
                         lambda m: m.group(1) + "400000", src, flags=re.M)
        check(n == 1, "doctoring rrabi.inc: RRP_ROOM found once (MODELS follows it)")
        pth = os.path.join(tmp, "rrabi.inc")
        open(pth, "w", encoding="utf-8").write(txt)
        rc, out = run_gate(spine_p, mods, abi=pth)
        check(rc != 0 and "launch claim" in out, "rrbudget refuses a launch "
              "claim over the ceiling (rc %d)" % rc,
              "a gate that passes this would let it ship:\n" + out)
        # STN grown 8KB: the spine's slot table is stale
        nav = [pth for pth in mods if open(pth, "rb").read()[4]
               == K["RRM_STN"]][0]
        nb = bytearray(open(nav, "rb").read())      # (16KB, or to the
        nb += bytes(min(16384, 0xFFFF - len(nb)))   # header's 64KB less 1)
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
    short["S"] = (lay["S"][0] - 512, lay["S"][1])   # (its margin short)
    _l, bad = rrbudget.every_check(kk, dirs, short, evp, kitp, zf, rrgen)
    check(any("overtake" in b for b in bad), "rrbudget refuses THE IMAGE "
          "overtaking its own stream - the block's last slot its margin short (%s)"
          % bad[:1])
    # SECTION A IS ANY SIZE (7.6.9): padded past 64KB it passes, its reads
    # counted; padded past the block's room for a base's scratch, refused
    import rrgroup
    import rrtext
    gk = rrgroup.equs()
    bases = [os.path.join(d, n) for n in ("rrvid.bin", "rr3dh.bin")]
    datas = [os.path.join(rrgen, n) for n in ("rrtext.bin", "rrart.bin",
                                              "rrprops.bin")] + \
        [os.path.join(rrgen, "rrtops%d.bin" % i) for i in sorted(
            t for t, _k in rrtext.TOPICS.values())]    # (RREV_DATA's topics)
    emods = [os.path.join(d, n + ".bin") for n in (
        "rrflt", "rrnav", "rrscr", "rrshl", "rrstn", "rrsnd")]
    lyp = os.path.join(rrgen, "rrlayout.inc")
    nat, ioff = rrgroup.build_every(bases, datas, emods, gk, zf, rrgen, lyp)
    eq(bytes(nat), bytes(ev), "rrgroup.py rebuilds the tree's everything "
       "part byte for byte")
    blk = (sum(lay[x][0] for x in rrbudget.MBLOCK) + 511) // 512 * 512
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
        # (on the largest module under 41KB: STN alone is past it since
        # 19.13.4)
        wb = bytearray(open(max((m for m in mods if "rrstn" not in m),
                                key=lambda p: os.path.getsize(p)), "rb").read())
        watch = bytearray(wb)
        struct.pack_into("<H", watch, 10, 41 * 1024 - len(wb))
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
    # THE STATION ONE MODULE (19.13.4): STN as this row assembles it is
    # the slot the build carved; its bytes are held to the ratchet, and a
    # copy 26 bytes longer (the red arm) is past it, a copy a KB longer past
    # the slot's KB ratchet
    src = open(os.path.join(ROOT, "apps", "regulus", "rrstn.asm")).read()
    eq(stn_kb(src, rrgen), kb[SLOTS.index("M4")], "this row assembles STN to "
       "the slot the build carved")
    tb = stn_bytes(src, rrgen)
    check(tb is not None and tb <= STN_BYTES[0], "STN needs %s bytes, at most %d"
          % (tb, STN_BYTES[0]), "a RAM saving came undone - " + STN_BYTES[1])
    end = "RR_MODULE_END ST_BSS"
    redt = src.replace(end, "times 26 db 0\n    " + end, 1)
    rt = stn_bytes(redt, rrgen)
    check(redt != src and rt is not None and rt > STN_BYTES[0], "STN's byte "
          "ratchet's red arm: 26 bytes more in STN (%s) is past it" % rt)
    redk = src.replace(end, "times 1024 db 0\n    " + end, 1)
    rk = stn_kb(redk, rrgen)
    check(redk != src and rk is not None and rk > RAM_KB["M4"][0], "slot M4's "
          "red arm: STN a KB longer (%s KB) is past the ratchet" % rk)
    # ...and one module: no second copy of the core to bind (RRC_STC) and no
    # module in the retired slots
    check("RRC_STC" not in K and "RRS_M5" not in K and "RRS_M6" not in K,
          "the station is one module: no RRC_STC, no slot M5 or M6 (19.13.4)")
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
    # H2 (3.2): SHL reads FLT's presets out of FLT's image (RRC_LFLT) -
    # none of its own; the red arm is SHL with its presets again
    doc = src.replace("%define FSIM_NOPRESETS", "%define FSIM_NOPRESETS_OFF", 1)
    red = held2_red(d, rrgen, "rrshl", doc)
    check(doc != src and red is not None and any(
        x.startswith("rrsim.inc is held twice by 1440") and "at most 0" in x
        for x in held2_bad(red)), "H2's red arm: SHL with its own copy of the "
        "presets again is refused", red and "; ".join(held2_bad(red)))
    # (size pass, cross-module) STN far-calls NAV's ms_end, sr_find, sr_make
    # and in_hash (rrnavx.inc); the red arm is STN with its own ms_end again
    src = open(os.path.join(ROOT, "apps", "regulus", "rrstn.asm")).read()
    doc = (src.replace("%define MS_ENDNAV ", "%define MS_ENDNAV_OFF ", 1)
              .replace("ms_end:\n    push ax\n    mov ax, NVX_OMEND", "st_nvmend:\n    push ax\n    mov ax, NVX_OMEND", 1)
              .replace("ms_sfree:\n    push ax", "st_nvsfree:\n    push ax", 1)
              .replace("ms_sfind:\n    push ax", "st_nvsfind:\n    push ax", 1))
    red = held2_red(d, rrgen, "rrstn", doc)
    check(doc != src and red is not None and any(
        x.startswith("rrmsnc.inc is held twice by") and "at most" in x
        for x in held2_bad(red)), "the STN rows' red arm: STN with its own "
        "ms_end again is refused", red and "; ".join(held2_bad(red)))
    # N1 (17.21.1): SCR far-calls NAV's arithmetic; the red arm is SCR with
    # it as SOURCE again - rrnavm.inc whole, NAV's tables, rrfuel.inc
    src = open(os.path.join(ROOT, "apps", "regulus", "rrscr.asm")).read()
    # (size pass: the state rows' sf_settled, sr_find, sr_make come back as
    # source with the rest - rrsurf.inc and rrstnrec.inc where their notes are)
    doc = (src.replace('%include "rrnavx.inc"\n%define NVM_SCR\n',   # (27.12: nv_pskim's
                       'NVX_N equ 0\nNVX_NT equ 0\ng_mix:\nnv_cn0:\n    ret\n', 1)  # g_mix is NAV's rrgalg.inc;
              # nv_cn0 NAV's rrnav.asm, which rrfuel.inc's fu_stamp calls since the disk pass)
              .replace("%define NV_NOMATH", "%define NV_NOMATH_OFF", 1)
              .replace("    call nvx_bind ", "    ; nvx_bind ")
              .replace("%define MS_NOEND ", "%define nvx_mend ms_end\n%define MS_NOEND_OFF ", 1)
              .replace("; (rrstnrec.inc's sr_find, sr_make:", '%include "rrfuel.inc"\n%include "rrstnrec.inc"\n;', 1)
              .replace("; (rrsurf.inc's sf_settled:", '%include "rrsurf.inc"\n;', 1))
    red = held2_red(d, rrgen, "rrscr", doc)
    check(red is not None and sum(1 for x in held2_bad(red) if "at most" in x and
                                  x.split()[0] in ("rrnavm.inc", "rrnav.inc", "rrfuel.inc")) == 3,
          "N1's red arm: SCR with NAV's arithmetic, its tables and jump fuel's "
          "stock as source again is refused, all three", red and "; ".join(held2_bad(red)))
    # RR_ABI 152 (17.21.1): SCR's ABANDON ends through NAV's ms_end
    # (nvx_mend); the red arm is SCR with its own ms_end and ms_sfree again
    doc = src.replace("%define MS_NOEND ", "%define MS_NOEND_OFF ", 1)
    red = held2_red(d, rrgen, "rrscr", doc)
    check(doc != src and red is not None and any(
        x.startswith("rrmsnc.inc is held twice by") and "at most" in x
        for x in held2_bad(red)), "nvx_mend's red arm: SCR with its own "
        "ms_end and ms_sfree again is refused", red and "; ".join(held2_bad(red)))
    # F1 (12.7.13.1): FLT far-calls STN's derivation; the red arm is FLT
    # with it as SOURCE again - rrderive.inc, rrdtab.inc and rrw_rec
    src = open(os.path.join(ROOT, "apps", "regulus", "rrflt.asm")).read()
    doc = (src.replace("%define RRARMS_NOREC\n", "%define RD_STOCK fs_pship0\n"
                       "%define RD_WREC rrw_rec\n%define RD_NOREP\n", 1)
              .replace(" %error \"rr_etier's records are FLT's mounts\"\n%endif\n",
                       " %error \"rr_etier's records are FLT's mounts\"\n%endif\n"
                       "%include \"rrdtab.inc\"\n%include \"rrderive.inc\"\n", 1))
    red = held2_red(d, rrgen, "rrflt", doc)
    check(doc.count("rrderive.inc") > src.count("rrderive.inc") and red is not None and
          sum(1 for x in held2_bad(red) if "at most" in x and
              x.split()[0] in ("rrderive.inc", "rrdtab.inc", "rrarms.inc")) == 3,
          "F1's red arm: FLT with the derivation, its tables and the engine "
          "records as source again is refused, all three", red and "; ".join(held2_bad(red)))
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
    check(K["RR_MODELS_SIZE"] <= MODELS_BYTES[0], "MODELS is %d bytes, at most %d"
          % (K["RR_MODELS_SIZE"], MODELS_BYTES[0]), "a RAM saving came undone - " + MODELS_BYTES[1])
    eq((K["RRP_OFF"], K["RR_ARTB_OFF"], K["RR_ARTB_OFF"] + K["RR_ARTB_SIZE"]),
       (X.TOPIC_WIN + X.TOPIC_ROOM, K["RRP_OFF"] + K["RRP_ROOM"], K["RR_MODELS_SIZE"]),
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
        mm.group(1), K["RRP_ROOM"] + 8), abi, count=1, flags=re.M)
    check(abi_ok(abi) and red != abi and not abi_ok(red), "B4's red arm: RRP_ROOM grown "
          "by less than a paragraph fails rrabi.inc (MODELS is paragraphs, 2.5)")
    import rrbudget as RB2
    with tempfile.TemporaryDirectory() as tmp:
        p = os.path.join(tmp, "rrabi.inc")
        open(p, "w").write(re.sub(r"^RRP_ROOM(\s+)equ \d+", lambda mm: "RRP_ROOM%sequ %d"
                                  % (mm.group(1), K["RRP_ROOM"] + 1024), abi, count=1,
                                  flags=re.M))
        check(RB2.equs(p)["RR_MODELS_SIZE"] > MODELS_BYTES[0], "B4's ratchet's red arm: "
              "RRP_ROOM grown by 1KB grows MODELS past it")
    done("t_regulus_budget")


if __name__ == "__main__":
    main()
