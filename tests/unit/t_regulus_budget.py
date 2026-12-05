#!/usr/bin/env python3
"""t_regulus_budget - Regulus Run's module budget and module ABI, read off a
private-tree `make regulus` (docs/REGULUS-SPEC.md 2, 4, 7, 9).

Host only. `make regulus` already runs tools/rrbudget.py as its gate; this row
is the SECOND READER of the same bytes, so a gate that stops biting (a
threshold edited, a check deleted, a module the Makefile forgot to hand it) is
caught by something that is not the gate:

  * tools/rrbudget.py passes on the tree's spine and modules, and FAILS on a
    doctored module over 90% of its slot and on one built with another ABI
    (the gate's own red arm, run every time);
  * every module's header is a module's ('RRM1', the ABI, a slot that exists,
    an image length equal to the part, ds_cell and the context block zero as
    shipped, the context block straight after the verbs), its verb table has
    INIT/EXIT/INFO/SELFTEST plus every verb its SLOT CLASS defines
    (REGULUS-SPEC 4.2), and every verb lands inside its image past the
    context block;
  * no module's image + bss is over 90% of its slot, the spine's image + bss
    is under RR_SPINE_MAX (12KB), and the spine carries its debug block at
    RR_DBG_OFF with the ABI;
  * the spine's module directory (rr_mdir, read out of the ASSEMBLED spine
    through its listing) names each module's id, slot and part row, and the
    STITCHED package's part there, unpacked, is that module's binary byte for
    byte, with that id and slot in its header - so what was gated is what
    ships;
  * the carve's rows 0..11 are OP_ZERO scratch of exactly the slot and shared
    segment KB rrabi.inc says (REGULUS-SPEC 2's table), and the total is the
    launch claim.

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
SLOTS = ("V", "W1", "W2", "M1", "S", "X1", "X2")
SEGS = ("STATE", "SCENE", "COMPOSE", "TABLES", "MODELS")
# REGULUS-SPEC 4.2: the slot-class verbs, so a module in a slot has at least
# 4 + this many. (W2 has DRAW; M1 TICK, FRAME; V PRESENT, HUD, PICK, SETUP.)
CLASS_VERBS = {"V": 4, "W1": 2, "W2": 1, "M1": 2, "S": 1, "X1": 1, "X2": 1}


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
    """[(id, slot, row)] out of the ASSEMBLED spine: rr_mdir's offset from the
    listing, its bytes from the image."""
    lines = open(lst_path, encoding="utf-8", errors="replace").read().split("\n")
    for i, ln in enumerate(lines):
        if re.search(r"^\s*\d+\s+rr_mdir:", ln):
            for nxt in lines[i + 1:i + 4]:
                m = re.match(r"^\s*\d+\s+([0-9A-F]{8})\s+[0-9A-F]", nxt)
                if m:
                    at = int(m.group(1), 16)
                    out = []
                    while spine[at]:
                        out.append(tuple(spine[at:at + 3]))
                        at += 3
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
    cap = K["RRS_%s_KB" % sname] * 1024
    if 100.0 * (image + bss) / cap > 90.0:
        bad.append("%s: image + bss %d is %.1f%% of slot %s's %d - over 90%%"
                   % (name, image + bss, 100.0 * (image + bss) / cap, sname,
                      cap))
    if image + K["RR_LOAD_ROOM"] > cap:
        bad.append("%s: image %d leaves the loader under %d bytes of slot %s"
                   % (name, image, K["RR_LOAD_ROOM"], sname))
    return bad


def audit_spine(b):
    bad = []
    if b[:2] != b"O8":
        return ["spine: not a package image"]
    image, bss = struct.unpack_from("<HH", b, 8)
    if image + bss > K["RR_SPINE_MAX"]:
        bad.append("spine: image + bss %d, over RR_SPINE_MAX %d"
                   % (image + bss, K["RR_SPINE_MAX"]))
    o = K["RR_DBG_OFF"]
    if b[o:o + 4] != b"RRDB":
        bad.append("spine: no 'RRDB' at RR_DBG_OFF %d" % o)
    elif b[o + K["RRDB_ABI"]] != K["RR_ABI"]:
        bad.append("spine: debug block says abi %d" % b[o + K["RRDB_ABI"]])
    return bad


def part_bytes(raw, row):
    """A lazy OP_COMP part, unpacked. os88parts.part_bytes decodes LZ4 only,
    and `make regulus` packs parts with $(PKGZBFMT) - LZB by default - so the
    format is taken from the package's own flags (os88pkg PKG_COMP_FMT), the
    same choice os88pkg made for the image and the parts alike."""
    import os88lz
    import os88pkg
    at = row["off"] * row["gran"]
    if not row["flags"] & os88parts.EQU["OP_COMP"]:
        return raw[at:at + row["len"]]
    fid = os88lz.LZB if raw[3] & os88pkg.PKG_COMP_FMT else os88lz.LZ4
    return os88lz.decompress(raw[at:at + row["zkb"]], fid, row["len"])


def run_gate(spine, mods):
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools",
                                                     "rrbudget.py"),
                        "--spine", spine] + mods,
                       capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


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

    # --- the carve: rows 0..11 ---------------------------------------------
    want_kb = [K["RRS_%s_KB" % s] for s in SLOTS] + \
              [K["RR_%s_KB" % s] for s in SEGS]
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
    for mid, slot, row in dirs:
        ok = check(row < len(rows), "rr_mdir row %d is in the part table"
                   % row)
        if not ok:
            continue
        part = part_bytes(raw, rows[row])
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

    # --- the gate itself, and its red arm ----------------------------------
    mods = list(by_name.values())
    rc, out = run_gate(spine_p, mods)
    eq(rc, 0, "tools/rrbudget.py over the tree's spine and modules",
       "make regulus would have refused this package:\n" + out)
    with tempfile.TemporaryDirectory() as tmp:
        victim = max(mods, key=lambda p: os.path.getsize(p))
        b = bytearray(open(victim, "rb").read())
        cap = K["RRS_%s_KB" % SLOTS[b[6]]] * 1024
        over = bytearray(b)
        struct.pack_into("<H", over, 10, int(cap * 0.95) - len(b))
        wrong = bytearray(b)
        wrong[5] = (K["RR_ABI"] + 1) & 0xFF
        verbs = bytearray(b)
        struct.pack_into("<H", verbs, K["RRH_VERBS"], len(b) + 2)
        for tag, img, gate_sees, mine in (
                ("over 90%", over, "90%", "over 90%"),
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
        big = bytearray(spine)
        struct.pack_into("<H", big, 10, K["RR_SPINE_MAX"] - u16(spine, 8) + 1)
        check(any("RR_SPINE_MAX" in q for q in audit_spine(bytes(big))),
              "this row's own audit refuses a spine one byte over 12KB")
    done("t_regulus_budget")


if __name__ == "__main__":
    main()
