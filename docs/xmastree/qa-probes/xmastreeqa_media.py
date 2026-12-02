#!/usr/bin/env python3
"""MANUAL PROBE - not a gate (host only; the registered row for disk contents is xmdisk). xmastreeqa_media.py - qa3: the INSTALLED disk sets and the WPK, on the host.

    python3 docs/xmastree/qa-probes/xmastreeqa_media.py [--faults]

Reads every shipped image under build/ with os88flush.Volume (independent of
os88disk and of os88xmdisk's own gate), and for each geometry's set:
  * lists the files, compares them with `os88xmdisk.py table`;
  * extracts every XPK from the IMAGE (not from build/) and reads it with
    os88xmpack.read_pack (every checksum, every chunk decoded);
  * checks the set covers 16 rooms x 16 trees in colour (0) and mono (1),
    and four-colour CGA (2), and that XMASCGA.O88 sits beside XMCGA.XPK;
  * says which disk of the set holds each (kind, id, depth);
  * prints each disk's XMDISK.TXT.
Then the WPK: verifies it, dumps its entries.
--faults also writes the fault images the guest scripts mount (into
build/xmqa-captures/ (or $XMQA_CAPTURES)disks/): a WRONG-STAMP and a DAMAGED copy
of the disk that holds XMROOM1.XPK, for 720 KB and 360 KB.
"""
import argparse
import json
import os
import re
import struct
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path[:0] = [os.path.join(ROOT, "tools")]
from os88flush import Volume  # noqa: E402
import os88xmpack as XP  # noqa: E402

B = os.path.join(ROOT, "build")
CAP = os.environ.get("XMQA_CAPTURES") or os.path.join(ROOT, "build", "xmqa-captures")
SETS = {
    "1.44 MB": ["xmastree.img"],
    "1.2 MB": ["xmastree120.img"],
    "720 KB": ["xmastree720.img", "xmastree720b.img"],
    "360 KB": ["xmastree360.img", "xmastree360b.img", "xmastree360c.img", "xmastree360d.img"],
}


def plan():
    """os88xmdisk.py table -> {image: [files]}"""
    out = subprocess.check_output([sys.executable, os.path.join(ROOT, "tools/os88xmdisk.py"), "table"],
                                  cwd=ROOT, text=True)
    res, cur = {}, None
    for line in out.splitlines():
        m = re.match(r"(\S+\.img)\s", line)
        if m:
            cur = m[1]
            res[cur] = []
            continue
        m = re.match(r"\s+(\S+\.(?:O88|TXT|XPK))\s", line)
        if m and cur:
            res[cur].append(m[1])
    return res


def file_extent(vol, path):
    """[(image byte offset, length)] of a file's clusters"""
    e = vol.find(path) if hasattr(vol, "find") else None
    ent = [x for x in vol.walk() if x.path.upper() == path.upper()][0]
    out, left = [], ent.size
    csz = vol.spc * 512
    for c in vol.chain(ent.cluster):
        off = (vol.data_lba + (c - 2) * vol.spc) * 512
        n = min(csz, left)
        out.append((off, n))
        left -= n
        if left <= 0:
            break
    return out


def patch(img, vol, path, file_off, data):
    """overwrite bytes of `path` inside the image at its file offset"""
    pos = 0
    for off, n in file_extent(vol, path):
        for i in range(n):
            k = pos + i - file_off
            if 0 <= k < len(data):
                img[off + i] = data[k]
        pos += n
    return img


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--faults", action="store_true")
    ap.add_argument("--out", default=os.path.join(CAP, "media.json"))
    a = ap.parse_args()
    os.makedirs(CAP, exist_ok=True)
    pl = plan()
    rep = {"sets": {}, "problems": []}
    stamp = None
    for line in open(os.path.join(ROOT, "apps/xmastree/xt_ids.h")):
        m = re.search(r"#define XT_CONTENT_STAMP\s+(0x[0-9A-Fa-f]+|\d+)", line)
        if m:
            stamp = int(m[1], 0)
    rep["content_stamp"] = "%04X" % stamp
    with tempfile.TemporaryDirectory() as tmp:
        for geo, imgs in SETS.items():
            cover = {}
            srep = {"disks": []}
            for img in imgs:
                raw = open(os.path.join(B, img), "rb").read()
                vol = Volume(raw, img)
                files = sorted(e.path for e in vol.walk() if not e.is_dir)
                dirs = sorted(e.path for e in vol.walk() if e.is_dir)
                d = {"image": img, "files": files, "dirs": dirs,
                     "plan": pl.get(img), "xmdisk": None, "packs": {}}
                rootfiles = [f for f in files if "/" not in f]
                want = set(pl.get(img, [])) | {"XMDISK.TXT", "ASSOC.DAT"}
                extra = set(rootfiles) - want
                missing = set(pl.get(img, [])) - set(rootfiles)
                if extra or missing:
                    rep["problems"].append("%s: root differs from plan: extra %s missing %s" %
                                           (img, sorted(extra), sorted(missing)))
                # XMASTREE-SPEC 10.1/11.3 (round A, qa2-01): ONLY a program disk
                # carries SYSTEM/APPDATA, so a save can never land on a content disk
                isprog = "XMASTREE.O88" in rootfiles
                if isprog and "SYSTEM/APPDATA" not in dirs:
                    rep["problems"].append("%s: a program disk without SYSTEM/APPDATA" % img)
                if not isprog and any(x.startswith("SYSTEM") for x in dirs):
                    rep["problems"].append("%s: a content disk WITH %s" % (img, [x for x in dirs if x.startswith("SYSTEM")]))
                if "XMDISK.TXT" in files:
                    d["xmdisk"] = vol.read("XMDISK.TXT").decode("latin-1")
                for f in rootfiles:
                    if f.endswith(".XPK"):
                        data = vol.read(f)
                        p = os.path.join(tmp, img + "-" + f)
                        open(p, "wb").write(data)
                        try:
                            hdr, ents = XP.read_pack(p, want_stamp=stamp)
                        except XP.PackError as e:
                            rep["problems"].append("%s/%s: %s" % (img, f, e))
                            continue
                        d["packs"][f] = {"id": hdr["id"], "stamp": "%04X" % hdr["stamp"], "n": hdr["n"],
                                         "same_as_build": data == open(os.path.join(B, "xmastree", f), "rb").read()}
                        for e in ents:
                            key = ("room" if e["kind"] == 1 else "tree", e["id"], e["depth"])
                            cover.setdefault(key, []).append("%s:%s" % (img, f))
                    if f == "XMASTREE.O88" or f == "XMASCGA.O88":
                        same = vol.read(f) == open(os.path.join(B, f.lower()), "rb").read()
                        d.setdefault("programs", {})[f] = {"same_as_build": same}
                        if not same:
                            rep["problems"].append("%s/%s differs from build/" % (img, f))
                if isprog and "XMASCGA.O88" not in rootfiles:
                    rep["problems"].append("%s: a program disk without XMASCGA.O88" % img)
                if not isprog and "XMASCGA.O88" in rootfiles:
                    rep["problems"].append("%s: XMASCGA.O88 on a content disk" % img)
                srep["disks"].append(d)
            gaps = []
            for kind in ("room", "tree"):
                for i in range(1, 17):
                    for depth in (0, 1, 2):
                        if (kind, i, depth) not in cover:
                            gaps.append("%s %d depth %d" % (kind, i, depth))
            srep["missing"] = gaps
            srep["covered"] = len(cover)
            srep["where"] = {"%s %02d d%d" % k: v for k, v in sorted(cover.items())}
            if gaps:
                rep["problems"].append("%s set lacks %s" % (geo, gaps))
            # the program disk alone: a room and a tree, colour and mono, with no prompt
            prog = imgs[0]
            alone = {k for k, v in cover.items() if any(x.startswith(prog + ":") for x in v)}
            srep["program_disk_alone"] = sorted("%s %d d%d" % k for k in alone)
            for depth in (0, 1):
                if not any(k[0] == "room" and k[2] == depth for k in alone) or \
                        not any(k[0] == "tree" and k[2] == depth for k in alone):
                    rep["problems"].append("%s program disk alone has no room+tree at depth %d" % (geo, depth))
            rep["sets"][geo] = srep
            print("%-8s %d disks, %d of 96 (kind,id,depth) covered, missing %s; program disk alone: %d" % (
                geo, len(imgs), len(cover), gaps or "none", len(alone)))
    # the WPK
    wpk = os.path.join(B, "XMASTREE.WPK")
    v = subprocess.run([sys.executable, os.path.join(ROOT, "tools/os88wire.py"), "--verify", wpk],
                       capture_output=True, text=True)
    dmp = subprocess.run([sys.executable, os.path.join(ROOT, "tools/os88wire.py"), "--dump", wpk],
                         capture_output=True, text=True)
    rep["wpk"] = {"verify_rc": v.returncode, "verify": (v.stdout + v.stderr).strip(),
                  "size": os.path.getsize(wpk), "dump": dmp.stdout}
    names = re.findall(r"\b([A-Z0-9_]+\.(?:O88|XPK|TXT))\b", dmp.stdout)
    rep["wpk"]["names"] = sorted(set(names))
    print("WPK verify rc=%d: %s; %d bytes; holds %s" % (v.returncode, rep["wpk"]["verify"],
                                                       rep["wpk"]["size"], rep["wpk"]["names"]))
    if a.faults:
        rep["faults"] = faults(stamp)
    json.dump(rep, open(a.out, "w"), indent=1)
    print("problems:", rep["problems"] or "none")
    print("wrote", a.out)


def faults(stamp):
    """wrong-stamp and damaged copies of the disk that holds XMROOM1.XPK,
    each BUILT by os88disk from the plan's files with the one pack patched,
    so each has its own content-derived serial like a real other disk (a
    byte-patched copy would share the good disk's serial, and the kernel's
    sector cache, keyed on the boot sector's signature, would serve one for
    the other - SPEC.md 18.95)."""
    out = {}
    dd = os.path.join(CAP, "disks")
    os.makedirs(dd, exist_ok=True)
    pl = plan()
    for src, tag, kb in (("xmastree720b.img", "720", "720"), ("xmastree360b.img", "360", "360")):
        pack = open(os.path.join(B, "xmastree", "XMROOM1.XPK"), "rb").read()
        hdr = bytearray(pack[:512])
        h2 = bytearray(hdr)
        struct.pack_into("<H", h2, 6, (stamp + 0x1111) & 0xFFFF)
        z = bytearray(h2)
        z[10:12] = b"\0\0"
        struct.pack_into("<H", h2, 10, XP.fletcher16(z))
        stamped = bytes(h2) + pack[512:]
        n = struct.unpack_from("<H", hdr, 8)[0]
        damaged = None
        for i in range(n):
            kind, iid, depth, _z, sec, ln = struct.unpack_from("<BBBBHH", hdr, 16 + 8 * i)
            if kind == 1 and iid == 2 and depth == 0:
                mid = sec * 512 + ln // 2
                damaged = pack[:mid] + bytes(b ^ 0x5A for b in pack[mid:mid + 64]) + pack[mid + 64:]
                out.setdefault(tag, {}).update(room2_sector=sec, flipped_at=mid)
        for kind, data in (("stamp", stamped), ("damaged", damaged)):
            with tempfile.TemporaryDirectory() as t:
                args = []
                for f in pl[src]:
                    if f == "XMROOM1.XPK":
                        q = os.path.join(t, f)
                        open(q, "wb").write(data)
                    elif f == "XMASCGA.O88":
                        q = os.path.join(B, "xmascga.o88")
                    elif f == "HELP.TXT":
                        q = os.path.join(ROOT, "apps/xmastree/HELP.TXT")
                    else:
                        q = os.path.join(B, "xmastree", f)
                    args.append(q)
                args.append(os.path.join(B, "xmastree", "disks", src[:-4], "XMDISK.TXT"))
                img = os.path.join(dd, "%s%s.img" % (kind, tag))
                subprocess.run([sys.executable, os.path.join(ROOT, "tools/os88disk.py"), "-o", img, "--size", kb]
                               + args + ["--folder", "SYSTEM/APPDATA"], check=True, capture_output=True)
            raw = open(img, "rb").read()
            vol = Volume(raw, img)
            t2 = os.path.join(dd, "_chk.xpk")
            open(t2, "wb").write(vol.read("XMROOM1.XPK"))
            try:
                XP.read_pack(t2, want_stamp=stamp)
                verdict = "READS OK (fault not injected!)"
            except XP.PackError as e:
                verdict = str(e).replace(t2, "XMROOM1.XPK")
            os.unlink(t2)
            ser = struct.unpack_from("<I", raw, 39)[0]
            good = struct.unpack_from("<I", open(os.path.join(B, src), "rb").read(), 39)[0]
            out.setdefault(tag, {})[kind] = {"img": img, "reader_says": verdict, "serial": "%08X" % ser,
                                             "good_serial": "%08X" % good,
                                             "files": sorted(e.path for e in vol.walk() if not e.is_dir)}
            print("fault %s%s: serial %08X (good disk %08X); host reader says %s" % (kind, tag, ser, good, verdict))
    return out


if __name__ == "__main__":
    main()
