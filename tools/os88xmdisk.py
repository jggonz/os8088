#!/usr/bin/env python3
"""Christmas Tree Decorator's distribution plan: which file rides which floppy.

    python3 tools/os88xmdisk.py table   [--build DIR] [--markdown]
    python3 tools/os88xmdisk.py check   [--build DIR] [--assume NAME=BYTES]
    python3 tools/os88xmdisk.py build   IMAGE|all [--build DIR] [--out DIR]
    python3 tools/os88xmdisk.py text    [--out apps/xmastree/xt_disks.txt] [--check]
    python3 tools/os88xmdisk.py stage   DIR [--build DIR]       # the WPK's files
    python3 tools/os88xmdisk.py names                           # image names

STDLIB ONLY. The plan is the DISKS table below, DATA: every other part of this
file, the Makefile's xmastreedisk rules, the fit gate (tests/unit/t_xmdisk.py)
and the user guide's disk table read it. A file moves between floppies by
editing one line here.

WHY THE NUMBERS COME FROM FILES. A raw byte total is not proof a set fits
(a FAT12 floppy hands out whole clusters, and a file cannot span two disks),
so `check` and `table` size every file from the REAL build output in clusters
of the geometry's own size, add the fixed overhead the way tools/os88disk.py
lays a disk out (the SYSTEM and APPDATA folders, ASSOC.DAT, XMDISK.TXT), and
`build` then builds the image with os88disk.py itself and reads the cluster
count it REPORTS back: the prediction must equal the build, or the tool says
so. Every disk keeps SPARE (4) clusters free, PageDesk's margin
(tests/unit/t_pd360.py).

LAYOUT. Every file sits in the ROOT of its floppy, none in a folder, so a plain
copy of any disk (or of all of them) into one hard-disk folder XMASTREE
is a working installation: the program looks for a pack in its launch folder
first (XMASTREE-SPEC 11.1). XMDISK.TXT (the disk's own name and contents, the
words the program's "insert the disk" dialog uses) is the one file that differs
disk to disk; copied over one another it is harmless. Pack files are raw,
never CZ-wrapped: the program reads them by offset.

EVERY file the plan names must be built: a missing one is an error (a disk that
silently shipped without a file the guide promises was a real defect).
"""
import argparse
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPARE = 4                       # clusters every disk keeps free

# ---------------------------------------------------------------- geometries
# size (KB) -> (cluster bytes, data clusters), tools/os88disk.py's Layout
GEOM = {
    1440: (512, 2847),
    1200: (512, 2371),
    720: (1024, 713),
    360: (1024, 354),
}
GEOM_NAME = {1440: "1.44 MB", 1200: "1.2 MB", 720: "720 KB", 360: "360 KB"}

# ---------------------------------------------------------------- the files
# name on the disk -> (source relative to the build dir, or "@" repo-relative;
# the label the program shows in its insert-disk dialog; the estimate in bytes
# the (now unused) estimate in bytes; what it holds, in the player's words).
FILES = {
    "XMASTREE.O88": ("xmastree.o88", None, None, "the program"),
    "HELP.TXT": ("@apps/xmastree/HELP.TXT", None, None, "the help text"),
    "XMBASE.XPK": ("xmastree/XMBASE.XPK", "Colour trees and Kyiv", None,
                   "every tree in colour, and the Kyiv room in colour"),
    "XMROOM1.XPK": ("xmastree/XMROOM1.XPK", "Colour rooms 2-8", None,
                    "rooms 2 to 8 in colour"),
    "XMROOM2.XPK": ("xmastree/XMROOM2.XPK", "Colour rooms 9-16", None,
                    "rooms 9 to 16 in colour"),
    "XMMONO.XPK": ("xmastree/XMMONO.XPK", "Black and white set", None,
                   "every room and every tree in black and white"),
    "XMCGA.XPK": ("xmastree/XMCGA.XPK", "CGA colour set", None,
                  "every room and tree in four-colour CGA"),
    "XMASCGA.O88": ("xmascga.o88", None, None,
                    "the full-screen four-colour CGA program"),
    "XMSTART.XPK": ("xmastree/XMSTART.XPK", "Starter scene", None,
                    "a starter room and tree, in colour and in black and white"),
}

# ---------------------------------------------------------------- the plan
# 1.44 MB and 1.2 MB: ONE disk with everything. 720 KB: a program disk that is
# a complete game (every tree and Kyiv in colour, every room in black and
# white) and a rooms disk. 360 KB: four disks; the program disk carries a
# small starter pack so a first scene needs no swap on either kind of machine.
# XMASCGA.O88 sits beside XMASTREE.O88 on every program disk (the windowed
# program starts it BY NAME from its own folder, XMASTREE-SPEC 14) and again
# beside XMCGA.XPK, so a CGA-colour player can also run it from the disk that
# holds its pictures with no swap at all.
ALL = ["XMASTREE.O88", "HELP.TXT", "XMBASE.XPK", "XMROOM1.XPK", "XMROOM2.XPK",
       "XMMONO.XPK", "XMCGA.XPK", "XMASCGA.O88"]
DISKS = [
    dict(img="xmastree.img", kb=1440, set=1, of=1,
         title="Christmas Tree Decorator", files=ALL),
    dict(img="xmastree120.img", kb=1200, set=1, of=1,
         title="Christmas Tree Decorator", files=ALL),
    dict(img="xmastree720.img", kb=720, set=1, of=2, title="Program disk",
         files=["XMASTREE.O88", "HELP.TXT", "XMBASE.XPK", "XMMONO.XPK",
                "XMASCGA.O88"]),
    dict(img="xmastree720b.img", kb=720, set=2, of=2, title="Rooms and CGA disk",
         files=["XMROOM1.XPK", "XMROOM2.XPK", "XMCGA.XPK", "XMASCGA.O88"]),
    dict(img="xmastree360.img", kb=360, set=1, of=4, title="Program disk",
         files=["XMASTREE.O88", "HELP.TXT", "XMSTART.XPK", "XMASCGA.O88"]),
    dict(img="xmastree360b.img", kb=360, set=2, of=4,
         title="Black and white and rooms 2-8 disk",
         files=["XMMONO.XPK", "XMROOM1.XPK"]),
    dict(img="xmastree360c.img", kb=360, set=3, of=4,
         title="Colour trees and rooms 9-16 disk",
         files=["XMBASE.XPK", "XMROOM2.XPK"]),
    dict(img="xmastree360d.img", kb=360, set=4, of=4, title="CGA colour disk",
         files=["XMASCGA.O88", "XMCGA.XPK"]),
]


def is_program(d):
    """Only a disk that carries XMASTREE.O88 has SYSTEM/APPDATA: a save goes to
    the disk the program was started from, so a content disk with the folder
    could take one when swapped in (QA qa2-01 damaged one that way)."""
    return "XMASTREE.O88" in d["files"]


def build_dir(arg):
    return os.path.abspath(arg) if arg else os.path.join(ROOT, "build")


def src_path(name, bdir):
    s = FILES[name][0]
    return os.path.join(ROOT, s[1:]) if s.startswith("@") else os.path.join(bdir, s)


ASSUME = {}                     # name -> bytes: `--assume XMASTREE.O88=262144`


def file_size(name, bdir):
    """(bytes, estimated?) - the real size (an --assume what-if is `estimated`)."""
    if name in ASSUME:
        return ASSUME[name], True
    p = src_path(name, bdir)
    if os.path.exists(p):
        return os.path.getsize(p), False
    est = FILES[name][2]
    if est is None:
        raise SystemExit("os88xmdisk: %s is not built (%s)" % (name, p))
    return est, True


def clusters(nbytes, cb):
    return max(1, -(-nbytes // cb))


def disk_text(d):
    """XMDISK.TXT: what the disk is called and holds, in the program's words."""
    out = ["CHRISTMAS TREE DECORATOR", ""]
    if d["of"] > 1:
        out.append("Disk %d of %d: %s" % (d["set"], d["of"], d["title"]))
    else:
        out.append("%s (the whole game on one disk)" % d["title"])
    out.append("")
    out.append("This disk holds:")
    for n in d["files"]:
        out.append("  %-12s %s" % (n, FILES[n][3]))
        if FILES[n][1]:
            out.append("  %-12s (the game asks for it as: %s)" % ("", FILES[n][1]))
    out.append("")
    if d["of"] > 1 and d["set"] > 1:
        out.append("Play from the Program disk. The game asks for this")
        out.append("disk when you choose something that is kept on it.")
    if not is_program(d):
        out.append("Nothing is saved on this disk: scenes go to the Program disk.")
    out.append("To install on a hard disk, copy every file of every")
    out.append("disk of the set into one folder named XMASTREE.")
    return "\r\n".join(out) + "\r\n"


def plan(bdir):
    """Per disk: its files (name, bytes, clusters, est) and the totals."""
    rows = []
    for d in DISKS:
        cb, nclus = GEOM[d["kb"]]
        fl = []
        for n in d["files"]:
            sz, est = file_size(n, bdir)
            fl.append((n, sz, clusters(sz, cb), est))
        fixed = (2 if is_program(d) else 0) + clusters(len(disk_text(d)), cb)  # folders, XMDISK.TXT
        if any(n.endswith(".O88") for n in d["files"]):
            fixed += 1                                    # ASSOC.DAT
        used = fixed + sum(c for _, _, c, _ in fl)
        rows.append(dict(d=d, files=fl, fixed=fixed, used=used, total=nclus,
                         free=nclus - used, est=any(e for *_, e in fl)))
    return rows


def fmt_table(rows, md=False):
    out = []
    for r in rows:
        d = r["d"]
        if md:
            out.append("| %s | %s | %s |" % (
                GEOM_NAME[d["kb"]],
                ("%d of %d: %s" % (d["set"], d["of"], d["title"])) if d["of"] > 1
                else "the whole game on one disk",
                ", ".join(n for n, *_ in r["files"])))
            continue
        out.append("%s  %s  (%s)" % (d["img"], GEOM_NAME[d["kb"]], d["title"]))
        for n, sz, c, e in r["files"]:
            out.append("    %-13s %9d B %5d cl%s" % (n, sz, c, "  est" if e else ""))
        out.append("    %-13s %9s   %5d cl  (folders, ASSOC.DAT, XMDISK.TXT)" % (
            "overhead", "", r["fixed"]))
        out.append("    used %d of %d clusters, %d free%s" % (
            r["used"], r["total"], r["free"],
            "  [includes estimates]" if r["est"] else ""))
        out.append("")
    return "\n".join(out)


def cmd_check(a):
    rows = plan(build_dir(a.build))
    print(fmt_table(rows))
    bad = [r for r in rows if r["free"] < SPARE]
    for r in bad:
        print("os88xmdisk: %s does not fit with %d clusters spare: %d used of %d "
              "(%d free). Move a file in tools/os88xmdisk.py DISKS or shrink the "
              "package." % (r["d"]["img"], SPARE, r["used"], r["total"], r["free"]),
              file=sys.stderr)
    return 1 if bad else 0


def md_table():
    """The user guide's disk table: structure only (no sizes, which move)."""
    o = ["| Floppy | Disk | Files |", "|---|---|---|"]
    for d in DISKS:
        o.append("| %s | %s | %s |" % (
            GEOM_NAME[d["kb"]],
            ("%d of %d: %s" % (d["set"], d["of"], d["title"])) if d["of"] > 1
            else "the whole game on one disk", ", ".join(d["files"])))
    return "\n".join(o)


def cmd_table(a):
    if a.markdown:
        print(md_table())
        return 0
    print(fmt_table(plan(build_dir(a.build))))
    return 0


def cmd_names(a):
    print(" ".join(d["img"] for d in DISKS))
    return 0


def build_one(d, bdir, out_dir):
    cb, nclus = GEOM[d["kb"]]
    sd = os.path.join(bdir, "xmastree", "disks", os.path.splitext(d["img"])[0])
    os.makedirs(sd, exist_ok=True)
    with open(os.path.join(sd, "XMDISK.TXT"), "w", newline="") as f:
        f.write(disk_text(d))
    args, missing = [], []
    for n in d["files"]:
        p = src_path(n, bdir)
        if not os.path.exists(p):
            raise SystemExit("os88xmdisk: %s is not built (%s): `make xmastree xmascga`"
                             % (n, p))
        args.append(p)
    args.append(os.path.join(sd, "XMDISK.TXT"))
    img = os.path.join(out_dir, d["img"])
    disk = [sys.executable, os.path.join(ROOT, "tools", "os88disk.py")]
    r = subprocess.run(disk + ["-o", img, "--size", str(d["kb"])] + args +
                       (["--folder", "SYSTEM/APPDATA"] if is_program(d) else []),
                       capture_output=True, text=True, cwd=ROOT)
    txt = (r.stdout + r.stderr).strip()
    if r.returncode:
        print(txt, file=sys.stderr)
        return 1
    v = subprocess.run(disk + ["--verify", img], capture_output=True, text=True, cwd=ROOT)
    if v.returncode:
        print(v.stdout + v.stderr, file=sys.stderr)
        return 1
    m = re.search(r"(\d+)/%d clusters" % nclus, txt)
    if not m:
        print("os88xmdisk: cannot read the cluster count from: " + txt, file=sys.stderr)
        return 1
    used = int(m.group(1))
    free = nclus - used
    note = ""
    print("%s: %d of %d clusters, %d free%s" % (d["img"], used, nclus, free, note))
    if free < SPARE:
        print("os88xmdisk: %s keeps only %d clusters free (need %d). Move a file "
              "in tools/os88xmdisk.py DISKS." % (d["img"], free, SPARE), file=sys.stderr)
        return 1
    if not missing:
        pr = [x for x in plan(bdir) if x["d"]["img"] == d["img"]][0]
        if pr["used"] != used and not pr["est"]:
            print("os88xmdisk: %s: predicted %d clusters, os88disk used %d - the "
                  "overhead model is out of date" % (d["img"], pr["used"], used),
                  file=sys.stderr)
            return 1
    return 0


def cmd_build(a):
    bdir = build_dir(a.build)
    out_dir = os.path.abspath(a.out) if a.out else bdir
    todo = DISKS if a.image == "all" else [d for d in DISKS if d["img"] == a.image]
    if not todo:
        print("os88xmdisk: no such image %s (names: %s)" % (
            a.image, " ".join(d["img"] for d in DISKS)), file=sys.stderr)
        return 2
    rc = 0
    for d in todo:
        rc |= build_one(d, bdir, out_dir)
    return rc


# ---------------------------------------------------------------- the labels
# The insert-disk dialog (apps/xmastree/xt_ui_dlg.c xu_disk) shows
#   "Please insert the disk with"
#   "<label of the pack> (XMROOM1.XPK)"
# and takes the label from the catalog text line 208 + (pack id - 1)
# (XU_CAT_DISK, art/ui/tx-cat.txt). The label names the CONTENT, never a disk
# number: which floppy holds a pack differs by geometry, and the program cannot
# tell a 360KB disk from a 720KB one by name. Every disk's XMDISK.TXT prints
# the same words beside the file, so the player matches words to the disk.
# apps/xmastree/xt_disks.txt is these lines, GENERATED; tx-cat.txt must carry
# them verbatim (tests/unit/t_xmdisk.py checks it once the UI has them).
PACK_IDS = {"XMBASE.XPK": 1, "XMROOM1.XPK": 2, "XMROOM2.XPK": 3,
            "XMMONO.XPK": 4, "XMCGA.XPK": 5, "XMSTART.XPK": 6}
CAT_DISK = 208


def labels_text():
    o = ["# GENERATED by tools/os88xmdisk.py text from its FILES table; do not edit.",
         "# The words of the insert-disk dialog: catalog text line 208 + (pack id - 1),",
         "# the same words each disk's XMDISK.TXT prints beside the pack's file name."]
    for k, v in sorted(PACK_IDS.items(), key=lambda kv: kv[1]):
        o.append('%d "%s"' % (CAT_DISK + v - 1, FILES[k][1]))
    return "\n".join(o) + "\n"


def cmd_text(a):
    out = os.path.join(ROOT, a.out)
    txt = labels_text()
    if a.check:
        cur = open(out).read() if os.path.exists(out) else ""
        if cur != txt:
            print("os88xmdisk: %s is stale; run tools/os88xmdisk.py text" % a.out,
                  file=sys.stderr)
            return 1
        return 0
    with open(out, "w", newline="\n") as f:
        f.write(txt)
    print("wrote " + a.out)
    return 0


# ---------------------------------------------------------------- the bundle
BUNDLE_ORDER = ["XMASTREE.O88", "HELP.TXT", "XMBASE.XPK", "XMMONO.XPK",
                "XMROOM1.XPK", "XMROOM2.XPK", "XMSTART.XPK", "XMCGA.XPK",
                "XMASCGA.O88"]


def cmd_stage(a):
    """Copy the files the Wire archive carries into DIR. An archive is under
    WIRE_ARCMAX (1,048,576 bytes); entries are stored, so the set is the
    program, its help and every pack that fits, in value order."""
    bdir = build_dir(a.build)
    os.makedirs(a.dir, exist_ok=True)
    cap = 1048576 - 8192                     # headers, directory, margin
    tot, put, left = 0, [], []
    for n in BUNDLE_ORDER:
        p = src_path(n, bdir)
        if not os.path.exists(p):
            raise SystemExit("os88xmdisk: %s is not built (%s)" % (n, p))
        sz = os.path.getsize(p)
        if tot + sz > cap:
            left.append(n)
            continue
        tot += sz
        put.append(n)
        with open(p, "rb") as f, open(os.path.join(a.dir, n), "wb") as g:
            g.write(f.read())
    if "XMASCGA.O88" in put and "XMCGA.XPK" in left:     # a program with no pictures
        put.remove("XMASCGA.O88")
        left.append("XMASCGA.O88")
        os.unlink(os.path.join(a.dir, "XMASCGA.O88"))
        tot -= os.path.getsize(src_path("XMASCGA.O88", bdir))
    print("stage: %s (%d bytes)" % (" ".join(put), tot))
    if left:
        print("stage: LEFT OUT (does not fit one archive): " + " ".join(left))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, fn in (("table", cmd_table), ("check", cmd_check), ("names", cmd_names)):
        p = sub.add_parser(name)
        p.add_argument("--build")
        p.add_argument("--markdown", action="store_true")
        p.add_argument("--assume", action="append", metavar="NAME=BYTES",
                       help="size a file as if it were this big (what-if: the "
                            "package growing to its budget)")
        p.set_defaults(fn=fn)
    p = sub.add_parser("build")
    p.add_argument("image")
    p.add_argument("--build")
    p.add_argument("--out")
    p.set_defaults(fn=cmd_build)
    p = sub.add_parser("text")
    p.add_argument("--out", default="apps/xmastree/xt_disks.txt")
    p.add_argument("--check", action="store_true")
    p.set_defaults(fn=cmd_text)
    p = sub.add_parser("stage")
    p.add_argument("dir")
    p.add_argument("--build")
    p.set_defaults(fn=cmd_stage)
    a = ap.parse_args(argv)
    for kv in getattr(a, "assume", None) or []:
        k, _, v = kv.partition("=")
        if k not in FILES or not v.isdigit():
            ap.error("--assume NAME=BYTES with a name from FILES")
        ASSUME[k] = int(v)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
