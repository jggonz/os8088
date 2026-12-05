#!/usr/bin/env python3
"""CPWIDE.DAT, the wide Control Panel's assets, and the driver catalog behind it.

    python3 tests/unit/t_cpwdat.py

SPEC.md 135.6 / 135.7. Four things go wrong here without any compiler noticing:

  * A DRIVER IS ADDED and nobody writes its catalog entry: the wide Drivers
    page then shows it with the Unknown icon and no description (it still
    works, which is why nothing else fails), or an entry is left behind for a
    driver that was renamed or removed.
  * A LINE OUTGROWS ITS FIELD. The page draws a long name in a 25-character
    column and a description line in 46; past either the draw is clipped.
  * AN ICON SHEET IS EDITED with a colour that is not in the sixteen-colour
    palette (an anti-aliased brush, a re-exported PNG): the converter would
    have to guess an index, so it refuses - and this row refuses first, naming
    the cell and pixel.
  * THE ASSETS THE MODULE CARRIES ARE STALE - the tool, a sheet, the catalog
    or cpwfmt.inc changed and build/cpwdat.bin, or the CPWIDE.DRV image it
    was assembled into (SPEC.md 135.6: the assets ride inside the module, one
    file and one read), did not.

The drv_tab side is read from kernel/driver.inc as the UNION of every kernel's
rows (one source, ifdefs per kernel): a row on any shipped kernel needs an
entry. The file is then read back by a SECOND reader written here, from
cpwfmt.inc's numbers, and compared with the sheets pixel by pixel and with the
catalog record by record - so a converter that agreed with itself and disagreed
with the format fails.
"""
import os
import re
import sys
import tomllib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from harness import check, eq, done                        # noqa: E402
import cpwdat                                              # noqa: E402

BUILD = os.environ.get("OS88_BUILD") or os.path.join(ROOT, "build")


def sheet_problems(path, cell):
    """Every pixel that is not a palette colour or the key, by cell."""
    from PIL import Image
    im = Image.open(path).convert("RGB")
    w, h = im.size
    ok = set(cpwdat.PALETTE) | {cpwdat.KEY}
    bad = []
    px = im.load()
    cols = w // cell
    for y in range(h):
        for x in range(w):
            r, g, b = px[x, y]
            if ((r << 16) | (g << 8) | b) not in ok:
                n = (y // cell) * cols + x // cell
                bad.append("cell %d pixel (%d,%d) #%02X%02X%02X"
                           % (n, x % cell, y % cell, r, g, b))
    return (w, h), bad


def main():
    f = cpwdat.parse_fmt()
    why_fmt = ("kernel/cpwfmt.inc is what CPWIDE.DRV assembles with; "
               "tools/cpwdat.py must write what it says")

    # --- the catalog against drv_tab ----------------------------------------
    with open(cpwdat.CATALOG, "rb") as fh:
        cat = tomllib.load(fh)
    rows = cpwdat.drv_tab_files()
    check(len(rows) >= 13, "drv_tab scrape found %d rows (>= 13)" % len(rows),
          "kernel/driver.inc's table layout changed under the scraper")
    for r in rows:
        check(r in cat, "drv_tab row %s has an entry in drivers/catalog.toml" % r,
              "SPEC.md 135.7: without one the wide Drivers page shows it with "
              "the Unknown icon and no description. Add a table named %s; the "
              "recipe is the comment at the top of the file" % r)
    for k in cat:
        check(k in rows, "catalog entry [%s] names a drv_tab row" % k,
              "a renamed or removed driver leaves its entry behind; delete it "
              "or fix the name to the file kernel/driver.inc's drv_f_* label "
              "spells")

    # --- the limits, read from the raw TOML (not through the converter) -----
    for k, e in cat.items():
        nm = e.get("name", "")
        check(isinstance(nm, str) and 1 <= len(nm) <= 25,
              "[%s] long name %r is 1..25 characters (%d)" % (k, nm, len(nm)),
              "the table column and the details box are 25 characters wide")
        d = e.get("description", [])
        d = [d] if isinstance(d, str) else d
        check(1 <= len(d) <= 2, "[%s] description is one or two lines" % k,
              "a catalog record holds a description line 1 and a line 2")
        for ln in d:
            check(isinstance(ln, str) and 1 <= len(ln) <= f["CWD_DESC_MAX"],
                  "[%s] description line %r is 1..%d characters (%d)"
                  % (k, ln, f["CWD_DESC_MAX"], len(ln)),
                  "CWD_DESC_MAX: the details box clips at that column")
        ic = e.get("icon")
        if isinstance(ic, str):
            ic = f.get("CWI16_" + ic)
        check(isinstance(ic, int) and 0 <= ic < f["CWI16_N"],
              "[%s] icon %r is a slot of the 16x16 block (0..%d)"
              % (k, e.get("icon"), f["CWI16_N"] - 1),
              "an index past CWI16_N reads the next record's bytes as a bitmap")
        check(("CWC_" + str(e.get("category"))) in f
              and e.get("category") != "N",
              "[%s] category %r is a CWC_* of cpwfmt.inc" % (k, e.get("category")))

    # --- the sheets ----------------------------------------------------------
    for path, cell, n in ((cpwdat.SHEET16, 16, f["CWD_S16_N"]),
                          (cpwdat.SHEET32, 32, f["CWI32_N"])):
        (w, h), bad = sheet_problems(path, cell)
        rel = os.path.relpath(path, ROOT)
        gcols, grows = cpwdat.sheet_grid(n)
        eq((w, h), (gcols * cell, grows * cell), "%s is the %d-cell grid of "
           "%dx%d (%dx%d)" % (rel, n, cell, cell, gcols * cell, grows * cell),
           why_fmt)
        check(not bad, "%s uses only palette colours and the key (%d bad)"
              % (rel, len(bad)),
              "the converter maps a pixel to a palette index by EXACT match; "
              "first offenders: " + "; ".join(bad[:3]))

    # --- the built file ------------------------------------------------------
    try:
        fresh = cpwdat.build(f, None)
    except cpwdat.CpwError as e:
        check(False, "cpwdat.build() succeeds: %s" % e, why_fmt)
        done("t_cpwdat")
    have = os.path.join(BUILD, "cpwdat.bin")
    if not check(os.path.exists(have), "%s exists" % have,
                 "make builds it before the kernel, which assembles it into "
                 "CPWIDE.DRV's image (SPEC.md 135.6)"):
        done("t_cpwdat")
    raw = open(have, "rb").read()
    check(raw == fresh, "build/cpwdat.bin is what tools/cpwdat.py writes now",
          "a sheet, the catalog, cpwfmt.inc or the tool changed and the blob "
          "did not: run make", got=raw, want=fresh)
    mod = os.path.join(BUILD, "cpwide.drv")
    if check(os.path.exists(mod), "%s exists" % mod,
             "make cuts it out of the kernel's assembly (SPEC.md 2.8)"):
        img = cpwdat.unwrap(open(mod, "rb").read())
        eq(img.count(fresh), 1, "CPWIDE.DRV's image carries CPWIDE.DAT, as "
           "tools/cpwdat.py writes it now, exactly once",
           "kernel/cpwide.inc incbins build/cpwdat.bin at its foot: a module "
           "cut before the blob changed ships the old icons and catalog")
        o = img.find(fresh)
        eq(o & 1, 0, "CPWIDE.DAT starts on a word of the image (%#x)" % o,
           "cpwide.inc aligns it, as the claim it was read into was")

    # --- a second reader: the file against the sheets and the catalog -------
    # no header (kern_mega size pass 3): the keys, the 32x32 block, the
    # 16x16 block and the catalog, back to back at cpwfmt.inc's constants
    eq(f["CWD_OFFKEY"], 0, "the keys are the file's first bytes", why_fmt)
    eq(f["CWD_OFF32"], f["CWI16_N"] + f["CWI32_N"], "the 32x32 block "
       "follows the keys", why_fmt)
    from PIL import Image
    for tag, path, cell, n, off, sz, stride, keyo in (
            ("16x16", cpwdat.SHEET16, 16, f["CWI16_N"], f["CWD_OFF16"],
             f["CWD_I16_SZ"], f["CWD_I16_STR"], f["CWD_OFFKEY"]),
            ("32x32", cpwdat.SHEET32, 32, f["CWI32_N"], f["CWD_OFF32"],
             f["CWD_I32_SZ"], f["CWD_I32_STR"],
             f["CWD_OFFKEY"] + f["CWI16_N"])):
        im = Image.open(path).convert("RGB")
        px = im.load()
        cols = im.size[0] // cell
        # the cells cpwfmt.inc says the sheet HAS (CWD_S16_N; the 32x32
        # sheet stores every cell); the last row's spare cells past them are
        # the key colour and nothing else (135.6, the joystick's third row)
        ncell = f["CWD_S16_N"] if tag == "16x16" else n
        allc = (im.size[0] // cell) * (im.size[1] // cell)
        spare = [c for c in range(ncell, allc)
                 if any(px[(c % cols) * cell + x, (c // cols) * cell + y]
                        != (255, 0, 255)
                        for y in range(cell) for x in range(cell))]
        eq(spare, [], "%s: the sheet's spare cells are the key" % tag,
           "a cell past CWD_S16_N is not read; drawn on, it is art lost")
        # the slots: the sheet's DISTINCT cells in sheet order (135.6)
        grid = [bytes(v for y in range(cell) for x in range(cell)
                      for v in px[(c % cols) * cell + x, (c // cols) * cell + y])
                for c in range(ncell)]
        # less the cells cpwfmt.inc says are the sheet's and no slot's
        skip = (set(range(f["CWD_S16_SKIP"], f["CWD_S16_SKIP"]
                          + f["CWD_S16_SKN"])) if tag == "16x16" else set())
        slot_cell, first = [], {}
        for c, gbytes in enumerate(grid):
            if c in skip:
                continue
            if gbytes not in first:
                first[gbytes] = len(slot_cell)
                slot_cell.append(c)
        eq(len(slot_cell), n, "%s: %d distinct cells, one a slot" % (tag, n),
           why_fmt)
        if tag == "16x16":
            # every name's slot holds the cell cpwfmt.inc says it is
            cells = {}
            for ln in open(cpwdat.FMT_INC, encoding="utf-8"):
                m = re.match(r"^(CWI16_\w+)\s+equ\s+[^;]*;\s*cell\s+(\d+)", ln)
                if m:
                    cells[m.group(1)] = int(m.group(2))
            eq(sorted(cells.values()),
               [c for c in range(ncell) if c not in skip],
               "every stored 16x16 cell has one CWI16_* name", why_fmt)
            for nm, c in cells.items():
                eq(f[nm], first[grid[c]], "%s (cell %d) is the slot holding "
                   "that cell" % (nm, c), why_fmt)
        # no mask (135.6): every nibble is the pixel XOR the icon's key, so
        # 0 is transparent and anything else is that colour XOR the key
        wrong = 0
        for i in range(n):
            base = off + i * sz
            sc = slot_cell[i]
            key = fresh[keyo + i]
            if not check(key < 16, "%s icon %d's key %d is a colour"
                         % (tag, i, key), why_fmt):
                continue
            for y in range(cell):
                for x in range(cell):
                    r, g, b = px[(sc % cols) * cell + x, (sc // cols) * cell + y]
                    rgb = (r << 16) | (g << 8) | b
                    byte = fresh[base + y * stride + x // 2]
                    nib = byte >> 4 if x % 2 == 0 else byte & 15
                    if rgb == cpwdat.KEY:
                        okp = nib == 0
                    else:
                        okp = nib != 0 and cpwdat.PALETTE[nib ^ key] == rgb
                    wrong += not okp
        eq(wrong, 0, "%s icons read back equal the sheet (%d wrong pixels)"
           % (tag, wrong), why_fmt)
    # the catalog: fixed records from CWD_OFFCAT - FILE[12] NUL-padded,
    # category, icon, and TEXT, the offset of the long name, line 1 and line
    # 2 (empty = none) as NUL strings - and a 0 byte where the next FILE
    # would start (135.7)
    o = f["CWD_OFFCAT"]
    eq(o, f["CWD_OFF16"] + f["CWI16_N"] * f["CWD_I16_SZ"], "the catalog "
       "follows the 16x16 block", why_fmt)
    recs = []
    while o < len(fresh) and fresh[o] != 0:
        r = fresh[o:o + f["CWD_CAT_SZ"]]
        t = int.from_bytes(r[f["CWD_C_TEXT"]:f["CWD_C_TEXT"] + 2], "little")
        txt = [x.decode("ascii") for x in fresh[t:].split(b"\0")[:3]]
        recs.append((r[:12].split(b"\0")[0].decode("ascii"),
                     r[f["CWD_C_CAT"]], r[f["CWD_C_ICON"]], txt))
        o += f["CWD_CAT_SZ"]
    eq(len(recs), len(cat), "catalog count is the catalog's table count",
       why_fmt)
    for i, ((file_, cnum, ic, txt), (file, e)) in enumerate(
            zip(recs, cat.items())):
        eq(file_, file, "record %d file" % i, why_fmt)
        eq(cnum, f["CWC_" + str(e["category"])], "record %d (%s) category"
           % (i, file), why_fmt)
        eq(txt[0], e["name"], "record %d (%s) long name" % (i, file), why_fmt)
        d = e["description"]
        d = [d] if isinstance(d, str) else d
        eq(txt[1], d[0], "record %d line 1" % i, why_fmt)
        eq(txt[2] or None, d[1] if len(d) > 1 else None,
           "record %d line 2" % i, why_fmt)

    print("t_cpwdat: %d drv_tab rows, %d catalog entries, %d bytes in "
          "CPWIDE.DRV's image" % (len(rows), len(cat), len(fresh)))
    done("t_cpwdat")


if __name__ == "__main__":
    main()
