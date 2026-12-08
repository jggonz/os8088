#!/usr/bin/env python3
"""t_regulus_delta - Regulus Run's DELTAS, read off a private-tree
`make regulus` (docs/REGULUS-SPEC.md 7.5, RR_ABI 49).

Host only. Every R3D and VID build but its slot's BASE ships as
tools/rrdelta.py's delta against it, and SCR as one against NAV; the spine
rebuilds the module in its slot (rr_dbase, rr_dapply). This row is the
SECOND READER of what was stitched, with an applier of its own written the
way the guest's walks (a run's odd first byte alone, then words, each byte
mod 256):

  * every RRMC_DELTA row of the ASSEMBLED spine's directory names (its
    part's trailer) a base that is whole: an alternate's, its slot's other
    build, the delta coming before the scratch slot's (M1's) own occupant
    so no first door reads that twice; any other's, a PIN module with no
    alternate earlier in the directory, resident when the delta is read,
    and no run over that base's header and context block (the spine's);
  * every delta part, unpacked out of REGULUS.O88, applied to its base's
    part, unpacked, is the built module byte for byte (its trailer's L the
    module's length, its runs in order and inside both images) - the image
    the slot holds after the load IS today's image;
  * the slots the carve grants hold the read: the delta's slot its part and
    the loader's 1,536 bytes, the scratch slot every base and the same;
  * tools/rrdelta.py is DETERMINISTIC: run again over the tree's builds and
    listings it writes the parts that were stitched;
  * red arms: a delta byte flipped, a run moved out of order and a run past
    the base are each refused (here and by `rrdelta.py --check`), and
    tools/rrbudget.py refuses a doctored delta and a directory that puts a
    delta after M1's occupant.
"""
import os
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
import t_regulus_budget as TB                               # noqa: E402

K = TB.K
SLOTS = TB.SLOTS


def runs_of(part):
    """(L, [(target, base, length)]) by this row's own reading, or None."""
    if len(part) < 20:
        return None
    L = struct.unpack_from("<H", part, len(part) - 2)[0]
    n, rem = divmod(len(part) - 4 - L, 6)
    if L < 16 or rem or n < 0:
        return None
    return L, [struct.unpack_from("<HHH", part, L + 6 * i) for i in range(n)]


def guest_apply(part, base):
    """The guest's pass (regulus.asm rr_dapply), on the host: None when the
    layout would have it write outside the build or read past the base."""
    got = runs_of(part)
    if got is None:
        return None
    L, runs = got
    y = bytearray(part[:L])
    end = 0
    for t, b, n in runs:
        if n == 0 or t < end or t + n > L or b + n > len(base):
            return None
        end = t + n
        if n & 1:
            y[t] = (y[t] + base[b]) & 255
            t, b, n = t + 1, b + 1, n - 1
        for j in range(0, n, 2):
            y[t + j] = (y[t + j] + base[b + j]) & 255
            y[t + j + 1] = (y[t + j + 1] + base[b + j + 1]) & 255
    return bytes(y)


def main():
    t = os88build.tree(targets=("regulus.o88",))
    d = t.dir
    spine = open(os.path.join(d, "regulus.bin"), "rb").read()
    raw = open(os.path.join(d, "regulus.o88"), "rb").read()
    rows = os88parts.image_rows(raw)
    dirs = TB.mdir(os.path.join(d, "regulus.lst"), spine)
    D = K["RRMC_DELTA"]
    bins = {}
    for n in os.listdir(d):
        if n.startswith("rr") and n.endswith(".bin"):
            b = open(os.path.join(d, n), "rb").read()
            if b[:4] == b"RRM1":
                bins[b[4]] = (n[:-4], b)
    deltas = [x for x in dirs if x[3] & D]
    check(len(deltas) >= 5, "the directory has %d DELTA rows (R3DC, R3DP, "
          "R3DH, VIDC, VP at least)" % len(deltas),
          "no delta rows makes every check below vacuous")
    at = {x[0]: i for i, x in enumerate(dirs)}
    G = K["RRMC_GRP"]
    mid_of = {x[2]: x[0] for x in dirs}

    def base_of(row, mid=None):
        """the base's (index, id, row, class), named by the part's trailer"""
        pb = TB.mod_bytes(raw, rows, row, mid if mid is not None
                          else mid_of[row])
        bid = struct.unpack_from("<H", pb, len(pb) - 4)[0]
        if bid not in at:
            return (None, bid, None, 0)
        return (at[bid],) + tuple(dirs[at[bid]][i] for i in (0, 2, 3))
    dslot = K["RRS_M1"]
    occ = [i for i, x in enumerate(dirs) if x[1] == dslot]
    cbase = len(SLOTS) + len(TB.SEGS)
    sr = TB.srow(os.path.join(d, "regulus.lst"), spine)
    kb = [rows[sr[i]]["zkb"] for i in range(len(SLOTS))]
    saved = 0
    for i, (mid, slot, row, cls) in enumerate(deltas and dirs):
        if not cls & D:
            continue
        name = bins.get(mid, ("0x%02X" % mid,))[0]
        bi, bid, brow, bcls = base_of(row, mid)
        if not check(bi is not None and not bcls & D and bid != mid,
                     "%s: its base (module %d) is a whole module of the "
                     "directory" % (name, bid)):
            continue
        bslot = dirs[bi][1]
        if bslot == slot:
            check(cls & bcls & K["RRMC_ALT"], "%s: a delta against its "
                  "slot's other build, both alternates" % name)
            check(occ and i < min(occ), "%s comes before slot M1's occupant "
                  "in the directory" % name, "the base is read into M1: a "
                  "delta after SHL would read SHL twice at every first door")
        else:
            check(not bcls & K["RRMC_ALT"] and bi < i and
                  (cls & G) == (bcls & G) and (not cls & G or brow == row),
                  "%s: its base %s is no alternate, earlier in the directory "
                  "and in its GROUP (expanded before it, 7.6)" % (
                      name, bins.get(bid, ("?",))[0]))
            got = runs_of(TB.mod_bytes(raw, rows, row, mid))
            cend = TB.u16(bins[bid][1], K["RRH_CTX"]) + K["RRC_SIZE"]
            check(got and all(b >= cend for _t, b, _n in got[1]),
                  "%s: no run over its resident base's header and context "
                  "block (below %d: the spine writes them)" % (name, cend))
        part = TB.mod_bytes(raw, rows, row, mid)
        base = TB.mod_bytes(raw, rows, brow, bid)
        if not check(mid in bins and bid in bins, "%s and its base are built "
                     "modules" % name):
            continue
        eq(base, bins[bid][1], "%s's base part is %s's binary"
           % (name, bins[bid][0]))
        y = guest_apply(part, base)
        check(y is not None, "%s: the delta's runs are in order, inside the "
              "build and the base" % name)
        eq(y, bins[mid][1], "%s: the delta part applied to its base, as the "
           "guest walks it, is the built module byte for byte" % name,
           "the slot would hold another image than the one that was built")
        cap = kb[slot] * 1024
        room = 0 if cls & G else K["RR_LOAD_ROOM"]
        check(len(part) + room <= cap, "%s: slot %s (%d) holds the delta part "
              "%d and the loader's room %d" % (name, SLOTS[slot], cap,
                                               len(part), room))
        if bslot == slot:
            check(len(base) + K["RR_LOAD_ROOM"] <= kb[dslot] * 1024,
                  "%s's base: slot M1 (%d) holds it, %d, and the loader's room"
                  % (name, kb[dslot] * 1024, len(base)))
        zp = TB.mod_packed(raw, rows, row, mid)
        saved += zp
        print("t_regulus_delta: %-7s against %-6s: part %6d bytes, %5d packed"
              % (name, bins[bid][0], len(part), zp))
    # --- the tool, again: deterministic -----------------------------------
    with tempfile.TemporaryDirectory() as tmp:
        tool = os.path.join(ROOT, "tools", "rrdelta.py")
        for mid, slot, row, cls in deltas:
            name = bins[mid][0]
            bname = bins[base_of(row, mid)[1]][0]
            out = os.path.join(tmp, name + ".rrd")
            r = subprocess.run([sys.executable, tool,
                                os.path.join(d, bname + ".bin"),
                                os.path.join(d, name + ".bin"), "-o", out],
                               capture_output=True, text=True)
            eq(r.returncode, 0, "rrdelta.py rebuilds %s's delta" % name,
               r.stdout + r.stderr)
            if r.returncode == 0:
                eq(open(out, "rb").read(), TB.mod_bytes(raw, rows, row, mid),
                   "rrdelta.py is deterministic: %s's delta again is the part "
                   "that was stitched" % name)
        # --- red arms ------------------------------------------------------
        mid, slot, row, cls = deltas[0]
        name, good = bins[mid][0], TB.mod_bytes(raw, rows, row, mid)
        base = bins[base_of(row, mid)[1]][1]
        L, runs = runs_of(good)
        flip = bytearray(good)
        flip[runs[0][0]] ^= 1
        swap = bytearray(good)
        if len(runs) > 1:
            struct.pack_into("<HHH", swap, L, *runs[1])
            struct.pack_into("<HHH", swap, L + 6, *runs[0])
        past = bytearray(good)
        struct.pack_into("<HHH", past, L, runs[0][0], len(base), runs[0][2])
        for tag, bad in (("a byte flipped", flip), ("runs out of order", swap),
                         ("a run past the base", past)):
            y = guest_apply(bytes(bad), base)
            check(y != bins[mid][1], "this row refuses %s's delta with %s"
                  % (name, tag))
            p = os.path.join(tmp, "bad.rrd")
            open(p, "wb").write(bad)
            r = subprocess.run([sys.executable, tool, "--check", p,
                                os.path.join(d, bins[base_of(row, mid)[1]][0] + ".bin"),
                                os.path.join(d, name + ".bin")],
                               capture_output=True, text=True)
            check(r.returncode != 0, "rrdelta.py --check refuses %s's delta "
                  "with %s" % (name, tag), r.stdout + r.stderr)
        import rrbudget
        kk = rrbudget.equs()
        rrbudget.equs(rrbudget.SPINE_ASM, kk)
        paths = [os.path.join(d, n + ".bin") for n, _b in bins.values()]
        dparts = {bins[m][0]: TB.mod_bytes(raw, rows, r, m)
                  for m, _s, r, _c in deltas}
        _o, bad = rrbudget.delta_check(kk, dirs, paths, dparts)
        eq(bad, [], "rrbudget.delta_check passes the tree's deltas")
        dparts[name] = bytes(flip)
        _o, bad = rrbudget.delta_check(kk, dirs, paths, dparts)
        check(any("byte for byte" in b for b in bad), "rrbudget refuses a "
              "doctored delta (%s)" % bad)
        dparts[name] = good
        late = [x for x in dirs if x != deltas[0]] + [deltas[0]]
        assert dirs[base_of(deltas[0][2], deltas[0][0])[0]][1] == deltas[0][1]
        _o, bad = rrbudget.delta_check(kk, late, paths, dparts)
        check(any("twice" in b for b in bad), "rrbudget refuses a delta "
              "after M1's occupant (%s)" % bad)
    print("t_regulus_delta: %d deltas, %d packed bytes on the disk"
          % (len(deltas), saved))
    done("t_regulus_delta")


if __name__ == "__main__":
    main()
