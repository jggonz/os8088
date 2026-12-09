#!/usr/bin/env python3
"""rrbudget.py - Regulus Run's memory LAYOUT and its gate (docs/REGULUS-SPEC.md 2).

    python3 tools/rrbudget.py --emit build/rrgen/rrlayout.inc build/rrvid.bin ...
    python3 tools/rrbudget.py --spine build/regulus.bin --layout L build/rr*.bin

THE LAYOUT IS DERIVED, NOT KEPT (RR_ABI 34, the owner's 2026-12-07
direction: "take what it needs, only, and when we need more, grow it").
`--emit` reads every module's header (apps/regulus/rrabi.inc: 'RRM1', id,
abi, slot, nverbs, image, bss) and writes the slot table the SPINE
assembles with: a slot is its largest occupant's need - image + bss, or the
image and the loader's RR_LOAD_ROOM (the slot is op_into's read buffer),
whichever is more - rounded up to the next KB, the carve's own unit (an
OP_ZERO row is whole KB, and at least 1). A module that grows gets a bigger
slot at the next build and the launch claim moves with it; nobody edits a
number. The file is rewritten only when it changes, so an edit that crosses
no KB line does not even reassemble the spine. Modules never see it (a
module does not depend on its own slot's size), so a size-only change is no
RR_ABI bump.

The gate (`--spine`) prints the whole table every build - every slot, its
occupant, used and idle; every shared segment's used and size; the launch
claim against the ceiling - and FAILS only at a REAL limit:

  * a module's image + bss, or its image and the loader's room, no longer
    fits a 64KB segment; a shared segment's contents past its size; the
    spine past its 64KB;
  * the spine was assembled with a slot table these modules disagree with;
  * the launch claim and the spine pass CEILING_KB, what the game may claim
    on the machine the owner named (REGULUS-SPEC 2);
  * a module's abi differs from the spine's, its header is not a module's,
    or the file's length is not the image its header claims; a module's
    listing shows a direct far call - a kernel cell: every kernel call is
    the spine's (REGULUS-SPEC 3);
  * a module SHARES its slot with another module that is not one of its
    alternates (REGULUS-SPEC 7.4: every module is RESIDENT in its slot since
    RR_ABI 70, when the module cache went; the cockpit composer has a home
    of its own since RR_ABI 87, RR_CK_KB);
  * THE GROUPS (REGULUS-SPEC 7.6, RR_ABI 87; --group, GROUPS, CARVE): a
    group's modules are not the directory's rows naming its part, its slots
    not a run of the carve's rows in the block's order, its bytes past one
    READ_AT, or a module's expansion down the block would overtake its own
    stream at the worst sector slack; a group of no module (THE DATA,
    7.6.5) lands in a block a LATER group's read overwrites, and the
    spine's rr_gdir says what GROUPS says;
  * THE ART / THE PROPS are not the files their tools write, or do not fit
    their segments with the loader's room;
  * THE RENDERER DELTAS (REGULUS-SPEC 7.5, RR_ABI 49): an RRMC_DELTA row
    that is not an alternate, whose slot's first row (its BASE) is a delta,
    whose part (`--delta`, tools/rrdelta.py's) does not rebuild its module
    byte for byte from the base, or that comes AFTER the scratch slot's
    (RR_DSLOT, M1) own occupant in the directory - which would read that
    module twice at every first door. The scratch slot is sized for the
    largest base (its image and the loader's room).

and it WARNS - every build, in the table, not a line that scrolls away -
when any one 64KB segment's worth (a module's image + bss, a shared segment,
the spine) passes WATCH_KB, naming what would have to be split:
that is years of notice to plan the split, not a limit (the owner: "the
warning is good to keep, so we can plan times to do work as needed").
"""
import argparse
import os
import re
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))     # (rrdelta, os88parts)
ABI_INC = os.path.join(ROOT, "apps", "regulus", "rrabi.inc")
SPINE_ASM = os.path.join(ROOT, "apps", "regulus", "regulus.asm")
FLT_ASM = os.path.join(ROOT, "apps", "regulus", "rrflt.asm")
SLOT_NAMES = ("V", "W1", "W2", "M1", "S", "X1", "M2", "M3", "M4", "M5", "M6")
# (X2, REC's, never built: retired at RR_ABI 107 - M2 M3 M4 are slots 6 7 8;
# M5, TLK's, slot 9 since RR_ABI 117, REGULUS-SPEC 19.13.2; M6, the station
# core STC's, slot 10 since RR_ABI 124, 19.13.3)
# THE CARVE'S ORDER (RR_ABI 87, REGULUS-SPEC 7.6): the slots' rows as the
# spine's part table lays them - each GROUP's slots a BLOCK of rows that lie
# together, the group read into the block's top and expanded down it. The
# spine's rr_srow (slot -> row) must say the same; GROUPS is the table that
# says which module is in which half - move a module here and in rr_mdir.
CARVE = ("X1", "W1", "M2", "M3", "M1", "M4", "M5", "M6", "S")
# (slots V and W2 have no row of their own since RR_ABI 125: they are pieces of
# THE ADAPTER'S BLOCK, row 0 - REGULUS-SPEC 2.4, block() below)
BLOCK_SLOTS = ("V", "W2")
# ...and a RELEASE package's (RR_ABI 121, REGULUS-SPEC 2.1.2): slot X1 is
# DBG's alone, so it has no row - its words are slot V's, and 0 KB of it


def carve_order(k):
    """The carve's slot rows for this build: X1's only in a DEBUG package"""
    return CARVE if k.get("RR_DEBUG") else tuple(s for s in CARVE if s != "X1")
# A row a group, in the part table's order (the file's, and the door's
# reads': regulus.asm rr_gdir, the Makefile's RRGROUPS): its label, the
# slots whose MODULES it carries (its BLOCK), and the block its one read
# lands in - its own, or for a group with no module (THE DATA, 7.6.4) the
# block of a LATER group, which the door has not read yet and whose own read
# then overwrites it. A fourth group is a row here, one in rr_gdir and
# rr_mdir, RR_NGRP and a name in RRGROUPS.
GROUPS = (("the data", (), ("M1", "M4")),
          ("the flight half", ("W1", "M2", "M3"), ("W1", "M2", "M3")),
          ("the shell half", ("M1", "M4"), ("M1", "M4")),
          ("the pages", ("M5", "M6", "S"), ("M5", "M6", "S")))   # (7.6.7, RR_ABI 117:
# SND and TLK - the station's pages split off STN, SND with them so that the
# shell half keeps room to grow in one read)
GROUP_CHUNK = 0xFE00             # a group is ANY size (RR_ABI 91, 7.6.6):
ONE_READ = GROUP_CHUNK - 511    # the spine reads it in OSAPI_FILE_READ_ATs of
                                # at most this many whole sectors, and a group
                                # of ONE_READ bytes or less is one of them at
                                # the worst head slack. Each more is ~400 ms at
                                # the door: a WATCH, never a failure - the
                                # failure is the BLOCK (its bytes, the in-place
                                # rule), which is memory and not arithmetic
GROUP_WATCH = 56 * 1024         # past it a group WARNS that its second read is
                                # near (and past ONE_READ, how many it takes)


def group_reads(n):
    """The OSAPI_FILE_READ_ATs a group of n bytes takes at the worst head
    slack - one more for each 64KB DMA page the read crosses on a sector of
    its own in real mode (where its block lies is the machine's, 7.6.6)."""
    secs = (n + 511 + 511) // 512
    return (secs * 512 + GROUP_CHUNK - 1) // GROUP_CHUNK


CK_BSS = 2304          # rrckp.asm's bss past its image (the row table, the hashes; %error there)
SEG_NAMES = ("STATE", "SCENE", "COMPOSE", "TABLES", "MODELS")
CARVE_SEGS = ("STATE", "SCENE", "MODELS")   # the shared ROWS (COMPOSE and
                                # TABLES are pieces of the block, RR_ABI 125)
SEG64 = 65536                   # a segment: the one REAL limit of a slot, a
                                # shared segment, the spine
# THE 64KB WATCH (the owner, 2026-12-07: no early FAIL line - "the warning
# is good to keep, so we can plan times to do work as needed"): a WARNING,
# in the table, when one segment's worth passes this. 40KB of 64 leaves
# 24KB, four times what R3D - the largest module - grew from RR_ABI 11 to
# 34 (25,967 -> 31,482 bytes): years of notice to plan a split.
WATCH_KB = 40
# What the game may claim (REGULUS-SPEC 2.3): MEASURED on the machine the
# owner named - 640KB, kern_big, SOUND.DRV (no Sound Blaster buffers),
# HDD.DRV, ETHER.DRV and JOYSTICK.DRV loaded (QEMU, 2026-12-06): an arena of
# 544KB, 40.5KB of drivers, so 504KB free once the kernel's purgeable caches
# are shed. The ceiling is that 504 less the READ-AHEAD THE GAME COMMANDS at
# its door (regulus.asm's RR_RAHW chunks of 4.5KB through OSAPI_DSK_CACHE:
# 4, the knee its own reads were measured at, 2026-12-07 - the door's fill
# 33 int 13h calls at 0 or 1 chunk, 25 at 2, 19 at 3 and at 4 to 7) and a
# margin of 32 for what the measurement did not have (a mounted hard disk
# volume's FAT window, a Sound Blaster's buffers). It kept the read-ahead
# WHOLE (32KB, seven chunks) until RR_ABI 34: 440. The launch claim and the
# spine over it fail the build; a spine whose RR_RAHW is not the one counted
# here fails it too.
FREE_KB, RAH_CHUNKS, MARGIN_KB = 504, 4, 32
READAHEAD_KB = (RAH_CHUNKS * 9 + 1) // 2        # 4.5KB a chunk, rounded up
CEILING_KB = FREE_KB - READAHEAD_KB - MARGIN_KB  # 504 - 18 - 32 = 454
# THE MACHINES: the alternates the door picks TOGETHER (regulus.asm rr_fly;
# REGULUS-SPEC 7.4's table), by RRM_* name. (The module cache was simulated
# for these until RR_ABI 70; tests/regulusmods.py still names its machine by
# them.)
MACHINES = (("lone Hercules", ("RRM_VID", "RRM_R3DH")),
            ("Hercules + colour", ("RRM_VID", "RRM_R3D")),
            ("CGA", ("RRM_VIDC", "RRM_R3DC")),
            ("VGA, EGA", ("RRM_VP", "RRM_R3DP")))
# ...and what THE ADAPTER'S BLOCK (REGULUS-SPEC 2.4, RR_ABI 125) needs to know
# of each: does its R3D COMPOSE (R3_PG == 0: the frame and the lines' pieces
# in COMPOSE - R3DC and R3D; the paged builds use its 256-byte header alone),
# its cockpit composer's letter ('L' draws a RAM canvas in COMPOSE, 'H' on the
# card: regulus.asm rr_ckfmt) and its pilot store (rrfst<n>.bin, 21.8: 0
# Hercules, 1 CGA, 2 mode 0Dh - by its VID, the 'F' member's id)
MACHINE_BLK = {"lone Hercules": (False, "H", 0),
               "Hercules + colour": (True, "H", 0),
               "CGA": (True, "L", 1),
               "VGA, EGA": (False, "L", 2)}
CK_CANVAS = 16000       # the 'L' composer's RAM canvas past RR_COMP_PIX
                        # (rrckp.asm: CGA 80 x 200, mode 0Dh 2 x 40 x 200)
COMP_HEAD = 256         # COMPOSE's header, every machine (RR_COMP_PIX)


def equs(path=ABI_INC, out=None):
    """{name: int} for every `NAME equ <expr>` of rrabi.inc (or another
    file) whose expression is numbers and names already read."""
    out = {} if out is None else out
    for line in open(path, encoding="utf-8"):
        m = re.match(r"^(\w+)\s+equ\s+([^;]+?)\s*(;.*)?$", line)
        if not m:
            continue
        try:
            out[m.group(1)] = int(eval(m.group(2), {"__builtins__": {}}, out))
        except Exception:                                   # noqa: BLE001
            pass
    return out


def header(path):
    """(name, id, abi, slot, nverbs, image, bss, ctx, bytes) or None."""
    b = open(path, "rb").read()
    if len(b) < 16 or b[:4] != b"RRM1":
        return None
    image, bss, _ds, ctx = struct.unpack_from("<HHHH", b, 8)
    name = os.path.basename(path)
    return (name[:-4] if name.endswith(".bin") else name, b[4], b[5], b[6],
            b[7], image, bss, ctx, b)


def need(image, bss, k):
    """What a module needs of its slot: its image and bss, or its image and
    the loader's read room (op_into expands the packed stream down from the
    slot's top), whichever is more."""
    return max(image + bss, image + k["RR_LOAD_ROOM"])


def deltas_of(dpaths):
    """{module name: the delta part's bytes} of the --delta files."""
    out = {}
    for p in dpaths or ():
        n = os.path.basename(p)
        out[n[:-4] if n.endswith(".rrd") else n] = open(p, "rb").read()
    return out


def bases(dparts):
    """{base module id} the delta parts name (their trailer, 7.5)."""
    import rrdelta
    return {rrdelta.base_id(d) for d in dparts.values()}


def grouped(k):
    """{module id} the spine's directory reads with a GROUP (RRMC_GRP)."""
    try:
        return {mid for mid, _s, cls in src_mdir(k) if cls & k["RRMC_GRP"]}
    except (OSError, ValueError, KeyError):
        return set()


def layout(paths, k, cockpits=(), dparts=None):
    """The DERIVED slot table: {slot name: (KB, [(module, need)])}. A slot
    is its largest occupant's need rounded up to the next KB - the carve's
    unit - and 1KB (OP_ZERO's least) when no module is built for it. The
    cockpit composers (REGULUS-SPEC 13.2.1) are slot M4's occupants too:
    the door reads one there, its image and its bss or the loader's room.
    A DELTA build's read is its delta part and the loader's room; the
    scratch slot (RR_DSLOT) holds every BASE build while a delta is
    applied, its image and the loader's room (REGULUS-SPEC 7.5)."""
    occ = {s: [] for s in SLOT_NAMES}
    dparts = dparts or {}
    heads = {}
    ids = {}
    grp = grouped(k)
    for p in paths:
        h = header(p)
        if h and h[3] < len(SLOT_NAMES):
            heads[h[1]] = h
            if h[1] in grp:             # a GROUP's module (7.6): expanded
                n = h[5] + h[6]         # into its slot from the group's read
                if h[0] in dparts:      # in the block's top - no loader room
                    n = max(n, len(dparts[h[0]]))
            else:
                n = need(h[5], h[6], k)
                if h[0] in dparts:
                    n = max(n, len(dparts[h[0]]) + k["RR_LOAD_ROOM"])
            occ[SLOT_NAMES[h[3]]].append((h[0], n))
            ids[h[1]] = n
    if dparts and "RR_DSLOT" in k:
        for b in sorted(bases(dparts)):
            if b in heads:
                occ[SLOT_NAMES[k["RR_DSLOT"]]].append(
                    ("base " + heads[b][0], heads[b][5] + k["RR_LOAD_ROOM"]))
    out = {s: (max([1] + [(n + 1023) // 1024 for _m, n in occ[s]]), occ[s])
           for s in SLOT_NAMES}
    if "X1" not in carve_order(k):      # (a release package: X1 has no row,
        out["X1"] = (0, occ["X1"])      # 2.1.2)
    ck = [(os.path.basename(p)[:-4], os.path.getsize(p)
           + max(CK_BSS, k["RR_LOAD_ROOM"])) for p in cockpits or ()]
    out["CK"] = (max([1] + [(n + 1023) // 1024 for _m, n in ck]), ck)
    for s in BLOCK_SLOTS:               # (pieces of the block, 2.4: no row)
        out[s] = (0, occ[s])
    out["_ids"] = ids
    ckl = {}
    for p in cockpits or ():
        b = open(p, "rb").read()
        if len(b) > 2:
            ckl[chr(b[2])] = len(b) + max(CK_BSS, k["RR_LOAD_ROOM"])
    out["_ck"] = ckl
    return out


def para(n):
    return (n + 15) // 16


def block(lay, k, gen):
    """THE ADAPTER'S BLOCK (REGULUS-SPEC 2.4, RR_ABI 125): -> (KB, rows),
    a row a machine: (label, its R3D id, [(piece, paragraph at, paragraphs,
    need bytes)], paragraphs of the sum). The pieces in their fixed order -
    TABLES, V, W2, COMPOSE, the home - each this machine's need in whole
    paragraphs; the block the largest sum rounded up to a KB. The home runs
    from its paragraph to the block's end (its capacity in RR_BTAB)."""
    ids, ckl = lay.get("_ids", {}), lay.get("_ck", {})
    rows = []
    for label, (vn, rn) in MACHINES:
        comp, letter, st = MACHINE_BLK[label]
        f = os.path.join(gen, "rrfst%d.bin" % st)
        store = os.path.getsize(f) if os.path.exists(f) else 0
        tab = max(k["RRF_OFF"] + store,
                  k["RR_GLYPH_OFF"] + k["RR_GLYPH_BYTES"])
        cmp_ = COMP_HEAD
        if comp:
            cmp_ = max(cmp_, k["RRD_LRECT"] + k["RRD_MAXLRECT"] * 4)
        if letter == "L":
            cmp_ = max(cmp_, k["RR_COMP_PIX"] + CK_CANVAS)
        need = [("TABLES", tab), ("V", ids.get(k[vn], 0)),
                ("W2", ids.get(k[rn], 0)), ("COMPOSE", cmp_),
                ("home", ckl.get(letter, 0))]
        at, pcs = 0, []
        for name, n in need:
            pcs.append((name, at, para(n), n))
            at += para(n)
        rows.append((label, k[rn], pcs, at))
    kb = max([1] + [(at * 16 + 1023) // 1024 for _l, _i, _p, at in rows])
    return kb + runx(kb, rows), rows


def runx(kb, rows):
    """THE RUN'S HEADROOM (REGULUS-SPEC 23.14.1): the KB the block grows past
    its largest machine's pieces so that THE RUN'S RAM (13.2.2, the
    composer's home lent in a run) holds the encounter sets. As much as the
    home that is ALREADY the largest (the machine with the least pieces)
    still addresses from one segment: the home is one ES, 0FFFFh at most"""
    top = max((kb * 64 - pcs[-1][1]) * 16 for _l, _i, pcs, _a in rows)
    return max(0, (0xFFFF - top) // 1024)


def runram_least(kb, rows):
    """RRSV_RUNRAM's BX: the least machine's bytes of THE RUN'S RAM past the
    lender's head (RRCK_LHEAD 16) - every card loads the same sets (23.14.1)"""
    return min(min(0xFFFF, (kb * 64 - pcs[-1][1]) * 16)
               for _l, _i, pcs, _a in rows) - 16


def btab(kb, rows):
    """rrlayout.inc's RR_BTAB: a row a machine (regulus.asm rr_btab, RRB_*):
    db its R3D id, 0; dw the paragraphs of V, W2, COMPOSE and the home; dw
    the bytes of V, W2 and the home (the home's: to the block's end)."""
    out = ["RR_BLK_KB equ %d ; THE ADAPTER'S BLOCK (REGULUS-SPEC 2.4): the "
           "largest machine's pieces" % kb,
           "RRB_N equ %d" % len(rows),
           "RR_RUNRAM_LEAST equ %d ; RRSV_RUNRAM's BX: the least machine's run's RAM "
           "(REGULUS-SPEC 23.14.1)" % runram_least(kb, rows),
           "%macro RR_BTAB 0"]
    end = kb * 64
    for label, rid, pcs, at in rows:
        p = {n: (a, sz) for n, a, sz, _b in pcs}
        out.append("    db %d, 0 ; %s: slack %d bytes" % (rid, label,
                                                          (end - at) * 16))
        out.append("    dw %d, %d, %d, %d, %d, %d, %d" % (
            p["V"][0], p["W2"][0], p["COMPOSE"][0], p["home"][0],
            min(0xFFFF, p["V"][1] * 16), min(0xFFFF, p["W2"][1] * 16),
            min(0xFFFF, (end - p["home"][0]) * 16)))
    out.append("%endmacro")
    return out


def src_mdir(k, path=SPINE_ASM):
    """The module directory as the spine's SOURCE writes it (rr_mdir's
    `db id, slot, row, class` lines): [(id, slot, class)]. --emit runs
    before the spine is assembled, so it reads the table here; the gate
    holds the assembled one to it."""
    src = open(path, encoding="utf-8").read()
    at = src.index("\nrr_mdir:")
    out = []
    skip = False
    for line in src[at:].split("\n")[2:]:
        if line.startswith("%ifdef RR_DEBUG"):      # a DEBUG package's row
            skip = not k.get("RR_DEBUG")            # (make RRDEBUG=1, 16)
            continue
        if line.startswith("%endif"):
            skip = False
            continue
        if skip:
            continue
        m = re.match(r"^\s+db\s+([^;]+?)\s*(;.*)?$", line)
        if not m or m.group(1).strip() == "0":
            break
        f = [int(eval(x, {"__builtins__": {}}, k))
             for x in m.group(1).split(",")]
        out.append((f[0], f[1], f[3]))
    return out


def machines(k, mdir_rows):
    """[(label, frozenset of the alternates it loads)] - MACHINES, and any
    alternate no machine names paired with every alternate of the others."""
    import itertools
    alts = {}
    for mid, slot, cls in mdir_rows:
        if cls & k["RRMC_ALT"]:
            alts.setdefault(slot, []).append(mid)
    known = [(label, frozenset(k[n] for n in pair)) for label, pair in MACHINES]
    named = frozenset().union(*[ids for _label, ids in known])
    out = []
    for pick in itertools.product(*[alts[s] for s in sorted(alts)]):
        label = [lb for lb, ids in known if ids == frozenset(pick)]
        if label:
            out.append((label[0], frozenset(pick)))
        elif not set(pick) <= named:
            out.append(("(no machine names it)", frozenset(pick)))
    return out


def emit(path, paths, k, cockpits=(), dparts=None):
    """Write the slot table the spine assembles with - only if it changed,
    so an edit that crosses no KB line reassembles nothing."""
    lay = layout(paths, k, cockpits, dparts)
    lines = ["; GENERATED by tools/rrbudget.py --emit from the modules' "
             "headers: never edit, never",
             "; commit. REGULUS-SPEC 2: a slot is its largest occupant's "
             "need - image + bss, or",
             "; image + RR_LOAD_ROOM - rounded up to the next KB. Only the "
             "SPINE includes this: a",
             "; module never depends on its own slot's size, so a size "
             "changes no RR_ABI."]
    for s in SLOT_NAMES:
        kb, occ = lay[s]
        who = ", ".join("%s %d" % (m, n) for m, n in occ) or "no module"
        lines.append("RRS_%s_KB%s equ %d ; %s" % (s, " " * (4 - len(s)), kb,
                                                  who))
    bkb, brows = block(lay, k, os.path.dirname(path))
    lines += btab(bkb, brows)
    skb, why = state_kb(k, os.path.dirname(path))
    if skb is None:
        raise SystemExit("rrbudget: " + why)
    tkb, tb = topics_kb(os.path.dirname(path))
    lines.append("RR_TOPICS_KB equ %d ; THE TOPIC STORE: every topic part, %d "
                 "bytes, rounded up to a KB (19.11.2)" % (tkb, tb))
    lines.append("RR_STATE_KB equ %d ; STATE: FLT's scratch end, after the RUN "
                 "block, rounded up to a KB (2.1)" % skb)
    txt = "\n".join(lines) + "\n"
    old = open(path, encoding="utf-8").read() if os.path.exists(path) else None
    if old != txt:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        open(path, "w", encoding="utf-8").write(txt)
    return lay


def module(path, k, grp=()):
    """(row, problems) for one module binary."""
    h = header(path)
    if h is None:
        return None, ["%s: not a module (no 'RRM1' at offset 0)"
                      % os.path.basename(path)]
    name, mid, abi, slot, nverbs, image, bss, ctx, b = h
    bad = []
    if image != len(b):
        bad.append("%s: header says image = %d and the file is %d bytes"
                   % (name, image, len(b)))
    if abi != k["RR_ABI"]:
        bad.append("%s: abi %d, rrabi.inc's RR_ABI is %d - rebuild it"
                   % (name, abi, k["RR_ABI"]))
    if slot >= len(SLOT_NAMES):
        return None, bad + ["%s: slot %d does not exist" % (name, slot)]
    if nverbs < 4:
        bad.append("%s: %d verbs; INIT, EXIT, INFO and SELFTEST at least"
                   % (name, nverbs))
    if not 16 + 2 * nverbs <= ctx <= image:
        bad.append("%s: its context block (offset %d) is outside its image"
                   % (name, ctx))
    used = image + bss if mid in grp else need(image, bss, k)
    if used > SEG64:
        bad.append("%s: %d bytes (image %d and %s) no longer fit one 64KB "
                   "segment - split it (docs/plans/REGULUS-PLAN.md 4.7)"
                   % (name, used, image, "bss %d" % bss
                      if image + bss >= used else "the loader's room"))
    lst = os.path.splitext(path)[0] + ".lst"
    if os.path.exists(lst):
        # a direct far CALL (opcode 9A) is a kernel cell: a module's only
        # far call is the indirect one through its context block (FF /3)
        far = re.compile(r"^\s*\d+\s+[0-9A-F]{8}\s+9A[0-9A-F]{8}\s.*\bcall\b")
        for line in open(lst, encoding="utf-8", errors="replace"):
            if far.match(line):
                bad.append("%s: calls the kernel - `%s`"
                           % (name, " ".join(line.split()[3:])))
    return (name, mid, SLOT_NAMES[slot], image, bss, used), bad


def spine(path, k):
    b = open(path, "rb").read()
    if b[:2] != b"O8":
        return None, ["%s: not a package image" % path]
    image, bss = struct.unpack_from("<HH", b, 8)
    bad = []
    if image != len(b):
        bad.append("spine: header says image = %d and the file is %d bytes"
                   % (image, len(b)))
    off = k["RR_DBG_OFF"]
    if b[off:off + 4] != b"RRDB":
        bad.append("spine: no debug block ('RRDB') at offset %d" % off)
    elif b[off + 4] != k["RR_ABI"]:
        bad.append("spine: built with abi %d, rrabi.inc says %d"
                   % (b[off + 4], k["RR_ABI"]))
    if image + bss > SEG64:
        bad.append("spine: %d bytes of image + bss no longer fit its 64KB "
                   "segment" % (image + bss))
    return (image, bss), bad


# THE TOPIC STORE'S CEILING (REGULUS-SPEC 21.7; the owner, 2026-12-08: "We're
# going to have a lot of text. The 14kb is made up" - the 12KB WATCH that
# stood here was invented, not derived). What really binds the store: it is
# ONE segment the spine addresses by a word offset a topic (rr_tsoff), so at
# most 64KB; each topic is unpacked whole into MODELS' window (RRK_MAX)
# when it is open. The count is bounded by nothing else since the PACKED
# STORE (REGULUS-SPEC 19.11.5, RR_ABI 119: rr_tokb a bit a topic, any
# number). The launch claim's headroom binds after those. The WATCH is three
# quarters of the segment: the point to build the step after packing - a
# store not all resident (19.11.5's last paragraph) - before it is needed.
TOPIC_SEG = 65536          # the store's hard ceiling: one segment, word offsets
TOPIC_WATCH = TOPIC_SEG * 3 // 4


def topics_kb(gen):
    """THE TOPIC STORE (REGULUS-SPEC 19.11.2): rrtext.py's RRK_STORE (every
    topic part on its paragraph) -> (KB, bytes); 0 before topics exist."""
    f = os.path.join(gen, "rrtopic.inc")
    if not os.path.exists(f):
        return 0, 0
    m = re.search(r"^RRK_STORE equ (\d+)", open(f).read(), re.M)
    b = int(m.group(1)) if m else 0
    return (b + 1023) // 1024, b


def pstore_kb(gen):
    """THE PILOT STORE (REGULUS-SPEC 21.8): rrface.py --store's rrpstore.inc
    -> (KB, bytes of the largest adapter's); 0 before it exists."""
    f = os.path.join(gen, "rrpstore.inc")
    if not os.path.exists(f):
        return 0, 0
    m = re.search(r"^RR_PSTORE_KB equ (\d+) ; (\d+) bytes", open(f).read(), re.M)
    return (int(m.group(1)), int(m.group(2))) if m else (0, 0)


def carve(b):
    """The spine's part table's KB per row, as ASSEMBLED."""
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import os88parts
    return [r["zkb"] for r in os88parts.image_rows(b)]


def mdir(b, k):
    """The spine's module directory: [(id, slot, part row, class)]."""
    off = k["RR_DBG_OFF"]
    at, = struct.unpack_from("<H", b, off + k["RRDB_MDIR"])
    n = b[off + k["RRDB_NMOD"]]
    return [tuple(b[at + 4 * i:at + 4 * i + 4]) for i in range(n)]


def flt_scratch(k, gen=None):
    """Where FLT's private scratch in STATE ends (rrflt.asm's SCV lines,
    from RRST_PRIV, with rrsim.inc's names: `gen` is the build's rrgen
    directory), or None if the source is not as this reads it."""
    try:
        src = open(FLT_ASM, encoding="utf-8").read()
    except OSError:
        return None
    if gen and os.path.exists(os.path.join(gen, "rrsim.inc")):
        k = equs(os.path.join(gen, "rrsim.inc"), dict(k))
    n = k["RRST_PRIV"]
    for m in re.finditer(r"^SCV\s+\w+\s*,\s*([^;\n]+)", src, re.M):
        try:
            n += int(eval(m.group(1), {"__builtins__": {}}, k))
        except Exception:                                   # noqa: BLE001
            return None
    return n


def state_kb(k, gen):
    """STATE's KB, DERIVED (RR_ABI 53, REGULUS-SPEC 2.1; the owner: "take
    what it needs, only, and when we need more, grow it"): the last byte
    anything is placed at - FLT's scratch end, which follows the RUN block
    (rrabi.inc's RRST_PRIV) - rounded up to the next KB. -> (KB, None) or
    (None, why): a source this cannot read is a FAILED build, never a guess."""
    fl = flt_scratch(k, gen)
    if fl is None:
        return None, ("STATE's size cannot be derived: rrflt.asm's SCV lines "
                      "do not evaluate with rrabi.inc and %s's rrsim.inc"
                      % (gen or "no rrgen directory"))
    return max(1, (max(fl, k["RRST_RUN"] + k["RRRN_SIZE"]) + 1023) // 1024), None


def seg_use(k, art, props, gen=None):
    """{shared segment: (bytes used, what is in it)} - each segment's last
    byte anything is placed at (REGULUS-SPEC 2's shared-segment lines)."""
    fl = flt_scratch(k, gen)
    run = k["RRST_RUN"] + k["RRRN_SIZE"]
    st = "the run block ends at %d, %d before FLT's scratch at %d" % (
        run, k["RRST_PRIV"] - run, k["RRST_PRIV"])
    if fl is not None:
        st += ", which ends at %d" % fl
    out = {"STATE": (max(run, fl or 0), st),
           "SCENE": (k["RR_SCENE_USED"], "the packet, the instruments, the "
                     "panel, the lane's record (RRSL, the last region)"),
           "COMPOSE": (k["RRD_LRECT"] + k["RRD_MAXLRECT"] * 4,
                       "the dirty lists and the 1bpp/2bpp frame (8.2)")}
    out["TABLES"] = (k["RR_GLYPH_OFF"] + k["RR_GLYPH_BYTES"],
                     "the ART %d, then %d free, then the glyphs %d at %d "
                     "(13.4)" % (art or 0, k["RR_GLYPH_OFF"] - (art or 0),
                                 k["RR_GLYPH_BYTES"], k["RR_GLYPH_OFF"]))
    pr = props or 0
    out["MODELS"] = (k["RR_ARTB_OFF"] + k["RR_ARTB_SIZE"],
                     "the panel TEXT (to %d), the PROPS %d at %d, the cockpit's "
                     "ART BUFFER %d at %d (13.2.1)"
                     % (k["RR_TEXT_MAX"], pr, k["RRP_OFF"], k["RR_ARTB_SIZE"],
                        k["RR_ARTB_OFF"]))
    return out


def delta_check(k, dirs, paths, dparts):
    """-> (lines, failures) for the deltas (REGULUS-SPEC 7.5). A delta's base
    is the module its trailer names: in the delta's own slot (an alternate's
    base, the slot's whole build), it is read into the scratch slot, so the
    delta must come before that slot's occupant in the directory (or the door
    reads it twice); in a slot of its own, it must be a PIN module that is
    no alternate and comes earlier in the directory - resident when the
    delta is read."""
    import rrdelta
    out, bad = [], []
    D, ALT = k["RRMC_DELTA"], k["RRMC_ALT"]
    GRP = k["RRMC_GRP"]
    byid = {}
    for p in paths:
        h = header(p)
        if h:
            byid[h[1]] = (h[0], h[8])
    at = {mid: i for i, (mid, _s, _r, _c) in enumerate(dirs)}
    scr = [i for i, (mid, slot, _r, cls) in enumerate(dirs)
           if slot == k["RR_DSLOT"]]
    named = []
    for i, (mid, slot, _row, cls) in enumerate(dirs):
        if not cls & D:
            continue
        name = byid.get(mid, ("0x%02X" % mid,))[0]
        named.append(name)
        if name not in dparts or mid not in byid:
            bad.append("%s: an RRMC_DELTA row with no --delta part (or no "
                       "module)" % name)
            continue
        bid = rrdelta.base_id(dparts[name])
        if bid not in at or bid not in byid:
            bad.append("%s: its delta's base, module %d, is in no row of the "
                       "directory or was not built" % (name, bid))
            continue
        _m, bslot, _r, bcls = dirs[at[bid]]
        if bcls & D:
            bad.append("%s: its base %s is a delta itself" % (name,
                                                            byid[bid][0]))
        if slot == k["RR_DSLOT"]:
            bad.append("%s: a delta in the scratch slot itself" % name)
        if bslot == slot:
            if not cls & bcls & ALT:
                bad.append("%s: a delta against another occupant of its "
                           "slot that is not one of its alternates" % name)
            if scr and i > min(scr):
                bad.append("%s: a delta after slot %s's own occupant in the "
                           "directory - the door would read that module twice "
                           "(the base is read into it, REGULUS-SPEC 7.5)"
                           % (name, SLOT_NAMES[k["RR_DSLOT"]]))
        elif bcls & ALT or at[bid] > i or (cls & GRP) != (bcls & GRP) or \
                (cls & GRP and dirs[at[bid]][2] != _row):
            bad.append("%s: its base %s lives in another slot, so it must be "
                       "a module with no alternate, earlier in the directory "
                       "and in the same GROUP (expanded before it, 7.6)"
                       % (name, byid[bid][0]))
        try:
            ok = rrdelta.apply(dparts[name], byid[bid][1]) == byid[mid][1]
        except ValueError as e:
            ok = False
            bad.append("%s's delta: %s" % (name, e))
        if not ok:
            bad.append("%s's delta applied to %s is not %s byte for byte"
                       % (name, byid[bid][0], name))
        else:
            out.append("rrbudget: delta %-7s against %-7s: %6d bytes of part "
                       "rebuild its %d byte for byte (%s)" % (
                           name, byid[bid][0], len(dparts[name]),
                           len(byid[mid][1]), "the base read into slot %s"
                           % SLOT_NAMES[k["RR_DSLOT"]] if bslot == slot
                           else "the base resident in slot %s"
                           % SLOT_NAMES[bslot]))
    for name in dparts:
        if name not in named:
            bad.append("--delta %s: no RRMC_DELTA row of the directory "
                       "names it" % name)
    return out, bad


def slot_check(k, dirs, images, names):
    """-> (lines to print, failures). Every module is RESIDENT in its slot
    (REGULUS-SPEC 7.4): a slot it shares with anything but its own
    alternates would overwrite it at a mode change and turn the next load
    into a return door. Since RR_ABI 87 NOTHING else shares one: the cockpit
    composer has a home of its own (13.2.1). `images`: {id: image bytes} of
    the modules handed to this run; `names`: {id: name}."""
    out, bad = [], []
    rows = [(mid, slot, cls) for mid, slot, _row, cls in dirs
            if mid in images]
    for mid, slot, cls in rows:
        if cls & ~(k["RRMC_GRP"] | k["RRMC_ALT"] | k["RRMC_DELTA"]):
            bad.append("%s: class %02X - not PIN, a group's or an alternate "
                       "(RRMC_KEEP went with the composer's home, RR_ABI 87)"
                       % (names[mid], cls))
        if cls & k["RRMC_GRP"] and cls & k["RRMC_ALT"]:
            bad.append("%s: an alternate in a group - the alternates are this "
                       "machine's own parts (7.6)" % names[mid])
        for m2, s2, c2 in rows:
            if s2 == slot and m2 != mid and not (cls & c2 & k["RRMC_ALT"]):
                bad.append("the module %s shares slot %s with %s, which is "
                           "not one of its alternates: every module is "
                           "RESIDENT in its slot (REGULUS-SPEC 7.4) - give "
                           "the other a slot of its own"
                           % (names[mid], SLOT_NAMES[slot], names[m2]))
    out.append("rrbudget: no module cache (RR_ABI 70): every module resident "
               "in its own slot; the cockpit composer in a home of its own "
               "(RR_ABI 87: STN never displaced)")
    return out, bad


def src_gdir(path=SPINE_ASM):
    """rr_gdir as the spine's SOURCE writes it: [(group, the block's first
    slot's name, the group whose modules the block holds)] - part rows as
    offsets from RR_ROW_GRP, slots as RRS_<name>."""
    src = open(path, encoding="utf-8").read()
    at = src.index("\nrr_gdir:")
    end = src.index("%if ($ - rr_gdir)", at)
    rows = re.findall(r"db RR_ROW_GRP \+ (\d+), RRS_(\w+)[^\n]*\n"
                      r"\s+dw [^\n]*\n\s+db RR_ROW_GRP \+ (\d+), "
                      r"(?:0|RRGD_FREE)",
                      src[at:end])
    return [(int(a), b, int(c)) for a, b, c in rows]


def group_check(k, dirs, lay, gpaths, gen):
    """-> (lines, failures) for THE GROUPS (REGULUS-SPEC 7.6). Each group's
    modules are exactly the directory's rows naming its part, in the order
    of its BLOCK (CARVE: its slots lie together); its bytes fit the block it
    LANDS in, read into its top - in as many READ_ATs as it takes (7.6.6:
    any size; past ONE_READ a WATCH says how many); a group with no module
    (THE DATA, 7.6.5) lands in a LATER group's block, read before that
    group's own;
    the spine's rr_gdir says the same; and every module, expanded down the
    block in the group's order, ENDS at or before the end of its own stream
    - the stream placed as the spine places it with the worst sector slack
    (its end up to 511 bytes below the block's) - so no expansion overtakes
    a stream not yet read (SPEC.md 20.13.7, op_into's rule for a run of
    slots). The proof is in BYTES of the block, whatever its size: the spine
    reads the WHOLE group before it expands a member, so how many reads
    brought it there cannot matter, and a block past 64KB is only a longer
    run of slots. A line "WATCH ..." is the caller's to print with the other
    warnings (GROUP_WATCH)."""
    import rrgroup
    out, bad = [], []
    kb = {s: lay[s][0] for s in SLOT_NAMES}
    if len(gpaths) != len(GROUPS):
        bad.append("--group: %d handed to the gate, GROUPS has %d (the "
                   "Makefile's RRGROUPS)" % (len(gpaths), len(GROUPS)))
    grows = sorted({r for _m, _s, r, c in dirs if c & k["RRMC_GRP"]})
    mg = [gi for gi, g in enumerate(GROUPS) if g[1]]
    base = grows[0] - mg[0] if grows and mg else None
    if base is None or [r - base for r in grows] != mg:
        bad.append("the directory's group rows %s are not GROUPS' module "
                   "groups %s, a part row a group in GROUPS' order"
                   % (grows, mg))
    try:
        sg = src_gdir()
    except (OSError, ValueError):
        sg = []
    want_g = []
    for gi, (_l, _b, land) in enumerate(GROUPS):
        host = [hi for hi, g in enumerate(GROUPS) if g[1] == land]
        want_g.append((gi, land[0], host[0] if host else -1))
    if sg != want_g:
        bad.append("the spine's rr_gdir %s is not GROUPS %s (the group, its "
                   "block's first slot, the group whose modules it holds)"
                   % (sg, want_g))
    for gi, (label, block, land) in enumerate(GROUPS):
        if gi >= len(gpaths):
            bad.append("--group: %s not handed to the gate" % label)
            continue
        b = open(gpaths[gi], "rb").read()
        try:
            ents = rrgroup.parse(b)
        except ValueError:
            bad.append("%s: not a group" % gpaths[gi])
            continue
        row = base + gi if base is not None else -1
        want = [(mid, slot) for mid, slot, r, cls in dirs if r == row]
        got = [(e[6], e[1]) for e in ents if e[0] == 0]
        if sorted(want) != sorted(got):
            bad.append("%s: its modules %s are not the directory's rows "
                       "naming part %d %s" % (label, got, row, want))
        order = [SLOT_NAMES[sl] for _m, sl in got if sl < len(SLOT_NAMES)]
        if order != [x for x in block if x in order] or \
                set(order) != set(block):
            bad.append("%s: its modules' slots %s are not its block %s, in "
                       "its order" % (label, order, block))
        ci = [CARVE.index(x) for x in land]
        if ci != list(range(ci[0], ci[0] + len(ci))):
            bad.append("%s: its block %s is not a run of the carve's rows %s"
                       % (label, land, CARVE))
        if block and tuple(land) != tuple(block):
            bad.append("%s: a group with modules lands in its own block"
                       % label)
        if not block:
            host = [hi for hi, g in enumerate(GROUPS) if g[1] == tuple(land)]
            if not host or host[0] <= gi:
                bad.append("%s: it lands in %s, which no LATER group's own "
                           "read overwrites - the door would read it over "
                           "resident modules (7.6.4: the data first)"
                           % (label, "+".join(land)))
        if any(e[0] == 0 for e in ents[:-1]) and any(
                e[0] for e in ents[[e[0] for e in ents].index(0):]):
            bad.append("%s: a data member after a module - the data go first "
                       "(their segments are outside the block)" % label)
        bbytes = sum(kb[x] * 1024 for x in land)
        if len(b) + 511 > bbytes:
            bad.append("%s: %d bytes and the slack do not fit its block's %d"
                       % (label, len(b), bbytes))
        start = {}
        at = 0
        for x in land:
            start[x] = at
            at += kb[x] * 1024
        gend = bbytes - 511             # the group's end, at the worst slack
        lo = None
        for e in ents:
            kind, dest, off, ln, packed, soff, mid = e
            send = gend - len(b) + soff + packed
            if kind == 0:
                sl = SLOT_NAMES[dest] if dest < len(SLOT_NAMES) else "?"
                if sl not in start:
                    continue            # (reported above: not its block)
                oend = start[sl] + ln
                if oend > send:
                    bad.append("%s: module 0x%02X's expansion ends at %d of "
                               "the block, past its stream's end %d - it would "
                               "overtake its own stream" % (label, mid, oend,
                                                             send))
                if ln > kb[sl] * 1024:
                    bad.append("%s: module 0x%02X's %d bytes pass slot %s"
                               % (label, mid, ln, sl))
                if lo is not None and start[sl] < lo:
                    bad.append("%s: module 0x%02X expands below one before it"
                               % (label, mid))
                lo = start[sl]
            else:
                t = chr(kind)
                cap = {"A": k["RR_GLYPH_OFF"], "T": k["RRK_WIN"]
                       if "RRK_WIN" in k else k["RR_TEXT_MAX"],
                       "P": k["RRP_ROOM"]}.get(t)
                if t == "F":
                    pkb = pstore_kb(gen)[0]
                    if off * 16 != k["RRF_OFF"] or ln > pkb * 1024 or \
                            k["RRF_OFF"] + ln > 65536:
                        bad.append("%s: a pilot store of %d bytes at %d passes "
                                   "TABLES' RR_PSTORE_KB %d past RRF_OFF %d"
                                   % (label, ln, off * 16, pkb, k["RRF_OFF"]))
                elif t in ("K", "Z"):
                    tb = topics_kb(gen)[1]
                    if off * 16 + ln > tb:
                        bad.append("%s: topic %d passes the store's %d bytes"
                                   % (label, mid, tb))
                elif cap is not None and ln > cap:
                    bad.append("%s: the %s member's %d bytes pass its %d"
                               % (label, t, ln, cap))
        nr = group_reads(len(b))
        out.append("rrbudget: group %d, %-16s %6d bytes, %d read%s, %6d to "
                   "%s%s; %s %s (%d bytes): %s" % (
                       gi, label + ":", len(b), nr, "s" if nr > 1 else "",
                       nr * GROUP_CHUNK - 511 - len(b),
                       "a second" if nr == 1 else "read %d" % (nr + 1),
                       " WATCH" if len(b) > GROUP_WATCH else "",
                       "into the top of" if block else
                       "below a 64KB page (rr_gpage) in",
                       "+".join(land), bbytes,
                       ", ".join(("0x%02X" % e[6] if e[0] == 0 else chr(e[0]))
                                 + " %d->%d" % (e[3], e[4]) for e in ents)))
        if nr > 1:
            out.append("WATCH group %d, %s: %d bytes packed - %d reads at the "
                       "door (~400 ms each past the first, more where its "
                       "block crosses a 64KB DMA page; 7.6.6): move a member "
                       "to another group (GROUPS, rr_mdir, the Makefile) or "
                       "add a group, if the door's time matters more"
                       % (gi, label, len(b), nr))
        elif len(b) > GROUP_WATCH:
            out.append("WATCH group %d, %s: %d bytes packed, past %d - %d "
                       "short of a SECOND read (~400 ms at the door; a group "
                       "may be any size, 7.6.6): plan a member's move or a "
                       "group more" % (gi, label, len(b), GROUP_WATCH,
                                       ONE_READ - len(b)))
    return out, bad


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--emit", metavar="INC",
                    help="write the derived slot table (rrlayout.inc) and stop")
    ap.add_argument("--spine", help="build/regulus.bin")
    ap.add_argument("--art", help="the ART part (tools/rrface.py --art)")
    ap.add_argument("--props", help="the PROPS part (tools/rrmodel.py props)")
    ap.add_argument("--cockpit", action="append",
                    help="a cockpit composer part (apps/regulus/rrckp.asm, 13.2.1)")
    ap.add_argument("--debug", action="store_true",
                    help="the spine was assembled with -DRR_DEBUG (DBG in)")
    ap.add_argument("--delta", action="append",
                    help="a build's delta part (tools/rrdelta.py, 7.5)")
    ap.add_argument("--group", action="append",
                    help="a GROUP part, in GROUPS' order (tools/rrgroup.py, 7.6)")
    ap.add_argument("modules", nargs="*", help="module binaries")
    a = ap.parse_args()
    k = equs()
    equs(SPINE_ASM, k)
    k["RR_DEBUG"] = 1 if a.debug else 0
    dparts = deltas_of(a.delta)
    if a.emit:
        emit(a.emit, a.modules, k, a.cockpit, dparts)
        return 0
    lay = layout(a.modules, k, a.cockpit, dparts)
    for s in SLOT_NAMES:
        k["RRS_%s_KB" % s] = lay[s][0]
    gen = os.path.join(os.path.dirname(a.spine) if a.spine else os.path.join(ROOT, "build"),
                       "rrgen")         # (no spine: the tree's own build)
    skb, why = state_kb(k, gen)
    k["RR_STATE_KB"] = skb or 0
    bkb, brows = block(lay, k, gen)
    rows, bad, watch = [], [], []
    dirs, sp = [], None
    if a.spine:
        sp, b = spine(a.spine, k)
        bad += b
        sb = open(a.spine, "rb").read()
        if sp:
            dirs = mdir(sb, k)
            want = [lay[s][0] for s in SLOT_NAMES]
            cv = carve(sb)
            order = carve_order(k)
            got = [cv[1 + order.index(s)] if s in order else 0
                   for s in SLOT_NAMES]
            if a.cockpit and cv[0] != bkb:
                bad.append("the spine was assembled with THE ADAPTER'S BLOCK "
                           "of %d KB and the machines need %d - a stale "
                           "rrlayout.inc (REGULUS-SPEC 2.4)" % (cv[0], bkb))
            src = open(os.path.join(gen, "rrlayout.inc")).read() \
                if os.path.exists(os.path.join(gen, "rrlayout.inc")) else ""
            if a.cockpit and "\n".join(btab(bkb, brows)) not in src:
                bad.append("the spine's RR_BTAB is not these machines' cut - "
                           "a stale rrlayout.inc (REGULUS-SPEC 2.4)")
            if [(d[0], d[1], d[3]) for d in dirs] != src_mdir(k):
                bad.append("the spine's assembled module directory is not "
                           "its source's rr_mdir")
            if skb is None:
                bad.append(why)
            elif cv[1 + len(order)] != skb:
                bad.append("the spine was assembled with STATE %d KB and FLT's "
                           "scratch needs %d - a stale rrlayout.inc "
                           "(REGULUS-SPEC 2.1)" % (cv[1 + len(order)], skb))
            if got != want:
                bad.append("the spine was assembled with slots of %s KB and "
                           "these modules need %s - a stale rrlayout.inc "
                           "(REGULUS-SPEC 2: `make regulus` derives it)"
                           % (got, want))
    for p in a.modules:
        r, b = module(p, k, grouped(k))
        bad += b
        if r:
            rows.append(r)
    # --- THE TABLE: every slot, its occupants, the slot, the idle bytes ----
    print("rrbudget: %-4s %5s  %-8s %-5s %6s %6s %6s %6s"
          % ("slot", "KB", "module", "id", "image", "bss", "need", "idle"))
    for s in SLOT_NAMES:
        kb = lay[s][0]
        mine = [r for r in rows if r[2] == s]
        if s in BLOCK_SLOTS:            # (a piece of the block: its machine's
            for name, mid, _s, image, bss, used in mine:     # cut, 2.4)
                print("rrbudget: %-4s %5s  %-8s 0x%02X %6d %6d %6d %6s"
                      % (s, "blk", name, mid, image, bss, used, "-"))
            continue
        for who, n in lay[s][1]:
            if who.startswith("base "):
                print("rrbudget: %-4s %5d  %-8s %-5s %6s %6s %6d %6d - a "
                      "delta's scratch: %s and the loader's room"
                      % (s, kb, "(scratch)", "-", "-", "-", n, kb * 1024 - n,
                         who[5:]))
        if not mine:
            print("rrbudget: %-4s %5d  %-8s" % (s, kb, "(none)"))
        for name, mid, _s, image, bss, used in mine:
            w = image + bss > WATCH_KB * 1024
            if w:
                watch.append("module %s: %d bytes of image + bss, %.1f KB of "
                             "its 64KB segment - plan its split (overall "
                             "plan 4.7: a second module beside it, or its "
                             "tables a part)" % (name, image + bss,
                                                 (image + bss) / 1024.0))
            print("rrbudget: %-4s %5d  %-8s 0x%02X %6d %6d %6d %6d%s"
                  % (s, kb, name, mid, image, bss, used, kb * 1024 - used,
                     " WATCH" if w else ""))
    if sp:
        w = sum(sp) > WATCH_KB * 1024
        if w:
            watch.append("the spine: %d bytes - move what is not the spine's "
                         "to a module" % sum(sp))
        print("rrbudget: %-4s %5s  %-8s %-5s %6d %6d %6d %6s%s"
              % ("-", "-", "spine", "-", sp[0], sp[1], sum(sp), "-",
                 " WATCH" if w else ""))
    art = len(open(a.art, "rb").read()) if a.art else None
    pr = open(a.props, "rb").read() if a.props else None
    use = seg_use(k, art, len(pr) if pr else None, gen)
    for s in SEG_NAMES:
        cap = k["RR_%s_KB" % s] * 1024
        used, what = use[s]
        if s not in CARVE_SEGS:         # (a piece of the block, 2.4: its
            print("rrbudget: %-7s %5s bytes: used %5d at most - %s, a piece of "
                  "THE ADAPTER'S BLOCK" % (s, "-", used, what))
            if used > cap:
                bad.append("shared segment %s: %d bytes placed in its %d"
                           % (s, used, cap))
            continue
        w = cap > WATCH_KB * 1024
        if w:
            watch.append("shared segment %s: %d KB of its 64KB - plan to "
                         "move a region to a segment of its own" % (s,
                                                                   cap // 1024))
        print("rrbudget: %-7s %5d bytes: used %5d, idle %5d - %s%s"
              % (s, cap, used, cap - used, what, " WATCH" if w else ""))
        if used > cap:
            bad.append("shared segment %s: %d bytes placed in its %d"
                       % (s, used, cap))
    images = {r[1]: r[3] for r in rows}
    names = {r[1]: r[0] for r in rows}
    if dirs:
        for mid in images:
            if mid not in [d[0] for d in dirs]:
                bad.append("%s: id 0x%02X is in no row of the spine's module "
                           "directory (rr_mdir)" % (names[mid], mid))
        lines, b = slot_check(k, dirs, images, names)
        for line in lines:
            print(line)
        bad += b
        if a.group or any(d[3] & k["RRMC_GRP"] for d in dirs):
            lines, b = group_check(k, dirs, lay, a.group or [], gen)
            for line in lines:
                if line.startswith("WATCH "):
                    watch.append(line[6:])
                else:
                    print(line)
            bad += b
        if any(d[3] & k["RRMC_DELTA"] for d in dirs) or dparts:
            lines, b = delta_check(k, dirs, a.modules, dparts)
            for line in lines:
                print(line)
            bad += b
    if art is not None:
        a_b = open(a.art, "rb").read()
        cap = k["RR_TABLES_KB"] * 1024
        if a_b[:4] != b"RRA\x01" or len(a_b) < 6 or struct.unpack_from(
                "<H", a_b, k["RRA_SIZE"])[0] != len(a_b):
            bad.append("%s: not the ART (no 'RRA', 1, or RRA_SIZE is not "
                       "its length)" % a.art)
        if len(a_b) > k["RR_GLYPH_OFF"]:
            bad.append("the ART: %d bytes runs into the glyphs at %d of "
                       "TABLES (REGULUS-SPEC 13.4)" % (len(a_b),
                                                       k["RR_GLYPH_OFF"]))
        if len(a_b) > cap:
            bad.append("the ART: %d bytes pass TABLES' %d" % (len(a_b), cap))
    if pr is not None:
        cap = k["RRP_ROOM"]
        n = pr[k["RRP_COUNT"]] if len(pr) > 8 else 0
        big = max((struct.unpack_from("<H", pr, k["RRP_DIR"] + k["RRPD_SIZE"]
                                      * i + k["RRPD_LEN"])[0]
                   for i in range(n)), default=0)
        print("rrbudget: the PROPS %d bytes (%d props, the largest %d of the "
              "guest slot's %d), into MODELS' %d at %d"
              % (len(pr), n, big, k["RRP_GUEST"], cap, k["RRP_OFF"]))
        if pr[:4] != b"RRP\x01" or len(pr) < 8 or struct.unpack_from(
                "<H", pr, k["RRP_SIZE"])[0] != len(pr) or \
                pr[k["RRP_ID0"]] != k["RRP_FIRST"]:
            bad.append("%s: not the PROPS (no 'RRP', 1, RRP_SIZE is not its "
                       "length, or the first id is not RRP_FIRST)" % a.props)
        if len(pr) > cap:
            bad.append("the PROPS: %d bytes pass RRP_ROOM's %d above RRP_OFF - "
                       "grow RRP_ROOM and RR_MODELS_KB by the paragraphs it "
                       "needs (REGULUS-SPEC 11.6.4)" % (len(pr), cap))
        if big > k["RRP_GUEST"]:
            bad.append("the PROPS: a %d-byte model, over R3D's %d-byte guest "
                       "slot" % (big, k["RRP_GUEST"]))
        if k["RRP_OFF"] + cap != k["RR_ARTB_OFF"]:
            bad.append("RRP_OFF + RRP_ROOM is not the art buffer's start")
    for ck in a.cockpit or ():
        b = open(ck, "rb").read()
        room = min([(bkb * 64 - dict((n, a_) for n, a_, _z, _b in pcs)["home"])
                    * 16 for _l, _r, pcs, _at in brows
                    if MACHINE_BLK[_l][1] == chr(b[2])] or [0])
        print("rrbudget: the cockpit composer %s: %d bytes and its bss into its home's "
              "%d at the door, with the loader's %d" % (os.path.basename(ck), len(b), room,
                                                      k["RR_LOAD_ROOM"]))
        if b[:2] != b"RR" or b[3] != 1 or b[4] | b[5] << 8 != len(b):
            bad.append("%s: not a cockpit composer ('RR', letter, 1, its size)" % ck)
        if len(b) + max(k["RR_LOAD_ROOM"], CK_BSS) > room:
            bad.append("%s: %d bytes and the loader's room or its bss pass its home's %d"
                       % (ck, len(b), room))
    kb = sum(lay[s][0] for s in SLOT_NAMES)
    skb = sum(k["RR_%s_KB" % s] for s in CARVE_SEGS)
    pkb, pbytes = pstore_kb(gen)
    print("rrbudget: THE PILOT STORE %d bytes (the largest adapter's; each "
          "adapter's own in its TABLES piece) past RRF_OFF %d (REGULUS-SPEC "
          "21.8)" % (pbytes, k["RRF_OFF"]))
    # --- THE ADAPTER'S BLOCK (REGULUS-SPEC 2.4): every machine's cut -------
    for label, _rid, pcs, at in brows:
        print("rrbudget: block %-17s %s = %6d, slack %5d of %d" % (
            label + ":", " ".join("%s %d" % (n, sz * 16) for n, _a, sz, _b
                                  in pcs), at * 16, bkb * 1024 - at * 16,
            bkb * 1024))
        for n, _a, sz, need_b in pcs:
            if need_b == 0 and ((n in BLOCK_SLOTS and lay[n][1]) or
                                (n == "home" and a.cockpit)):
                bad.append("block, %s: no %s built (a module, a composer or "
                           "a pilot store this machine needs)" % (label, n))
        if at * 16 > SEG64 * 4:
            bad.append("block, %s: %d bytes" % (label, at * 16))
    tkb, tbytes = topics_kb(gen)
    spkb = (sum(sp) + 1023) // 1024 if sp else 0
    tot = kb + skb + tkb + bkb + spkb
    print("rrbudget: launch claim %d KB (THE ADAPTER'S BLOCK %d, slots %d, "
          "shared segments %d, topic store %d) + the spine %d = %d KB of "
          "the ceiling %d (%d - read-ahead %d - margin %d): headroom %d KB"
          % (kb + skb + tkb + bkb, bkb, kb, skb, tkb, spkb, tot, CEILING_KB,
             FREE_KB, READAHEAD_KB, MARGIN_KB, CEILING_KB - tot))
    ntop = int(k.get("RRK_N", 0)) if "RRK_N" in k else len(re.findall(
        r"^RRK_T\d+_OFF equ", open(os.path.join(gen, "rrtopic.inc")).read(), re.M)) \
        if os.path.exists(os.path.join(gen, "rrtopic.inc")) else 0
    print("rrbudget: the topic store %d bytes in %d topics (packed: REGULUS-SPEC "
          "19.11.5), of its ceiling %d bytes (one segment) - %d bytes to it (21.7)"
          % (tbytes, ntop, TOPIC_SEG, TOPIC_SEG - tbytes))
    if tbytes > TOPIC_SEG:
        bad.append("the topic store: %d bytes in %d topics passes one segment "
                   "(REGULUS-SPEC 21.7)" % (tbytes, ntop))
    elif tbytes > TOPIC_WATCH:
        watch.append("the topic store is %d bytes, past three quarters of its "
                     "segment: build a store not all resident (REGULUS-SPEC "
                     "19.11.5)" % tbytes)
    if "RR_RAHW" in k and k["RR_RAHW"] != RAH_CHUNKS:
        bad.append("the spine commands %d read-ahead chunks at its door "
                   "(RR_RAHW) and the ceiling keeps room for %d (RAH_CHUNKS, "
                   "REGULUS-SPEC 2.3)" % (k["RR_RAHW"], RAH_CHUNKS))
    if tot > CEILING_KB:
        bad.append("the launch claim and the spine are %d KB, over the %d "
                   "KB the game may claim (REGULUS-SPEC 2)" % (tot, CEILING_KB))
    for line in watch:
        print("rrbudget: WATCH %s" % line)
    for line in bad:
        print("rrbudget: FAIL %s" % line, file=sys.stderr)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
