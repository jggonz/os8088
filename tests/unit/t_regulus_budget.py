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
    a KB; 1 for a slot no module is built for), and the shared segment and
    module cache rows rrabi.inc says, and the total is the launch claim;
  * THE MODULE CACHE (REGULUS-SPEC 7.4), by this row's own model of the door
    and not the gate's: the cache rows are the KB this row derives (every
    machine's KEEP and FRESH modules, first fit in 40KB rows); every
    machine's cached set fits them; every module with alternates is marked
    so and no other is; STN is KEEP, and every other module PIN - resident
    in a slot of its own (RR_ABI 34; the R3D builds since 36; NAV and SCR
    since 49), DBG in no row (a debug package's alone); and the gate REFUSES a KEEP module put in a PIN module's
    slot, a launch claim past the ceiling (a doctored rrabi.inc) and a spine
    whose cache rows its KEEP modules have outgrown;
  * THE DELTAS (REGULUS-SPEC 7.5, RR_ABI 49): a DELTA row's part is not a
    module but tools/rrdelta.py's delta against its slot's first row; this
    row rebuilds it (its own applier) and holds the result to the module
    binary, and derives the slot it is read into from the PART's length and
    slot M1, the scratch the base is read into, from every base
    (t_regulus_delta is the deltas' own row).

Every independent check also has a red arm: the audit is run again over
doctored copies, and each must be refused naming what was done to it.
"""
import os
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
SLOTS = ("V", "W1", "W2", "M1", "S", "X1", "X2", "M2", "M3", "M4")
SEGS = ("STATE", "SCENE", "COMPOSE", "TABLES", "MODELS")
# REGULUS-SPEC 4.2: the slot-class verbs, so a module in a slot has at least
# 4 + this many. (W2 has DRAW; M1 TICK, FRAME; V PRESENT, HUD, PICK, SETUP,
# OPTS.)
CLASS_VERBS = {"V": 5, "W1": 2, "W2": 1, "M1": 2, "S": 1, "X1": 1, "X2": 1,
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
            for nxt in lines[i + 1:i + 4]:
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
    is the image, a delta's part (7.5) or, in M1, a base."""
    out = [1] * len(SLOTS)
    for slot, image, bss, read in heads:
        n = max(image + bss, max(image, read) + K["RR_LOAD_ROOM"])
        out[slot] = max(out[slot], -(-n // 1024))
    return out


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


def cached(dirs, pick):
    """What a machine's cache holds (REGULUS-SPEC 7.4): KEEP and FRESH,
    never PIN."""
    return [mid for mid, _slot, _row, cls in dirs
            if cls & (K["RRMC_KEEP"] | K["RRMC_FRESH"])
            and (not cls & K["RRMC_ALT"] or mid in pick)]


def cache_kb(dirs, isize):
    """This row's derivation of the cache rows: the machines that the
    BUILD names (rrbudget.MACHINES: the alternates loaded together), first
    fit into rows of 40KB, a row the most any machine fills, KB-rounded."""
    import rrbudget
    picks = [{K[n] for n in pair} for _l, pair in rrbudget.MACHINES]
    for cap in (40 * 64, 4096):
        most, left = [0] * K["RR_NCROW"], False
        for pick in picks:
            top = [0] * K["RR_NCROW"]
            for mid in cached(dirs, pick):
                n = (isize[mid] + 15) // 16
                for r in range(len(top)):
                    if top[r] + n <= cap:
                        top[r] += n
                        break
                else:
                    left = True
            most = [max(a, b) for a, b in zip(most, top)]
        if not left:
            break
    return [max(1, -(-t * 16 // 1024)) for t in most]


def fits(paras, caps):
    """First fit of `paras` (in order) into rows of `caps` paragraphs: this
    row's own model of the door's fill (REGULUS-SPEC 7.4) -> the ones left
    out."""
    top = [0] * len(caps)
    out = []
    for i, n in enumerate(paras):
        for r, c in enumerate(caps):
            if c - top[r] >= n:
                top[r] += n
                break
        else:
            out.append(i)
    return out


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

    # --- the carve: rows 0..12 - the slots, the shared segments and the
    # module cache (REGULUS-SPEC 7.4) -----------------------------------------
    heads, isize, image_of = [], {}, {}
    row_of = {mid: row for mid, _slot, row, _cls in dirs}
    for mid, slot, row, cls in dirs:
        if row < len(rows):
            pb = part_bytes(raw, rows[row])
            read = len(pb)
            if cls & K["RRMC_DELTA"]:
                base = part_bytes(raw, rows[row_of[u16(pb, len(pb) - 4)]])
                pb = undelta(pb, base)
                heads.append((K["RRS_M1"], len(base), 0, len(base)))
                DELTA_ARGS.append(os.path.join(d, "%s.rrd" % [
                    n for n in os.listdir(d) if n.endswith(".bin")
                    and open(os.path.join(d, n), "rb").read() == pb][0][:-4]))
            image_of[row] = pb
            if pb[:4] == b"RRM1":
                heads.append((pb[6], u16(pb, 8), u16(pb, 10), read))
                isize[mid] = u16(pb, 8)
    import rrbudget as RB              # (RR_ABI 53: STATE's KB is derived)
    skb, why = RB.state_kb(K, os.path.join(d, "rrgen"))
    check(skb is not None, "rrbudget derives STATE's KB", why)
    want_kb = slot_kb(heads) + \
              [skb if s == "STATE" else K["RR_%s_KB" % s] for s in SEGS] + \
              cache_kb(dirs, isize)
    got_kb = [r["zkb"] for r in rows[:len(want_kb)]]
    eq(got_kb, want_kb, "the carve's scratch KB, rows 0..%d"
       % (len(want_kb) - 1),
       "REGULUS-SPEC 2: a slot's size is its occupant's budget, and the "
       "carve is what the kernel actually grants")
    check(all(not r["off"] for r in rows[:len(want_kb)]),
          "the carve's rows carry no file bytes",
          "launch reads no part: a refusal costs no disk (REGULUS-SPEC 2)")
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
        part = image_of.get(row) or part_bytes(raw, rows[row])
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

    # --- the module cache: classes, alternates, and the PIN set's fit --------
    import itertools
    ALT, KEEP = K["RRMC_ALT"], K["RRMC_KEEP"]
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
    PINC = K["RRMC_KEEP"] | K["RRMC_FRESH"]
    for n in ("RRM_STN",):
        check(cls_of.get(K[n], 0) & KEEP, "%s is a KEEP module" % n,
              "it shares slot M4 with the cockpit composer; REGULUS-SPEC 7.4")
    for n in ("RRM_VID", "RRM_VP", "RRM_VIDC", "RRM_FLT", "RRM_SND",
              "RRM_SHL", "RRM_R3D", "RRM_R3DC", "RRM_R3DP", "RRM_R3DH",
              "RRM_NAV", "RRM_SCR"):
        check(not cls_of.get(K[n], PINC) & PINC, "%s is a PIN module" % n,
              "it is RESIDENT in its slot (RR_ABI 34; R3D's builds since 36, "
              "their EXIT putting back every site they patch; NAV and "
              "SCR since 49, neither writing its own image): never cached")
    check(K["RRM_DBG"] not in cls_of, "the release package has no DBG row",
          "DBG is not a release feature (the owner, 2026-12-07): only a "
          "make RRDEBUG=1 package carries it (REGULUS-SPEC 16)")
    for mid, slot, row, cls in dirs:            # a PIN module's slot is its
        if cls & PINC:                          # own and its alternates'
            continue
        for m2, s2, _r2, c2 in dirs:
            check(s2 != slot or m2 == mid or cls & c2 & ALT,
                  "PIN module 0x%02X shares slot %s only with its "
                  "alternates (0x%02X there)" % (mid, SLOTS[slot], m2),
                  "a PIN module is resident: another occupant overwrites it")
    size = {part_id: len(open(pth, "rb").read()) for part_id, pth in
            ((open(pth, "rb").read()[4], pth) for pth in by_name.values())}
    cbase = len(SLOTS) + len(SEGS)
    caps = [r["zkb"] * 64 for r in rows[cbase:cbase + K["RR_NCROW"]]]
    check(all(c <= 4096 for c in caps), "every cache row is one segment "
          "(%s paragraphs)" % caps)
    worst = 0
    for pick in machines(dirs):
        if not any({K[n] for n in pair} == pick for _l, pair in
                   __import__("rrbudget").MACHINES):
            continue
        held = [(size[mid] + 15) // 16 for mid in cached(dirs, pick)]
        worst = max(worst, sum(held))
        check(not fits(held, caps), "the cached set (KEEP and FRESH) of the "
              "machine that loads %s fits the cache rows (%d paragraphs into "
              "%s)" % ([hex(m) for m in pick], sum(held), caps),
              "a module the cache cannot hold is a miss at every load")
    print("t_regulus_budget: the largest cached set is %d bytes of the "
          "cache's %d" % (worst * 16, sum(caps) * 16))

    # --- the gate itself, and its red arm ----------------------------------
    mods = list(by_name.values())
    rc, out = run_gate(spine_p, mods)
    eq(rc, 0, "tools/rrbudget.py over the tree's spine and modules",
       "make regulus would have refused this package:\n" + out)
    check("module cache: %d rows" % K["RR_NCROW"] in out,
          "the gate printed its per-machine cache table",
          "no table means it never found the directory: the cache rule is "
          "not being checked:\n" + out)
    import rrbudget
    kk = rrbudget.equs()
    rrbudget.equs(rrbudget.SPINE_ASM, kk)
    kk.update({"RR_CACHE%d_KB" % r: caps[r] // 64
               for r in range(K["RR_NCROW"])})
    imgs = {mid: size[mid] for mid in size}
    nms = {mid: "0x%02X" % mid for mid in size}
    shared = [(mid, K["RRS_V"] if mid == K["RRM_STN"] else slot, row, cls)
              for mid, slot, row, cls in dirs]
    _l, bad = rrbudget.cache_check(kk, shared, imgs, nms)
    check(any("shares slot" in b for b in bad), "rrbudget refuses a KEEP "
          "module put in a PIN module's slot (%s)" % bad,
          "the PIN module would be overwritten at a mode change")
    with tempfile.TemporaryDirectory() as tmp:
        src = open(ABI_INC, encoding="utf-8").read()
        txt, n = re.subn(r"^(RR_COMPOSE_KB\s+equ\s+)\d+",
                         lambda m: m.group(1) + "400", src, flags=re.M)
        check(n == 1, "doctoring rrabi.inc: RR_COMPOSE_KB found once")
        pth = os.path.join(tmp, "rrabi.inc")
        open(pth, "w", encoding="utf-8").write(txt)
        rc, out = run_gate(spine_p, mods, abi=pth)
        check(rc != 0 and "launch claim" in out, "rrbudget refuses a launch "
              "claim over the ceiling (rc %d)" % rc,
              "a gate that passes this would let it ship:\n" + out)
        # a KEEP module grown 16KB: the spine's cache rows are stale
        nav = [pth for pth in mods if open(pth, "rb").read()[4]
               == K["RRM_STN"]][0]
        nb = bytearray(open(nav, "rb").read()) + bytes(16384)
        struct.pack_into("<H", nb, 8, len(nb))
        p2 = os.path.join(tmp, os.path.basename(nav))
        open(p2, "wb").write(nb)
        rc, out = run_gate(spine_p, [p2 if m == nav else m for m in mods])
        check(rc != 0 and "cache rows of" in out, "rrbudget refuses a spine "
              "whose cache rows its KEEP modules have outgrown (rc %d)" % rc,
              "the door's fill would leave a module out:\n" + out)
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
    done("t_regulus_budget")


if __name__ == "__main__":
    main()
