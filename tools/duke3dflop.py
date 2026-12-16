#!/usr/bin/env python3
"""
duke3dflop.py - Pack and verify Duke Nukem 3D's 4-disk 1.44 MB installer set
(SPEC.md 144.6).

Format of DUKE3D.Pk (k = 1..4):
  16-byte header (<4sBBHII):
    magic           "DKP1"
    disk_num        1..4
    total_disks     4
    block_count     number of block records in this part
    total_raw_bytes len(DUKE32.BIN) + len(DUKE3D.GRP)
    reserved        0
  Followed by `block_count` sequential records, each:
    10-byte record header (<BBHHI):
      file_idx      0 = DUKE32.BIN, 1 = DUKE3D.GRP
      method        0 = stored raw, 1 = raw DEFLATE (RFC 1951, -15 window)
      comp_len      payload bytes (<= 16384)
      raw_len       uncompressed bytes (<= 16384)
      adler32       Adler-32 of uncompressed bytes
    `comp_len` payload bytes.

No block spans a floppy boundary.
"""

import argparse
import os
import struct
import subprocess
import sys
import zlib

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(TOOLS_DIR, ".."))
sys.path.insert(0, TOOLS_DIR)
from os88fat import Fat12  # noqa: E402

OS88DISK = os.path.join(TOOLS_DIR, "os88disk.py")

HDR_FMT = "<4sBBHII"
HDR_MAGIC = b"DKP1"
REC_FMT = "<BBHHI"
HDR_SIZE = struct.calcsize(HDR_FMT)  # 16
REC_SIZE = struct.calcsize(REC_FMT)  # 10

BLK_SIZE = 16384
TOTAL_DISKS = 4
# 1.44 MB FAT12 holds 2847 * 512 = 1,457,664 data bytes.
# Disk 1 also carries DUKEINST.O88, DUKE3D.O88, COPYING, BUILDLIC.TXT (~36 KB).
DISK_CAPS = (1380000, 1440000, 1440000, 1440000)


def _encode_blocks(file_idx, data):
    """Split `data` into <=16 KB DKP1 records (raw deflate if strictly smaller)."""
    recs = []
    for off in range(0, len(data), BLK_SIZE):
        raw = data[off:off + BLK_SIZE]
        adler = zlib.adler32(raw) & 0xFFFFFFFF
        co = zlib.compressobj(9, zlib.DEFLATED, -15)
        comp = co.compress(raw) + co.flush()
        if len(comp) < len(raw):
            method, payload = 1, comp
        else:
            method, payload = 0, raw
        rec_hdr = struct.pack(REC_FMT, file_idx, method, len(payload),
                              len(raw), adler)
        recs.append(rec_hdr + payload)
    return recs


def _run_os88disk(args):
    subprocess.run([sys.executable, OS88DISK] + args, check=True)


def cmd_pack(a):
    for p in (a.inst, a.pkg, a.bin, a.grp, a.copying, a.buildlic):
        if not os.path.isfile(p):
            sys.exit("duke3dflop: missing input %s" % p)

    bin_data = open(a.bin, "rb").read()
    grp_data = open(a.grp, "rb").read()
    total_raw = len(bin_data) + len(grp_data)

    recs = _encode_blocks(0, bin_data) + _encode_blocks(1, grp_data)

    disks = [[] for _ in range(TOTAL_DISKS)]
    disk_sizes = [HDR_SIZE] * TOTAL_DISKS
    cur = 0
    for rec in recs:
        while cur < TOTAL_DISKS and disk_sizes[cur] + len(rec) > DISK_CAPS[cur]:
            cur += 1
        if cur >= TOTAL_DISKS:
            sys.exit("duke3dflop: payload exceeds %d x 1.44 MB floppies" % TOTAL_DISKS)
        disks[cur].append(rec)
        disk_sizes[cur] += len(rec)

    stage = os.path.join(a.outdir, "duke3d-flop")
    os.makedirs(stage, exist_ok=True)
    os.makedirs(a.outdir, exist_ok=True)

    # Stage clean uppercase 8.3 copies of root files on Disk 1
    inst_p = os.path.join(stage, "DUKEINST.O88")
    pkg_p = os.path.join(stage, "DUKE3D.O88")
    copy_p = os.path.join(stage, "COPYING")
    lic_p = os.path.join(stage, "BUILDLIC.TXT")
    for src, dst in ((a.inst, inst_p), (a.pkg, pkg_p),
                     (a.copying, copy_p), (a.buildlic, lic_p)):
        open(dst, "wb").write(open(src, "rb").read())

    for idx in range(TOTAL_DISKS):
        dnum = idx + 1
        part_path = os.path.join(stage, "DUKE3D.P%d" % dnum)
        hdr = struct.pack(HDR_FMT, HDR_MAGIC, dnum, TOTAL_DISKS,
                          len(disks[idx]), total_raw, 0)
        with open(part_path, "wb") as f:
            f.write(hdr)
            for r in disks[idx]:
                f.write(r)

        img_path = os.path.join(a.outdir, "duke3d144-%d.img" % dnum)
        if dnum == 1:
            files = [inst_p, pkg_p, copy_p, lic_p, part_path]
        else:
            files = [part_path]
        _run_os88disk(["-o", img_path, "--size", "1440"] + files)
        _run_os88disk(["--verify", img_path])
        print("duke3dflop: disk %d -> %s (%d blocks, DUKE3D.P%d %d bytes)"
              % (dnum, img_path, len(disks[idx]), dnum,
                 os.path.getsize(part_path)))
    return 0


def cmd_verify(a):
    if not os.path.isfile(a.bin) or not os.path.isfile(a.grp):
        sys.exit("duke3dflop: missing reference DUKE32.BIN or DUKE3D.GRP")
    want_bin = open(a.bin, "rb").read()
    want_grp = open(a.grp, "rb").read()
    want_total = len(want_bin) + len(want_grp)

    out_streams = [bytearray(), bytearray()]
    for dnum in range(1, TOTAL_DISKS + 1):
        img_path = os.path.join(a.outdir, "duke3d144-%d.img" % dnum)
        if not os.path.isfile(img_path):
            sys.exit("duke3dflop: missing image %s" % img_path)
        _run_os88disk(["--verify", img_path])
        fat = Fat12(img_path)
        part_name = "DUKE3D.P%d" % dnum
        blob = fat.read(part_name)
        if len(blob) < HDR_SIZE:
            sys.exit("duke3dflop: %s truncated (%d bytes)" % (part_name, len(blob)))
        magic, got_dnum, got_tot, nblk, got_raw, resv = struct.unpack_from(
            HDR_FMT, blob, 0)
        if magic != HDR_MAGIC or got_dnum != dnum or got_tot != TOTAL_DISKS or resv != 0:
            sys.exit("duke3dflop: bad header in %s" % part_name)
        if got_raw != want_total:
            sys.exit("duke3dflop: total_raw mismatch in %s (%d != %d)"
                     % (part_name, got_raw, want_total))
        pos = HDR_SIZE
        for b in range(nblk):
            if pos + REC_SIZE > len(blob):
                sys.exit("duke3dflop: truncated record header %d in %s"
                         % (b, part_name))
            fidx, meth, clen, rlen, adler = struct.unpack_from(
                REC_FMT, blob, pos)
            pos += REC_SIZE
            if pos + clen > len(blob):
                sys.exit("duke3dflop: truncated payload %d in %s"
                         % (b, part_name))
            payload = blob[pos:pos + clen]
            pos += clen
            if fidx not in (0, 1):
                sys.exit("duke3dflop: invalid file_idx %d" % fidx)
            if meth == 0:
                raw = payload
            elif meth == 1:
                raw = zlib.decompress(payload, -15)
            else:
                sys.exit("duke3dflop: invalid method %d" % meth)
            if len(raw) != rlen:
                sys.exit("duke3dflop: raw_len mismatch (%d != %d)" % (len(raw), rlen))
            if (zlib.adler32(raw) & 0xFFFFFFFF) != adler:
                sys.exit("duke3dflop: Adler-32 mismatch at %s block %d"
                         % (part_name, b))
            out_streams[fidx].extend(raw)
        if pos != len(blob):
            sys.exit("duke3dflop: trailing bytes in %s" % part_name)

    if bytes(out_streams[0]) != want_bin:
        sys.exit("duke3dflop: reconstructed DUKE32.BIN mismatch")
    if bytes(out_streams[1]) != want_grp:
        sys.exit("duke3dflop: reconstructed DUKE3D.GRP mismatch")
    print("duke3dflop: verify ok (4 disks, %d + %d bytes exact)"
          % (len(want_bin), len(want_grp)))
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("pack", help="Pack 4x 1.44 MB installer floppy images")
    p.add_argument("--inst", required=True)
    p.add_argument("--pkg", required=True)
    p.add_argument("--bin", required=True)
    p.add_argument("--grp", required=True)
    p.add_argument("--copying", required=True)
    p.add_argument("--buildlic", required=True)
    p.add_argument("--outdir", required=True)

    v = sub.add_parser("verify", help="Verify 4x 1.44 MB installer floppy images")
    v.add_argument("--outdir", required=True)
    v.add_argument("--bin", required=True)
    v.add_argument("--grp", required=True)

    a = ap.parse_args()
    if a.cmd == "pack":
        return cmd_pack(a)
    return cmd_verify(a)


if __name__ == "__main__":
    sys.exit(main())
