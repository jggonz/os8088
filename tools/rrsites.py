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
tool's table of the sites' bytes as assembled, as RUNS (`stream`: db the
length | 80h for a run of zeros, db the address step from the last run's
end - 0FFh then a dw address - and the bytes), out of the FIRST pass's
listing and image:

  - every MOV whose destination is a direct address inside the image (the
    listing's encoding names it), a byte or a word by its operand;
  - the sites R3D reaches through its own tables: r3_iltab (dw site, plain,
    aware: a word), r3_lctab (dw the entry, ...: four bytes, a JMP over
    them) and r3_ppat (two words a plot), and the planar cores' slope
    bytes and segment end (r3_skslt: r3_pcore points the stores at them);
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
    if lab.get("r3_lctab") is not None and lab.get("r3_skslt") is not None:   # (r3_skslt: the
                                        # planar build's alone - its cores' own labels are a
                                        # macro's parameter, which the listing does not name)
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
    if lab.get("r3_skslt") is not None:
        p = lab["r3_skslt"]             # (the planar cores' slope bytes and
        for k in range(4):              # end: stored through [r3_sksl] and
            a = img[p + 2 * k] | img[p + 2 * k + 1] << 8    # r3_sbe's patched
            for j in (0, 3, 6, 9):      # operand, r3_pcore - four bytes 3
                add(a + j, False)       # apart, then ADD BX, stride and the
            assert img[a + 13] == 0x81 and img[a + 14] == 0xFB, hex(a)  # CMP
            add(a + 15, True)           # BX, imm16 whose immediate is the end)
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


def runs(tab):
    """The sites' BYTES as runs: [(address, [values])], each run the
    contiguous bytes some site covers (overlapping sites merged), in order"""
    by = {}
    for s, v in tab:
        if s & 0x8000:
            by[s & 0x7FFF] = v & 0xFF
        else:
            by[s] = v & 0xFF
            by[s + 1] = v >> 8
    out = []
    for a in sorted(by):
        if out and out[-1][0] + len(out[-1][1]) == a and len(out[-1][1]) < 127:
            out[-1][1].append(by[a])
        else:
            out.append((a, [by[a]]))
    return out


def stream(tab):
    """r3_exit's table (REGULUS-SPEC 11.4.3): a run is db H, db D, then
    its bytes - H its length (1..127) | 80h when every byte is 0 (no bytes
    follow), D its address less the last run's end (0..254; 0FFh: dw the
    address follows); H = 0 ends it"""
    b, end = bytearray(), 0
    for a, vals in runs(tab):
        z = not any(vals)
        b.append(len(vals) | (0x80 if z else 0))
        d = a - end
        if 0 <= d < 0xFF:
            b.append(d)
        else:
            b += bytes((0xFF, a & 0xFF, a >> 8))
        if not z:
            b += bytes(vals)
        end = a + len(vals)
    b.append(0)
    return bytes(b)


def emit(tab):
    s = stream(tab)
    return ("; GENERATED by tools/rrsites.py from R3D's first pass (never "
            "committed):\n; %d sites as %d runs in %d bytes (tools/rrsites.py "
            "stream)\n" % (len(tab), len(runs(tab)), len(s))
            + "".join("    db %s\n" % ", ".join("%d" % x for x in s[i:i + 16])
                      for i in range(0, len(s), 16)))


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
    print("rrsites: %s: %d sites, %d bytes" % (out, len(tab), len(stream(tab))))


if __name__ == "__main__":
    main(sys.argv[1:])
