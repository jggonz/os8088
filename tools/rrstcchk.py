#!/usr/bin/env python3
"""rrstcchk - THE STATION CORE's offsets held to its callers (REGULUS-SPEC
19.13.3, RR_ABI 124).

The station core (apps/regulus/rrstc.asm, slot M6) is ONE copy of the code STN
(rrstn.asm, M4) and TLK (rrtlk.asm, M5) share, far-called, running on the
CALLER's data segment. So every table, word and bss field it names must be at
the same offset in both callers - THE FRONT (rrstcf.inc), laid right after a
six-verb header and the context block in all three. This holds it, every
build, and fails the build when it does not:

  - each of the three re-assembled with a symbol map, the image checked byte
    for byte against build/'s (the map is of the module that ships);
  - every label of the core's FRONT section (its labels, no bytes) is a label
    of STN and of TLK at the same offset;
  - every equate the core knows (the bss chain's part A, the layout words, the
    generated tables' names) has the same value in each caller that knows it;
  - THE FRONT's bytes are the same in STN and TLK, but for the class records'
    two outline words (STN's alone point at outlines: STN_HASWORDS) - so the
    core reads the same tables whoever called it;
  - every thunk a caller has (rrstcj.inc's entries) lands on the jump table's
    row: a CALL to the label of that name in the core, then RETF.

usage: rrstcchk.py [--build DIR] [--stamp FILE]
"""
import argparse
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODS = ("rrstc", "rrstn", "rrtlk")
SKIP = {"RR_MOD_BSS", "SC_VER", "ST_VER", "TL_VER", "stc_i", "stc_f1"}  # (stc_f1:
# the callers' FRONT ends after part A's zeros, the core's at its labels)


def assemble(build, name, out, src=None):
    """-> {section: {symbol: value}}, after checking the image is build's
    (not for a doctored SOURCE tree, src: a red arm's)"""
    mp = os.path.join(out, name + ".map")
    bn = os.path.join(out, name + ".bin")
    rr = src or os.path.join(ROOT, "apps", "regulus")
    cmd = ["nasm", "-f", "bin", "-w+error", "-I", "apps/", "-I", rr + "/",
           "-I", os.path.join(build, "rrgen") + "/", "--before", "[map symbols %s]" % mp,
           "-o", bn, os.path.join(rr, "%s.asm" % name)]
    if subprocess.run(cmd, cwd=ROOT).returncode:
        sys.exit("rrstcchk: %s does not assemble" % name)
    if src is None and open(bn, "rb").read() != open(os.path.join(build, name + ".bin"), "rb").read():
        sys.exit("rrstcchk: %s assembled again is not %s/%s.bin - rebuild" % (name, build, name))
    secs, cur = {}, None
    for ln in open(mp):
        m = re.match(r"^---- (?:Section (\S+)|No Section)", ln)
        if m:
            cur = secs.setdefault(m.group(1) or "", {})
            continue
        m = (re.match(r"^\s*[0-9A-F]+\s+([0-9A-F]+)\s+(\S+)\s*$", ln)
             or re.match(r"^([0-9A-F]{8})\s+(\S+)\s*$", ln))
        if m and cur is not None:
            cur[m.group(2)] = int(m.group(1), 16)
    return secs, open(bn, "rb").read()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", default=os.path.join(ROOT, "build"))
    ap.add_argument("--stamp")
    ap.add_argument("--src", help="a doctored copy of apps/regulus (a red arm)")
    a = ap.parse_args()
    bad = []
    with tempfile.TemporaryDirectory() as t:
        got = {m: assemble(a.build, m, t, a.src) for m in MODS}
    core, _ = got["rrstc"]
    front = core.get(".stcf", {})
    if not front:
        bad.append("the core has no FRONT section (.stcf)")
    for m in ("rrstn", "rrtlk"):
        secs, _ = got[m]
        text, equ = secs.get(".text", {}), secs.get("", {})
        for k, v in sorted(front.items(), key=lambda kv: kv[1]):
            if k.startswith("..") or k.startswith("%") or k in SKIP:
                continue
            if text.get(k) != v:
                bad.append("%s: THE FRONT's %s at %s, the core reads it at 0x%04X"
                           % (m, k, "nowhere" if k not in text else "0x%04X" % text[k], v))
        for k, v in core.get("", {}).items():
            if k in SKIP or k not in equ:
                continue
            if equ[k] != v:
                bad.append("%s: %s = 0x%X, the core's 0x%X" % (m, k, equ[k], v))
    # the FRONT's bytes alike in both callers, but the outline words
    f0, f1 = front.get("stc_f0"), front.get("ST_B0")
    eq = core.get("", {})
    if f0 is not None and f1 is not None:
        (_, stn), (_, tlk) = got["rrstn"], got["rrtlk"]
        skip = set()
        cls, n, sz = front.get("stn_classes"), eq.get("STN_NCLASS"), eq.get("STNC_SIZE")
        for w in ("STNC_OUT0", "STNC_OUT1"):
            if None in (cls, n, sz) or w not in eq:
                bad.append("the class records' outline words (%s) not found" % w)
                continue
            for c in range(n):
                o = cls + c * sz + eq[w]
                skip |= {o, o + 1}
        diff = [o for o in range(f0, f1) if o not in skip and stn[o] != tlk[o]]
        if diff:
            bad.append("THE FRONT's bytes differ between STN and TLK at %d offsets, "
                       "the first 0x%04X (a table the core reads must be one table)"
                       % (len(diff), diff[0]))
    # the thunks: each caller's entry (`call far [stc_fp + 4n]`, `ret`) names
    # row n of the core's jump table, and row n is `call <the same name>`,
    # `retf` (rrstcx.inc, rrstc.asm)
    (_, cimg) = got["rrstc"]
    ctext = core.get(".text", {})
    jt0 = ctext.get("stc_jt")
    nth = 0
    for m in ("rrstn", "rrtlk"):
        secs, img = got[m]
        text = secs.get(".text", {})
        fp = secs.get("", {}).get("stc_fp", text.get("stc_fp"))
        for name, at in text.items():
            if at + 5 > len(img) or img[at:at + 2] != b"\xFF\x1E" or img[at + 4] != 0xC3:
                continue
            if not (name.startswith("st") or name.startswith("rd_") or name.startswith("sr_")):
                continue
            if name not in ctext or jt0 is None or fp is None:
                bad.append("%s: a thunk %s the core has no label of" % (m, name))
                continue
            d = int.from_bytes(img[at + 2:at + 4], "little") - fp
            jt = jt0 + d
            nth += 1
            if d < 0 or d & 3 or cimg[jt] != 0xE8 or cimg[jt + 3] != 0xCB or \
                    (jt + 3 + int.from_bytes(cimg[jt + 1:jt + 3], "little", signed=True)) & 0xFFFF != ctext[name]:
                bad.append("%s: the thunk %s lands on 0x%04X of the core, not its CALL to %s"
                           % (m, name, jt, name))
    if bad:
        for b in bad:
            print("rrstcchk: FAIL " + b)
        sys.exit(1)
    n0 = len([k for k in front if not k.startswith("..")])
    print("rrstcchk: THE FRONT %d labels at one offset in the core, STN and TLK (0x%04X..0x%04X); "
          "%d thunks land on their routines" % (n0, f0 or 0, f1 or 0, nth))
    if a.stamp:
        open(a.stamp, "w").close()


if __name__ == "__main__":
    main()
