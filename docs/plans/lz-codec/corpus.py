#!/usr/bin/env python3
"""Build the SHIPPED corpus: every compressed stream the build logged
(os88lz instrumented, scratch worktree) whose OUTPUT bytes appear in a file on
a shipped disk image. Writes corpus.pk: list of dicts
  {key, data, out, fmt, filt, tail, prefix, caller, files:[(img,path)]}
"""
import sys, os, glob, pickle, struct, hashlib
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "wt", "tools"))
import os88fat, os88lz

B = os.path.join(HERE, "b2")
IMGS = ["os8088-360", "apps360", "office360", "network360", "games360",
        "games2-360", "emu360", "util360", "media360", "regulus360",
        "small360", "win16-360", "arcrel360", "setup-360", "os8088", "apps"]


def walk(v, first=None, path=""):
    """every file on a FAT12 volume, recursively: (path, bytes)"""
    csz = v.spc * v.bps
    if first is None:
        raw = bytes(v.img[v.root_off:v.root_off + v.nroot * 32])
    else:
        raw = b"".join(bytes(v.img[v.cluster_off(c):v.cluster_off(c) + csz])
                       for c in v.chain(first))
    for o in range(0, len(raw), 32):
        e = raw[o:o + 32]
        if e[0] == 0:
            break
        if e[0] == 0xE5 or e[11] & 0x08 or e[11] == 0x0F:
            continue
        name = v.pretty(e[:11])
        if name in (".", ".."):
            continue
        fc = struct.unpack_from("<H", e, 26)[0]
        size = struct.unpack_from("<I", e, 28)[0]
        if e[11] & 0x10:
            yield from walk(v, fc, path + name + "/")
        else:
            body = b"" if not fc else b"".join(
                bytes(v.img[v.cluster_off(c):v.cluster_off(c) + csz])
                for c in v.chain(fc))[:size]
            yield path + name, body


def main():
    logs = []
    for f in sorted(glob.glob(os.path.join(HERE, "log", "*.pk"))):
        r = pickle.load(open(f, "rb"))
        logs.append(r)
    print(len(logs), "logged compress calls")
    files = {}
    disks = {}
    for im in IMGS:
        p = os.path.join(B, im + ".img")
        if not os.path.exists(p):
            print("missing", p); continue
        v = os88fat.Fat12(p)
        lst = list(walk(v))
        disks[im] = dict(csz=v.spc * v.bps, nclus=v.nclus,
                         free=len(v.free_clusters()),
                         files=[(n, len(b)) for n, b in lst])
        for n, b in lst:
            files[(im, n)] = b
    # kernel.sys is on the system disks; also its blob
    blobs = {}
    for k, b in files.items():
        blobs.setdefault(hashlib.sha1(b).hexdigest(), (k, b))
    print(len(files), "files,", len(blobs), "distinct")
    used = []
    seen = set()
    for r in logs:
        out = r["out"]
        if len(out) < 8:
            continue
        key = hashlib.sha1(out).hexdigest()
        if key in seen:
            continue
        hits = [k for h, (k, b) in blobs.items() if out in b]
        if not hits:
            continue
        seen.add(key)
        allhits = [k for k, b in files.items() if out in b]
        fmt = None
        a, kw = r["args"], r["kw"]
        if r["fn"] == "compress":
            fmt = a[0] if a else kw.get("fmt", 0)
        elif r["fn"] == "lz4_compress":
            fmt = 0
        else:
            fmt = 1
        tail = kw.get("tail", a[1] if r["fn"] == "compress" and len(a) > 1 else True)
        if r["fn"] == "lz4_compress":
            tail = kw.get("tail", True)
        prefix = kw.get("prefix", 0 if r["fn"] == "lz4_compress" else b"")
        used.append(dict(key=key, data=r["data"], out=out, fmt=fmt,
                         filt=kw.get("filt", False), tail=tail, prefix=prefix,
                         tight=kw.get("tight", False),
                         deep=kw.get("deep", 0),
                         caller=os.path.basename(r["argv"][0]),
                         argv=r["argv"], files=allhits))
    print(len(used), "shipped streams")
    pickle.dump(dict(streams=used, disks=disks), open(os.path.join(HERE, "corpus.pk"), "wb"))
    from collections import Counter
    c = Counter((u["caller"], u["fmt"], bool(u["prefix"]), u["tail"]) for u in used)
    for k, v in sorted(c.items()):
        print(k, v)
    raw = sum(len(u["data"]) for u in used)
    z = sum(len(u["out"]) for u in used)
    print("raw", raw, "shipped", z)


main()
