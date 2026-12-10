#!/usr/bin/env python3
"""rrdups.py - what Regulus Run's co-resident modules hold TWICE, read off
their NASM listings (docs/plans/REGULUS-SHARED-RAM-PLAN.md 1, REGULUS-SPEC
3.1).

Every byte a module's listing emits is charged to the innermost `%include`
it came from (a macro's expansion to the file that invoked it) and to the
last global label above it in that file; `times` and `incbin` lines count by
their counts, and a NOBITS section's lines by none. A module's total is
checked equal to its image. A label of an include emitted into two modules
that are resident together is HELD TWICE; the second and later copies (the
sum less the largest) are its cost, and an include's cost is its labels'.

    python3 tools/rrdups.py [BUILD]     # the table, BUILD defaults to build/

`t_regulus_budget` holds the table to its allowance (the held-twice
ratchet). This is the listing half of the plan's two methods; the
identical-run search (its lower bound) is not built.
"""
import os
import re
import sys

# THE MODULE BLOCK (REGULUS-SPEC 7.6) and one occupant each of slots V and
# W2 (an adapter's: resident beside the block on every machine, 3.1)
RESIDENT = ("rrflt", "rrnav", "rrscr", "rrshl", "rrstn", "rrtlk", "rrstc",
            "rrsnd", "rrvid", "rr3dh")

_LINE = re.compile(r"^\s*\d+\s(?:\s*([0-9A-F]{8})\s((?:[0-9A-F]*<(?:rep|bin|res) [0-9A-F]+h>)|\S*))?\s*(?:<(\d+)>)?\s?(.*)$")
_INC = re.compile(r'^\s*%include\s+"([^"]+)"', re.I)
_LBL = re.compile(r"^\s*([A-Za-z_][\w]*)(?::|\s+(?:db|dw|dd|times|incbin|res[bwd])\b)", re.I)
_COND = re.compile(r"^\s*%(ifdef|ifndef|ifn?\w*|elif\w*|else|endif)\b\s*(\w*)", re.I)
_DEF = re.compile(r"^\s*%x?i?define\s+(\w+)", re.I)
_SEC = re.compile(r"^\s*section\s+(\S+)(.*)$", re.I)


def _nbytes(hexf):
    """bytes a listing line's data field stands for"""
    m = re.match(r"^(?:([0-9A-F]*)<rep ([0-9A-F]+)h>|<bin ([0-9A-F]+)h>|<res ([0-9A-F]+)h>)$", hexf)
    if m:
        if m.group(4) is not None:
            return 0
        if m.group(3) is not None:
            return int(m.group(3), 16)
        return len(m.group(1)) // 2 * int(m.group(2), 16)
    h = hexf.rstrip("-")
    h = re.sub(r"[\[\]()]", "", h)
    return len(h) // 2


def attribute(lst_path, top=None):
    """{(include, label): bytes} of one module's listing, and its total.
    The top-level file is charged as `top` (the .lst's own name's .asm)"""
    top = top or os.path.basename(lst_path)[:-4] + ".asm"
    stack = [top]
    pending = None
    label = {top: "(top)"}
    nobits = False
    conds, defs = [], set()
    out, total = {}, 0
    for raw in open(lst_path, errors="replace"):
        m = _LINE.match(raw.rstrip("\n"))
        if not m:
            continue
        addr, hexf, lvl, text = m.groups()
        lvl = int(lvl) if lvl else 0
        while len(stack) - 1 > lvl:
            stack.pop()
        while len(stack) - 1 < lvl:
            stack.append(pending or stack[-1])
            pending = None
        f = stack[lvl]
        im = _INC.match(text)
        if im:
            pending = os.path.basename(im.group(1))
            label.setdefault(pending, "(top)")
            continue
        # (a listing shows a false conditional's lines too: a SECTION is
        # obeyed only where %ifdef/%ifndef, the one kind read here, are true)
        cm = _COND.match(text)
        if cm:
            d, sym = cm.group(1).lower(), cm.group(2)
            if d in ("ifdef", "ifndef"):
                conds.append((sym in defs) == (d == "ifdef"))
            elif d.startswith("if"):
                conds.append(True)
            elif d == "else" and conds:
                conds[-1] = not conds[-1]
            elif d == "endif" and conds:
                conds.pop()
            continue
        live = all(conds)
        dm = _DEF.match(text)
        if dm and live:
            defs.add(dm.group(1))
        sm = _SEC.match(text)
        if sm:
            if live:
                nobits = "nobits" in sm.group(2).lower()
            continue
        lm = _LBL.match(text)
        if lm and live and not lm.group(1).startswith("."):
            label[f] = lm.group(1)
        if addr is None or not hexf or nobits:
            continue
        n = _nbytes(hexf)
        if n:
            k = (f, label.get(f, "(top)"))
            out[k] = out.get(k, 0) + n
            total += n
    return out, total


def held_twice(build, mods=RESIDENT, check_image=True):
    """{include: (cost, {module: bytes})} over the modules' listings in
    BUILD, the cost the second and later copies of each label; raises if a
    listing's total is not its image's length"""
    per = {}
    for mname in mods:
        lst = os.path.join(build, mname + ".lst")
        a, total = attribute(lst, "rrmodule.asm")
        if check_image:
            size = os.path.getsize(os.path.join(build, mname + ".bin"))
            if total != size:
                raise ValueError("%s: the listing charges %d bytes, the image "
                                 "is %d" % (mname, total, size))
        per[mname] = a
    return fold(per)


def fold(per):
    """held_twice's table from {module: attribute()'s map}"""
    labels = {}
    for mname, a in per.items():
        for (f, lab), n in a.items():
            if f == "rrmodule.asm":
                continue                # (a module's own source: never shared)
            labels.setdefault((f, lab), {})[mname] = n
    inc = {}
    for (f, lab), by in labels.items():
        if len(by) < 2:
            continue
        cost = sum(by.values()) - max(by.values())
        c, mods = inc.get(f, (0, {}))
        for mname, n in by.items():
            mods[mname] = mods.get(mname, 0) + n
        inc[f] = (c + cost, mods)
    return {f: v for f, v in inc.items() if v[0]}


def main():
    build = sys.argv[1] if len(sys.argv) > 1 else "build"
    t = held_twice(build)
    tot = 0
    for f, (cost, mods) in sorted(t.items(), key=lambda kv: -kv[1][0]):
        tot += cost
        print("%-16s %6d   %s" % (f, cost, ", ".join(
            "%s %d" % (m[2:].upper(), n) for m, n in sorted(mods.items()))))
    print("%-16s %6d" % ("total", tot))


if __name__ == "__main__":
    main()
