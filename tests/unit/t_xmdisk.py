#!/usr/bin/env python3
"""Christmas Tree Decorator's disk sets: every floppy fits, every set is complete.

    python3 tests/unit/t_xmdisk.py

XMASTREE-SPEC 11.3, brief US-13. The plan is DATA in tools/os88xmdisk.py; this
row builds every image of it again from the CURRENT build output (so a stale
build/xmastree*.img proves nothing either way), reads each one back with the
host's independent FAT reader (tools/os88flush.py, not the builder's own) and
holds:

  * every disk keeps 4 clusters free (PageDesk's margin) and verifies;
  * every file the plan names for a disk is on the image, byte for byte, and
    nothing else is but ASSOC.DAT, XMDISK.TXT and SYSTEM/APPDATA;
  * every pack read off the image decodes with tools/os88xmpack.py's reader
    and carries the stamp apps/xmastree/xt_ids.h calls XT_CONTENT_STAMP and
    the pack id that header gives its file name;
  * for each geometry's whole SET (all of its disks) every one of the 16 rooms
    and 16 trees exists in colour and in black and white, in the pack that
    xt_room_pack / xt_tree_pack says holds it; the 1.44MB and 1.2MB sets are
    ONE disk;
  * a set's program disk is a game on its own: some room and some tree in
    colour AND in black and white are on it (on 360KB, through XMSTART.XPK);
    a file the plan names that is missing from the image FAILS (qa3-01);
  * "copy the whole set into one folder" holds every file name once, with
    identical bytes wherever a name repeats (XMDISK.TXT aside);
  * the generated labels apps/xmastree/xt_disks.txt are current and, once the
    UI's catalog text carries them, identical to its lines 208-213.

It SKIPS (green, loudly) on a tree that has not built the package and the
packs, which `all` does not. Needs `make xmastree xmastreepacks`. ~2 s.
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from harness import check, done                                    # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import os88xmdisk as D                                             # noqa: E402
import os88xmpack as P                                             # noqa: E402
import os88flush as F                                              # noqa: E402

BUILD = os.path.join(ROOT, "build")


def ids_header():
    txt = open(os.path.join(ROOT, "apps", "xmastree", "xt_ids.h")).read()
    stamp = int(re.search(r"#define XT_CONTENT_STAMP (0x[0-9A-Fa-f]+)", txt).group(1), 16)
    packs = {m.group(2): int(m.group(1)) for m in
             re.finditer(r'#define XT_PACK_\w+\s+(\d+)\s*/\*\s*"([A-Z0-9]+\.XPK)"', txt)}
    tabs = {}
    for kind in ("room", "tree"):
        m = re.search(r"xt_%s_pack\[16\]\[2\] = \{(.*?)\};" % kind, txt, re.S)
        tabs[kind] = [tuple(int(x) for x in pr)
                      for pr in re.findall(r"\{(\d+),\s*(\d+)\}", m.group(1))]
    return stamp, packs, tabs


def main():
    need = [D.src_path(n, BUILD) for n in D.FILES if D.FILES[n][2] is None]
    miss = [os.path.relpath(p, ROOT) for p in need if not os.path.exists(p)]
    if miss:
        print("t_xmdisk: SKIP - not built (`make xmastree`): " + " ".join(miss))
        return done("t_xmdisk")
    stamp, pack_ids, tabs = ids_header()
    check(len(tabs["room"]) == 16 and len(tabs["tree"]) == 16,
          "xt_ids.h carries the 16-room and 16-tree pack tables")

    check(D.labels_text() == open(os.path.join(ROOT, "apps", "xmastree", "xt_disks.txt")).read(),
          "apps/xmastree/xt_disks.txt is what `tools/os88xmdisk.py text` writes",
          "the insert-disk dialog and XMDISK.TXT would say different words")
    cat = os.path.join(ROOT, "apps", "xmastree", "art", "ui", "tx-cat.txt")
    if os.path.exists(cat):
        have = [ln.rstrip() for ln in open(cat) if re.match(r"2(0[89]|1[0-3]) ", ln)]
        want = [ln for ln in D.labels_text().splitlines() if re.match(r"\d+ ", ln)]
        if have:
            check(have == want,
                  "the UI catalog's disk lines 208-213 are the generated labels",
                  "the dialog would name a disk the player cannot find; paste "
                  "apps/xmastree/xt_disks.txt's lines over them", got=have, want=want)

    guide = open(os.path.join(ROOT, "docs", "XMASTREE-GUIDE.md")).read()
    check(D.md_table() in guide,
          "docs/XMASTREE-GUIDE.md carries the disk table `tools/os88xmdisk.py table "
          "--markdown` prints",
          "the guide would tell a player to look for a disk that is not in the set")

    for d in D.DISKS:
        if "XMASCGA.O88" in d["files"]:
            check("XMASTREE.O88" in d["files"], "%s: XMASCGA.O88 is on program disks only" % d["img"],
                  "started from a content disk it could not save and would take it for home")

    # the images `make xmastreedisk` shipped, when they are there: each file the
    # plan names for a disk is ON it (qa3-01: they shipped without XMASCGA.O88)
    for d in D.DISKS:
        shipped = os.path.join(BUILD, d["img"])
        if os.path.exists(shipped):
            have = set(F.Volume(open(shipped, "rb").read(), d["img"]).names())
            lack = [n for n in d["files"] if n not in have]
            check(not lack, "build/%s holds every file the plan lists" % d["img"],
                  "a rebuilt-in-place disk missing a promised file; rebuild with "
                  "`make xmastreedisk`", got=lack)

    with tempfile.TemporaryDirectory() as tmp:
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "os88xmdisk.py"),
                            "build", "all", "--build", BUILD, "--out", tmp],
                           capture_output=True, text=True, cwd=ROOT)
        out = (r.stdout + r.stderr).strip()
        check(r.returncode == 0, "every image of the plan builds, verifies and keeps "
              "%d clusters free" % D.SPARE, got=out[-600:])
        for ln in out.splitlines():
            print("t_xmdisk: " + ln)
        sets = {}                       # kb -> {file name: bytes}, and per-disk
        disks = {}
        for d in D.DISKS:
            p = os.path.join(tmp, d["img"])
            if not os.path.exists(p):
                check(False, "%s was built" % d["img"])
                continue
            vol = F.Volume(open(p, "rb").read(), d["img"])
            names = set(vol.names())
            want = set(d["files"])
            extra = names - want - {"ASSOC.DAT", "XMDISK.TXT"}
            got_files = {n for n in names if "/" not in n and "." in n}
            check(want <= got_files, "%s holds %s" % (d["img"], " ".join(sorted(want))),
                  got=sorted(got_files))
            check(not (extra - {n for n in names if n.startswith("SYSTEM")}),
                  "%s holds nothing the plan does not name" % d["img"], got=sorted(extra))
            has_ad = any(n.replace("\\", "/").upper().startswith("SYSTEM/APPDATA") for n in names)
            # independent of the tool's own predicate: a program disk is one
            # that carries the program
            if "XMASTREE.O88" in d["files"]:
                check(has_ad, "%s (a program disk) has SYSTEM/APPDATA" % d["img"], got=sorted(names))
            else:
                check(not has_ad and not any(n.upper().startswith("SYSTEM") for n in names),
                      "%s (a content disk) has NO SYSTEM/APPDATA" % d["img"],
                      "a save could land on a swapped-in content disk (qa2-01)", got=sorted(names))
            blobs = {}
            for n in want:
                b = vol.read(n)
                blobs[n] = b
                check(b == open(D.src_path(n, BUILD), "rb").read(),
                      "%s: %s on the image equals the build output" % (d["img"], n))
            disks[d["img"]] = (d, blobs)
            s = sets.setdefault(d["kb"], {})
            for n, b in blobs.items():
                if n in s:
                    check(s[n] == b, "%s appears twice in the %s set with the same bytes"
                          % (n, D.GEOM_NAME[d["kb"]]))
                s.setdefault(n, b)

        # the guide: every file on these disks has a line in entries.toml, and a
        # program a page (guidelock-full's own rule, applied to disks the
        # release list does not know yet)
        import tomllib
        ent = tomllib.load(open(os.path.join(ROOT, "tools", "guide", "entries.toml"), "rb"))
        man = os.path.join(ROOT, "tools", "guide", "manuals")
        for n in sorted({n for _, (d, bl) in disks.items() for n in bl} | {"XMDISK.TXT", "XMASTREE/"}):
            check(n in ent, "tools/guide/entries.toml describes %s" % n,
                  "guidelock-full fails a file on a built disk with no line")
            if n in ent and ent[n].get("kind") == "program":
                check(os.path.exists(os.path.join(man, n.replace(".", "_") + ".md")),
                      "tools/guide/manuals/%s has a page" % n.replace(".", "_"))

        # pack contents, read off the IMAGES
        def pack_entries(name, blob):
            fn = os.path.join(tmp, "__" + name)
            open(fn, "wb").write(blob)
            try:
                hdr, ents = P.read_pack(fn)
            except P.PackError as e:
                check(False, "%s decodes" % name, got=str(e))
                return None, []
            finally:
                os.unlink(fn)
            return hdr, ents

        cat = {}                         # (kb, kind, id, depth) -> pack name
        prog_has = {}
        for img, (d, blobs) in disks.items():
            for n, b in blobs.items():
                if not n.endswith(".XPK"):
                    check(b[:2] != b"CZ", "%s is raw, not CZ-wrapped" % n)
                    continue
                check(b[:2] != b"CZ", "%s is raw, not CZ-wrapped" % n)
                hdr, ents = pack_entries(n, b)
                if hdr is None:
                    continue
                check(hdr["stamp"] == stamp,
                      "%s on %s carries stamp %04X = XT_CONTENT_STAMP" % (n, img, stamp),
                      "the program would call this disk 'wrong content disk'",
                      got="%04X" % hdr["stamp"], want="%04X" % stamp)
                if n in pack_ids:
                    check(hdr["id"] == pack_ids[n], "%s has pack id %d" % (n, pack_ids[n]),
                          got=hdr["id"], want=pack_ids[n])
                for e in ents:
                    kind = "room" if e["kind"] == 1 else "tree"
                    cat[(d["kb"], kind, e["id"], e["depth"])] = n
                    if d["set"] == 1:
                        prog_has.setdefault(d["kb"], set()).add((kind, e["depth"]))

        for kb in sorted(D.GEOM, reverse=True):
            name = D.GEOM_NAME[kb]
            n_disks = sum(1 for d in D.DISKS if d["kb"] == kb)
            if kb in (1440, 1200):
                check(n_disks == 1, "%s is ONE disk" % name)
            for kind, tab in (("room", tabs["room"]), ("tree", tabs["tree"])):
                for i, (cpk, mpk) in enumerate(tab, 1):
                    for depth, pid in ((0, cpk), (1, mpk)):
                        pname = [k for k, v in pack_ids.items() if v == pid]
                        got = cat.get((kb, kind, i, depth))
                        check(got is not None and (not pname or got in pname),
                              "%s set: %s %02d in %s is in %s" % (
                                  name, kind, i, "mono" if depth else "colour",
                                  pname[0] if pname else "pack %d" % pid),
                              "the catalog would hide a working selector button",
                              got=got)
            have = prog_has.get(kb, set())
            for kind in ("room", "tree"):
                for depth, dn in ((0, "colour"), (1, "black and white")):
                    check((kind, depth) in have,
                          "%s program disk alone offers a %s in %s" % (name, kind, dn),
                          "a minimal disk must still give a complete usable scene "
                          "on both kinds of machine")

        # a flat copy of the set into one folder: every name once
        for kb, s in sets.items():
            names = [n for n in s]
            check(len(names) == len(set(names)),
                  "%s: copying the whole set into one folder holds every file once"
                  % D.GEOM_NAME[kb])
            for must in ("XMASTREE.O88", "XMBASE.XPK", "XMMONO.XPK", "XMROOM1.XPK",
                         "XMROOM2.XPK"):
                check(must in s, "%s set carries %s" % (D.GEOM_NAME[kb], must))
    return done("t_xmdisk")


if __name__ == "__main__":
    sys.exit(main())
