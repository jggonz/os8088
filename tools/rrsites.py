#!/usr/bin/env python3
"""rrsites.py - R3D's SELF-PATCHED SITES, for the EXIT that puts them back
(docs/REGULUS-SPEC.md 7.4, 11.3: R3D is RESIDENT in slot W2).

    python3 tools/rrsites.py LST BIN OUT.inc          # write the table
    python3 tools/rrsites.py --check LST BIN OUT.inc  # the table still holds

R3D writes its own code (the cores' inks, slopes and ends, the dust's and
the field's immediates, the lines' view, the doors it patches for a frame)
and a few words of initialised data that cache what the code holds. A
RESIDENT module's next INIT takes the image its last EXIT left, so EXIT
must leave every such site as assembled: `r3_exit` walks `r3_sites`, this
tool's table of (dw the site, dw its value as assembled; bit 15 of the
site: a byte), out of the FIRST pass's listing and image:

  - every MOV whose destination is a direct address inside the image (the
    listing's encoding names it), a byte or a word by its operand;
  - the sites R3D reaches through its own tables: r3_iltab (dw site, plain,
    aware: a word), r3_lctab (dw the entry, ...: four bytes, a JMP over
    them) and r3_ppat (two words a plot);
  - NOT r3_conv (the models stay converted: INIT converts once an image) and
    nothing the spine writes (rr_ds, rr_ctx).

The table has a FIXED capacity (R3_NSITE in rr3d.asm), so the second pass
lays the image out exactly as the first; --check reads the second pass's
listing and image and fails unless they give the same table. The Makefile
runs both passes and both calls."""
import re
import sys

BYTE_REGS = {"al", "ah", "bl", "bh", "cl", "ch", "dl", "dh"}
SKIP = {"r3_conv"}


def labels(L):
    out = {}
    for ln in L:
        m = re.match(r"\s*\d+ ([0-9A-F]{8}) ", ln)
        t = ln[40:] if len(ln) > 40 else ""
        ml = re.match(r"\s*(?:<\d+>\s*)?([A-Za-z_][\w]*):", t)
        if ml:
            out.setdefault(ml.group(1), None)
            out["_pending"] = ml.group(1)
        if m and out.get("_pending"):
            out[out.pop("_pending")] = int(m.group(1), 16)
    out.pop("_pending", None)
    return out


def sites(lst, binf):
    L = open(lst, errors="replace").read().split("\n")
    img = open(binf, "rb").read()
    lab = labels(L)
    n = len(img)
    S = {}

    def add(a, w):
        if a in skip:
            return
        if a >= top:                    # (bss - r3_cvtt on a page: the
            return                      # load zeroes it)
        if a + (2 if w else 1) > top:
            raise SystemExit("rrsites: a site at %04X runs into r3_sites (%04X)" % (a, top))
        S[a] = max(S.get(a, 1), 2 if w else 1)
    skip = {lab[k] for k in SKIP if lab.get(k) is not None}
    if lab.get("r3_sites") is None:
        raise SystemExit("rrsites: no r3_sites in %s" % lst)
    top = lab["r3_sites"]               # (the table itself and what follows
    for ln in L:                        # are not sites)
        m = re.match(r"\s*\d+ ([0-9A-F]{8}) ([0-9A-F\[\]()]+)", ln)
        if not m:
            continue
        t = (ln[40:] if len(ln) > 40 else "").split(";")[0].strip()
        t = re.sub(r"^<\d+>\s*", "", t)
        t = re.sub(r"^[\w.@%+ ]+:\s*", "", t)          # a label on the line
        mm = re.match(r"mov\s+(byte |word )?\[([^\]]+)\]\s*,\s*(.+)$", t)
        if not mm:
            continue
        ex = mm.group(2)
        if re.search(r"\b(bx|si|di|bp|es|ss|cs|ds)\b", ex):
            continue                    # (indirect, or another segment)
        b = re.search(r"\[([0-9A-F]{4})\]", m.group(2))
        if not b:
            continue
        a = int(b.group(1)[2:4] + b.group(1)[0:2], 16)
        if a >= n or a >= top:
            continue                    # (bss, or the table)
        sz = mm.group(1)
        src = mm.group(3).strip().lower()
        w = (sz == "word ") if sz else src not in BYTE_REGS
        add(a, w)
    # the sites R3D reaches through its own tables
    if lab.get("r3_iltab") is not None:
        p = lab["r3_iltab"]
        while True:
            a = img[p] | img[p + 1] << 8
            if a == 0:
                break
            add(a, True)
            p += 6
    if lab.get("r3_lctab") is not None and lab.get("r3p_vclip") is not None:
        p = lab["r3_lctab"]             # (the planar cores', rr3dp.inc: four
        for k in range(4):              # rows of five words, the first the site)
            add(img[p + 10 * k] | img[p + 10 * k + 1] << 8, True)
    elif lab.get("r3_lctab") is not None:
        p = lab["r3_lctab"]             # (COMPOSE's cores: dw the entry, ...:
        nk = (lab["r3_lctabe"] - p) // 4 if lab.get("r3_lctabe") else 2
        for k in range(nk):             # four bytes, to r3_lctabe)
            a = img[p + 4 * k] | img[p + 4 * k + 1] << 8
            add(a, True)
            add(a + 2, True)
    if lab.get("r3_kp0") is not None:   # (COMPOSE's cores' slope and end
        p = lab["r3_kp0"]               # sites, R3SLOPE's and R3SEGEND's
        while img[p] == 0xC7:           # stores addressed per core: r3_kp0..,
            for j in range(10):         # ten MOV WORD [site], imm and a RET a
                                        # core - eight bytes, two words)
                assert img[p] == 0xC7 and img[p + 1] == 0x06, hex(p)
                add(img[p + 4] | img[p + 5] << 8, j >= 8)
                p += 6
            assert img[p] == 0xC3, hex(p)
            p += 1
    if lab.get("r3_ppat") is not None:
        p, e = lab["r3_ppat"], min(v for v in lab.values() if v is not None and v > lab["r3_ppat"])
        while p < e:
            add(img[p] | img[p + 1] << 8, True)
            p += 2
    out = []
    for a in sorted(S):
        if S[a] == 2:
            out.append((a, img[a] | img[a + 1] << 8))
        else:
            out.append((a | 0x8000, img[a]))
    return out


def emit(tab):
    return ("; GENERATED by tools/rrsites.py from R3D's first pass (never "
            "committed):\n; dw the site (bit 15: a byte), dw its value as assembled\n"
            + "".join("    dw 0%04Xh, 0%04Xh\n" % e for e in tab))


def main(a):
    chk = a and a[0] == "--check"
    if chk:
        a = a[1:]
    lst, binf, out = a
    tab = sites(lst, binf)
    if chk:
        if open(out).read() != emit(tab):
            raise SystemExit("rrsites: %s's sites are not %s's - the two passes "
                             "laid R3D out differently (R3_NSITE?)" % (binf, out))
        img = open(binf, "rb").read()
        for s, v in tab:
            a_ = s & 0x7FFF
            got = img[a_] if s & 0x8000 else img[a_] | img[a_ + 1] << 8
            if got != v:
                raise SystemExit("rrsites: %04X is %04X in %s, not %04X" % (a_, got, binf, v))
        return
    open(out, "w").write(emit(tab))
    print("rrsites: %s: %d sites" % (out, len(tab)))


if __name__ == "__main__":
    main(sys.argv[1:])
