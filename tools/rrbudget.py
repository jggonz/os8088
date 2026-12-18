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
  * THE EVERYTHING PART and THE KITS (REGULUS-SPEC 7.6, RR_ABI 135;
    --every, --kits): the part's modules are not the directory's RRMC_GRP
    rows each at its slot's offset in THE MODULE BLOCK (CARVE's W1..S), its
    bases not the slots' base rows, THE IMAGE's expansion in place would
    overtake its stream at the worst sector slack, section A and the largest
    base (expanded into the block's bottom as a delta's scratch) do not fit
    the block together, or a machine's kit run does not fit the block's
    first segment;
  * THE ART / THE PROPS are not the files their tools write, or do not fit
    their segments with the loader's room;
  * THE RENDERER DELTAS (REGULUS-SPEC 7.5, RR_ABI 49): an RRMC_DELTA row
    that is not an alternate, whose base (its slot's alternate that is no
    delta, a member of the everything part) is a delta, or whose part
    (`--delta`, tools/rrdelta.py's) does not rebuild its module byte for
    byte from the base.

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
SLOT_NAMES = ("V", "W1", "W2", "M1", "S", "X1", "M2", "M3", "M4")
# (X2, REC's, never built: retired at RR_ABI 107 - M2 M3 M4 are slots 6 7 8;
# M5, TLK's, slot 9 RR_ABI 117-145, REGULUS-SPEC 19.13.2; M6, the station
# core STC's, slot 10 RR_ABI 124-145, 19.13.3 - STN's source again, 19.13.4)
# THE CARVE'S ORDER (RR_ABI 87, REGULUS-SPEC 7.6): the slots' rows as the
# spine's part table lays them - the module slots one BLOCK of rows that lie
# together (MBLOCK), THE IMAGE read into its top and expanded down it. The
# spine's rr_srow (slot -> row) must say the same.
CARVE = ("X1", "W1", "M2", "M4", "M3", "M1", "S")
# (slots V and W2 have no row of their own since RR_ABI 125: they are pieces of
# THE ADAPTER'S BLOCK, row 0 - REGULUS-SPEC 2.4, block() below)
BLOCK_SLOTS = ("V", "W2")
# ...and a RELEASE package's (RR_ABI 121, REGULUS-SPEC 2.1.2): slot X1 is
# DBG's alone, so it has no row - its words are slot V's, and 0 KB of it


def carve_order(k):
    """The carve's slot rows for this build: X1's only in a DEBUG package"""
    return CARVE if k.get("RR_DEBUG") else tuple(s for s in CARVE if s != "X1")
# THE MODULE BLOCK (REGULUS-SPEC 7.6, RR_ABI 135): the carve's module rows
# W1..S, THE IMAGE's destination - every module every machine loads at its
# slot's offset, the everything part read into the block's top and THE
# IMAGE expanded in place down it (tools/rrgroup.py's BLOCK says the same).
MBLOCK = ("W1", "M2", "M4", "M3", "M1", "S")
GROUP_CHUNK = 0xFE00            # the spine's READ_AT: at most this many bytes
                                # (whole sectors in a word), and a read past
                                # a 64KB DMA page in real mode stops at it
IMAGE_MARGIN = 512              # THE IMAGE's in-place proof (7.6): its end -
                                # the block's last module's image - at least
                                # this far below the block's end, where its
                                # stream ends at the worst sector slack (511):
                                # the block's last slot is sized for it
DOOR_WATCH = 6                  # READ_ATs at a first door past which a WATCH
                                # line says the door's reads are growing


def group_reads(n):
    """The OSAPI_FILE_READ_ATs a read of n bytes takes at the worst head
    slack - and one more for each 64KB DMA page it crosses in real mode
    (where the block lies is the machine's: not counted here)."""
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
# its cockpit composer's letter ('L' draws a RAM canvas in its home, 'H' on the
# card: regulus.asm rr_ckfmt) and the pilot store its KIT carries (rrfst<n>.bin,
# 21.8: 0 Hercules, 1 CGA, 2 mode 0Dh - the 'F' member's adapter). With the
# CGA DERIVATION built in (make RRCGAD=1, off as shipped: REGULUS-SPEC
# 21.8.2, RR_ABI 137) CGA's kit carries mode 0Dh's instead and VIDC's INIT
# DERIVES the CGA's (1) out of it in place: DERIVED names the store a
# machine ends with, and its TABLES piece holds the larger of the two.
# cgad() sets both from the build's rrgen/rrcgadsw.inc - the shipped shape
# below until it is called
MACHINE_BLK = {"lone Hercules": (False, "H", 0),
               "Hercules + colour": (True, "H", 0),
               "CGA": (True, "L", 1),
               "VGA, EGA": (False, "L", 2)}
DERIVED = {}
CGAD_INC = "rrcgadsw.inc"


def cgad(gen):
    """Is the CGA store DERIVED at INIT in the build whose rrgen is `gen`
    (the Makefile's RRCGAD knob, which %defines RR_CGAD in rrcgadsw.inc there:
    REGULUS-SPEC 21.8.2)? Sets MACHINE_BLK's CGA store and DERIVED to match
    and answers it; no such file is the shipped shape, off."""
    on = False
    p = os.path.join(gen, CGAD_INC) if gen else ""
    if p and os.path.exists(p):
        m = re.search(r"^%define\s+RR_CGAD\s+(\d+)", open(p).read(), re.M)
        on = bool(m and int(m.group(1)))
    MACHINE_BLK["CGA"] = (True, "L", 2 if on else 1)
    DERIVED.clear()
    if on:
        DERIVED["CGA"] = 1
    return on
CK_CANVAS = 16000       # the 'L' composer's RAM canvas, past its bss in its
                        # own home since the size pass (rrckp.asm ck_canvas,
                        # REGULUS-SPEC 8.2.1: CGA 80 x 200, mode 0Dh 2 x 40 x
                        # 200) - in COMPOSE's frame before


def ck_bss(letter):
    """A composer's bytes past its image: its bss, and the 'L' part's canvas
    after it (rrckp.asm ck_canvas, at its image's end + CK_BSS)"""
    return CK_BSS + (CK_CANVAS if letter == b"L" else 0)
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
    """{module id} the door expands straight into its slot - no loader's
    room (REGULUS-SPEC 7.6, RR_ABI 135): THE IMAGE's modules (RRMC_GRP) and
    every alternate (RRMC_ALT: a base out of the everything part, a delta
    out of its kit)."""
    try:
        return {mid for mid, _s, cls in src_mdir(k)
                if cls & (k["RRMC_GRP"] | k["RRMC_ALT"])}
    except (OSError, ValueError, KeyError):
        return set()


def layout(paths, k, cockpits=(), dparts=None):
    """The DERIVED slot table: {slot name: (KB, [(module, need)])}. A slot
    is its largest occupant's need rounded up to the next KB - the carve's
    unit - and 1KB (OP_ZERO's least) when no module is built for it. A
    module the door expands into its slot (grouped(): THE IMAGE's, the
    alternates) needs its image and bss - and a DELTA build its delta part,
    which its kit expands there before the base's bytes are added (7.5);
    the block's LAST module its image and IMAGE_MARGIN (THE IMAGE's stream
    ends past it, 7.6);
    DBG, read by op_into, its image and the loader's room. The cockpit
    composers' home (REGULUS-SPEC 13.2.1) holds the larger, its image and
    its bss or the loader's room (rr_ckld reads it alone with op_into)."""
    occ = {s: [] for s in SLOT_NAMES}
    dparts = dparts or {}
    ids = {}
    grp = grouped(k)
    for p in paths:
        h = header(p)
        if h and h[3] < len(SLOT_NAMES):
            if h[1] in grp:
                n = h[5] + h[6]
                if h[0] in dparts:
                    n = max(n, len(dparts[h[0]]))
                if SLOT_NAMES[h[3]] == MBLOCK[-1]:
                    n = max(n, h[5] + IMAGE_MARGIN)
            else:
                n = need(h[5], h[6], k)
            occ[SLOT_NAMES[h[3]]].append((h[0], n))
            ids[h[1]] = n
    out = {s: (16 * para(max([0] + [n for _m, n in occ[s]])), occ[s])
           for s in SLOT_NAMES}         # (BYTES since the size pass: THE CARVE
    if "X1" not in carve_order(k):      # is one row cut at paragraphs, 2.5)
        out["X1"] = (0, occ["X1"])      # (a release package: no X1, 2.1.2)
    ck = [(os.path.basename(p)[:-4], os.path.getsize(p)
           + max(ck_bss(open(p, "rb").read()[2:3]), k["RR_LOAD_ROOM"]))
          for p in cockpits or ()]
    out["CK"] = (max([1] + [(n + 1023) // 1024 for _m, n in ck]), ck)
    for s in BLOCK_SLOTS:               # (pieces of the block, 2.4: no row)
        out[s] = (0, occ[s])
    out["_ids"] = ids
    ckl = {}
    for p in cockpits or ():
        b = open(p, "rb").read()
        if len(b) > 2:
            ckl[chr(b[2])] = len(b) + max(ck_bss(b[2:3]), k["RR_LOAD_ROOM"])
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
    cgad(gen)
    rows = []
    for label, (vn, rn) in MACHINES:
        comp, letter, st = MACHINE_BLK[label]
        store = 0
        for n_ in (st, DERIVED.get(label, st)):     # (in place: the larger)
            f = os.path.join(gen, "rrfst%d.bin" % n_)
            store = max(store, os.path.getsize(f) if os.path.exists(f) else 0)
        tab = max(k["RRF_OFF"] + store,
                  k["RR_GLYPH_OFF"] + k["RR_GLYPH_BYTES"])
        cmp_ = COMP_HEAD
        if comp:                        # the lines' pieces, then the frame
            fr = "RRD_FRAME1" if letter == "H" else "RRD_FRAME2"    # (8.2.1:
            cmp_ = max(cmp_, k["RR_COMP_PIX"] + k[fr])  # the 'L' canvas is
                                        # in its home since the size pass)
        need = [("TABLES", tab), ("V", ids.get(k[vn], 0)),
                ("W2", ids.get(k[rn], 0)), ("COMPOSE", cmp_),
                ("home", ckl.get(letter, 0))]
        at, pcs = 0, []
        for name, n in need:
            pcs.append((name, at, para(n), n))
            at += para(n)
        rows.append((label, k[rn], pcs, at))
    return max([1] + [at for _l, _i, _p, at in rows] + [runx(rows)]), rows


# THE RUN'S RAM TARGET (REGULUS-SPEC 23.14.1, the owner, 2026-12-11: "give
# every run a full 64KB segment of run RAM"): the bytes THE LEAST machine's
# home must hold - one ES's whole reach, 0FFFFh. The block grows past its
# largest machine's pieces until EVERY machine's home holds it, so
# RR_RUNRAM_LEAST is RUNRAM_TARGET less the lender's head (16), 65,519, on
# every build whose claim fits the ceiling - a CONSTANT of the design, not a
# figure that moves with every module's size (rrenc.RUN_BUDGET is the same
# number, folded into the content key, 23.19.10). A larger home is no use: it
# is addressed from one segment, its capacity capped at 0FFFFh (btab)
def _abi_n(name):
    for line in open(ABI_INC, encoding="utf-8"):
        m = re.match(r"^%s\s+equ\s+(\d+)" % name, line)
        if m:
            return int(m.group(1))
    raise SystemExit("rrbudget: no %s in rrabi.inc" % name)


# (REGULUS-SPEC 23.20, the owner 2026-12-14) THE RUN'S RAM is TWO segments
# since RR_ABI 189: the HOME (RRE_ESEG, the encounter segment - the head, the
# rolled sets, the base and THE POOL) and THE MISSION SEGMENT behind it
# (RRE_MSEG, every mission a run, read whole) - each machine's home holds
# both. RUNRAM_TARGET is the home's (RR_RUNRAM_LEAST is 16 less), RUNRAM_M
# the mission segment's: ONE constant in rrabi.inc, raised toward 64 KB when
# the launch claim has the room. (Until 23.20 one segment, 0FFFFh.)
RUNRAM_TARGET = _abi_n("RRE_ESEG")
RUNRAM_M = _abi_n("RRE_MSEG")
RUNRAM_HEAD = 16                # RRCK_LHEAD: the lender's head, not the run's


def runx(rows):
    """THE RUN'S HEADROOM (REGULUS-SPEC 23.14.1): the PARAGRAPHS the block
    must reach so that THE RUN'S RAM (13.2.2, the composer's home lent in a
    run) is RUNRAM_TARGET on EVERY machine: the home of the machine with the
    MOST pieces (the least home) reaches it"""
    return max(pcs[-1][1] + para(RUNRAM_TARGET) + para(RUNRAM_M)
               for _l, _i, pcs, _a in rows)


def runram_least(bp, rows):
    """RRSV_RUNRAM's BX: the least machine's bytes of THE RUN'S RAM past the
    lender's head (RRCK_LHEAD 16) - every card loads the same sets (23.14.1)"""
    return min(min(RUNRAM_TARGET, (bp - pcs[-1][1]) * 16)
               for _l, _i, pcs, _a in rows) - RUNRAM_HEAD


def btab(bp, rows, at0=0):
    """rrlayout.inc's RR_BTAB: a row a machine (regulus.asm rr_btab, RRB_*):
    db its R3D id, 0; dw the paragraphs INTO THE CARVE (the block at `at0`)
    of V, W2, COMPOSE and the home; dw the bytes of V, W2 and the home (the
    home's: to the block's end)."""
    out = ["RR_BLK_P equ %d ; THE ADAPTER'S BLOCK's paragraphs (REGULUS-SPEC 2.4): "
           "the largest machine's pieces and THE RUN'S RAM (23.14.1)" % bp,
           "RRB_N equ %d" % len(rows),
           "RR_RUNRAM_LEAST equ %d ; RRSV_RUNRAM's BX: the least machine's run's RAM "
           "(REGULUS-SPEC 23.14.1)" % runram_least(bp, rows),
           "%macro RR_BTAB 0"]
    end = bp
    for label, rid, pcs, at in rows:
        p = {n: (a, sz) for n, a, sz, _b in pcs}
        out.append("    db %d, 0 ; %s: slack %d bytes" % (rid, label,
                                                          (end - at) * 16))
        out.append("    dw %d, %d, %d, %d, %d, %d, %d" % (
            at0 + p["V"][0], at0 + p["W2"][0], at0 + p["COMPOSE"][0],
            at0 + p["home"][0],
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


CARVE_ROWS = ("STATE", "SCENE", "MODELS", "TOPICS")   # past the block, in order


def plan(lay, k, gen):
    """THE CARVE (REGULUS-SPEC 2.5, the size pass, 2026-12-12): ONE OP_ZERO row, cut at
    PARAGRAPHS - THE MODULE BLOCK first (its slots in MBLOCK order, the
    block a whole number of SECTORS: its reads lie on its bottom or end at
    its top, 7.6.2), then THE ADAPTER'S BLOCK (2.4), STATE, SCENE, MODELS,
    THE TOPIC STORE and (a debug package's) slot X1 - each its contents'
    bytes in whole paragraphs, and only the row's total rounded up to a KB
    (the carve's unit). -> ({name: (paragraph at, paragraphs)}, the
    adapter's block's machine rows, None or why it cannot be derived)."""
    p, at = {}, 0
    for s in MBLOCK:
        n = lay[s][0] // 16
        p[s] = (at, n)
        at += n
    at = (at + 31) & ~31
    p["MB"] = (0, at)
    bp, rows = block(lay, k, gen)
    p["BLK"] = (at, bp)
    at += bp
    st, why = state_used(k, gen)
    sizes = {"STATE": st or 0, "SCENE": k["RR_SCENE_USED"],
             "MODELS": k["RR_MODELS_SIZE"], "TOPICS": topics_kb(gen)[1]}
    for x in CARVE_ROWS:
        p[x] = (at, para(sizes[x]))
        at += para(sizes[x])
    if "X1" in carve_order(k):
        p["X1"] = (at, lay["X1"][0] // 16)
        at += lay["X1"][0] // 16
    p["ALL"] = (0, at)
    return p, rows, why


def carve_kb(p):
    return (p["ALL"][1] + 63) // 64


def emit_text(paths, k, cockpits=(), dparts=None, gen=None):
    """rrlayout.inc's text, and the layout it derives"""
    lay = layout(paths, k, cockpits, dparts)
    p, brows, why = plan(lay, k, gen)
    if why:
        raise SystemExit("rrbudget: " + why)
    lines = ["; GENERATED by tools/rrbudget.py --emit from the modules' "
             "headers: never edit, never",
             "; commit. REGULUS-SPEC 2, 2.5: THE CARVE is ONE row cut at "
             "paragraphs; a slot is its",
             "; largest occupant's need in whole paragraphs. Only the SPINE "
             "includes this: a module",
             "; never depends on its own slot's size, so a size changes no "
             "RR_ABI."]
    for s in SLOT_NAMES:
        n, occ = lay[s]
        at = p[s][0] if s in p else 0
        who = ", ".join("%s %d" % (m, b) for m, b in occ) or "no module"
        lines.append("RRS_%s_N%s equ %d ; %s" % (s, " " * (4 - len(s)),
                                                 n if s in p else 0, who))
        lines.append("RRS_%s_AT%s equ %d" % (s, " " * (4 - len(s)), at))
    lines.append("RR_MBLK equ %d ; THE MODULE BLOCK's paragraphs, from the "
                 "carve's first (whole sectors)" % p["MB"][1])
    lines.append("RR_BLK_AT equ %d" % p["BLK"][0])
    lines += btab(p["BLK"][1], brows, p["BLK"][0])
    for x in CARVE_ROWS:
        lines.append("RR_%s_AT equ %d ; %d paragraphs" % (x, p[x][0], p[x][1]))
    lines.append("RR_CARVE_KB equ %d ; THE CARVE: %d bytes, ONE OP_ZERO row "
                 "(REGULUS-SPEC 2.5)" % (carve_kb(p), p["ALL"][1] * 16))
    return "\n".join(lines) + "\n", lay


def emit(path, paths, k, cockpits=(), dparts=None):
    """Write the layout the spine assembles with - only if it changed."""
    txt, lay = emit_text(paths, k, cockpits, dparts, os.path.dirname(path))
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


def state_used(k, gen):
    """STATE's bytes, DERIVED (RR_ABI 53, REGULUS-SPEC 2.1; the owner: "take
    what it needs, only, and when we need more, grow it"): the last byte
    anything is placed at - FLT's scratch end, which follows the RUN block
    (rrabi.inc's RRST_PRIV). -> (bytes, None) or (None, why): a source this
    cannot read is a FAILED build, never a guess."""
    fl = flt_scratch(k, gen)
    if fl is None:
        return None, ("STATE's size cannot be derived: rrflt.asm's SCV lines "
                      "do not evaluate with rrabi.inc and %s's rrsim.inc"
                      % (gen or "no rrgen directory"))
    return max(fl, k["RRST_RUN"] + k["RRRN_SIZE"]), None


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
           "COMPOSE": (k["RR_COMP_PIX"] + max(k["RRD_FRAME1"], k["RRD_FRAME2"]),
                       "the dirty lists and the 1bpp/2bpp frame (8.2, 8.2.1)")}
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
    is the module its trailer names: its own slot's BASE - the alternate of
    that slot that is no delta, a member of the everything part (7.6) - and
    applying the part to it rebuilds the module byte for byte."""
    import rrdelta
    out, bad = [], []
    D, ALT = k["RRMC_DELTA"], k["RRMC_ALT"]
    byid = {}
    for p in paths:
        h = header(p)
        if h:
            byid[h[1]] = (h[0], h[8])
    at = {mid: i for i, (mid, _s, _r, _c) in enumerate(dirs)}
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
        if bslot != slot or not cls & bcls & ALT:
            bad.append("%s: its base %s is not its own slot's base "
                       "alternate (7.6: the bases are the everything part's)"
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
                       "rebuild its %d byte for byte (the base expanded into "
                       "the module block's bottom)" % (
                           name, byid[bid][0], len(dparts[name]),
                           len(byid[mid][1])))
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


def kit_table(gen):
    """THE KITS' table as rrkits.inc writes it: ([(kind, id, len, packed,
    paragraph)], [(R3D id, first, count)], format) - or None."""
    p = os.path.join(gen, "rrkits.inc")
    if not os.path.exists(p):
        return None
    src = open(p, encoding="utf-8").read()
    ents = [(a, int(b), int(c), int(d), int(e)) for a, b, c, d, e in
            re.findall(r"db '(\w)', (\d+)\n\s+dw (\d+), (\d+), (\d+)", src)]
    runs = [(int(a), int(b), int(c)) for a, b, c in
            re.findall(r"^\s+db (\d+), (\d+), (\d+), 0 ;", src, re.M)]
    fm = re.search(r"^RRKIT_FMT equ (\d+)", src, re.M)
    return ents, runs, int(fm.group(1)) if fm else None


def every_check(k, dirs, lay, every, kits, fmt, gen, mbb=None):
    """-> (lines, failures) for THE EVERYTHING PART and THE KITS
    (REGULUS-SPEC 7.6, RR_ABI 135). THE IMAGE's modules are exactly the
    directory's RRMC_GRP rows, each at its slot's offset in THE MODULE BLOCK
    (MBLOCK: its rows lie together in the carve); its bases exactly the
    slots' base alternates; THE IMAGE, read into the block's top with the
    worst sector slack (its stream ending up to 511 bytes below the block's
    end), ends at or below its stream's end - expanded in place it never
    overtakes a byte not yet read (SPEC.md 20.13.7); section A, read into
    the block's top, leaves the block's bottom room for the largest base a
    delta needs (its scratch); every machine's kit run, read into the
    block's bottom, fits the block's first segment (one source segment).
    The door's reads, a line a machine; a line "WATCH ..." is the caller's
    to print with the other warnings (DOOR_WATCH)."""
    import rrgroup
    cgad(gen)
    out, bad = [], []
    kb = {s: lay[s][0] for s in SLOT_NAMES}
    if not every:
        bad.append("--every: THE EVERYTHING PART not handed to the gate")
        return out, bad
    ci = [CARVE.index(x) for x in MBLOCK]
    if ci != list(range(ci[0], ci[0] + len(ci))):
        bad.append("THE MODULE BLOCK %s is not a run of the carve's rows %s"
                   % (MBLOCK, CARVE))
    if tuple(MBLOCK) != tuple(rrgroup.BLOCK):
        bad.append("rrbudget's MBLOCK and rrgroup's BLOCK differ")
    start, at = {}, 0
    for x in MBLOCK:
        start[x] = at
        at += kb[x]                     # (bytes, paragraph cuts: the size pass, 2026-12-12)
    blk = mbb or (at + 511) // 512 * 512   # (THE MODULE BLOCK: whole sectors)
    b = open(every, "rb").read()
    try:
        ents = rrgroup.parse(b)
    except ValueError as e:
        bad.append("%s: %s" % (every, e))
        return out, bad
    GRP, ALT, D = k["RRMC_GRP"], k["RRMC_ALT"], k["RRMC_DELTA"]
    want = sorted((mid, slot) for mid, slot, _r, cls in dirs if cls & GRP)
    got = sorted((e[6], e[1]) for e in ents if e[0] == 0)
    if want != got:
        bad.append("THE IMAGE's modules %s are not the directory's RRMC_GRP "
                   "rows %s" % (got, want))
    wantb = sorted((mid, slot) for mid, slot, _r, cls in dirs
                   if cls & ALT and not cls & D)
    gotb = sorted((e[6], e[1]) for e in ents if e[0] == ord("B"))
    if wantb != gotb:
        bad.append("the everything part's bases %s are not the directory's "
                   "base alternates %s" % (gotb, wantb))
    kinds = [e[0] for e in ents]
    if ord("I") not in kinds:
        bad.append("the everything part has no IMAGE")
        return out, bad
    ii = kinds.index(ord("I"))
    if any(kd != 0 for kd in kinds[ii + 1:]) or 0 in kinds[:ii]:
        bad.append("the everything part's table: THE IMAGE's entry and then "
                   "its modules last (the spine copies them, RREV_NI)")
    if len(kinds) - ii > k.get("RR_GMAX", 99):
        bad.append("THE IMAGE's entry and its %d modules pass the spine's "
                   "RR_GMAX %d" % (len(kinds) - ii - 1, k["RR_GMAX"]))
    im = ents[ii]
    ilen, ipk, ioff = im[3], im[4], im[5]
    if im[1] != k["RRS_W1"]:
        bad.append("THE IMAGE's destination is not slot W1, the block's first")
    iend = 0
    for kind, dest, x, ln, _pk, soff, mid in ents:
        if kind:
            continue
        sl = SLOT_NAMES[dest] if dest < len(SLOT_NAMES) else "?"
        if sl not in start:
            bad.append("module 0x%02X's slot %s is not in THE MODULE BLOCK"
                       % (mid, sl))
            continue
        if soff != start[sl]:
            bad.append("module 0x%02X at %d of THE IMAGE, its slot %s at %d"
                       % (mid, soff, sl, start[sl]))
        if ln > kb[sl]:
            bad.append("module 0x%02X's %d bytes pass slot %s" % (mid, ln, sl))
        iend = max(iend, soff + ln)
    if iend != ilen:
        bad.append("THE IMAGE is %d bytes and its last module ends at %d"
                   % (ilen, iend))
    sread = (ipk + 511 + 511) // 512 * 512      # its read, the worst slack
    if ilen > blk - 511:
        bad.append("THE IMAGE's %d bytes end past its stream's end at the "
                   "worst sector slack (the block's %d less 511): expanded in "
                   "place it would overtake its own stream" % (ilen, blk))
    if sread > blk:
        bad.append("THE IMAGE's stream, %d bytes, and its slack pass the "
                   "block's %d" % (ipk, blk))
    aread = (ioff + 511 + 511) // 512 * 512
    dbase = {}
    for mid, slot, _r, cls in dirs:
        if cls & D:
            dbase[slot] = 1
    scratch = max([e[3] for e in ents if e[0] == ord("B") and e[1] in dbase]
                  or [0])
    if scratch + aread > blk:
        bad.append("section A (%d bytes, read into the block's top) and the "
                   "largest base a delta needs (%d, its scratch at the bottom) "
                   "pass the block's %d" % (ioff, scratch, blk))
    for kind, dest, x, ln, pk, soff, mid in ents:
        if kind in (0, ord("I"), ord("B")):
            continue
        t = chr(kind)
        cap = {"A": k["RR_GLYPH_OFF"], "T": k["RRK_WIN"]
               if "RRK_WIN" in k else k["RR_TEXT_MAX"],
               "P": k["RRP_ROOM"]}.get(t)
        if t in ("K", "Z"):
            tb = topics_kb(gen)[1]
            if x * 16 + ln > tb:
                bad.append("topic %d passes the store's %d bytes" % (mid, tb))
        elif cap is not None and ln > cap:
            bad.append("the %s member's %d bytes pass its %d" % (t, ln, cap))
    out.append("rrbudget: THE EVERYTHING PART %d bytes (%s): section A %d - "
               "%s; THE IMAGE %d -> %d into THE MODULE BLOCK %s, %d bytes "
               "(in place: %d bytes to the worst slack)" % (
                   len(b), fmt, ioff, ", ".join(
                       ("base 0x%02X" % e[6] if e[0] == ord("B") else chr(e[0]))
                       + " %d->%d" % (e[3], e[4]) for e in ents
                       if e[0] not in (0, ord("I"))),
                   ilen, ipk, "+".join(MBLOCK), blk, blk - 511 - ilen))
    kt = kit_table(gen)
    if kt is None or not kits:
        bad.append("THE KITS: no rrkits.inc in %s, or --kits not handed to "
                   "the gate" % gen)
        return out, bad
    kents, kruns, kfmt = kt
    kb_ = open(kits, "rb").read()
    if kfmt != rrgroup.fid_of(fmt):
        bad.append("THE KITS' format %s is not the gate's %s" % (kfmt, fmt))
    for i, (kind, mid, ln, pk, para_) in enumerate(kents):
        if para_ * 16 + pk > len(kb_):
            bad.append("kit member %d passes the kits' %d bytes" % (i, len(kb_)))
        if kind == "F" and (k["RRF_OFF"] + ln > 65536 or
                            ln > pstore_kb(gen)[0] * 1024):
            bad.append("kit member %d: a pilot store of %d bytes passes "
                       "TABLES' RR_PSTORE_KB past RRF_OFF" % (i, ln))
    byr = {rid: (f, n) for rid, f, n in kruns}
    for label, (vn, rn) in MACHINES:
        if k[rn] not in byr:
            bad.append("THE KITS: no run for %s" % label)
            continue
        f, n = byr[k[rn]]
        e0, e1 = kents[f], kents[f + n - 1]
        run = e1[4] * 16 + e1[3] - e0[4] * 16
        rread = (run + 511 + 511) // 512 * 512
        if rread > 65535 or rread > blk:
            bad.append("THE KITS: %s's run, %d bytes, and its slack pass the "
                       "block's first segment" % (label, run))
        nr = group_reads(run) + group_reads(ioff) + group_reads(ipk)
        out.append("rrbudget: door %-18s kit %6d + section A %6d + THE IMAGE "
                   "%6d = %6d bytes in %d READ_ATs (+1 a 64KB DMA page "
                   "crossed, real mode)" % (label + ":", run, ioff, ipk,
                                            run + ioff + ipk, nr))
        if nr > DOOR_WATCH:
            out.append("WATCH the first door, %s: %d READ_ATs - the "
                       "everything part has grown (7.6)" % (label, nr))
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
    ap.add_argument("--every", help="THE EVERYTHING PART (tools/rrgroup.py, 7.6)")
    ap.add_argument("--kits", help="THE KITS (tools/rrgroup.py, 7.6)")
    ap.add_argument("--fmt", default="lzb", choices=("lz4", "lzb"),
                    help="their streams' format (make RRZ=)")
    ap.add_argument("modules", nargs="*", help="module binaries")
    a = ap.parse_args()
    k = equs()
    equs(SPINE_ASM, k)
    k["RR_DEBUG"] = 1 if a.debug else 0
    dparts = deltas_of(a.delta)
    if a.emit:
        emit(a.emit, a.modules, k, a.cockpit, dparts)
        return 0
    if not a.spine and a.modules:       # the spine is part of what the game
        guess = os.path.join(os.path.dirname(a.modules[0]), "regulus.bin")
        if os.path.exists(guess):       # claims: never print a total without it
            a.spine = guess
    lay = layout(a.modules, k, a.cockpit, dparts)
    gen = os.path.join(os.path.dirname(a.spine) if a.spine else os.path.join(ROOT, "build"),
                       "rrgen")         # (no spine: the tree's own build)
    cp, brows, why = plan(lay, k, gen)
    bkb = cp["BLK"][1]                  # (THE ADAPTER'S BLOCK in PARAGRAPHS)
    rows, bad, watch = [], [], []
    dirs, sp = [], None
    if why:
        bad.append(why)
    if a.spine:
        sp, b = spine(a.spine, k)
        bad += b
        sb = open(a.spine, "rb").read()
        if sp:
            dirs = mdir(sb, k)
            cv = carve(sb)
            if [z for z in cv if z] != [carve_kb(cp)]:
                bad.append("the spine's carve is %s KB and THE CARVE these "
                           "modules derive is ONE row of %d (REGULUS-SPEC 2.5) "
                           "- a stale rrlayout.inc" % ([z for z in cv if z],
                                                       carve_kb(cp)))
            src = open(os.path.join(gen, "rrlayout.inc")).read() \
                if os.path.exists(os.path.join(gen, "rrlayout.inc")) else ""
            if a.cockpit and not why and \
                    emit_text(a.modules, k, a.cockpit, dparts, gen)[0] != src:
                bad.append("the spine's rrlayout.inc is not the layout these "
                           "modules derive - a stale rrlayout.inc (REGULUS-SPEC "
                           "2: `make regulus` derives it)")
            if [(d[0], d[1], d[3]) for d in dirs] != src_mdir(k):
                bad.append("the spine's assembled module directory is not "
                           "its source's rr_mdir")
    for p in a.modules:
        r, b = module(p, k, grouped(k))
        bad += b
        if r:
            rows.append(r)
    # --- THE TABLE: every slot, its occupants, the slot, the idle bytes ----
    print("rrbudget: %-4s %5s  %-8s %-5s %6s %6s %6s %6s"
          % ("slot", "bytes", "module", "id", "image", "bss", "need", "idle"))
    for s in SLOT_NAMES:
        kb = lay[s][0]                  # (BYTES since the size pass, 2026-12-12)
        mine = [r for r in rows if r[2] == s]
        if s in BLOCK_SLOTS:            # (a piece of the block: its machine's
            for name, mid, _s, image, bss, used in mine:     # cut, 2.4)
                print("rrbudget: %-4s %5s  %-8s 0x%02X %6d %6d %6d %6s"
                      % (s, "blk", name, mid, image, bss, used, "-"))
            continue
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
                  % (s, kb, name, mid, image, bss, used, kb - used,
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
        used, what = use[s]
        if s not in CARVE_SEGS:         # (a piece of the block, 2.4: its
            print("rrbudget: %-7s %5s bytes: used %5d at most - %s, a piece of "
                  "THE ADAPTER'S BLOCK" % (s, "-", used, what))
            continue
        cap = cp[s][1] * 16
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
        if a.every or any(d[3] & k["RRMC_GRP"] for d in dirs):
            lines, b = every_check(k, dirs, lay, a.every, a.kits, a.fmt, gen,
                                   cp["MB"][1] * 16)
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
        import rrmodel                  # (11.6.5: each blob PACKED - its
        big = 0                         # unpacked bytes against the slot)
        for i in range(n):
            o_, l_ = struct.unpack_from("<HH", pr, k["RRP_DIR"] + k["RRPD_SIZE"] * i)
            if l_:
                try:
                    big = max(big, len(rrmodel.unpack_blob(pr[o_:o_ + l_])))
                except rrmodel.ModelError as e:
                    bad.append("the PROPS: row %d: %s" % (i, e))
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
                       "grow RRP_ROOM (and so MODELS) by the paragraphs it "
                       "needs (REGULUS-SPEC 11.6.4)" % (len(pr), cap))
        if big > k["RRP_GUEST"]:
            bad.append("the PROPS: a %d-byte model, over R3D's %d-byte guest "
                       "slot" % (big, k["RRP_GUEST"]))
        if k["RRP_OFF"] + cap != k["RR_ARTB_OFF"]:
            bad.append("RRP_OFF + RRP_ROOM is not the art buffer's start")
    for ck in a.cockpit or ():
        b = open(ck, "rb").read()
        room = min([(bkb - dict((n, a_) for n, a_, _z, _b in pcs)["home"])
                    * 16 for _l, _r, pcs, _at in brows
                    if MACHINE_BLK[_l][1] == chr(b[2])] or [0])
        print("rrbudget: the cockpit composer %s: %d bytes and its bss into its home's "
              "%d at the door, with the loader's %d" % (os.path.basename(ck), len(b), room,
                                                      k["RR_LOAD_ROOM"]))
        if b[:2] != b"RR" or b[3] != 1 or b[4] | b[5] << 8 != len(b):
            bad.append("%s: not a cockpit composer ('RR', letter, 1, its size)" % ck)
        if len(b) + max(k["RR_LOAD_ROOM"], ck_bss(b[2:3])) > room:
            bad.append("%s: %d bytes and the loader's room or its bss pass its home's %d"
                       % (ck, len(b), room))
    pkb, pbytes = pstore_kb(gen)
    print("rrbudget: THE PILOT STORE %d bytes (the largest adapter's; each "
          "adapter's own in its TABLES piece) past RRF_OFF %d (REGULUS-SPEC "
          "21.8)" % (pbytes, k["RRF_OFF"]))
    for label, d in sorted(DERIVED.items()):
        fs = [os.path.join(gen, "rrfst%d.bin" % n_) for n_ in (MACHINE_BLK[label][2], d)]
        if all(os.path.exists(f) for f in fs):
            ks, ds = (os.path.getsize(f) for f in fs)
            print("rrbudget: the %s store DERIVED at INIT (21.8.2): its kit's %d bytes "
                  "read into TABLES at RRF_OFF and made the %d of its own in place - "
                  "the TABLES piece holds the larger, %d transient" % (
                      label, ks, ds, max(0, ks - ds)))
    # --- THE ADAPTER'S BLOCK (REGULUS-SPEC 2.4): every machine's cut -------
    for label, _rid, pcs, at in brows:
        print("rrbudget: block %-17s %s = %6d, slack %5d of %d" % (
            label + ":", " ".join("%s %d" % (n, sz * 16) for n, _a, sz, _b
                                  in pcs), at * 16, bkb * 16 - at * 16,
            bkb * 16))
        for n, _a, sz, need_b in pcs:
            if need_b == 0 and ((n in BLOCK_SLOTS and lay[n][1]) or
                                (n == "home" and a.cockpit)):
                bad.append("block, %s: no %s built (a module, a composer or "
                           "a pilot store this machine needs)" % (label, n))
        if at * 16 > SEG64 * 4:
            bad.append("block, %s: %d bytes" % (label, at * 16))
    least = runram_least(bkb, brows)
    print("rrbudget: THE RUN'S RAM (23.14.1, 23.20): %s; RR_RUNRAM_LEAST %d of the "
          "target %d (the home less the lender's head), THE MISSION SEGMENT %d "
          "behind it" % (", ".join(
              "%s %d" % (label, min(RUNRAM_TARGET, (bkb - pcs[-1][1]) * 16)
                         - RUNRAM_HEAD) for label, _r, pcs, _a in brows),
              least, RUNRAM_TARGET - RUNRAM_HEAD, RUNRAM_M))
    for label, _r, pcs, _a in brows:
        if (bkb - pcs[-1][1]) * 16 < RUNRAM_TARGET + RUNRAM_M:
            bad.append("block, %s: the home holds %d bytes, not the run's RAM's two "
                       "segments' %d (REGULUS-SPEC 23.20)" % (
                           label, (bkb - pcs[-1][1]) * 16, RUNRAM_TARGET + RUNRAM_M))
    encd = os.path.join(gen, "rrencdir.inc")
    if os.path.exists(encd):                # (23.20) the mission region's use of it
        mk = dict((m.group(1), int(m.group(2))) for m in re.finditer(
            r"^(ENC_MBYTES|ENC_NMSETS)\s+equ\s+(\d+)", open(encd).read(), re.M))
        if "ENC_MBYTES" in mk:
            used = _abi_n("RRE_MPLACE") + mk["ENC_MBYTES"] + 511
            print("rrbudget: THE MISSION SEGMENT (23.20): %d bytes, used %d (the place %d, "
                  "the mission region %d in %d sets, a read's tail 511), spare %d"
                  % (RUNRAM_M, used, _abi_n("RRE_MPLACE"), mk["ENC_MBYTES"],
                     mk.get("ENC_NMSETS", 0), RUNRAM_M - used))
            if used > RUNRAM_M:
                bad.append("THE MISSION SEGMENT: the mission region needs %d of its %d "
                           "bytes - raise RRE_MSEG (REGULUS-SPEC 23.20)" % (used, RUNRAM_M))
    if brows and least != RUNRAM_TARGET - RUNRAM_HEAD:
        bad.append("THE RUN'S RAM on the least machine is %d bytes, not the "
                   "target's %d (REGULUS-SPEC 23.14.1)"
                   % (least, RUNRAM_TARGET - RUNRAM_HEAD))
    tkb, tbytes = topics_kb(gen)
    spkb =(sum(sp) + 1023) // 1024 if sp else 0
    ckb = carve_kb(cp)
    tot = ckb + spkb
    mbb = cp["MB"][1] * 16
    shb = sum(cp[x][1] for x in CARVE_ROWS if x != "TOPICS") * 16
    print("rrbudget: THE CARVE (REGULUS-SPEC 2.5): ONE row of %d bytes - THE "
          "MODULE BLOCK %d (slots %d, to a sector %d), THE ADAPTER'S BLOCK %d, "
          "shared segments %d, topic store %d%s; %d to its KB"
          % (cp["ALL"][1] * 16, mbb, sum(lay[x][0] for x in MBLOCK),
             mbb - sum(lay[x][0] for x in MBLOCK), bkb * 16, shb,
             cp["TOPICS"][1] * 16, ", X1 %d" % (cp["X1"][1] * 16)
             if "X1" in cp else "", ckb * 1024 - cp["ALL"][1] * 16))
    print("rrbudget: REGULUS NEEDS %s KB of the ceiling %d KB, headroom %s KB "
          "(the carve %d KB (%d bytes) + the spine %s KB; ceiling = %d - "
          "read-ahead %d - margin %d)"
          % (tot if sp else "?", CEILING_KB,
             CEILING_KB - tot if sp else "? (no spine given - the total is NOT known)",
             ckb, cp["ALL"][1] * 16, spkb if sp else "NOT COUNTED",
             FREE_KB, READAHEAD_KB, MARGIN_KB))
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
    import rrtext
    if k.get("RR_TEXT_MAX") != rrtext.MAXSIZE or \
            rrtext.TOPIC_WIN + rrtext.TOPIC_MAX != k["RRP_OFF"]:
        bad.append("MODELS' layout (11.6.4, 2.5): the spine's RR_TEXT_MAX %s is "
                   "not rrtext.py's MAXSIZE %d, or the topic window's end %d not "
                   "rrabi.inc's RRP_OFF %d" % (k.get("RR_TEXT_MAX"), rrtext.MAXSIZE,
                                               rrtext.TOPIC_WIN + rrtext.TOPIC_MAX,
                                               k["RRP_OFF"]))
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
