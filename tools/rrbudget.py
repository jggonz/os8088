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
occupant, used and idle; every shared segment's used and size; the cache;
the launch claim against the ceiling - and FAILS only at a REAL limit:

  * a module's image + bss, or its image and the loader's room, no longer
    fits a 64KB segment; a shared segment's contents past its size; a cache
    row over 64KB; the spine past its 64KB;
  * the spine was assembled with a slot table these modules disagree with;
  * the launch claim and the spine pass CEILING_KB, what the game may claim
    on the machine the owner named (REGULUS-SPEC 2);
  * a module's abi differs from the spine's, its header is not a module's,
    or the file's length is not the image its header claims; a module's
    listing shows a direct far call - a kernel cell: every kernel call is
    the spine's (REGULUS-SPEC 3);
  * THE MODULE CACHE cannot hold what a machine needs (REGULUS-SPEC 7.4):
    this tool DOES WHAT THE DOOR DOES (rr_cfill, rr_croom, rr_cevict) for
    every MACHINE;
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
a cache row, the spine) passes WATCH_KB, naming what would have to be split:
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
SLOT_NAMES = ("V", "W1", "W2", "M1", "S", "X1", "X2", "M2", "M3", "M4")
CK_BSS = 2304          # rrckp.asm's bss past its image (the row table, the hashes; %error there)
SEG_NAMES = ("STATE", "SCENE", "COMPOSE", "TABLES", "MODELS")
SEG64 = 65536                   # a segment: the one REAL limit of a slot, a
                                # shared segment, a cache row, the spine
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
# REGULUS-SPEC 7.4's table), by RRM_* name. The cache is simulated for these
# and not for every product of the slots' alternates, which would pair what
# no machine loads (VIDC with a Hercules renderer) and gate the build on it.
# An alternate no machine here names is still simulated, with every
# alternate of the other slots - safe, and a prompt to add its machine.
MACHINES = (("lone Hercules", ("RRM_VID", "RRM_R3DH")),
            ("Hercules + colour", ("RRM_VID", "RRM_R3D")),
            ("CGA", ("RRM_VIDC", "RRM_R3DC")),
            ("VGA, EGA", ("RRM_VP", "RRM_R3DP")))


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
    for p in paths:
        h = header(p)
        if h and h[3] < len(SLOT_NAMES):
            heads[h[1]] = h
            n = need(h[5], h[6], k)
            if h[0] in dparts:
                n = max(n, len(dparts[h[0]]) + k["RR_LOAD_ROOM"])
            occ[SLOT_NAMES[h[3]]].append((h[0], n))
    if dparts and "RR_DSLOT" in k:
        for b in sorted(bases(dparts)):
            if b in heads:
                occ[SLOT_NAMES[k["RR_DSLOT"]]].append(
                    ("base " + heads[b][0], heads[b][5] + k["RR_LOAD_ROOM"]))
    for p in cockpits or ():
        n = os.path.getsize(p)
        occ["M4"].append((os.path.basename(p)[:-4], n + max(CK_BSS, k["RR_LOAD_ROOM"])))
    return {s: (max([1] + [(n + 1023) // 1024 for _m, n in occ[s]]), occ[s])
            for s in SLOT_NAMES}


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


def cached(k, mdir_rows, pick):
    """The directory rows a machine's cache holds: every KEEP module, and
    its FRESH ones (REGULUS-SPEC 7.4); never a PIN module, which is
    resident in its slot."""
    return [(mid, slot, cls) for mid, slot, cls in mdir_rows
            if cls & (k["RRMC_KEEP"] | k["RRMC_FRESH"])
            and (not cls & k["RRMC_ALT"] or mid in pick)]


def cache_layout(paths, k, mdir_rows):
    """The DERIVED cache rows (REGULUS-SPEC 7.4): for every machine, its
    cached modules (`cached`), first fit in the directory's order into rows
    of WATCH_KB each (of a segment's 64KB when they do not fit so); a row is
    the most any machine puts in it, rounded up to a KB (1 at least) ->
    [KB a row]."""
    paras = {}
    for p in paths:
        h = header(p)
        if h:
            paras[h[1]] = (h[5] + 15) // 16
    for cap in (WATCH_KB * 64, 4096):       # rows under the WATCH if the
        most, left = [0] * k["RR_NCROW"], 0  # rows hold them so, else full
        for _label, pick in machines(k, mdir_rows) or [("", frozenset())]:
            top = [0] * k["RR_NCROW"]
            for mid, _slot, _cls in cached(k, mdir_rows, pick):
                for r in range(len(top)):
                    if mid in paras and top[r] + paras[mid] <= cap:
                        top[r] += paras[mid]
                        break
                else:
                    left += mid in paras
            most = [max(a, b) for a, b in zip(most, top)]
        if not left:
            break
    return [max(1, (t * 16 + 1023) // 1024) for t in most], None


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
    rows, where = cache_layout(paths, k, src_mdir(k))
    for r, kb in enumerate(rows):
        lines.append("RR_CACHE%d_KB equ %d ; the most any machine's KEEP and "
                     "FRESH modules fill, first fit (7.4)" % (r, kb))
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


def module(path, k):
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
    used = need(image, bss, k)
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


TOPIC_WATCH = 12 * 1024    # the manager's line (2026-12-07): past it the
                           # topics-in-RAM choice is revisited (SHIPS-PLAN Q14)


def topics_kb(gen):
    """THE TOPIC STORE (REGULUS-SPEC 19.11.2): rrtext.py's RRK_STORE (every
    topic part on its paragraph) -> (KB, bytes); 0 before topics exist."""
    f = os.path.join(gen, "rrtopic.inc")
    if not os.path.exists(f):
        return 0, 0
    m = re.search(r"^RRK_STORE equ (\d+)", open(f).read(), re.M)
    b = int(m.group(1)) if m else 0
    return (b + 1023) // 1024, b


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
    out["MODELS"] = (k["RR_ARTB_OFF"] + k["RR_ARTB_KB"] * 1024,
                     "the panel TEXT (to %d), the PROPS %d at %d, the cockpit's "
                     "ART BUFFER %d at %d (13.2.1)"
                     % (k["RR_TEXT_MAX"], pr, k["RRP_OFF"], k["RR_ARTB_KB"] * 1024,
                        k["RR_ARTB_OFF"]))
    return out


class Cache(object):
    """The module cache as the spine runs it (regulus.asm rr_cfill, rr_croom,
    rr_cevict, rr_cdrop): rows that fill upward, first fit, and a KEEP image
    evicted least recently loaded first, its row closed up over it."""

    def __init__(self, caps):
        self.caps = list(caps)              # paragraphs a row
        self.rows = [[] for _ in caps]      # [id, paras, stamp, keep]
        self.clock = 0
        self.evicted = 0

    def top(self, r):
        return sum(e[1] for e in self.rows[r])

    def held(self, mid):
        return any(e[0] == mid for row in self.rows for e in row)

    def evict(self, but):
        best = None
        for r, row in enumerate(self.rows):
            for e in row:
                if e[3] and e[0] != but and (best is None
                                             or e[2] <= best[1][2]):
                    best = (r, e)
        if best is None:
            return False
        self.rows[best[0]].remove(best[1])  # (closed up: a row is a list)
        self.evicted += 1
        return True

    def store(self, mid, paras, keep, may_evict):
        while True:
            for r, cap in enumerate(self.caps):
                if cap - self.top(r) >= paras:
                    self.clock += 1
                    self.rows[r].append([mid, paras, self.clock, keep])
                    return True
            if not (may_evict and self.evict(mid)):
                return False

    def fill(self, mods, want=None):
        """rr_cfill: `mods` is this machine's directory rows in order,
        (id, paras, keep). -> the ids not held afterwards."""
        for mid, paras, keep in mods:
            if not self.held(mid):
                self.store(mid, paras, keep, not keep or mid == want)
        return [m[0] for m in mods if not self.held(m[0])]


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
    PINC = k["RRMC_KEEP"] | k["RRMC_FRESH"]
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
        elif bcls & (PINC | ALT) or at[bid] > i:
            bad.append("%s: its base %s lives in another slot, so it must be "
                       "a PIN module with no alternate, earlier in the "
                       "directory (resident when the delta is read)"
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


def cache_check(k, dirs, images, names):
    """-> (lines to print, failures). `images`: {id: image bytes} of the
    modules handed to this run; `names`: {id: name}."""
    import itertools
    out, bad = [], []
    caps = [k["RR_CACHE%d_KB" % r] * 64 for r in range(k["RR_NCROW"])]
    for r, c in enumerate(caps):
        if c > 64 * 64:
            bad.append("RR_CACHE%d_KB is %d: a cache row is one segment, "
                       "64KB at most (REGULUS-SPEC 7.4)" % (r, c // 64))
    rows = [(mid, slot, cls) for mid, slot, _row, cls in dirs
            if mid in images]
    if not rows:
        return out, bad
    # A PIN module is RESIDENT in its slot across doors (RR_ABI 34): a slot
    # it shares with anything but its own alternates would overwrite it at
    # a mode change and turn the next door into a disk read
    for mid, slot, cls in rows:
        if cls & (k["RRMC_KEEP"] | k["RRMC_FRESH"]):
            continue
        for m2, s2, c2 in rows:
            if s2 == slot and m2 != mid and not (cls & c2 & k["RRMC_ALT"]):
                bad.append("the PIN module %s shares slot %s with %s, which "
                           "is not one of its alternates: a PIN module is "
                           "resident in its slot (REGULUS-SPEC 7.4) - give "
                           "the other a slot of its own, or make both KEEP"
                           % (names[mid], SLOT_NAMES[slot], names[m2]))
    alts = {}
    for mid, slot, cls in rows:
        if cls & k["RRMC_ALT"]:
            alts.setdefault(slot, []).append(mid)
    slots = sorted(alts)
    worst_spare = None
    out.append("rrbudget: module cache: %d rows, %s KB - the KEEP and FRESH "
               "modules (a PIN one lives in its slot); by machine:"
               % (len(caps), " + ".join(str(c // 64) for c in caps)))
    known = [(label, frozenset(k[n] for n in pair)) for label, pair in MACHINES]
    named = frozenset().union(*[ids for _label, ids in known])
    picks = []
    for pick in itertools.product(*[alts[s] for s in slots]):
        label = [lb for lb, ids in known if ids == frozenset(pick)]
        if label:
            picks.append((pick, label[0] + ": "))
        elif not set(pick) <= named:
            picks.append((pick, "(no machine names it) "))
    for pick, label in picks:
        mine = [(mid, (images[mid] + 15) // 16, bool(cls & k["RRMC_KEEP"]))
                for mid, slot, cls in cached(k, rows, pick)]
        tag = label + (" + ".join(names[m] for m in pick)
                       or "(no alternates)")
        c = Cache(caps)
        out_ids = c.fill(mine)
        used = [c.top(r) * 16 for r in range(len(caps))]
        free = [caps[r] * 16 - used[r] for r in range(len(caps))]
        spare = sum(free)
        worst_spare = spare if worst_spare is None else min(worst_spare,
                                                            spare)
        out.append("rrbudget:   %-33s %s = %6d of %d (%.1f%%), spare %d, "
                   "largest image that still fits %d"
                   % (tag, " + ".join("%5d" % u for u in used), sum(used),
                      sum(caps) * 16, 100.0 * sum(used) / (sum(caps) * 16),
                      spare, max(free)))
        for mid, paras, keep in mine:
            if mid in out_ids and not keep:
                bad.append("the module cache: on %s the FRESH module %s (%d "
                           "bytes) is not held after the door's fill - raise "
                           "a cache row (REGULUS-SPEC 7.4)"
                           % (tag, names[mid], paras * 16))
        for mid in out_ids:
            if any(m[0] == mid and m[2] for m in mine):
                out.append("rrbudget:   FORECAST on %s: the KEEP module %s "
                           "does not fit beside the rest - a load of it is a "
                           "MISS, an eviction and a return door"
                           % (tag, names[mid]))
        # a miss must always be answerable: every KEEP module, wanted alone
        for mid, paras, keep in mine:
            if not keep:
                continue
            c2 = Cache(caps)
            c2.fill(mine)
            if not c2.held(mid):
                c2.fill(mine, want=mid)
            if not c2.held(mid):
                bad.append("the module cache: on %s the KEEP module %s (%d "
                           "bytes) cannot be brought in even with every "
                           "other KEEP image evicted - raise a cache row "
                           "(REGULUS-SPEC 7.4)" % (tag, names[mid],
                                                   paras * 16))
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
    crows, _where = cache_layout(a.modules, k, src_mdir(k))
    for r, kb in enumerate(crows):
        k["RR_CACHE%d_KB" % r] = kb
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
            got = cv[:len(SLOT_NAMES)]
            c0 = len(SLOT_NAMES) + len(SEG_NAMES)
            if cv[c0:c0 + k["RR_NCROW"]] != crows:
                bad.append("the spine was assembled with cache rows of %s KB "
                           "and these modules' KEEP set packs into %s - a "
                           "stale rrlayout.inc (REGULUS-SPEC 7.4)"
                           % (cv[c0:c0 + k["RR_NCROW"]], crows))
            if [(d[0], d[1], d[3]) for d in dirs] != src_mdir(k):
                bad.append("the spine's assembled module directory is not "
                           "its source's rr_mdir - --emit sized the cache "
                           "from a table the spine does not hold")
            if skb is None:
                bad.append(why)
            elif cv[len(SLOT_NAMES)] != skb:
                bad.append("the spine was assembled with STATE %d KB and FLT's "
                           "scratch needs %d - a stale rrlayout.inc "
                           "(REGULUS-SPEC 2.1)" % (cv[len(SLOT_NAMES)], skb))
            if got != want:
                bad.append("the spine was assembled with slots of %s KB and "
                           "these modules need %s - a stale rrlayout.inc "
                           "(REGULUS-SPEC 2: `make regulus` derives it)"
                           % (got, want))
    for p in a.modules:
        r, b = module(p, k)
        bad += b
        if r:
            rows.append(r)
    # --- THE TABLE: every slot, its occupants, the slot, the idle bytes ----
    print("rrbudget: %-4s %5s  %-8s %-5s %6s %6s %6s %6s"
          % ("slot", "KB", "module", "id", "image", "bss", "need", "idle"))
    for s in SLOT_NAMES:
        kb = lay[s][0]
        mine = [r for r in rows if r[2] == s]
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
        lines, b = cache_check(k, dirs, images, names)
        for line in lines:
            print(line)
        bad += b
        if any(d[3] & k["RRMC_DELTA"] for d in dirs) or dparts:
            lines, b = delta_check(k, dirs, a.modules, dparts)
            for line in lines:
                print(line)
            bad += b
        for r in range(k["RR_NCROW"]):
            if k["RR_CACHE%d_KB" % r] > WATCH_KB:
                watch.append("cache row %d: %d KB of its 64KB - a third row "
                             "is a constant and a part row (7.4)"
                             % (r, k["RR_CACHE%d_KB" % r]))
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
        if len(a_b) + k["RR_LOAD_ROOM"] > cap:
            bad.append("the ART: %d bytes leaves the loader less than %d of "
                       "TABLES (the segment is its read buffer; "
                       "REGULUS-SPEC 13.5)" % (len(a_b), k["RR_LOAD_ROOM"]))
    if pr is not None:
        cap = k["RRP_KB"] * 1024
        n = pr[k["RRP_COUNT"]] if len(pr) > 8 else 0
        big = max((struct.unpack_from("<H", pr, k["RRP_DIR"] + k["RRPD_SIZE"]
                                      * i + k["RRPD_LEN"])[0]
                   for i in range(n)), default=0)
        print("rrbudget: the PROPS %d bytes (%d props, the largest %d of the "
              "guest slot's %d), into MODELS' %d at %d with the loader's %d"
              % (len(pr), n, big, k["RRP_GUEST"], cap, k["RRP_OFF"],
                 k["RR_LOAD_ROOM"]))
        if pr[:4] != b"RRP\x01" or len(pr) < 8 or struct.unpack_from(
                "<H", pr, k["RRP_SIZE"])[0] != len(pr) or \
                pr[k["RRP_ID0"]] != k["RRP_FIRST"]:
            bad.append("%s: not the PROPS (no 'RRP', 1, RRP_SIZE is not its "
                       "length, or the first id is not RRP_FIRST)" % a.props)
        if len(pr) + k["RR_LOAD_ROOM"] > cap:
            bad.append("the PROPS: %d bytes leaves the loader less than %d of "
                       "MODELS' %d above RRP_OFF (REGULUS-SPEC 11.6)"
                       % (len(pr), k["RR_LOAD_ROOM"], cap))
        if big > k["RRP_GUEST"]:
            bad.append("the PROPS: a %d-byte model, over R3D's %d-byte guest "
                       "slot" % (big, k["RRP_GUEST"]))
        if k["RRP_OFF"] + cap != k["RR_ARTB_OFF"]:
            bad.append("RRP_OFF + RRP_KB is not the art buffer's start")
    for ck in a.cockpit or ():
        b = open(ck, "rb").read()
        room = k["RRS_M4_KB"] * 1024
        print("rrbudget: the cockpit composer %s: %d bytes and its bss into slot M4's "
              "%d at the door, with the loader's %d" % (os.path.basename(ck), len(b), room,
                                                      k["RR_LOAD_ROOM"]))
        if b[:2] != b"RR" or b[3] != 1 or b[4] | b[5] << 8 != len(b):
            bad.append("%s: not a cockpit composer ('RR', letter, 1, its size)" % ck)
        if len(b) + max(k["RR_LOAD_ROOM"], CK_BSS) > room:
            bad.append("%s: %d bytes and the loader's room or its bss pass slot M4's %d"
                       % (ck, len(b), room))
    kb = sum(lay[s][0] for s in SLOT_NAMES)
    skb = sum(k["RR_%s_KB" % s] for s in SEG_NAMES)
    ckb = sum(k["RR_CACHE%d_KB" % r] for r in range(k["RR_NCROW"]))
    tkb, tbytes = topics_kb(gen)
    spkb = (sum(sp) + 1023) // 1024 if sp else 0
    tot = kb + skb + ckb + tkb + spkb
    print("rrbudget: launch claim %d KB (slots %d, shared segments %d, "
          "module cache %d, topic store %d) + the spine %d = %d KB of the ceiling %d "
          "(%d - read-ahead %d - margin %d): headroom %d KB"
          % (kb + skb + ckb + tkb, kb, skb, ckb, tkb, spkb, tot, CEILING_KB, FREE_KB,
             READAHEAD_KB, MARGIN_KB, CEILING_KB - tot))
    if tbytes > TOPIC_WATCH:
        watch.append("the topic store is %d bytes, past %d: revisit holding the "
                     "topics in RAM (REGULUS-SHIPS-PLAN Q14)" % (tbytes, TOPIC_WATCH))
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
